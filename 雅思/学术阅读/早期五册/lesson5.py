from extract import select
from pathlib import Path
import re,sys,json,hashlib
from paper import B,paper
def check_airport(rows):
    """C2T1P1, printed page 6. Here m multiplies the volume by a million."""
    from decimal import Decimal
    en=re.compile(r'(?<![\d.,])(\d+)m cubic metres\b')
    zh=re.compile(r'(?<![\d.,])(\d+(?:,\d{3})*(?:\.\d+)?)(亿|万)立方米')
    expected={35:150,39:70,40:105,47:350}
    seen={}
    for r in rows:
        n=r['n']
        if n not in expected:
            assert not en.search(r['en']) and not zh.search(r['zh']),n
            continue
        target=expected[n]
        pairs=[(a,b) for a,b in r['v'] if en.search(a) or zh.search(b)]
        assert len(pairs)==1 and n not in seen,('C2T1P1',n,pairs)
        for a,b in [(r['en'],r['zh']),*pairs]:
            assert en.findall(a)==[str(target)],(n,a)
            nums=zh.findall(b)
            assert len(nums)==1,(n,b)
            number,unit=nums[0]
            amount=Decimal(number.replace(',',''))*{'万':10**4,'亿':10**8}[unit]
            assert amount==target*10**6,(n,a,b)
        seen[n]=target
    assert seen==expected,seen

def read(pid,edition=None):
    doc=paper(pid)
    src=json.loads((B.parent/'原稿'/f'{pid}.json').read_text())
    lines=json.loads((B/'备选'/f'{pid}.json').read_text())
    assert src['title']==doc['title'] and [r['en'] for r in lines]==sum(src['paragraphs'],[])
    lines=select(pid,lines)
    if pid=='C5T1P2':lines[0]['en']=lines[0]['en'].replace('‘leader in','‘leader’ in')
    if pid=='C5T2P1' and (B/'C5T2P1.txt').is_file():
        lines[6]['en']=lines[6]['en'].replace('Others are thermosetting', 'Others are ‘thermosetting')
    if pid=='C3T1P1':
        doc['answers']={k:v for k,v in doc['answers'].items() if v!='—'}
        doc['notes']='历史与科学史节选，沿用 A 至 F 段号。讲义覆盖第 1 至 10 题，原卷第 11 至 14 题不收录。'
    if (B/f'{pid}.txt').exists():
        data=(B/f'{pid}.txt').read_text().strip().splitlines()
        for row,s in zip(lines,data,strict=True):
            z,*v=s.split('|')
            row.update(zh=z,v=[tuple(pair.split('=',1)) for pair in v])
    else:
        data=edition if edition is not None else json.loads((B/'校稿'/f'{pid}.json').read_text())
        for row,d in zip(lines,data,strict=True):
            assert all(row[k]==d[k] for k in ('en','n','p'))
            row.update(zh=d['zh'],v=d['v'])
    if pid=='C2T1P1':check_airport(lines)
    for r in lines:
        assert r['zh'] and 1<=len(r['v'])<=5 and '\n' not in r['zh']
        for lang,i in [('en',0),('zh',1)]:
            ends=[]
            for v in r['v']:
                assert v[i] and v[i] in r[lang],(pid,r['n'],v[i])
                l=r[lang].index(v[i]);h=l+len(v[i])
                assert all(a>=h or b<=l for a,b in ends),(r['n'],v[i])
                ends.append((l,h))
    doc.update(title_zh=src['title_zh'],rows=lines,labels=src.get('paragraph_labels',[]) if pid not in ('C5T1P1','C5T4P2') else [])
    if pid=='C3T2P2':
        assert doc['labels']==['A','B','C','D',None,None,'E','F']
        doc['labels']=list('ABCDDDEF')
    if pid=='C4T3P2':
        assert doc['labels']==[None,'A',None,None,None,'B',None,'C',None,None,None,'D',None]
        doc['labels']=[None]+list('AAAABBCCCCDD')
    if pid=='C4T4P3':
        # The final paragraph continues section E on printed p.98.
        assert doc['labels']==['A','B','C','D','E',None]
        doc['labels'][-1]='E'
    if pid=='C2T1P2':
        # Printed E and F contain unlettered continuation paragraphs.
        assert doc['labels']==['A','B','C','D','E',None,None,'F',None,None]
        doc['labels']=list('ABCDEEEFFF')
    return doc
def save(d,p):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if __name__=='__main__':
    d=read(sys.argv[1]);print(d['pid'],len(d['rows']),sum(len(r['v']) for r in d['rows']))
