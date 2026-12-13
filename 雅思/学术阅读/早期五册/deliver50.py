"""Publish only the two reviewed jobs. Reuse exact files on retries and check all public downloads."""
from pathlib import Path
import json, os, re, shutil, sys, tempfile, subprocess as sp, zipfile, io, hashlib
from lesson5 import B, read, save, sha
from study import example, norm
from pairproof import prove_pairs
from video_ready import verify
from publish import api, recover, prepare, release_ready
from published_pairs import verify as match
from translation_review import audit
import fitz, student_pack, handout_release, bundle_films
from contextlib import chdir

branch=os.environ['GITHUB_REF_NAME']
assert branch=='codex/ielts-reading-5-1' and os.environ['GITHUB_REPOSITORY']==bundle_films.REPO
req=json.loads((B/'第二十八批发布.json').read_bytes())
required=json.loads((B/'交付/两部合成回读.json').read_bytes())
assert set(req)==set(required)=={'C1T2P1','C3T4P3'}
proof=B/'交付'
base=B/'已排版'
old=json.loads((proof/'四十八篇交叉验收.json').read_bytes())
readfile=lambda f:json.loads(f.read_bytes())
reports=[]
config={}
inputs=[]
def put(path,raw):
    if path.is_file():assert path.read_bytes()==raw,path
    else:path.write_bytes(raw)
def retrieve(pid,folder):
    h=req[pid];ref=required[pid];code='-'.join(pid[1::2])
    run=api(f"actions/runs/{h['run']}")
    assert run['head_sha']==h['ref'] and run['conclusion']=='success'
    assert run['head_branch']==branch and run['path']=='.github/workflows/ielts-5-1-pair-proof.yml'
    a=api('actions/artifacts/'+str(h['artifact']))
    assert a['workflow_run']['id']==h['run'] and a['name']=='checked-'+pid and not a['expired']
    raw=sp.check_output(['gh','api',f"repos/{bundle_films.REPO}/actions/artifacts/{a['id']}/zip"])
    assert len(raw)==a['size_in_bytes']==h['size'] and 'sha256:'+hashlib.sha256(raw).hexdigest()==a['digest']==h['digest']
    bookfile=f'IELTS-{code}-Reading-PDF.zip'
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert len(z.namelist())==4 and not z.testzip()
        for name in (bookfile,pid+'-check.json'):put(base/name,z.read(name))
        timing=pid+'-timing.json'
        put(proof/timing,z.read(timing))
        rep=json.loads(z.read(pid+'-media.json'))
    doc=read(pid);questions,syntax=example(pid)
    assert [str(q['i']) for q in questions]==list(doc['answers'])
    d=readfile(base/(pid+'-check.json'))
    assert d['source_sha256']==doc['source_sha256']
    assert d['archive']['sha256']==h['pdfzip']==sha(base/bookfile)
    name=code+' '+doc['title_zh']
    with zipfile.ZipFile(base/bookfile) as z:
        assert not z.testzip() and len(z.namelist())==4
        for idx,(p,f) in enumerate(zip(d['files'],sorted(z.namelist()),strict=True)):
            assert f==name+'/'+p['file'] and re.fullmatch('0'+str(idx+1)+r' [^/]+\.pdf',p['file'])
            dest=base/f
            put(dest,z.read(f))
            assert sha(dest)==p['sha256'] and dest.stat().st_size==p['size']
            with fitz.open(dest) as pdf:
                assert len(pdf)==p['pages']==len(pdf.get_toc())==h['pages'][idx]
                texts=[norm(pg.get_text()) for pg in pdf]
                assert all('�' not in t for t in texts)
                if idx==0:
                    assert verify(pid,dest)['pairs']==prove_pairs(doc,dest)
                    assert sha(dest)==ref['pdf']==rep['pdf']
                    assert audit(pid,None,None,None,{})==ref['audit']
                if idx==1:
                    for n,q in enumerate(questions):
                        t=texts[len(pdf)-len(questions)+n]
                        r=doc['rows'][q['refs'][0]-1]
                        for s in (q['stem'],q['mean'],q['infer'],r['en'],r['zh'],doc['answers'][str(q['i'])].strip('*')):
                            assert norm(s) in t,(q['i'],s)
                    assert sum(len(pg.get_links()) for pg in pdf)>=2*len(questions)
                if idx==2:
                    for item,t in zip(syntax,texts,strict=True):
                        row=doc['rows'][item['n']-1]
                        assert all(norm(v) in t for v in (row['en'],row['zh'],item['trap'],item['s'],item['z']))
                if idx==3:
                    assert all(norm(q['test']) in ''.join(texts[:4]) and norm(q['why']) in ''.join(texts[4:8]) for q in questions)
            inputs.append(dest)
    inputs.extend([base/(pid+'-check.json'),base/bookfile,proof/timing])
    r=readfile(proof/timing)
    assert rep['sha']==h['movie']==r['film_sha256'] and rep['pcm']==r['pcm']==h['pcm']
    assert rep['review']==r['review']==ref['review']
    assert rep['checks']['checks']==r['actual']['checks']==len(doc['rows'])+1 and rep['checks']['max_error']<3
    for row,m in zip(doc['rows'],r['sentences'],strict=True):
        assert row['en']==m['text'] and row['n']==m['n'] and m['speaker']=='Aiden'
        if pid=='C3T4P3':
            allowed={('programme','program'),('programmes','programs'),('organised','organized'),('organisation','organization'),('endeavoured','endeavored'),('labelled','labeled')}
            assert all(tuple(diff) in allowed for diff in m['final_diff']),m['n']
    assert r['source_pdf_sha256']==ref['pdf']
    with chdir(folder):
        recover(ref['run'],pid)
        assert sha(Path(timing))==sha(proof/timing)
        assert sha(Path(code+'.mp4'))==h['movie']
        assert api('actions/runs/'+str(ref['run']))['head_sha']==ref['ref']
        for art in ref['artifacts']:
            assert 'sha256:'+sha(Path(str(art['id'])+'.zip'))==art['digest']
        cfg=dict(sha=h['movie'],run=ref['run'],ref=ref['ref'],reviewed=r['review'],note=h['note'],release_branch=branch)
        prepare(pid,cfg)
    rep.update(video=r['actual'],archive=next(m['digest'][7:] for m in ref['artifacts'] if m['name'].endswith('4K')),
               复核运行=h['run'],核听说明=h['note'],原音复听屏号=list(range(1,1+len(doc['rows']))))
    reports.append(rep)
    config[pid]=cfg
    print('ADMITTED',pid,rep['sha'],h['pages'],len(questions),len(syntax))

