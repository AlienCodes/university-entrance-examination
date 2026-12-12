"""Print a bilingual study manual. All prompts / answers / highlights come from the video source."""
from board import *
from collections import defaultdict
import math
def readnotes(ts):
    chunks=(HERE/'逐句讲法.txt').read_text().strip().split('#')[1:]
    assert len(chunks)==len(ts)
    for t,b in zip(ts,chunks):
        k,*units=b.strip().splitlines()
        assert k==t['id'] and len(units)==len(t['lines']),k
        t['notes']=[s.split('|') for s in units]
        assert all(len(s)==2 and all(len(q)>16 for q in s) for s in t['notes'])
def paren(t):
    groups=[];i=0
    for para in t['source']['paragraphs']:
        n=''; words=[]
        while n!=para:
            l=t['lines'][i];i+=1
            n+=l['zh'];words.append(l['en'])
            assert para.startswith(n)
        groups.append(' '.join(words))
    return groups
CSS="""
@page{size:A4;margin:0}
*{box-sizing:border-box;margin:0;padding:0;-webkit-print-color-adjust:exact}
body{color:#15353b;font-family:'Liberation Sans','Noto Sans CJK SC',sans-serif;font-size:17px}
section{width:793px;height:1122px;position:relative;overflow:hidden;break-after:page;padding:0 51px}
section:last-child{break-after:auto}
header,footer{display:flex;align-items:center;justify-content:space-between;font-weight:600;color:#30575c;letter-spacing:.6px;font-size:15.5px;height:70px}
header{border-bottom:2px solid #284d50}
header b,footer b{color:#16477d}
header i{color:#a44527;font-weight:700;font-style:normal;font-size:16px;margin-right:11px}
footer{position:absolute;left:51px;right:51px;bottom:0;border-top:1.5px solid #b3c9c5;height:60px;color:#547074;font-size:14px}
footer b{font-size:16px}
h1,h2{font-family:'Noto Serif CJK SC';font-weight:700;letter-spacing:1px}
h1{font-size:64px;line-height:1.32}
h2{font-size:36px}
.cover{background:#182e49;color:#f8faed;padding:70px 66px}
.cover header{color:#b2e5d5;border-bottom:2px solid #78a49d;font-size:19px;letter-spacing:2px}
.cover h1{margin-top:100px}.cover h1 span{color:#ffca86}
.cover h5{font-size:20px;letter-spacing:2px;margin:25px 0 40px;color:#afddca}
.cover .example{border:1.5px solid #618a84;border-left:6px solid #95d8c8;border-radius:5px;padding:24px 28px;line-height:1.7;margin-top:60px;font-size:22px}
.cover .example div{font-size:28px;line-height:1.32;font-family:'Liberation Serif';margin-top:10px}
.cover .example em{font-style:normal;color:#ffca86;font-weight:700}
.cover .mini{font-size:15px;margin-bottom:10px;color:#9bd4c3;letter-spacing:1.5px}
.counts{position:absolute;bottom:91px;left:66px;right:66px;border-top:1px solid #7c9e98;display:flex;gap:53px;padding-top:28px;font-size:17px}
.counts b{display:block;color:#ffca86;font-size:43px}
.dir h2{margin:30px 0 8px}
.dir p{line-height:1.6;font-size:16.5px;color:#415e60;margin-bottom:18px}
.row{font-size:18px;display:grid;grid-template-columns:58px 250px auto 54px;align-items:center;height:49px;border-bottom:1px solid #d8e4df}
.row b{color:#b04c2c}
.row span{font-size:16px;color:#35625f}
.row strong{font-size:18px}
.row i{font-size:17px;font-weight:600;color:#216456;font-style:normal;text-align:right}
.lead{background:#e9f4ef;color:#1f6756;border:none;height:38px;padding:0 8px 0 0}
.lead>*{font-size:14px!important;color:#216456!important}
.main{height:972px;padding-top:21px}
.main h2{border-left:6px solid #b44b29;padding-left:14px;line-height:1.35;margin:5px 0 24px}
h3{color:#156857;font-size:16.5px;letter-spacing:1px;margin-bottom:10px}
h3 span{font-size:13.5px;color:#647e78;font-weight:500;letter-spacing:0;margin-left:14px}
.cn{font-size:18.5px;line-height:1.68;text-align:justify;line-break:strict;letter-spacing:.3px}
.en{font:normal 22px/1.41 'Liberation Serif';color:#132f39;text-wrap:pretty}
.main .en p+p,.cn p+p{margin-top:7px}
.divider{margin:21px 0;border-top:1.5px solid #b8ceca}
.explain{font-size:17.5px;margin-top:22px;padding:15px 20px 17px;line-height:1.63;background:#f1f6f4;border-radius:5px}
.explain b{color:#a44124;margin-right:1em}
.study{display:flex;flex-direction:column;height:974px;justify-content:space-evenly}
.unit{font-size:18px;position:relative;padding:2px 0;line-break:strict}
.num{font-size:.9em;font-weight:700;display:flex;gap:12px;align-items:center;color:#244e81}
.num b{background:#146252;border-radius:4px;color:white;min-width:42px;padding:4px 10px;text-align:center;font-size:1.08em}
.num small{letter-spacing:1.5px;color:#6a7f7d;font:600 .78em 'Liberation Sans';margin-left:auto}
.unit .src{font-size:1.04em;line-height:1.55;margin:9px 0 7px;color:#142e35;font-weight:500}
.unit .tgt{font:normal 1.31em/1.27 'Liberation Serif';text-wrap:pretty;margin-bottom:11px}
.gloss{background:#edf5f1;padding:8px 12px;border-radius:5px;line-height:1.55;font-size:.89em;color:#275258}
.gloss span{display:inline-block;margin-right:1em}
.gloss b{color:#155f54;font-size:1.03em;margin-right:.5em}
.step{margin-top:9px;font-size:.96em;line-height:1.53;text-align:justify;display:grid;grid-template-columns:4.9em 1fr;gap:.7em}
.step b{color:#9e4027;font-size:.95em;letter-spacing:.5px}
.step+.step{margin-top:5px}
.rule{border-bottom:1.5px solid #a5c2be;width:100%;height:1px}
.drill{padding:14px 0;line-height:1.6;font-size:17px}
.drill p{margin-top:10px}
.drill div{height:39px;border-bottom:1px solid #a9bfbb}
.drill strong{margin-right:15px;color:#9a4026}
.drill h3{font-size:20px}
"""
def head(t,pg,label):
    return f'<header><b><i>CET-4</i>{esc(t["title"])}</b><span>{t["label"]}</span></header><footer><span>四级翻译真题　/　{label}</span><b>{pg-t["start"]+1:02d} / {1+(len(t["lines"])+1)//2:02d}</b></footer>'
