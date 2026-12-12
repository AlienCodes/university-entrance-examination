"""Cambridge 4 Test 4 Reading 2. Link the original question sets to their evidence."""
from proof import *
PID='C4T4P2'
def nav(n,desc):
    return f'<a href="#sheet{n}" style="text-decoration:none;color:#166559">{esc(desc)}</a>'
def stem(text):
    return ' '.join(text.replace('doc.umented','documented').replace('1WO','TWO').split())
def exam(d,qs):
    assert list(d['pages'])==['95','96']
    original=stem(' '.join(d['pages'].values()))
    assert [d['answers'][str(k)].strip('*') for k in range(14,28)]==['YES','NOT GIVEN','NO','YES','NOT GIVEN','NO','D','E','C','D','oral histories','humanistic study','historical discipline','scientist']
    for q in qs[:10]:
        assert stem(q['stem']) in original,q['stem']
    a=para('Do the following statements agree with the claims of the writer in Reading Passage 2?')
    a+=para('符合作者观点填 YES，相反填 NO，没有足够信息确定作者看法填 NOT GIVEN。请先作答，再点题号查看解析。')
    for q in qs[:6]:
        i=q['i'];a+=block(nav(i-9,f"{i}　{q['stem']}")+'<div class="line"></div>')
    b=para('Choose TWO letters A–E. 每组独立选两个字母，组内次序不限。先区分两组各自问的对象。')
    for i,group in [(20,'The list below gives some statements about anthropology.'),(22,'The list below gives some of the tasks of an archaeologist.')]:
        options=original.split(group)[1].split('writer of the text?')[1].strip()
        start=options.index('A ')
        opt=options[start:].split('Questions')[0]
        b+=head(f'Questions {i} and {i+1}')+para(group)
        b+=para('Which TWO '+('statements' if i==20 else 'of these tasks')+' are mentioned by the writer of the text?')
        contents=re.split(r'(?<!\S)[A-E] ',opt)[1:]
        assert len(contents)==5,contents
        for j,v in enumerate(contents):b+='<div><b>'+chr(65+j)+'</b>　'+esc(v.strip())+'</div>'
        b+='<p>填写字母　________　________　　　'+nav(i-9,'核对两项及排除依据 →')+'</p>'
    c=para('Complete the summary of the last two paragraphs of Reading Passage 2.')+para('Choose NO MORE THAN TWO WORDS from the passage for each answer.')
    t=original.split('Write your answers in boxes 24-27 on your answer sheet.')[1].strip().removesuffix('95').strip()
    t=re.sub(r'\b(2[4-7])\s+(?:\.\s*){3,}',lambda m:nav(int(m[1])-9,m[1]+' ______')+' ',t)
    assert t.count('href')==4,t
    c+='<blockquote style="line-height:1.83">'+t.strip().replace('</a> However','</a>. However')+'.'+'</blockquote>'
    c+=head('做完后再查这三点')+para('第 24 题在与哪种信息来源作比较？第 25、26 题的冠词是否已经给出？第 27 题 that 代替工作方式，还是人？')
    c+=ex('<b>答题限制</b>'+para('每空从原文取词，不超过两个词。保留原文中的单复数。点击空格前的题号查看对应解析。'))
    return [('作者观点判断　14–19','原书第 94 页　/　先独立完成',a),('两组五选二　20–23','原书第 94–95 页　/　先独立完成',b),('摘要填空　24–27','原书第 95 页　/　先独立完成',c)]
def make(root):
    d=read(PID);q,s=example(PID)
    folder=Path(root)/('4-4-2 '+d['title_zh'])
    folder.mkdir(parents=True,exist_ok=True)
    assert len(d['rows'])==40 and len(q)==14 and len(s)==len(set(t['n'] for t in s))==22
    assert all(r['en'].count(a)==r['zh'].count(b)==1 for r in d['rows'] for a,b in r['v'])
    assert not any('___' in r['en'] for r in d['rows'])
    for t in q:
        assert all(1<=k<=40 for k in t['refs'])
        if t['i']>=24:assert d['answers'][str(t['i'])].strip('*') in d['rows'][t['refs'][0]-1]['en']
    board(d,folder/'01 视频同款精读.pdf')
    guides(d,q,s,folder)
    with fitz.open(folder/'02 逐题解析.pdf') as f:
        assert len(f)==18
        want=[{4,5,6,7,8,9},{10,12},{14,15,16,17}]
        for i,v in enumerate(want):assert {a['page'] for a in f[i].get_links()}==v,(i,f[i].get_links())
        for j in range(4,18):
            assert [u['page'] for u in f[j].get_links()]==[0 if j<10 else 1 if j<14 else 2]
            assert '第1至3题' not in norm(f[j].get_text())
    prove(folder)
if __name__=='__main__':make(sys.argv[1])
