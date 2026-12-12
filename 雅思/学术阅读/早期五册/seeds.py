"""Collect earlier, unapproved records by exact English span, never by shifting line numbers."""
import json, sys, zipfile
from pathlib import Path
base=Path(__file__).resolve().parent
out=base/'备选'
def read(p):return json.loads(p.read_text())
def build(work):
 out.mkdir(exist_ok=True)
 counts=[0]*4
 for p in sorted((base.parent/'原稿').glob('C[1-5]T?P?.json')):
    pid=p.stem
    m=read(p)
    old={}
    for f in work.glob(pid+'-*-work.json'):
        d=read(f)
        for k in ['drafted','verified']:
            for r in d[k]:
                old[r['en']]=[r['zh'],[[w[0],w[-1]] for w in r['v']],k]
    sources=[]
    for f in work.glob(pid+'-*-teaching.zip'):
        with zipfile.ZipFile(f) as z:
            sources += [z.read(k).decode().splitlines() for k in z.namelist() if k.endswith('/双语精读.tsv') or k=='双语精读.tsv']
    tsv=base.parent/'篇目'/pid/'双语精读.tsv'
    if tsv.is_file():sources.append(tsv.read_text().splitlines())
    for lines in sources:
        for l in lines:
            if not l.strip():continue
            e,z,*v=l.split('\t')
            old[e]=[z,[[w.split('|')[0],w.split('|')[-1].split(' ',1)[-1]] for w in v],'tsv']
    rows=[]
    for i,para in enumerate(m['paragraphs'],1):
        for en in para:
            z,v,k=old.get(en,['',[],'gap'])
            counts[['tsv','verified','drafted','gap'].index(k)]+=1
            rows.append(dict(n=len(rows)+1,p=i,en=en,zh=z,v=v,source=k))
    (out/(pid+'.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=1)+'\n')
 print(counts)
if __name__=='__main__':build(Path(sys.argv[1]))
