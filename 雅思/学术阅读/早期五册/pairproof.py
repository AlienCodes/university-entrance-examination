"""Read both sides from actual PDF geometry and colours, including Chromium Type 3 CJK fonts."""
import re,unicodedata,sys,collections
from pathlib import Path
import fitz
from lesson5 import B,read,sha,save

COLORS=(0xffdb87,0x86ead1,0xa3d7ff,0xffb89b,0xe0c1ff)
def norm(t):
    return re.sub(r'[\s\u00ad\u200b]','',unicodedata.normalize('NFKC',t))

def page_cells(pg):
    left=[];right=[]
    for b in pg.get_text('rawdict')['blocks']:
        for l in b.get('lines',[]):
            for s in l['spans']:
                for c in s['chars']:
                    x,y,X,Y=c['bbox']
                    if not 84<(y+Y)/2<610 or not norm(c['c']):continue
                    assert x>=0 and X<=pg.rect.width+1 and y>=74 and Y<=624,(pg.number,x,y,X,Y)
                    if x>=790 and (y+Y)/2<150:continue
                    side=right if x>=790 else left
                    # NFKC maps the single ellipsis glyph to three periods.
                    # Keep one cell per normalised position while preserving the painted box.
                    side.extend((unit,c['bbox']) for unit in norm(c['c']))
    return left,right

def prove_pairs(doc,file):
    pid=doc['pid'];count=0;ambiguities=[];mismatches=[]
    with fitz.open(file) as pdf:
        assert len(pdf)==1+len(doc['rows'])
        for row in doc['rows']:
            i=row['n'];pg=pdf[i]
            assert abs(pg.rect.width-1200)<1
            left,right=page_cells(pg)
            A=''.join(k for k,_ in left);C=''.join(k for k,_ in right)
            assert norm(row['en']+row['zh'])==A,(pid,i,'正文',A[:56])
            full=''.join(a+b for a,b in row['v'])
            assert norm(full)==C,(pid,i,'右栏',C[:54],norm(full)[:54])
            pix=pg.get_pixmap()
            palette=collections.defaultdict(list)
            for rgb in pix.color_count(colors=True):
                for k,tint in enumerate(COLORS):
                    if max(abs(a-b) for a,b in zip(rgb,tint.to_bytes(3,'big')))<3:
                        palette[k].append(rgb)
            buf=pix.samples_mv
            def colour(cells,pos,length):
                # Inspect painted ink. Type3 text extraction may report black even for coloured glyphs.
                votes=collections.Counter()
                for _,box in cells[pos:pos+length]:
                    x,y,X,Y=map(int,box)
                    for j in range(y+1,Y-1,2):
                        off=3*(j*pix.width+x+1)
                        ink=bytes(buf[off:off+3*max(0,X-x-2)])
                        for k,values in palette.items():
                            for col in values:votes[k]+=ink.count(col)
                    if votes.total()>25:break
                return votes.most_common(1)[0] if votes and votes.total() else (-1,0)
            offset=0
            for k,term in enumerate(row['v']):
                for side in (0,1):
                    txt=norm(row[['en','zh'][side]]);piece=norm(term[side])
                    pos=txt.index(piece)
                    if txt.count(piece)>1:
                        ambiguities.append([i,k,side])
                        if pid=='C5T1P1' and i==11 and side==1 and term[0]=='himself':
                            pos=txt.index('自己编一部词典')
                    lpos=pos+(len(norm(row['en'])) if side else 0)
                    for col,cells,start in [('正文',left,lpos),('右栏',right,offset)]:
                        idx,hits=colour(cells,start,len(piece))
                        if idx!=k:mismatches.append([i,term[side],col,k,idx,hits])
                    offset+=len(piece)
                count+=1
    return dict(篇号=pid,页数=len(doc['rows'])+1,同页词组=count,疑似不同色=mismatches,同形位置=ambiguities,PDF摘要=sha(file))

if __name__=='__main__':
    results=[]
    for f in sorted(B.glob('C?T?P?.txt')):
        d=read(f.stem)
        file,=(B/'已排版').glob('-'.join(f.stem[1::2])+' */01*.pdf')
        out=prove_pairs(d,file)
        results.append(out)
        print(f.stem,out['同页词组'],len(out['疑似不同色']),out['疑似不同色'][:2],flush=True)
    if len(sys.argv)==2:save(results,Path(sys.argv[1]))
    assert not any(a['疑似不同色'] for a in results)
