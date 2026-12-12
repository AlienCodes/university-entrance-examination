"""A searchable, printable practice atlas. IDs, instruction pages and labels come from the books."""
from print5 import *
from collections import Counter,defaultdict
from zipfile import ZipFile,ZIP_DEFLATED
import math
def catalog():
    tips={}
    for s in (B/'专项提示.txt').read_text().splitlines():
        c,name,en,plan,source,demo,ask=s.split('|')
        assert c not in tips
        tips[c]=dict(name=name,en=en,plan=plan,source=source,demo=demo,ask=ask)
    groups=defaultdict(list)
    allkeys=set()
    for line in (B/'题型索引.txt').read_text().splitlines():
        k,*cells=line.split()
        pid='C%sT%sP%s'%tuple(k)
        d=paper(pid)
        original=json.loads((B.parent/'原稿'/(pid+'.json')).read_text())
        assert original['id']==pid and original['title']==d['title']
        answers={int(i):v for i,v in d['answers'].items() if v!='—'}
        start=min(answers)
        for cell in cells:
            end,c,hint=re.fullmatch(r'(\d+)([A-Z])(.+)',cell).groups()
            end=int(end)
            assert c in tips and start<=end
            rx=r'(?i)questions?\s*'+str(start)+(r'\s*(?:[-–—]|and|to)\s*'+str(end) if end!=start else '')+r'(?!\d)'
            if k=='131' and start==12:rx=r'12\s+Why was this article written'
            pg=[int(i) for i,t in d['pages'].items() if re.search(rx,t)]
            assert len(pg)==1,(pid,start,pg)
            for j in range(start,end+1):
                uid=(d['book'],d['test'],j)
                assert uid not in allkeys
                allkeys.add(uid)
                a=answers[j]
                if c in 'FY':
                    assert a in (('TRUE','FALSE','NOT GIVEN') if c=='F' else ('YES','NO','NOT GIVEN'))
                else:assert a not in ('YES','NO','TRUE','FALSE','NOT GIVEN')
                if c=='M':assert '*' in a or '+' in a
            groups[c].append(dict(pid=pid,loc=' – '.join(k),title=original['title_zh'],q=f'{start}–{end}' if start!=end else str(start),size=end-start+1,pg=pg[0],hint=hint))
            start=end+1
        assert start==max(answers)+1
    keys={(int(p.stem[1]),int(p.stem[3]),int(i)) for p in (B/'题本').glob('*.json') for i,v in paper(p.stem)['answers'].items() if v!='—'}
    assert len(keys)==794 and allkeys==keys and len(tips)==16 and len({g['pid'] for G in groups.values() for g in G})==60
    return tips,groups
def page(title,sub,html,ix,english,id_):
    return f'<section id="{id_}"><header><strong>IELTS　/　学术阅读</strong><span>剑桥雅思 5–1　 ·　题型专项</span></header><main><div class="kicker">{english}</div><h1>{title}</h1><p class="hint">{sub}</p>{html}</main><footer><a href="#toc">返回题型目录</a><span>题页按原卷 PDF 从第 1 页算起</span><b>{ix:02}</b></footer></section>'
