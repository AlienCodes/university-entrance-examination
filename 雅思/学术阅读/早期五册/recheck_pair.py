"""Recheck two existing renders against the pinned handouts without changing either input."""
from pathlib import Path
import sys, os, json, zipfile, shutil, tempfile, hashlib
from lesson5 import read, B, save, sha
from pairproof import prove_pairs
from translation_review import audit
from video_ready import verify
from publish import recover, prepare, check_movie, api

def load(p):
    return json.loads(p.read_bytes())

def check_media():
    from projection import decode, pages, finalvideo
    from read import spell, v
    run = ref['run']
    info = api('actions/runs/' + str(run))
    assert info['head_sha'] == ref['ref'] and info['conclusion'] == 'success'
    recover(run, pid)
    for a in ref['artifacts']:
        f = Path(str(a['id']) + '.zip')
        assert f.stat().st_size == a['bytes'] and 'sha256:' + sha(f) == a['digest']
    t = load(report)
    check_movie(t['film_sha256'])
    assert t['source_pdf_sha256'] == ref['pdf'] and not t.get('preview')
    assert t['film_sha256'] == sha(movie) and t['actual'] == ref['actual']
    assert t['review'] == ref['review']
    pcm = decode(movie)
    assert hashlib.sha256(pcm).hexdigest() == t['pcm']
    proof, _, errors = v.proof(pcm, t['sentences'])
    assert not errors, errors
    for stage in ('master', 'encoded', 'final_audio'):
        row = t[stage]
        assert row['certificate']['passed'] and row['loudness']['breath_count'] == 0
    assert proof['certificate']['mp3_sha256'] == t['final_audio']['certificate']['mp3_sha256']
    end = 0
    for r, m in zip(doc['rows'], t['sentences'], strict=True):
        assert m['k'] == pid+'-'+str(r['n']) and m['n'] == r['n']
        assert m['text'] == r['en'] and m['read'] == spell(r['en'])
        assert m['speaker'] == 'Aiden' and m['profile'] == v.IDENTITY and m['corr'] > .988
        assert v.diff(m['read'],m['final_text']) == m['final_diff']
        assert m['start'] > end and m['end'] > m['start']
        end = m['end']
        if m['final_diff']:
            print('LISTEN',m['k'],m['final_diff'],m['final_text'])
    assert abs(len(pcm)/48000-end-2) < .04
    with tempfile.TemporaryDirectory() as temp:
        states, thumbs = pages(pdf, t, Path(temp))
        result = finalvideo(movie, states, thumbs)
        assert result['checks'] == len(doc['rows'])+1 and result['frames'] == t['actual']['frames']
        print('MEDIA',pid,sha(movie),t['pcm'],result)
    save(dict(sha=sha(movie), pid=pid, run=run, pdf=sha(pdf), pcm=t['pcm'], checks=result,
              review=t['review'], screens=len(doc['rows']), pairs=ref['audit']['组'],
              bytes=movie.stat().st_size), out/(pid+'-media.json'))
    shutil.copy2(report,out/report.name)

def check_paper():
    from four_sets import make
    paper = Path(os.environ['SRC']) / (pid[1]+'.pdf')
    paper.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile('default.zip') as z:
        matched = [name for name in z.namelist() if name.lower().endswith('.pdf') and
                   hashlib.sha256(z.read(name)).hexdigest()==doc['source_sha256']]
        assert len(matched)==1
        paper.write_bytes(z.read(matched[0]))
    make(B/'已排版', pid)
    t = load(report)
    _, files = prepare(pid,dict(sha=t['film_sha256'], reviewed=t['review'],note='审核中，非正式发布'))
    manifest = B/'已排版'/(pid+'-check.json')
    print('BOOKS',pid,[(f['file'],f['pages']) for f in load(manifest)['files']])
    shutil.copy2(files[1], out/files[1].name)
    shutil.copy2(manifest, out/manifest.name)

if __name__=='__main__':
    task,pid = sys.argv[1:]
    ref = load(B/'交付/两部合成回读.json')[pid]
    doc = read(pid)
    code = '-'.join(pid[1::2])
    out = Path('checked')
    out.mkdir(exist_ok=True)
    movie = Path(code+'.mp4')
    report = Path(pid+'-timing.json')
    pdf, = (B/'已排版').glob(code+' */01 *.pdf')
    record = verify(pid,pdf)
    assert record['pairs']==prove_pairs(doc,pdf)
    assert ref['audit']==audit(pid,None,None,None,{})==record['audit']
    assert ref['pdf']==sha(pdf)
    {'media':check_media, 'paper':check_paper}[task]()