def intro(t,pg):
    zh=''.join('<p>'+esc(p)+'</p>' for p in t['source']['paragraphs'])
    en=''.join('<p>'+esc(p)+'</p>' for p in paren(t))
    return f'<section>{head(t,pg,"整篇对照")}<div class="main"><article><h2>{t["num"]:02d}　{t["title"]}</h2><h3>中文原题<span>请将下列段落译成英语　·　30 分钟</span></h3><div class="cn">{zh}</div><div class="divider"></div><h3>参考译文<span>与视频逐句对照</span></h3><div class="en">{en}</div><div class="explain"><b>动笔之前</b>{esc(t["note"])}</div></article></div></section>'
def unit(t,i):
    line=t['lines'][i];idea,build=t['notes'][i]
    g=''.join(f'<span><b>{esc(en)}</b>{esc(zh)}</span>' for en,zh in line['pairs'])
    return f'''<div class="unit"><div class="num"><b>{i+1:02d}</b>原句与参考译文<small>UNIT　{i+1:02d} / {len(t['lines']):02d}</small></div>
      <div class="src">{esc(clean(line['zh']))}</div><div class="tgt">{esc(line['en'])}</div>
      <div class="gloss">{g}</div>
      <div class="step"><b>抓住句意</b><span>{esc(idea)}</span></div>
      <div class="step"><b>组织英文</b><span>{esc(build)}</span></div></div>'''
