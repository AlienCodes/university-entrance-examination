"""Check the real 4K drafts, make a lossless listening copy and flag risky lines.
These reports cannot be substituted for reviewed publication assets.
"""
from pathlib import Path
import hashlib, json, math, os, re, subprocess as sp, sys, zipfile
from projection import decode, finalvideo, pages

B=Path(__file__).resolve().parent
def load(p):
    return json.loads(p.read_bytes())

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def fetch(pid,rec,kind,folder):
    key=f'proof-{pid}-{kind}'
    spec=rec['附件'][key]
    api='repos/'+os.environ['GITHUB_REPOSITORY']+'/actions/artifacts/'+str(int(spec['id']))
    meta=json.loads(sp.check_output(['gh','api',api]))
    assert meta['workflow_run']['id']==rec['run'] and meta['name']==key and not meta['expired']
    assert meta['size_in_bytes']==spec['size_in_bytes'] and meta['digest']==spec['digest']
    target=folder/(kind+'.zip')
    for _ in range(3):
        with target.open('wb') as f:
            if sp.run(['gh','api',api+'/zip'], stdout=f).returncode==0 and 'sha256:'+sha(target)==spec['digest']:
                break
    else:
        raise ValueError('下载附件校验失败 '+key)
    with zipfile.ZipFile(target) as z:
        assert not z.testzip()
        for item in z.infolist():
            if item.is_dir():continue
            n=Path(item.filename).name
            if n.endswith(('.pdf','.mp4','.json')):
                file=folder/n
                assert not file.exists()
                file.write_bytes(z.read(item))

def review(pid,rec,rows,m):
    assert m['preview'] is True and m['film_sha256']==rec['合成报告内MP4'] and m['source_pdf_sha256']==rec['pdf']
    for stage in ('master','encoded','final_audio'):
        assert m[stage]['certificate']['passed'] and not m[stage]['loudness']['breath_count']
    assert len(m['sentences'])==rec['屏']==len(rows)
    assert m['review']==rec['需听']
    end=0
    for i,(s,r) in enumerate(zip(m['sentences'],rows,strict=True),1):
        assert s['n']==i==r['n'] and s['k']==f'{pid}-{i}' and s['text']==r['en']
        assert end<s['start']<s['end'] and s['speaker']=='Aiden' and s['final_text']
        assert s['corr']>.98 and bool(s['final_diff'])==(i in m['review'])
        end=s['end']
        assert r['zh'] and r['v'] and all(a in r['en'] and b in r['zh'] for a,b in r['v'])
    assert abs(m['duration']-end-2)<.04
    assert sum(len(r['v']) for r in rows)==rec['词组']

def main(pid):
    refs=load(B/'交付/校样回读.json')['逐篇']
    rec=refs[pid]
    folder=Path('playback')
    folder.mkdir()
    out=Path('listening')
    out.mkdir()
    src=B/'片审输入'/(pid+'.json')
    assert sha(src)==rec['片审输入']
    rows=load(src)
    for key in ('report','4K'):
        fetch(pid,rec,key,folder)
    movie,=folder.glob('*.mp4')
    pdf,=folder.glob('*.pdf')
    m=load(folder/(pid+'-timing.json'))
    review(pid,rec,rows,m)
    assert sha(movie)==m['film_sha256'] and sha(pdf)==m['source_pdf_sha256']
    audio=decode(movie)
    assert hashlib.sha256(audio).hexdigest()==m['pcm']
    flac=out/(pid+'.flac')
    sp.run(['ffmpeg','-loglevel','error','-i',str(movie),'-vn','-c:a','flac','-sample_fmt','s32',str(flac)],check=True)
    assert len(decode(flac))==len(audio)
    # Verify actual screen contents on both sides, not just the header/first frame.
    states,thumbs=pages(pdf,m,folder)
    tests=finalvideo(movie,states,thumbs)
    assert tests['checks']==len(rows)+1
    report={'pid':pid,'stage':'校样回读，尚未终审','video':sha(movie),'pdf':sha(pdf),'pcm':m['pcm'],
            'pages':tests,'terms':rec['词组'],'flac':sha(flac),'source':sha(src),'sentences':[]}
    for r,s in zip(rows,m['sentences'],strict=True):
        report['sentences'].append(dict(n=r['n'],en=r['en'],zh=r['zh'],v=r['v'],start=s['start'],end=s['end'],
            heard=s['final_text'],changes=s['final_diff'],number_or_scope=re.findall(r"\d[\d,.]*|\b(?:no|not|only|never|unless|except|may|might|than|less|more|before|after|most|over|under)\b",r['en'],re.I)))
    (out/(pid+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=1)+'\n')
    print(pid,tests,rec['词组'],rec['需听'],flush=True)
if __name__=='__main__':
    main(sys.argv[1])
