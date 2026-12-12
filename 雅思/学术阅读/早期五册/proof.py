"""Read finished PDFs back and verify source, answer, evidence, branches and drill references."""
from study import *
from zipfile import ZipFile,ZIP_DEFLATED
def prove(path,extra=0):
    pid='C%sT%sP%s'%tuple(path.name.split()[0].split('-'))
    first=pid=='C5T1P1'
    d=read(pid);qs,ss=example(pid)
    result={'id':d['pid'],'source_sha256':d['source_sha256'],'files':[]}
    files=sorted(path.glob('*.pdf'))
    assert len(files)==4
    for j,(p,count) in enumerate(zip(files,[len(d['rows'])+1,1+len(qs)+extra+3*int(pid in ("C5T2P1","C3T3P1","C4T4P2","C5T3P3","C3T2P1"))+int(pid in {'C5T1P1','C5T1P3'}),len(ss),9],strict=True)):
        with fitz.open(p) as pdf:
            assert len(pdf)==len(pdf.get_toc())==count
            pages=[norm(x.get_text()) for x in pdf]
            for i,txt in enumerate(pages):
                assert len(txt)>45 and not re.search('[�\\x00]',txt)
                assert norm(label(d)) in txt
                pdf[i].get_pixmap(matrix=fitz.Matrix(.4,.4))
            if j==0:
                for r,s in zip(d['rows'],pages[1:],strict=True):
                    assert all(norm(k) in s for k in [r['en'],r['zh']]+[x+y for x,y in r['v']]),r['n']
            if j==1:
                for q in qs:
                    i=q['i'];ix=i+(i>3) if first else i-qs[0]["i"]+1+extra+3*int(pid in ("C5T2P1","C4T4P2","C5T3P3","C3T2P1"))+2*int(pid=="C3T3P1")
                    r=d['rows'][q['refs'][0]-1]
                    for v in [d['answers'][str(i)].strip('*'),q['stem'],q['mean'],q['infer'],r['en'],r['zh']]:
                        assert norm(v) in pages[ix],(i,v)
                if first:assert all(norm(x) in pages[4] for x in ['avoided','only English','number of people','ignored','originality'])
            if j==2:
                for a,s in zip(ss,pages,strict=True):
                    r=d['rows'][a['n']-1]
                    for k in [r['en'],r['zh'],a['main'],a['trap'],a['s'],a['z']]+sum(a['branches'],[]):
                        assert norm(k) in s,(a['n'],k)
            if j==3:
                for q in qs:
                    assert norm(q['test']) in ''.join(pages[:4])
                    assert norm(q['why']) in ''.join(pages[4:8])
            result['files'].append(dict(file=p.name,sha256=sha(p),size=p.stat().st_size,pages=len(pdf)))
    target=path.parent/('IELTS-'+path.name.split()[0]+'-Reading-PDF.zip')
    with ZipFile(target,'w',ZIP_DEFLATED) as z:
        for p in files:z.write(p,path.name+'/'+p.name)
    with ZipFile(target) as z:
        assert z.testzip()==None
        for file in result['files']:
            assert hashlib.sha256(z.read(path.name+'/'+file['file'])).hexdigest()==file['sha256']
    result['archive']=dict(size=target.stat().st_size,sha256=sha(target))
    save(result,path.parent/(pid+'-check.json'))
    print(result['archive'])
if __name__=='__main__':prove(Path(sys.argv[1]))