def write(f,d):
    save(d,f)
    inputs.append(f)

def push(message):
    for path in inputs:
        assert path.is_file() and path.is_relative_to(B)
    sp.run(['git','add','--sparse','-f','--',*map(str,inputs)],check=True)
    inputs.clear()
    if sp.run(['git','diff','--cached','--quiet']).returncode:
        sp.run(['git','config','user.name','github-actions[bot]'],check=True)
        sp.run(['git','config','user.email','41898282+github-actions[bot]@users.noreply.github.com'],check=True)
        sp.run(['git','commit','-qm',message],check=True)
        sp.run(['git','push','origin','HEAD:refs/heads/'+branch],check=True)
    return sp.check_output(['git','rev-parse','HEAD'],text=True).strip()

def download(tag,files):
    r=api('releases/tags/'+tag)
    assert not r['draft'] and not r['prerelease'] and r['tag_name']==tag
    assets={v['name']:v for v in r['assets']}
    assert len(assets)==len(files) and set(assets)=={f.name for f in files}
    rows=[]
    for path in files:
        a=assets[path.name]
        url=f'https://github.com/{bundle_films.REPO}/releases/download/{tag}/{path.name}'
        assert a['browser_download_url']==url
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/path.name
            sp.run(['curl','--retry','4','--retry-all-errors','--max-time','350','-fsSL','-o',str(p),url],check=True)
            sig=sha(p)
            assert p.stat().st_size==a['size']==path.stat().st_size and sig==sha(path) and 'sha256:'+sig==a['digest']
            if path.suffix=='.zip':
                with zipfile.ZipFile(p) as z:assert not z.testzip()
            if path.suffix=='.mp4':
                streams=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_streams',str(p)]))['streams']
                assert len(streams)==2 and streams[0]['width']==3840 and streams[0]['height']==2160 and streams[1]['codec_name']=='aac'
            print('PUBLIC',path.name,a['size'],sig,url,flush=True)
            rows.append(dict(file=path.name,size=a['size'],sha256=sig,url=url))
    return rows

