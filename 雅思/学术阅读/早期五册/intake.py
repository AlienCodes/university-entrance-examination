"""Fetch a batch by exact branch, run, artifact name and hash, never by folder order."""
import os,sys,time,hashlib,json,zipfile,subprocess as sp,re
from pathlib import Path
BASE='repos/'+os.environ.get('GITHUB_REPOSITORY','AlienCodes/university-entrance-examination')+'/actions/'
def api(p):
    for t in range(5):
        try:return json.loads(sp.check_output(['gh','api',BASE+p]))
        except sp.CalledProcessError:
            if t==4:raise
            time.sleep(4*(t+1))
def ingest(run,kind,b,p,to,workflow,expected):
    d=api('runs/'+str(run))
    assert d['head_branch']=='codex/ielts-reading-5-1' and d['path']==f'.github/workflows/ielts-5-1-{workflow}.yml'
    name=f'{kind}-C{b}-P{p}'
    for step in range(255):
        arts=[r for r in api(f'runs/{run}/artifacts?per_page=100')['artifacts'] if r['name']==name and not r['expired']]
        if arts:break
        if api('runs/'+str(run))['status']=='completed':
            if kind=='notes':
                print(name,'题句初稿未上传，从本篇试卷重新推导')
                return
            raise ValueError((name,run))
        time.sleep(50)
    assert len(arts)==1
    a=arts[0];dst=Path(to);dst.mkdir(parents=True,exist_ok=True)
    file=dst/(name+'.zip')
    for k in range(5):
        with file.open('wb') as out:
            code=sp.run(['gh','api',BASE+f"artifacts/{a['id']}/zip"],stdout=out).returncode
        if code==0 and 'sha256:'+hashlib.sha256(file.read_bytes()).hexdigest()==a['digest']:break
        time.sleep(5)
    assert 'sha256:'+hashlib.sha256(file.read_bytes()).hexdigest()==a['digest']
    take={f'C{b}T{t}P{p}' for t in range(1,5)}-set(expected)
    with zipfile.ZipFile(file) as z:
        assert z.testzip() is None
        for info in z.infolist():
            key=Path(info.filename).stem
            if key in take and info.filename==key+'.json':
                data=z.read(info)
                assert json.loads(data)
                (dst/info.filename).write_bytes(data)
                take.remove(key)
    if kind!='notes':assert not take,take
    elif take:print('本组需独立推导缺失题句',sorted(take))
    print(run,name,a['id'],a['digest'])
if __name__=='__main__':
    run,kind,b,p,dst=sys.argv[1:]
    exclusions=[p.stem for p in Path(__file__).resolve().parent.glob('C?T?P?.txt')]
    ingest(int(run),kind,int(b),int(p),dst,dict(cross='review',notes='guides',align='align')[kind],exclusions)
