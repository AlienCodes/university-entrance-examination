from pathlib import Path
import hashlib,json,sys,re
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def text(s):return re.sub('[^a-z]','',s.lower())
def blocks(p):
    parts=[b.strip().splitlines() for b in (HERE/p).read_text().strip().split('#')[1:]]
    return {k:v for k,*v in parts}
def data():
    items=json.loads((HERE/'原卷.json').read_text())
    audio=blocks('回读.txt')
    assert list(items)==list(audio)==[str(y)+v for y in range(2026,2020,-1) for v in 'ab']
    for n,(k,t) in enumerate(items.items(),1):
        t['k']=k;t['no']=n;t['name']=f"{n:02d} {t['paper']} 完形填空 {t['title']}"
        t['answers']=[r['ABCD'.index(a)] for r,a in zip(t['opts'],t['key'],strict=True)]
        t['read']=audio[k]
        assert all(len(set(r))==4 for r in t['opts'])
        assert len(t['answers'])==20 and re.findall(r'\{(\d+)\}',t['text'])==list(map(str,range(1,21)))
        full=t['text']
        for i,(a,v) in enumerate(zip(t['answers'],t['read'],strict=True),1):
            before,after=full.split('{'+str(i)+'}')
            full=before+a+after
            assert any(text(before).endswith(text(v)[:h]) and text(after).startswith(text(v)[h+len(text(a)):]) for h in range(len(text(v))) if text(v)[h:].startswith(text(a))),(k,i,a,v)
        t['full']=full
    return items
if __name__=='__main__':
    print(len(data()),'papers')
