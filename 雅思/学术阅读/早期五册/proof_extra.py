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

def previous_if_audio_only():
    """Allow only a rejected, unpublished film with immutable text, timing and print."""
    if 'retired' not in ref:
        return
    oldref = ref['retired']
    prior = B/'交付'/'逐篇终审'/pid/(pid+'-media.json')
    prior_meta = load(prior)
    old = load(B/'交付'/report.name)
    assert pid=='C2T4P3' and oldref['sentence']==8
    assert oldref['run']==prior_meta['run']==49112878385
    assert oldref['sha']==prior_meta['sha']==old['film_sha256']
    assert oldref['sha'] in load(B/'退回成片.json')
    assert ref['run'] != oldref['run'] and ref['pdf']==prior_meta['pdf']==old['source_pdf_sha256']
    assert not api('git/matching-refs/tags/ielts-reading-5-1-'+code+'-v1')
    assert oldref['book']==load(B/'已排版'/(pid+'-check.json'))['archive']['sha256']
    assert sha(B/'已排版'/('IELTS-'+code+'-Reading-PDF.zip'))==oldref['book']
    assert all(pid != x['篇号'] for x in load(B/'交付'/'前52部画面与讲义对应.json'))
    return old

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
    old = previous_if_audio_only()
    if old:
        assert old['film_sha256'] != t['film_sha256'] and old['pcm'] != t['pcm']
        assert len(old['sentences']) == len(t['sentences']) == 42
        for m,n in zip(old['sentences'], t['sentences'], strict=True):
            for field in ('text','read','start','end','speaker','profile','k','n','p'):
                assert m[field]==n[field], (field,m['k'])
            if n['n'] != 8:
                assert m['sha']==n['sha']
            else:
                assert m['sha'] != n['sha'] and not n['final_diff']
        print('Confirmed 41 unchanged sources, one corrected, timing identical.')
    print('MOVIE',sha(movie),movie.stat().st_size)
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
    import subprocess, numpy as np
    from scipy.io.wavfile import write
    import soxr
    folder=out/'复听'
    folder.mkdir(exist_ok=True)
    for m in t['sentences']:
        if m['final_diff'] or m['n'] in ref['listen']:
            i,j=[round(m[k]*48000) for k in ('start','end')]
            clip=pcm[i:j]
            file=folder/('%03d.wav'%m['n'])
            if clip.dtype.kind=='i':clip=clip.astype('float32')/32768
            write(file,24000,(np.clip(soxr.resample(clip,48000,24000),-1,1)*32767).astype('int16'))
            print('HEAR',m['n'],sha(file))


def check_paper():
    from four_sets import make
    paper = Path(os.environ['SRC']) / (pid[1]+'.pdf')
    paper.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile('default.zip') as z:
        matched = [name for name in z.namelist() if name.lower().endswith('.pdf') and
                   hashlib.sha256(z.read(name)).hexdigest()==doc['source_sha256']]
        assert len(matched)==1
        paper.write_bytes(z.read(matched[0]))
    # Preserve the printed question boundaries and a readable check copy from each page.
    import fitz
    outdir=out/'页图'
    outdir.mkdir(exist_ok=True)
    with fitz.open(paper) as src:
        for page in doc['pages']:
            pg=src[int(page)-1]
            print('PAGE',page,pg.rect,[(w[4],round(w[0],1),round(w[1],1)) for w in pg.get_text('words') if 'uestions' in w[4]])
        if pid=='C2T4P3':
            assert doc['key_page']==74
            pg=src[doc['key_page']-1]
            print('KEY PAGE',pg.rect,[(w[4],int(w[0]),int(w[1])) for w in pg.get_text('words') if w[4] in ('Apollo','century','genome','27','28')])
            pg.get_pixmap(matrix=fitz.Matrix(1.9,1.9)).save(outdir/'核对答案74.png')
    if previous_if_audio_only():
        from four_sets import prove, sheets
        from study import example
        qs,_ = example(pid)
        sheets(doc,qs)
        # Prove writes a zip with local mtime. Never overwrite the previously checked book.
        with tempfile.TemporaryDirectory() as work:
            staged = Path(work)/pdf.parent.name
            shutil.copytree(pdf.parent, staged)
            prove(staged,len(doc['sheets']))
            assert load(staged.parent/(pid+'-check.json'))['files']==load(pdf.parent.parent/(pid+'-check.json'))['files']
    else:
        make(B/'已排版', pid)
    paper_folder=pdf.parent
    with fitz.open(paper_folder/'02 逐题解析.pdf') as notes:
        for n in range(len(notes)-len(doc['answers'])-1):
            notes[n].get_pixmap(matrix=fitz.Matrix(1.1,1.1)).save(outdir/('题'+str(n+1)+'.png'))
    t = load(report)
    _, files = prepare(pid,dict(sha=t['film_sha256'], reviewed=t['review'],note='审核中，非正式发布'))
    manifest = B/'已排版'/(pid+'-check.json')
    print('BOOKS',pid,[(f['file'],f['pages']) for f in load(manifest)['files']])
    shutil.copy2(files[1], out/files[1].name)
    shutil.copy2(manifest, out/manifest.name)

def store_checked():
    import subprocess as sp
    branch=os.environ['GITHUB_REF_NAME']
    assert branch=='codex/ielts-reading-5-1'
    checks=B/'交付'/'逐篇终审'/pid
    old = previous_if_audio_only()
    if old:
        assert (checks/'复听').is_dir() and (checks/'页图').is_dir()
        for name in ('复听','页图'):
            assert sorted(f.name for f in (out/name).iterdir()) == sorted(f.name for f in (checks/name).iterdir())
    else:
        assert not checks.exists()
        checks.mkdir(parents=True)
    items=[]
    for name in ('复听','页图'):
        shutil.copytree(out/name,checks/name,dirs_exist_ok=bool(old))
    for f in out.glob('*-media.json'):shutil.copyfile(f,checks/f.name)
    auditfile=B/'交付'/report.name
    if not old:
        assert not auditfile.exists()
    shutil.copyfile(out/report.name,auditfile)
    assert sha(auditfile)==sha(report)
    book=B/'已排版'
    mark=book/(pid+'-check.json')
    docmeta=load(mark)
    assert docmeta['id']==pid and len(docmeta['files'])==4
    assert sha(pdf)==docmeta['files'][0]['sha256']==ref['pdf']
    items=[auditfile,mark,book/('IELTS-'+code+'-Reading-PDF.zip')]
    for item in docmeta['files']:
        path=pdf.parent/item['file']
        assert sha(path)==item['sha256']
        items.append(path)
    items.extend(f for f in checks.rglob('*') if f.is_file())
    for f in items:assert f.is_relative_to(B) and f.is_file()
    sp.run(['git','add','--sparse','-f','--',*map(str,items)],check=True)
    sp.run(['git','config','user.name','github-actions[bot]'],check=True)
    sp.run(['git','config','user.email','41898282+github-actions[bot]@users.noreply.github.com'],check=True)
    sp.run(['git','commit','-qm','保存 '+pid+' 印本、四册、逐句音轨与复听选段，待人工终审'],check=True)
    sp.run(['git','push','origin','HEAD:refs/heads/'+branch],check=True)

if __name__=='__main__':
    task,pid = sys.argv[1:]
    ref = load(B/'篇章复核.json')['pending'][pid]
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
    {'media':check_media, 'paper':check_paper, 'store':store_checked}[task]()
