"""Admit specifically reviewed films from checked-in page, audio and PDF records."""
from pathlib import Path
from contextlib import chdir
import tempfile,json,os,zipfile,hashlib
from lesson5 import B,read,save,sha
from video_ready import verify
from pairproof import prove_pairs
from translation_review import audit
from publish import api,recover,prepare,release_ready
from published_pairs import verify as match
from study import example,norm
import student_pack,handout_release,bundle_films,fitz
import subprocess as sp
branch=os.environ['GITHUB_REF_NAME']
assert branch=='codex/ielts-reading-5-1' and os.environ['GITHUB_REPOSITORY']==bundle_films.REPO
proof=B/'交付'
base=B/'已排版'
readfile=lambda p:json.loads(p.read_bytes())
cfg=readfile(B/'续发登记.json')
req=cfg['reviewed']
record=readfile(B/'篇章复核.json')['pending']
others=cfg.get('previously_checked',{})
assert not (set(record)&set(others))
record.update(others)
assert set(req)==set(record)
inputs=[]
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


def admit(pid,folder):
    r=record[pid]
    h=req[pid]
    code='-'.join(pid[1::2])
    history=proof/'逐篇终审'/pid
    checks=api('actions/runs/'+str(h['job_run']))
    assert checks['conclusion']=='success' and checks['head_branch']==branch
    assert checks['path']=='.github/workflows/ielts-5-1-proof-extra.yml'
    assert checks['head_sha']==h['source']
    timing=pid+'-timing.json'
    stamps=readfile(proof/timing)
    rep=readfile(history/(pid+'-media.json'))
    assert stamps['actual']==r['actual']==rep['checks']
    assert rep['sha']==stamps['film_sha256']==h['sha']
    assert rep['pcm']==stamps['pcm']==h['pcm']
    assert rep['review']==stamps['review']==r['review']
    assert sorted(set(stamps['review']+r['listen']))==h['heard']
    assert sorted(int(p.stem) for p in (history/'复听').glob('*.wav'))==h['heard']
    assert h['note'].strip() and len(h['heard'])>=len(stamps['review'])
    doc=read(pid)
    book=readfile(base/(pid+'-check.json'))
    assert book['source_sha256']==doc['source_sha256'] and book['id']==pid
    assert len(doc['rows'])==len(stamps['sentences'])==rep['screens']
    assert book['archive']['sha256']==h['book']
    assert [f['pages'] for f in book['files']]==h['pages']
    assert r['pdf']==rep['pdf']==stamps['source_pdf_sha256']
    folderpdf=base/(code+' '+doc['title_zh'])
    file=folderpdf/'01 视频同款精读.pdf'
    assert r['pdf']==sha(file)
    assert verify(pid,file)['pairs']==prove_pairs(doc,file)
    assert audit(pid,None,None,None,{})==r['audit']
    qs,syntax=example(pid)
    assert [str(q['i']) for q in qs]==list(doc['answers'])
    for i,p in enumerate(book['files']):
        f=folderpdf/p['file']
        assert sha(f)==p['sha256'] and f.stat().st_size==p['size']
        with fitz.open(f) as pdf:
            assert len(pdf)==len(pdf.get_toc())==p['pages']
            pages=[norm(pg.get_text()) for pg in pdf]
            if i==1:
                assert sum(len(pg.get_links()) for pg in pdf)>=len(qs)*2
                for q,s in zip(qs,pages[-len(qs):],strict=True):
                    row=doc['rows'][q['refs'][0]-1]
                    for val in (row['en'],row['zh'],q['stem'],q['infer'],q['mean'],doc['answers'][str(q['i'])].strip('*')):
                        assert norm(val) in s,(q['i'],val)
            if i==2:
                for t,s in zip(syntax,pages,strict=True):
                    row=doc['rows'][t['n']-1]
                    for val in (row['en'],row['zh'],t['s'],t['z'],t['trap'],t['main']):
                        assert norm(val) in s,(t['n'],val)
            if i==3:
                for q in qs:
                    assert norm(q['test']) in ''.join(pages[:4]) and norm(q['why']) in ''.join(pages[4:8])
    for r0,m in zip(doc['rows'],stamps['sentences'],strict=True):
        assert r0['en']==m['text'] and r0['n']==m['n']
    with chdir(folder):
        recover(r['run'],pid)
        assert sha(Path(timing))==sha(proof/timing)
        assert sha(Path(code+'.mp4'))==rep['sha']
        assert api('actions/runs/'+str(r['run']))['head_sha']==r['ref']
        for art in r['artifacts']:
            assert 'sha256:'+sha(Path(str(art['id'])+'.zip'))==art['digest']
        confirm=dict(sha=h['sha'],run=r['run'],ref=r['ref'],reviewed=r['review'],note=h['note'],release_branch=branch)
        prepare(pid,confirm)
        assert Path(code+'.mp4').stat().st_size==rep['bytes']
    print('ADMITTED',pid,h['sha'],h['pages'],len(qs),len(syntax))
    return confirm,dict(file=code+'.mp4',version='v1',sha256=h['sha'],size=rep['bytes'])

