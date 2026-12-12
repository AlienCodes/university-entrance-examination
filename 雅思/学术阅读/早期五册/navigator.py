"""Produce a non-spoiler print directory and an offline, linked index for the exact PDFs."""
from proof import *
import urllib.parse
PREFIX='IELTS-5-Test-1'
CUES="""引文来自哪个时期
找出完成时限
词义的细微差别
谁站在长桌旁
手边没有哪样东西
词典对英语的影响
区分两笔钱的来源
中产阶级的需求
生前和身后的名望
筹划和实际编纂
成立机构还是独立编纂
何时收到报酬
助手是否都活到了出版时
生物学如何解释行为
受试者听到的实验理由
扮演学生的人是谁
区分事前预测与实测
研究领域的一般目标
如何让实验继续
受试者以为在研究什么
按哪条指令行动
两组比例比较的对象
谁来自耶鲁大学
行为能否有正面解释
在权威面前如何选择
结论是否已经确定
区分作者与环保人士
年份对应哪个事件
人均产量与挨饿人数
消失与取代的关系
工业化与部分污染
看清作者建议的方向
经费投向与经费总量
两组森林损失数字
同一议题下的不同评价
报道目的与可能后果
区分假设和结论
挑战的持续时间
由负面警告转回正面条件
健康问题的优先次序""".splitlines()
def target(path,i,linked):
    if not linked:return str(i)
    url=urllib.parse.quote(path.parent.name+'/'+path.name)+f'#page={i}'
    return f'<a href="{url}" target="_blank" rel="noopener">{i}</a>'
def content(folder,linked=False):
    html='';caps=[]
    for t in (1,2,3):
        pid='C5T1P'+str(t)
        d=read(pid);qs,ss=example(pid)
        syn={s['n']:i for i,s in enumerate(ss,1)}
        files=sorted(folder.glob(f'5-1-{t} */*.pdf'))
        info=json.loads((folder/(pid+'-check.json')).read_text())
        docs=[]
        for p,f in zip(files,info['files'],strict=True):
            assert sha(p)==f['sha256']
            docs.append(fitz.open(p))
        body=''
        for ix,q in enumerate(qs,2):
            i=q['i'];ev=q['refs']
            study_page=ix+int(t==1 and i>=4)
            assert norm(q['stem']) in norm(docs[1][study_page-1].get_text())
            for n in ev:assert norm(d['rows'][n-1]['en']) in norm(docs[0][n].get_text())
            exercise=[j+1 for j in range(4) if norm(q['test']) in norm(docs[3][j].get_text())]
            assert len(exercise)==1 and norm(q['why']) in norm(docs[3][exercise[0]+3].get_text())
            sp=[syn[n] for n in ev if n in syn]
            for k in sp:assert norm(ss[k-1]['title']) in norm(docs[2][k-1].get_text())
            lst=lambda f,nums:' · '.join(target(files[f],k,linked) for k in nums) or '—'
            body+=f'<tr><th>{i:02}</th><td>{CUES[i-1]}</td><td>{lst(0,[ev[0]+1])}</td><td>{lst(1,[study_page])}</td><td>{lst(2,sp)}</td><td>{lst(3,[exercise[0],exercise[0]+4])}</td></tr>'
        for p in docs:p.close()
        title=d['title_zh'];caps.append(title)
        hint=['第 1 至 3 题共用一个题干，解析按 D、E、G 的顺序逐项讲解。其余选项的排除理由见 02 第 5 页。','第 14 至 19 题找段落信息。先读任务中的“预测”“实测”“真实目的”等限制，再回到原文。','第 27 至 32 题判断作者观点。第 33 至 40 题的完整选项见 02 第 16 页。'][t-1]
        intro='点击页码打开对应 PDF。请先解压整个文件夹。若未跳页，请输入页码。' if linked else '数字为页码。先看 01 核实原句，再读 02 的推导，最后用 04 自测。'
        html+=f'''<section><header>剑桥雅思 5　 /　 Test 1<span>复习索引　0{t} / 03</span></header>
            <main><div class="tag">PASSAGE　0{t}　　 /　　 {esc(d['title'])}</div><h1>{esc(title)}</h1><p>{intro}</p>
            <table><thead><tr><th>题号</th><th>先想清楚</th><th>01 精读</th><th>02 解析</th><th>03 长难句</th><th>04 练习 · 答案</th></tr></thead>
            <tbody>{body}</tbody></table>
            <aside>{hint}</aside>
            <small>01 列给出首要证据页。03 列指与本题相关的选讲页，横线表示未单独拆句。04 列先列出练习页，再列出订正页。</small></main>
            <footer>复盘时，把题干和原文中改变判断的词圈出来。<span>ACADEMIC　READING</span></footer></section>'''
    assert len(CUES)==40
    return html,caps