def build():
    tips,groups=catalog()
    pages=[];links={};toc=['按题型选练习']
    body=''
    for i,(c,x) in enumerate(tips.items(),1):
        pack=groups[c];parts=math.ceil(len(pack)/14)
        nodes=[pack[j*len(pack)//parts:(j+1)*len(pack)//parts] for j in range(parts)]
        size=sum(g['size'] for g in pack);page_no=len(pages)+2
        links[c]=page_no
        body+=f'<a class="entry" href="#{c}"><small>{i:02}</small><strong>{x["name"]}</strong><span>{size} 题</span><b>{page_no:02}</b></a>'
        for j,items in enumerate(nodes):
            title=x['name']+(f'　{j+1} / {parts}' if parts>1 else '')
            toc.append(title)
            sub='下表按册号、Test、Passage 排列。题页为这组题的指令起始页。'
            table='<table><thead><tr><th>册 / T / P</th><th>篇名</th><th>题号</th><th>题页</th><th>题面提示</th><th>重做</th></tr></thead><tbody>'
            for g in items:
                table+=f'''<tr><td>{g["loc"]}</td><td>{esc(g["title"])}</td><td>{g["q"]}</td><td>{g["pg"]}</td><td>{esc(g["hint"])}</td><td><i></i></td></tr>'''
            table+='</tbody></table>'
            guide=f'<article><b>做题前</b>　{x["plan"]}</article>' if j==0 else f'<article><b>换一篇检验</b>　{x["ask"]}　<a href="#{c}">回看前页示范</a></article>'
            if not j:table+=f'<aside><b>带着问题读　 /　{x["source"]}</b><p>{x["demo"]}</p></aside>'
            if not j:table+=f'<h3>订正时追问</h3><p>{x["ask"]}</p>'
            else:table+='<h3>第二次作答，写出判断依据</h3><p>先记录原文证据，再指出一个最容易被漏读的条件。只看对错很难发现两次是否犯了同一个错误。</p>'
            table+='<div class="rule">题号　　　　　　题干的限定词　　　　　　　　　　　证据所在段落</div>'
            if len(items)<9:table+='<div class="rule">原文里的对应表达</div><div class="rule">我这次改判的依据</div>'
            pages.append(page(title,sub,guide+table,len(pages)+2,f'{i:02}　/　{x["en"]}',c if j==0 else c+str(j)))
    intro='<div class="grid">'+body+'</div><aside><b>用法　 /　从一次错题开始</b><p>点题型或翻到右侧页码，任选两组。先读做题提示，限时完成第一组，写下证据。隔天遮住笔记，用另一篇同类题检验。打印后，在第二次答对的题组旁打勾。</p></aside>'
    intro+='<p class="note">本册按原卷题号编排，供选题和复练使用，不含答案。剑 1 Test 1 第一篇为节选。剑 3 Test 1 第一篇只收第 1–10 题。旧卷的作答标签和字数要求以各组题面为准。</p>'
    pages.insert(0,page(toc[0],'60 篇　 /　 16 类练习　 /　 181 组　 /　 794 题',intro,1,'ACADEMIC READING　 /　 PRACTICE INDEX','toc'))
    return ''.join(pages),toc,links
def make(dest):
    dest.mkdir(exist_ok=True,parents=True)
    name='IELTS-5-1-Practice'
    path=dest/(name+'.pdf')
    html,toc,links=build()
    css=(B/'practice.css').read_text()
    fit="""() => [...document.querySelectorAll('main')].map((m,i)=>{
    let height=()=>m.getBoundingClientRect().bottom-m.parentElement.getBoundingClientRect().top;
    if(height()>1092){m.classList.add('tight')}
    if(height()>1092||m.scrollWidth>743)throw Error('Page '+(i+1)+': '+height());
    return [i+1,Math.round(height())]})"""
    sizes=printout(html,css,fit,path,'剑桥雅思阅读 5–1 · 按题型选练习',toc)
    web=dest/(name+'.html')
    web.write_text(f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=865"><title>剑桥雅思阅读 5–1 · 按题型选练习</title><style>{css}</style><body>{html}</body></html>')
    tips,groups=catalog()
    with fitz.open(path) as doc:
        assert len(doc)==len(doc.get_toc())==len(toc)
        assert [a['page'] for a in doc[0].get_links() if a.get('page',0)>0]==[k-1 for k in links.values()]
        for i,p in enumerate(doc):
            assert not i or any(a.get('page')==0 for a in p.get_links())
            assert norm(toc[i]) in norm(p.get_text()) and '�' not in p.get_text()
            pix=p.get_pixmap(matrix=fitz.Matrix(.45,.45))
        starts=list(links.values())+[len(doc)+1]
        for i,(c,meta) in enumerate(tips.items()):
            text=norm(''.join(doc[j-1].get_text() for j in range(starts[i],starts[i+1])))
            for s in meta.values():assert norm(s) in text,s
            for r in groups[c]:
                test=norm(r['loc']+r['title']+r['q']+str(r['pg'])+r['hint'])
                assert test in text,(r,test)
    with ZipFile(dest/(name+'.zip'),'w',ZIP_DEFLATED) as z:
        for v in (path,web):z.write(v,v.name)
    print(len(toc),sha(path),max(j for i,j in sizes))
if __name__=='__main__':make(B/'已排版'/'题型专项')