def drill(t):
    n=len(t['lines']);ls=t['lines']
    rows=[]
    for i in [0,n//2,n-1]:
        a,b=max(ls[i]['pairs'],key=lambda pair:len(pair[0]))
        rows.append(f'<p><strong>{i+1:02d}</strong>{esc(b)}</p><div></div>')
    return '<div class="drill"><h3>合上译文再试一次</h3>先写出下列词组的英文，再口头复原整句。左侧数字对应本篇的讲解序号。'+''.join(rows)+'</div>'
def material(ts):
    parts=[];at=5;toc=[[1,'四级翻译 · 逐句详解',1],[1,'目录',2]];loc=[]
    for t in ts:
        t['start']=at
        n=len(t['lines']);loc.append(at)
        toc.extend([[1,t['name'],at],[2,'原题与整篇译文',at]])
        parts.append(intro(t,at));at+=1
        for i in range(0,n,2):
            title=f'逐句拆解　{i+1:02d}'+(f'–{i+2:02d}' if i+1<n else '　与回译练习')
            toc.append([2,title,at])
            a,b=unit(t,i),unit(t,i+1) if i+1<n else drill(t)
            parts.append(f'<section>{head(t,at,title)}<div class="study">{a}<div class="rule"></div>{b}</div></section>')
            at+=1
    cover='''<section class="cover"><header>大学英语四级　 /　CET-4 <span>2018.06　—　2026.06</span></header>
    <h1>四级翻译真题<br><span>逐句拆解讲义</span></h1><h5>读原句　·　找主干　·　选表达　·　连成篇</h5>
    <div class="example"><p class="mini">2026 年 6 月　/　第 1 套　·　尊师重道</p>中国有句老话：一日为师，<em>终身</em>为父。<div>An old Chinese saying goes, “A teacher for a day is a father <em>for life</em>.”</div></div>
    <div class="counts"><span><b>42</b>套翻译真题</span><span><b>225</b>个对译单元</span><span><b>853</b>组语境词语</span></div></section>'''
    dirs=''
    for j in range(3):
        h='先遮住译文，按题意写一遍，再逐句核对信息与表达。点击任一行即可跳到该题。' if not j else '按收录场次从近到远排列。译文供练习参考，同一句话也可以有其他恰当译法。'
        dirs+=f'<section class="dir"><header><b><i>CET-4</i>汉译英</b><span>目录　{j+1} / 3</span></header><h2>按场次查题</h2><p>{h}</p><div class="row lead"><b>编号</b><span>考试场次</span><strong>主题</strong><i>合订页</i></div>'
        for t in ts[j*14:j*14+14]:
            n=t['num']
            dirs+=f'<div class="row"><b>{n:02d}</b><span>{t["label"]}</span><strong>{t["title"]}</strong><i>{loc[n-1]:03d}</i></div>'
        dirs+=f'<footer><span>长句按意群分开。原题保留括号提示，逐句页展示中文正文。</span><b>{j+2:03d}</b></footer></section>'
    return cover+dirs+''.join(parts),toc,loc
FIT2="""
()=>{
 let sizes=[];
 for(let a of document.querySelectorAll('.main')){
    let v=1,el=a.firstChild;
    while(el.offsetHeight>946&&v>.72){
      v-=.02;
      for(let [q,sz] of [['.cn',18.5],['.en',22],['.explain',17.5]])a.querySelector(q).style.fontSize=sz*v+'px';
    }
    if(el.offsetHeight>946||v<.80)throw Error('excess text '+a.innerText.slice(0,25)+' '+v);
 }
 for(let a of document.querySelectorAll('.study')){
    let v=18.5,units=[...a.querySelectorAll('.unit')],z=()=>[...a.children].reduce((s,x)=>s+x.offsetHeight,0);
    units.forEach(p=>{p.style.flex='none';p.style.fontSize=v+'px'});
    if(a.querySelector('.drill'))a.querySelector('.drill').style.flex='none';
    while(z()>929&&v>13){
      v-=.25;units.forEach(p=>p.style.fontSize=v+'px');
    }
    if(v<14||z()>929||a.scrollWidth>a.clientWidth+1)throw Error('overflow '+a.innerText.slice(0,25)+' '+v+' '+a.scrollWidth);
    sizes.push(v)
 }
 return [sizes,Array.from(document.querySelectorAll('.dir .row:not(.lead)')).map(e=>[e.offsetTop,e.offsetHeight])]
}"""
def make_handbook():
    ts=lessons();readnotes(ts);html,toc,index=material(ts)
    out=HERE/'guide.pdf'
    with tempfile.TemporaryDirectory() as tmp:
        raw=Path(tmp)/'pages.pdf'
        sizes,rr=get_pdf('<style>'+CSS+'</style><body>'+html+'</body>',FIT2,raw)
        print('sizes',min(sizes),sum(sizes)/len(sizes),'links',len(rr))
        d=fitz.open(raw)
        assert len(d)==toc[-1][-1],(len(d),toc[-1])
        d.set_toc(toc)
        for i,(at,h) in enumerate(rr):
            d[1+i//14].insert_link(dict(kind=fitz.LINK_GOTO,page=index[i]-1,from_=None,**{'from':fitz.Rect(36,at*.75,560,(at+h)*.75)},to=fitz.Point(0,0)))
        d.set_metadata(dict(title='四级翻译真题 · 逐句拆解讲义',author='大学英语四级 | 汉译英'))
        d.save(out,deflate=True,garbage=4)
    d=fitz.open(out)
    assert [a['page']+1 for i in (1,2,3) for a in d[i].get_links()]==index
    for i,t in enumerate(ts):
        pg=index[i]-1;m=norm(d[pg].get_text())
        for full in [*t['source']['paragraphs'],*paren(t),t['note']]:
            assert norm(full) in m,(i,pg,full[:42],m[-68:])
        for j,l in enumerate(t['lines']):
            page=pg+1+j//2;m=norm(d[page].get_text())
            for part in [l['en'],clean(l['zh']),*t['notes'][j],*(a+b for a,b in l['pairs'])]:
                assert norm(part) in m,(i,page,part[:38],m[-62:])
    print(len(d),out.stat().st_size,'all prompts, translations, notes and glossary items matched')
if __name__=='__main__':make_handbook()