CSS="""@page{size:840px 1188px;margin:0}
*{box-sizing:border-box;margin:0;-webkit-print-color-adjust:exact}body{background:#e5efec;color:#163838;font:19px/1.55 'Liberation Sans','Noto Sans CJK SC', sans-serif}
section{position:relative;width:840px;height:1188px;background:white;padding:0 50px;break-after:page}section:last-child{break-after:auto}
header,footer{height:85px;color:#166255;font-size:18px;display:flex;align-items:center;justify-content:space-between;border-bottom:2px solid #31796d;font-weight:700}
footer{position:absolute;bottom:0;right:50px;left:50px;border-bottom:none;height:67px;border-top:1px solid #92aea8;font-size:15px}
.tag{font:700 18px 'Liberation Sans';color:#a6492a;margin:33px 0 10px}
h1{font:700 40px/1.5 'Noto Serif CJK SC';margin:0 0 8px}p{margin:0 0 26px}
table{border-collapse:collapse;width:100%;font-size:17px}th,td{padding:7px 5px;text-align:center;border-bottom:1px solid #cedfdc}
thead{background:#124342;color:#fff}tr>:nth-child(2){text-align:left;width:233px}tbody th{color:#ad4a24}tbody tr:nth-child(even){background:#f2f7f6}
aside{padding:13px 20px;margin:22px 0 12px;background:#faf4e9;border-left:4px solid #bd603b;font-size:18px}
small{display:block;color:#446561;font-size:16px}a{padding:6px 4px;color:#106b63;font-weight:700}
@media screen {section{margin:12px auto;border-radius:8px}tbody tr:hover{background:#ffe8b9}}"""
def create(folder,out):
    html,toc=content(folder);out.mkdir(exist_ok=True,parents=True)
    pdf=out/'00 题号与复习页码.pdf';web=out/'00 从题号打开讲义.html'
    printout(html,CSS,"() => [...document.querySelectorAll('main')].map(m=>{if(m.getBoundingClientRect().bottom-m.parentElement.getBoundingClientRect().top>1108) throw Error(m.getBoundingClientRect().bottom);return 1})",pdf,'剑桥雅思 5 Test 1 · 复习索引',toc)
    with fitz.open(pdf) as doc:
        assert len(doc)==3 and all(norm(x) in norm(''.join(p.get_text() for p in doc)) for x in CUES)
    web.write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=880"><title>剑桥雅思 5 · Test 1 复习索引</title><style>'+CSS+'</style>'+content(folder,True)[0]+'</html>')
    target=out/(PREFIX+'-Study.zip')
    with ZipFile(target,'w',ZIP_DEFLATED) as z:
        for p in [pdf,web]:z.write(p,p.name)
        for p in sorted(folder.glob('5-1-? */*.pdf')):z.write(p,str(p.relative_to(folder)))
    with ZipFile(target) as z:
        assert len(z.namelist())==14 and not z.testzip()
        for u,n in re.findall('href="([^"]+)#page=([0-9]+)"',web.read_text()):
            assert urllib.parse.unquote(u) in z.namelist()
    print(target,sha(target))
if __name__=='__main__':create(B/'已排版',Path(sys.argv[1]))
