"""Split the approved release without rerendering or re-encoding any files."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile,ZipInfo
import json,sys,urllib.request,time,subprocess
BASE=Path(__file__).resolve().parent
REPO='AlienCodes/university-entrance-examination'
PUBLIC=f'https://github.com/{REPO}/releases/download/'
ORIGINAL='CET6-Translation-2021-2026-4K.zip'
TAG='cet6-translation-4k-2021-2026'
OUTPUT=[
('cet6-translation-videos-only-2021-2026','CET6-Translation-31-Videos-4K.zip','六级翻译真题精读 · 纯视频版｜31 部 4K MP4','解压后直接得到 31 部 3840 × 2160 的 MP4。按时间倒序和套次排列，文件名保留序号、年份、月份、套次和主题。'),
('cet6-translation-pdfs-only-2021-2026','CET6-Translation-31-Handouts.zip','六级翻译真题精读 · 纯讲义版｜31 套 62 份 PDF','按题分成 31 个文件夹，每个文件夹仅含两份 PDF，分别是视频同款课件和逐句拆解讲义。文件夹名称与对应视频名称一致。')]
def require(ok,what):
    if not ok: raise ValueError(what)
def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def fetch(url,output):
    for n in range(4):
        try:
            with urllib.request.urlopen(url,timeout=150) as inp,output.open('wb') as f:
                require(inp.status==200,url)
                while chunk:=inp.read(1024*1024):f.write(chunk)
            return
        except OSError:
            if n==3:raise
            time.sleep(3+n)
def expected(i):
    audited=json.loads((BASE/'video-audit.json').read_text())['entries']
    suffix=('.mp4','.pdf')[i];members={}
    for path,n,h in audited:
        if not path.endswith(suffix):continue
        folder,f=path.split('/')
        require(folder not in ('.','..') and f.startswith(folder),path)
        if i==0:require(f==folder+'.mp4',path)
        elif i==1:require(f in [folder+' · 视频同款.pdf',folder+' · 逐句拆解讲义.pdf'],path)
        members[f if i==0 else path]=(path,n,h)
    require(len(members)==(31,62)[i],suffix)
    if i==1:
        require(Counter(k.split('/')[0] for k in members)==Counter({p[:-4]:2 for p in expected(0)}),'PDF pairing')
    return members
def check(path,i):
    pairs=expected(i)
    with ZipFile(path) as z:
        require(z.namelist()==list(pairs),path.name)
        for dst,(_,n,h) in pairs.items():
            require(z.getinfo(dst).file_size==n and sha256(z.read(dst)).hexdigest()==h,dst)
    tag,name,*_=OUTPUT[i]
    return dict(tag=tag,file=name,count=len(pairs),bytes=path.stat().st_size,sha256=digest(path),url=PUBLIC+tag+'/'+name)
def main():
    action=sys.argv[1];folder=Path(sys.argv[2]);folder.mkdir(parents=True,exist_ok=True)
    if action in ('build','local'):
        src=Path(sys.argv[3]) if action=='local' else folder/ORIGINAL
        if action=='build': fetch(PUBLIC+TAG+'/'+ORIGINAL,src)
        h=next(x.split()[0] for x in (BASE/'SHA256SUMS.txt').read_text().splitlines() if x.endswith(ORIGINAL))
        require(digest(src)==h,'Original release mismatch')
    records=[]
    for i,(tag,name,title,description) in enumerate(OUTPUT):
        path=folder/name
        if action in ('build','local'):
            with ZipFile(src) as source, ZipFile(path,'w') as z:
                for dst,(original,n,h) in expected(i).items():
                    info=ZipInfo(dst,(2026,12,12,0,0,0))
                    info.create_system=3;info.external_attr=0o100644<<16
                    z.writestr(info,source.read(original))
        elif action=='verify': fetch(PUBLIC+tag+'/'+name,path)
        else: raise ValueError(action)
        rec=check(path,i);records.append(rec);print(rec,flush=True)
    if action=='local':
        (BASE/'分包清单.json').write_text(json.dumps(records,indent=2,ensure_ascii=False)+'\n')
    else:
        require(records==json.loads((BASE/'分包清单.json').read_text()),'Unexpected split package')
    if action=='build':
        for i,(tag,name,title,desc) in enumerate(OUTPUT):
            path=folder/name
            info=subprocess.run(['gh','release','view',tag,'--json','isDraft,assets'],capture_output=True,text=True)
            if info.returncode==0:
                existing=json.loads(info.stdout)
                require(not existing['isDraft'] and len(existing['assets'])==1 and existing['assets'][0]['digest']=='sha256:'+records[i]['sha256'],tag)
                continue
            notes=desc+'\n\n收录仓库 2021 年 6 月至 2026 年 6 月的六级翻译真题。2021 年和 2022 年 6 月各收两套，其余场次各三套。英文为教学参考译文。\n\nSHA-256　'+records[i]['sha256']
            subprocess.run(['gh','release','create',tag,'--target',sys.argv[3],'--title',title,'--notes',notes,'--latest=false',str(path)],check=True)
if __name__=='__main__':main()
