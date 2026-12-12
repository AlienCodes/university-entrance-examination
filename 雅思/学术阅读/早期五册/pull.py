"""Restore only SHA-bound audio from the named run on this branch; no cross-lesson fallbacks."""
from pathlib import Path
import sys,json,os,subprocess,zipfile,hashlib,time
from lesson5 import B,read,sha
BASE='repos/'+os.environ.get('GITHUB_REPOSITORY','AlienCodes/university-entrance-examination')+'/actions/'
def get(path):
    return json.loads(subprocess.check_output(['gh','api',BASE+path]))
def pull(pid,run,missing=()):
    root=Path('source')
    root.mkdir(exist_ok=True)
    name=f'reading-{pid}-'
    info=get(f'runs/{run}')
    assert info['head_branch']=='codex/ielts-reading-5-1' and info['path']==('.github/workflows/ielts-5-1-history.yml' if pid=='C3T1P1' else '.github/workflows/ielts-5-1-aiden.yml'),info['path']
    for _ in range(128):
        jobs=[]
        for page in range(1,4):
            batch=get(f'runs/{run}/artifacts?per_page=100&page={page}')['artifacts']
            jobs.extend(a for a in batch if a['name'].startswith(name) and not a['expired'])
            if len(batch)<100:break
        if len(jobs)==3:break
        if get(f'runs/{run}')['status']=='completed':raise ValueError(('Missing audio',pid))
        print(pid,'awaiting verified recording',len(jobs),flush=True)
        time.sleep(45)
    assert {a['name'] for a in jobs}=={name+str(i) for i in range(3)}
    for a in jobs:
        p=Path(str(a['id'])+'.zip')
        for trial in range(4):
            with p.open('wb') as f:rc=subprocess.run(['gh','api',BASE+f"artifacts/{a['id']}/zip"],stdout=f).returncode
            if rc==0 and 'sha256:'+sha(p)==a['digest']:break
            time.sleep(4)
        assert 'sha256:'+sha(p)==a['digest']
        with zipfile.ZipFile(p) as z:
            for f in z.namelist():
                path=Path(f)
                assert '..' not in path.parts and len(path.parts)<=2 and not path.is_absolute()
                if f.endswith('/'):continue
                assert path.suffix in ['.json','.flac'] and path.stem.isdigit()
                dst=root/pid/path.name
                dst.parent.mkdir(exist_ok=True)
                assert not dst.exists()
                dst.write_bytes(z.read(f))
    required=set(range(1,len(read(pid)['rows'])+1))
    assert set(missing) <= required and len(set(missing))==len(missing)
    assert {int(p.stem) for p in (root/pid).glob('*.flac')}==required-set(missing)
if __name__=='__main__':pull(sys.argv[1],int(sys.argv[2]))
