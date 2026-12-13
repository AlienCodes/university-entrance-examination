"""Audit actual printed pairs, not a count of completed generation jobs.
Usage: python translation_review.py <cross|root> <alt1> <proof> <output.json>
All file arguments are local, except the versioned manual lessons and corrections.
"""
import argparse,json,hashlib,re
from pathlib import Path
from collections import Counter
from lesson5 import B,read,save,check_airport
from extract import select
from align import checks,lock
from print5 import highlight

def load(path):
    return json.loads(path.read_text())

def repeated(s,part):
    return len(list(re.finditer(re.escape(part),s)))>1

def audit(pid,first,second,proofs,edits):
    f=pid+'.json'
    manual=(B/(pid+'.txt')).exists()
    rev=edits.get(pid,{})
    if manual:
        rows=read(pid)['rows']
        stage='手工定稿'
    else:
        file=next(p for p in [proofs/pid/'译稿.json',second/f,first/f] if p.is_file())
        rows=load(file)
        stage='已取回校样' if file.parent==proofs/pid else ('二校' if file.parent==second else '初校')
        expected=select(pid,load(B/'备选'/f))
        assert [e['en'] for e in load(B/'备选'/f)]==sum(load(B.parent/'原稿'/f)['paragraphs'],[])
        if pid=='C5T4P2' and len(rows)==37:
            rows.extend(lock(src,rev[str(src['n'])]) for src in expected[37:])
        assert len(rows)==len(expected) and len(expected)>0
        for j,(row,src) in enumerate(zip(rows,expected,strict=True)):
            assert src['n']==row['n']==j+1
            if pid=='C1T1P2' and j>=13 and str(j+1) in rev:
                assert row['p'] in (src['p'],src['p']+1)
            else:assert src['p']==row['p']
            if str(j+1) in rev:
                rows[j]=lock(src,rev[str(j+1)])
            else:assert row['en']==src['en'],(pid,j+1)
        if len(rev)==len(rows):stage='逐句订正待排审'
    if pid=='C2T1P1':check_airport(rows)
    out={};terms=0
    for r in rows:
        notes=[]
        z=r.get('zh','')
        v=r.get('v',[])
        if not z or not re.search('[一-鿿]',z):notes.append('缺中文')
        if not v or len(v)>5:notes.append('词组数量')
        terms+=len(v)
        for k,s in enumerate((r['en'],z)):
            try:highlight(s,v,k,pid,r['n'])
            except (AssertionError,ValueError,IndexError):notes.append('词组重叠或未命中')
            for t in v:
                if not t[k] or t[k] not in s:notes.append('未在原句命中')
                elif repeated(s,t[k]) and not (pid=='C5T1P1' and r['n']==11 and k==1 and t==('himself','自己')):notes.append('多处同形，复核位置')
        if any(not re.search('[一-鿿]',t[1]) for t in v):notes.append('词义不含汉字，核对原名或数值')
        for k in ['risk']:
            value=r.get(k,'').strip(' 。无否-')
            if value:notes.append('初校提示 '+value[:60])
        notes.extend(checks(r['en'],z,v))
        if pid=='C3T4P1' and r['n'] in (2,13):
            wanted={2:('proposed, trialled and implemented','试行'),13:('annual stationary test','在车辆静止时检测')}[r['n']]
            if not manual or wanted[0] not in r['en'] or wanted[1] not in z or not (B/'交付'/'末三篇底本校读.json').is_file():
                notes.append('需核原版 Mailed / stationary rest')
        if notes:out[str(r['n'])]=list(dict.fromkeys(notes))
    body=[[r['n'],r['p'],r['en'],r['zh'],r['v']] for r in rows]
    sig=hashlib.sha256(json.dumps(body,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    return dict(阶段=stage,屏=len(rows),组=terms,指纹=sig,提示=out)

def main():
    parser=argparse.ArgumentParser()
    for key in ('first','second','proofs','out'):parser.add_argument(key,type=Path)
    a=parser.parse_args()
    edits=load(B/'逐句订正.json')
    data={p.stem:audit(p.stem,a.first,a.second,a.proofs,edits) for p in sorted((B/'题本').glob('C?T?P?.json'))}
    assert set(data)=={f'C{i}T{j}P{k}' for i in range(1,6) for j in range(1,5) for k in range(1,4)}
    assert data['C3T1P1']['屏']==23 and data['C3T3P1']['屏']==34
    result=dict(说明='以版面为单位。每屏可能包括小标题或两句。匹配、数量、否定、推测与范围均为初筛。提示可能由数字换算等产生，零提示也不表示语义正确。以逐篇终审为准。',篇数=len(data),总屏数=sum(d['屏'] for d in data.values()),词组数=sum(d['组'] for d in data.values()),阶段分布=dict(Counter(d['阶段'] for d in data.values())),提示屏数=sum(len(d['提示']) for d in data.values()),逐篇=data)
    save(result,a.out)
    print({k:v for k,v in result.items() if k not in ('说明','逐篇')})
    print(Counter(label[:16] for d in data.values() for x in d['提示'].values() for label in x).most_common(14))
if __name__=='__main__':main()