def main():
    first,second,prior=[readfile(B/x) for x in ['视频合集.json','视频增补.json','视频续包.json']]
    baseids=readfile(base/'首批50篇/内容核对.json')['ids']
    additional='C3T1P3 C4T4P3 C1T4P2 C4T1P2 C2T2P2 C1T4P3 C2T4P2 C1T3P1 C3T3P2 C2T3P3 C4T2P2 C3T4P2 C5T3P2 C2T3P2 C4T3P3 C1T3P3 C1T4P1 C5T4P3 C4T1P1 C2T2P3 C5T2P3 C5T3P1 C5T4P1 C1T2P1 C3T4P3'.split()
    n=cfg['count']
    assert 50<n<=60 and set(baseids).isdisjoint(req)
    with tempfile.TemporaryDirectory() as tmp:
        results={}
        films={f['file']:f for f in prior['files']}
        for pid in req:
            path=Path(tmp)/pid
            path.mkdir()
            results[pid],entry=admit(pid,path)
            assert entry==films.setdefault(entry['file'],entry)
        assert len(films)==n-48
        key=lambda r:(-int(r['file'][0]),r['file'][2:5])
        pack=dict(tag=f'ielts-reading-5-1-plus-48-to-{n}-v1',base=[first['tag'],second['tag']],files=sorted(films.values(),key=key))
        name=bundle_films.after_48(pack,first,second)
        for item in pack['files']:
            pid='C%sT%sP%s'%tuple(item['file'][:5].split('-'))
            if pid not in baseids:additional.append(pid)
        student_pack.make(additional=additional)
        b=handout_release.load()
        home=base/f'首批{n}篇'
        summary=readfile(home/'内容核对.json')
        assert b['pdf']==4*n+4 and len(b['ids'])==n and summary['page_total']==b['pages']==cfg['pages']
        for k,val in cfg['stats'].items():assert summary['body'][k]==val,(k,summary['body'][k],val)
        inputs.extend([home/'00 从这里开始.html',home/'内容核对.json',B/'讲义合集.json'])
        rows=sorted(first['files']+second['files']+pack['files'],key=key)
        matches=match(rows,b)
        assert [p['篇号'] for p in matches]==b['ids']
        write(B/'视频续包.json',pack)
        write(proof/f'前{n}部画面与讲义对应.json',matches)
        pin=push(f'保存{n}篇阅读讲义与三包互不重复的影片摘要')
        individual={}
        for pid,confirm in results.items():
            tag='ielts-reading-5-1-'+'-'.join(pid[1::2])+'-v1'
            pins=[x['object']['sha'] for x in api('git/matching-refs/tags/'+tag) if x['ref']=='refs/tags/'+tag]
            confirm['release_commit']=pins[0] if pins else pin
            with chdir(Path(tmp)/pid):
                release_ready(pid,confirm)
                _,files=prepare(pid,confirm)
                individual[pid]=download(tag,files)
        write(proof/f'已发布-{n}篇增量.json',results)
        write(proof/f'{n}篇新增单篇下载实测.json',individual)
        push(f'登记{n}篇中新增单篇附件的公开下载与签名')
        bundle_films.main(continuation=True)
        videos=download(pack['tag'],[Path(name),Path(name).with_suffix('.sha256')])
        handout_release.main()
        z=Path(f'IELTS-Reading-First-{n}.zip')
        books=download(b['tag'],[z,z.with_suffix('.sha256')])
        handout_release.verify(z,b)
        assert sha(z)==summary['sha256']
        write(proof/f'{n}篇续包与讲义下载实测.json',videos+books)
        push(f'实测至第{n}篇的视频续包和完整讲义')

if __name__=='__main__':main()
