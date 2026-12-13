"""Join each prompt and the specified answer key to the same book, test and passage."""
from pathlib import Path
import json,sys,re,hashlib
from itertools import groupby
B=Path(__file__).resolve().parent
slices={('211',8):(1,23),('212',8):(24,63),('212',10):(1,35),('213',11):(39,None),
 ('223',21):(1,37),('223',22):(28,None),('232',31):(78,94),('232',32):(1,22),('233',32):(23,None),
 ('241',40):(35,None),('241',41):(1,22),('242',42):(44,None),('242',43):(1,42),('243',44):(40,60),
 ('113',35):(51,None),('123',55):(31,None)}
def paper(pid):
    return json.loads((B/'题本'/(pid+'.json')).read_text())
def build(src):
    import fitz
    dest=B/'题本'
    dest.mkdir(exist_ok=True)
    rows={}
    for row in (B/'答案底本.txt').read_text().splitlines():
        if not row or row.startswith('#'):continue
        id3,pg,first,seq=row.split(' ',3)
        b,t,p=map(int,id3)
        key=(b,t)
        pid=f'C{b}T{t}P{p}'
        d=json.loads((B.parent/'原稿'/f'{pid}.json').read_text())
        assert (b,t,p,pid)==(d['book'],d['test'],d['passage'],d['id'])
        fp=src/f'{b}.pdf'
        doc=fitz.open(fp)
        pages={}
        for a in map(int,pg.split(',')):
            lines=doc[a-1].get_text().splitlines()
            i,j=slices.get((id3,a),(1,None))
            text='\n'.join(l.strip() for l in lines[i-1:j] if l.strip())
            text=re.split(r'WRITING TASK 1',text,flags=re.I)[0]
            if pid=='C4T1P1' and a==22:
                text=text.replace('\n0\nThe destruction','\nO\nThe destruction')
            if pid=='C5T4P3' and a==97:
                text=text.replace('abietifo/ia','abietifolia').replace("you1' answer sheet","your answer sheet")
            assert text
            pages[str(a)]=text.strip()
        keys={str(n):k for n,k in enumerate(seq.split('|'),int(first))}
        ref={1:137+(t-1)*4+p-1,2:70+t}.get(b,152+t*2)
        pos=rows.setdefault(key,[])
        assert len(pos)+1==int(first)
        pos.extend(map(int,keys))
        obj=dict(pid=pid,title=d['title'],book=b,test=t,passage=p,source_sha256=hashlib.sha256(fp.read_bytes()).hexdigest(),
            text_pages=d['pdf_pages'],key_page=ref,pages=pages,answers=keys,notes=d.get('editorial_notice',''))
        (dest/f'{pid}.json').write_text(json.dumps(obj,ensure_ascii=False,indent=1)+'\n')
        doc.close()
    assert len(rows)==20 and sum(map(len,rows.values()))==798
    for (b,t),ns in rows.items():assert ns==list(range(1,1+([40,41,38,39][t-1] if b==1 else 40)))
if __name__=='__main__':build(Path(sys.argv[1]))
