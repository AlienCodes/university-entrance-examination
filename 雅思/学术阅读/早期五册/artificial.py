"""C5 Test 3 Reading 3. Check question text against the scanned pages before typesetting."""
from proof import *
from archaeology import nav
PID='C5T3P3'
CHOICES=[
['a general theory of AI would never be developed.', 'original expectations of AI may not have been justified.', 'a wide range of applications was close to fruition.', 'more powerful computers were the key to further progress.'],
['changing perceptions.', 'premature implementation.', 'poorly planned projects.', 'commercial pressures.'],
['existing AI applications.', 'new business models.', 'orders from internet-only companies.', 'new investment priorities.']]
def exam(d,qs):
    assert list(d['pages'])==['74','75'] and d['key_page']==158
    original=' '.join(' '.join(d['pages'].values()).split())
    original=original.replace('researchers.,','researchers,').replace("Leake's","Leake’s").replace('intemet-only','internet-only')
    assert [d['answers'][str(k)] for k in range(27,41)]==['E','B','A','F','B','NOT GIVEN','FALSE','NOT GIVEN','TRUE','FALSE','TRUE','B','A','D']
    for q in qs:
        assert q['stem'] in original,q['stem']
        if q['i']<38:
            assert q['cue'] in q['stem'],q
        else:
            choices=CHOICES[q['i']-38]
            assert choices[ord(d['answers'][str(q['i'])])-65]==q['cue']
            for s in choices:assert s in original,s
    a=para('Reading Passage 3 has seven paragraphs, A–G.')+para('Which paragraph contains the following information?')
    a+=para('Write the correct letter A–G in boxes 27–31 on your answer sheet.')+para('NB　You may use any letter more than once.')
    a+=ex(para('首句为导语，不计入 A 至 G 段。先独立答题，再点题号查看证据。解析页下方可返回原题。'))
    b=para('Do the following statements agree with the information given in Reading Passage 3?')
    b+=para('In boxes 32–37 on your answer sheet, write')
    for letter,desc in [('TRUE','if the statement agrees with the information'),('FALSE','if the statement contradicts the information'),('NOT GIVEN','if there is no information about this')]:
        b+='<div><b>'+letter+'</b>　'+desc+'</div>'
    def line(q):
        i=q['i']
        return block(nav(i-22,f"{i}　{q['stem']}")+'<div class="line"></div>')
    a+=''.join(line(q) for q in qs[:5])
    b+=''.join(line(q) for q in qs[5:11])
    c=para('Choose the correct letter A, B, C or D.')+para('Write your answers in boxes 38–40 on your answer sheet.')
    for q,choices in zip(qs[11:],CHOICES,strict=True):
        i=q['i']
        c+=block('<p>'+nav(i-22,f"{i}　{q['stem']}")+'</p>'+''.join('<div><b>'+chr(65+j)+'</b>　'+esc(o)+'</div>' for j,o in enumerate(choices))+'<div class="line"></div>')
    return [('段落信息匹配　27–31','原书第 73 页　/　点题号查看解析',a),('事实判断　32–37','原书第 73 页　/　点题号查看解析',b),('四选一　38–40','原书第 74 页　/　点题号查看解析',c)]
def make(root):
    d=read(PID);q,s=example(PID)
    folder=Path(root)/('5-3-3 '+d['title_zh'])
    folder.mkdir(parents=True,exist_ok=True)
    assert len(d['rows'])==46 and len(q)==14 and len(s)==len(set(t['n'] for t in s))==23
    assert d['labels']==[None]+list('ABCDEFG')
    assert all(r['en'].count(a)==r['zh'].count(b)==1 for r in d['rows'] for a,b in r['v'])
    assert all('___' not in r['en'] and not re.search(r'\bAl\b',r['en']) for r in d['rows'])
    for t in q:
        assert all(1<=k<=46 for k in t['refs'])
        if t['i']<32:assert d['answers'][str(t['i'])]==d['labels'][d['rows'][t['refs'][0]-1]['p']-1]
    exam(d,q)
    board(d,folder/'01 视频同款精读.pdf')
    guides(d,q,s,folder)
    with fitz.open(folder/'02 逐题解析.pdf') as f:
        assert len(f)==18
        for i,v in enumerate([range(4,9),range(9,15),range(15,18)]):
            assert sorted(set(a['page'] for a in f[i].get_links()))==list(v)
        for j in range(4,18):
            assert [u['page'] for u in f[j].get_links()]==[0 if j<9 else 1 if j<15 else 2]
        for s in sum(CHOICES,[]):assert norm(s) in norm(f[2].get_text())
    prove(folder)
if __name__=='__main__':make(sys.argv[1])
