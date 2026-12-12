"""Anonymous re-download and hash check of every attachment and every lesson asset."""
import hashlib,json,sys,zipfile,io,time,urllib.request
from pathlib import Path
import fitz
HERE=Path(__file__).resolve().parent
PUBLIC='https://github.com/AlienCodes/university-entrance-examination/releases/download/cet6-translation-4k-2021-2026/'
def get(name):
    for i in range(4):
        try:
            with urllib.request.urlopen(PUBLIC+name+'?v='+str(time.time_ns()),timeout=120) as stream:
                assert stream.status==200
                return stream.read()
        except (OSError,TimeoutError):
            if i==3:raise
            time.sleep(2**i)
def verify(folder):
    r=json.loads((HERE/'video-audit.json').read_text())
    out=[]
    links=sorted(folder.glob('*'))
    assert len(links)==5
    for f in links:
        public=get(f.name)
        h=hashlib.sha256(public).hexdigest()
        assert len(public)==f.stat().st_size
        assert h==hashlib.sha256(f.read_bytes()).hexdigest()
        if f.suffix=='.zip':
            with zipfile.ZipFile(io.BytesIO(public)) as z:
                assert len(z.namelist())==95
                assert z.read('查题目录.csv')==(folder/'CET6-Translation-Index.csv').read_bytes()
                assert len({a.split('/')[0] for a in z.namelist() if '/' in a})==31
                for k,n,d in r['entries']:
                    assert n==z.getinfo(k).file_size and hashlib.sha256(z.read(k)).hexdigest()==d
                assert sum(k.endswith('.mp4') for k in z.namelist())==31
                assert sum(k.endswith('.pdf') for k in z.namelist())==62
        if f.suffix=='.pdf':
            assert len(fitz.open(stream=public,filetype='pdf'))==(250 if 'Slides' in f.name else 136)
        out.append(dict(url=PUBLIC+f.name,bytes=len(public),sha256=h));print(f.name,len(public),h,flush=True)
    return out
if __name__=='__main__':
    files=verify(Path(sys.argv[1]))
    (HERE/'公开下载校验.json').write_text(json.dumps(files,indent=1,ensure_ascii=False)+'\n')
