"""Thirteen worked passages from the grammar notes. Every exercise maps to the same paper and sentence."""
from verify_batch import *
from classroom import amendments
from pathlib import Path
index=[
('C1T1P3',16,'括号里的人名要不要另算一人？','圈出 were 前的全部并列主语，写出人数。再判断 among 是否把其他人排除在外。'),
('C1T1P2',16,'两个 which 分别指谁？','先给两处 which 画回指箭头，再看 1981 究竟修饰哪一个名词。'),
('C3T2P1',34,'“大多数”是在哪群人中统计的？','把 most of whom 改为 most of 加名词短语。谁和谁成了竞争对手？'),
('C3T4P3',1,'同一个 increases，词性一样吗？','分别找出两个 increases 前面的词。哪一处表示施加压力，哪一处表示产量增长？'),
('C1T1P2',6,'主句说了什么，作者又保留了什么？','先跳过 although 与 document 之间的内容，看 which 接上哪个谓语。作者是否肯定文件一定过于乐观？'),
('C1T2P2',36,'两个被动动作怎样共用一个 are？','圈出完成两个动作的对象，再找出 where 从句中真正执行动作的主语。'),
('C5T3P1',27,'长主语隔了多远才遇到谓语？','标出并列主语和 were provided 之间的范围，想一想为什么不能把 grows 当作主句谓语。'),
('C4T3P2',47,'until 限定的是哪一个动作？','分号前后分别找主语。再看 which 回指什么，until 限定哪一个动作。'),
('C3T2P3',32,'标题结束后，正文从哪里开始？','遮住标题后，用一个条件句解释角色模糊何时发生。双方必须同时感到困惑吗？'),
('C3T2P3',40,'第二个不定式表示目的，还是解释结果？','找出两个不定式。i.e. 让后一个不定式和前一个构成什么关系？'),
('C3T1P3',13,'三个 that 为什么能放在同一层？','用方括号划出三组对照，各自补全省略的部分，再写出它们共同的判断依据。'),
('C1T3P3',15,'比较的是两笔成本，还是两种工时？','将 to ask 和 to hire 分别单列。算出每种安排的总工时，再看是谁觉得前者更划算。'),
('C3T4P1',33,'受到危害和最易受害是一回事吗？','画出两句话的主语。哪一组人身上发现了证据？最高级比较落在哪一组人身上？')]
def link(n,label):
    return f'<a href="#p{n}" style="color:#146858;text-decoration:none">{esc(label)}</a>'
def make():
    pages=[];toc=[];tests=[];nav=[]
    def page(top,cap,body,sign,need,links):
        j=len(pages)+1
        pages.append(f'<section id="p{j}"><header><span>剑桥雅思阅读　/　长难句精讲</span><b>{top}</b></header><main><div class="tag">{sign}</div><h1>{esc(cap)}</h1>{body}</main><footer><span>{link(1,"返回目录") if j>1 else "剑 1、3、4、5　·　11 篇选读"}</span><span>{j:02}　/　27</span></footer></section>')
        toc.append(cap);tests.append([cap,*need]);nav.append(set(links+([1] if j>1 else [])))
    intro=para('先在原句中圈出谓语，找出谁做什么，再把修饰语逐一放回去。每讲两页，第一页对照主干与译文，第二页检查容易读错的地方，并换个话题仿写。点击问题可以直接进入对应页。')
    for i,(pid,n,title,_) in enumerate(index,1):
        code='-'.join(pid[1::2])
        intro+=f'<div class="idx"><b>{i:02}</b>{link(2*i,title)}<small>{code}　句 {n:02}</small></div>'
    intro+=ex('<b>如何找到原句</b>'+para('例如，5-3-1 代表剑 5、Test 3、Passage 1。句子编号与精读画面一致。标题与正文同屏时，按同一个编号查找。'))
    page('结构专项　/　13 讲','读懂长句，先认清它的主干',intro,'阅读训练　·　目录',[],list(range(2,27,2)))
    edits=get(B/'逐句订正.json')
    for j,(pid,n,title,quiz) in enumerate(index,1):
        r=select(pid,get(B/'备选'/(pid+'.json')))[n-1]
        orig=get(B.parent/'原稿'/(pid+'.json'))
        assert sum(orig['paragraphs'],[])[n-1]==get(B/'备选'/(pid+'.json'))[n-1]['en']
        r=lock(r,edits[pid][str(n)])
        s=amendments(pid)[str(n)]
        assert not tests_for(s,r['en'])
        top='剑 '+pid[1]+'　Test '+pid[3]+'　Passage '+pid[5]+'　/　第 '+str(n)+' 句'
        mark=f'{j:02}　{orig["title_zh"]}'
        a=qtext(r['en'])+para(quiz)+head('对照译文')+para(r['zh'])+head('先读主干')+en(s['core'])
        a+=head('主语和中心词')+para(s['subject'])+head('谓语、时态和语态')+para(s['verb'])+head('其他成分')+para(s['object'])
        a+='<div style="margin-top:.8em">'+link(2*j+1,'下一页　看修饰关系和仿写 →')+'</div>'
        page(top,title,a,mark,[r['en'],quiz,r['zh'],s['core'],s['subject'],s['verb'],s['object']],[2*j+1])
        t=[];b=''
        for v in s['branches']:
            b+=duo(v['en'],v['role']+'　'+v['link']);t.extend(v.values())
        b+=head('读句顺序')+para(s['logic'])+ex('<b>最容易读错的一步</b>'+para(s['trap']))+head('用中文重新组织')+para(s['rebuild'])
        b+=ex('<b>换个情境仿写</b>'+en(s['example'])+para(s['translation']))
        b+='<div style="margin-top:.7em">'+link(2*j,'← 回看原句')+'</div>'
        page(top,'拆分与仿写　'+str(j).zfill(2),b,mark,t+[s[k] for k in ['logic','trap','rebuild','example','translation']],[2*j])
    out=B/'已排版/题型专项/IELTS-Reading-13-Sentences.pdf'
    css=(B/'study.css').read_text()+'.idx{display:grid;grid-template-columns:2.4em 1fr auto;align-items:center;padding:.39em .12em;border-bottom:1px solid #c8dfdb}.idx small{font-size:.83em}'
    fit=printout(''.join(pages),css,FITNOTES,out,'剑桥雅思阅读 · 长难句精讲 13 讲',toc)
    require(out,tests)
    with fitz.open(out) as f:
        assert len(f)==27
        for i,p in enumerate(f):
            assert {t['page']+1 for t in p.get_links()}==nav[i]
            assert all(0<=b[0] and b[2]<=p.rect.width+.1 and 0<=b[1] and b[3]<=p.rect.height+.1 for b in p.get_text('blocks'))
    check=dict(sha256=sha(out),pages=27,items=len(index),links=sum(map(len,nav)),minimum=min(fit),bytes=out.stat().st_size)
    print(check);save(check,out.with_suffix('.json'))
from verify_batch import tests as tests_for
if __name__=='__main__':make()