def collect():
    extra='C3T1P3 C4T4P3 C1T4P2 C4T1P2 C2T2P2 C1T4P3 C2T4P2 C1T3P1 C3T3P2 C2T3P3 C4T2P2 C3T4P2 C5T3P2 C2T3P2 C4T3P3 C1T3P3 C1T4P1 C5T4P3 C4T1P1 C2T2P3 C5T2P3 C5T3P1 C5T4P1 C1T2P1 C3T4P3'.split()
    student_pack.make(additional=extra)
    b=handout_release.load()
    summary=readfile(base/'首批50篇/内容核对.json')
    assert b['pdf']==204 and len(b['ids'])==50 and b['pages']==4103
    assert summary['body']['items']==657 and summary['body']['terms']==8006 and summary['body']['screens']==1806
    inputs.extend([base/'首批50篇/00 从这里开始.html',base/'首批50篇/内容核对.json',B/'讲义合集.json'])
    first=readfile(B/'视频合集.json')
    second=readfile(B/'视频增补.json')
    more=[dict(file='-'.join(v['pid'][1::2])+'.mp4',version='v1',sha256=v['sha'],size=v['bytes']) for v in reports]
    key=lambda r:(-int(r['file'][0]),r['file'][2:5])
    pack=dict(tag='ielts-reading-5-1-plus-48-to-50-v1',base=[first['tag'],second['tag']],files=sorted(more,key=key))
    name=bundle_films.after_48(pack,first,second)
    rows=sorted(first['files']+second['files']+more,key=key)
    matches=match(rows,b)
    assert [p['篇号'] for p in matches]==b['ids']
    write(B/'视频续包.json',pack)
    write(proof/'前50部画面与讲义对应.json',matches)
    write(proof/'第二十八批核验.json',reports)
    return pack,name,b,summary


def main():
    with tempfile.TemporaryDirectory() as tmp:
        dirs={pid:Path(tmp)/pid for pid in req}
        for pid,dest in dirs.items():
            dest.mkdir()
            retrieve(pid,dest)
        pack,name,b,summary=collect()
        src=push('保存第49和50篇四本讲义与50篇核验清单')
        print('PRESERVED',src)
        individual={}
        for pid,cfg in config.items():
            tag='ielts-reading-5-1-'+'-'.join(pid[1::2])+'-v1'
            pins=[x['object']['sha'] for x in api('git/matching-refs/tags/'+tag) if x['ref']=='refs/tags/'+tag]
            cfg.update(release_commit=pins[0] if pins else src)
            with chdir(dirs[pid]):
                release_ready(pid,cfg)
                _,files=prepare(pid,cfg)
                individual[pid]=download(tag,files)
        write(proof/'第二十八批公开下载实测.json',individual)
        write(proof/'已发布-第二十八批.json',config)
        push('记录两个单篇正式版本和八个附件的实测信息')
        bundle_films.main(continuation=True)
        videos=download(pack['tag'],[Path(name),Path(name).with_suffix('.sha256')])
        write(proof/'两部续包下载实测.json',videos)
        handout_release.main()
        z=Path('IELTS-Reading-First-50.zip')
        books=download(b['tag'],[z,z.with_suffix('.sha256')])
        handout_release.verify(z,b)
        assert sha(z)==summary['sha256']
        write(proof/'首批五十篇讲义下载实测.json',books)
        push('实测两部续包、50篇讲义及逐文件校验清单')

if __name__=='__main__':main()
