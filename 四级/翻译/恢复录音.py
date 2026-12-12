"""Restore only hash-matched takes from one of this repository's recorded jobs."""
from corpus import *
import subprocess,tempfile,zipfile,os
def restore(k):
    r=json.loads((HERE/'制作请求.json').read_text()).get('archives',{}).get(k)
    if not r:return
    assert k in {t['id'] for t in lessons()}
    assert re.fullmatch('[0-9a-f]{64}',r['sha']) and str(r['id']).isdecimal()
    out=ROOT/'takes';out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        f=Path(td)/'takes.zip'
        with f.open('wb') as h:
            subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{r['id']}/zip"],stdout=h,check=True)
        assert sha(f)==r['sha']
        with zipfile.ZipFile(f) as z:
            for j in z.namelist():
                if not re.fullmatch(r'(?:takes/)?[0-9a-f]{64}\.json',j):continue
                meta=json.loads(z.read(j))
                if meta['k'].partition(':')[0]!=k:continue
                a=j[:-5]+'.flac'
                content=z.read(a)
                assert hashlib.sha256(content).hexdigest()==meta['sha']
                (out/Path(a).name).write_bytes(content)
                (out/Path(j).name).write_bytes(z.read(j))
                print('restored',meta['k'])
if __name__=='__main__': restore(sys.argv[1])
