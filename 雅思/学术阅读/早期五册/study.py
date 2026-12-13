"""Print separate solver, structure and retrieval booklets with source-anchored page checks."""
from print5 import *
FITNOTES="""() => [...document.querySelectorAll('main')].map((m,i)=>{
 let f=parseFloat(getComputedStyle(m).fontSize);
 while(m.offsetHeight>976&&f>15.2){f-=.2;m.style.fontSize=f+'px'}
 while(m.offsetHeight<836&&f<21){
   const next=Math.min(f+.25,21);
   m.style.fontSize=next+'px';
   if(m.offsetHeight>976||m.scrollWidth>732){m.style.fontSize=f+'px';break}
   f=next;
 }
 if(m.offsetHeight>980||m.scrollWidth>732||f<15.2)throw Error('page '+(i+1)+' '+m.offsetHeight+' '+m.scrollWidth+' '+f);
 return [Number(f.toFixed(2)),m.offsetHeight]})"""
def para(text):return '<p>'+esc(text)+'</p>'
def en(s):return '<p class="en">'+esc(s)+'</p>'
def ex(s):return '<div class="ex">'+s+'</div>'
def item(k,t):return f'<div class="rule"><span>{esc(str(k))}</span><p>{t}</p></div>'
def block(t):return f'<div class="block">{t}</div>'
def head(t):return f'<h2>{esc(t)}</h2>'
def duo(k,v):return '<div class="step"><div class="syn">'+esc(k)+'</div>'+para(v)+'</div>'
def row(t,a,b):return f'<div class="rw"><b>{esc(t)}</b><i>{esc(a)}</i><span>{esc(b)}</span></div>'
def key(k,v):return f'<div class="key"><small>{esc(k)}</small><strong>{esc(v)}</strong></div>'
def qtext(s):return f'<blockquote>{esc(s)}</blockquote>'
def notes(d,paths,pages,name):
    if name=='02 逐题解析' and d['pid']=='C5T2P1':
        from bakelite import sheets
        pages=sheets()+pages
    n=len(pages);html=''
    for i,(cap,sub,content) in enumerate(pages,1):
        nav=''
        if name=='02 逐题解析' and i in d.get('route',{}):
            from archaeology import nav as jump
            dst=d['route'][i]
            nav=jump(dst,f'返回原题　{dst:02}　→')
        if name=='02 逐题解析' and d['pid']=='C5T2P1' and i!=4:
            dst=(5,8,13)[i-1] if i<4 else 1 if i<=7 else 2 if i<=12 else 3
            marker='查看解析' if i<4 else '返回原题'
            nav=f'<a href="#sheet{dst}" style="color:#166559;text-decoration:none">{marker}　{dst:02}　→</a>'
        if d['pid']=='C3T3P1' and name=='02 逐题解析' and 4<=i<=15:
            dst=1 if i<=9 else 2
            nav=f'<a href="#sheet{dst}" style="color:#166559;text-decoration:none">返回原题　{dst:02}　→</a>'
        if d['pid']=='C4T4P2' and name=='02 逐题解析' and i>=5:
            from archaeology import nav as jump
            dst=1 if i<=10 else (2 if i<=14 else 3)
            nav=jump(dst,f'返回原题　0{dst}　→')
        if d['pid']=='C5T3P3' and name=='02 逐题解析' and i>=5:
            from artificial import nav as jump
            dst=1 if i<=9 else (2 if i<=15 else 3)
            nav=jump(dst,f'返回原题　0{dst}　→')
        if d['pid']=='C3T2P1' and name=='02 逐题解析' and i>=5:
            from archaeology import nav as jump
            dst=1 if i<=9 else (2 if i<=12 else 3)
            nav=jump(dst,f'返回原题　0{dst}　→')
        footer_style=' style="font-size:14px"' if nav and d['pid']=='C4T3P1' else (' style="font-size:13.5px;white-space:nowrap"' if nav and d['pid']=='C2T3P1' else '')
        if d['pid'] in ('C1T3P2','C1T1P3','C3T2P2','C1T4P2','C2T2P2','C5T4P3','C4T1P1'):
            footer_style=' style="white-space:nowrap;gap:12px;font-size:14px"'
            if nav:footer_style=' style="white-space:nowrap;gap:12px;font-size:12.25px"'
        html+=f'''<section id="sheet{i}"><header><span>{label(d)}</span><span>{name[3:]}</span></header>
        <main><div class="tag">{esc(sub)}</div><h1>{esc(cap)}</h1>{content}</main>
        <footer{footer_style}><span>{esc(d['title_zh'])}　·　{esc(d['title'])}</span>{nav}<span>{i:02}　/　{n:02}</span></footer></section>'''
    out=paths/(name+'.pdf')
    s=printout(html,(B/'study.css').read_text(),FITNOTES,out,d['title_zh']+' · '+name[3:],[k for k,_,_ in pages])
    with fitz.open(out) as pdf:
        for i,p in enumerate(pdf):
            assert norm(pages[i][0]) in norm(p.get_text()),(name,i)
            assert all(b[0]>=0 and b[2]<=p.rect.width+.1 and b[1]>=0 and b[3]<=p.rect.height+.1 for b in p.get_text('blocks'))
        print(name,len(pdf),min(s),max(s),flush=True)
    return {'name':name,'sha256':sha(out),'pages':len(s),'type':s}
def example(pid="C5T1P1"):
    qs=[]
    for l in (B/('例题精讲.txt' if pid=='C5T1P1' else pid+'-题.txt')).read_text().strip().splitlines():
        if l.startswith('#'):continue
        i,kind,stem,refs,cue,mean,infer,test,why=l.split('|')
        if pid in ('C2T2P3','C4T1P1','C5T4P3','C1T4P1','C1T3P3','C4T3P3','C4T2P2','C3T4P2','C5T3P2'):stem=stem.replace('\\n','\n')
        qs.append(dict(i=int(i),kind=kind,stem=stem,refs=list(map(int,refs.split(','))),cue=cue,mean=mean,infer=infer,test=test,why=why))
    sentences=[]
    for l in (B/('例句拆解.txt' if pid=='C5T1P1' else pid+'-句.txt')).read_text().strip().splitlines():
        i,title,core,main,*pairs,trap,s,z=l.split('|')
        sentences.append(dict(n=int(i),title=title,core=core,main=main,branches=[a.split('=',1) for a in pairs],trap=trap,s=s,z=z))
    return qs,sentences
def location(r):return ('第二部分 · 第 '+str(r['n']).zfill(2)+' 句') if r.get('part_two') else (r["letter"]+" 段 · 第 "+str(r["n"]).zfill(2)+" 句") if r.get("letter") else f"第 {r['p']} 段 · 第 {r['n']:02} 句"
def p1(d):
    body=para('先完成试卷，再对照下方索引。第 1 至 3 题共用一个题干，三个字母可以按任意顺序填写。下文为方便讲解，依次讲 D、E、G。')
    body+=row('题号','参考答案','翻到同款精读 PDF 的对应句')
    for (i,a),k in zip(d['answers'].items(),[18,20,22,14,17,31,32,6,7,11,11,13,16],strict=True):
        body+=row(i,{'4':'clerks / copying clerks'}.get(i,a.strip('*')),location(d['rows'][k-1]))
    body+=ex('<b>版本说明</b>'+para('本套试卷把签约年印作 1764 年，出版年印作 1775 年，精读沿用卷面。史实为 1746 年签约、1755 年初版。做第 10 题要区分计划和编纂，不能用两个年份相减来推算筹划时长。'))
    return [('约翰逊词典 · 13 题速查','原卷 PDF 第 19、20 页　/　答案第 154 页',body)]
def options():
    h=qtext("Which THREE of the following statements are true of Johnson’s Dictionary?")
    for a,b,c in [
    ('A','It avoided all scholarly words.','第 5 句的主语是考德雷的词典，说的是它偏重学术性词语。换成约翰逊后，文中没有说他排斥全部学术词。主体和范围都变了。'),
    ('B','It was the only English dictionary in general use for 200 years.','第 24 句只说一个多世纪内没有真正的匹敌者。没有强劲对手不代表市场上只有这一部，over a century 也不能锁定为两百年。'),
    ('C','It was famous because of the large number of people involved.','第 16 句说有六名助手，第 28 至 29 句强调他用很少的人力做到与学术机构相媲美。四十位学者参与的是法国词典。这里还擅自补出了成名原因。'),
    ('F','It ignored work done by previous dictionary writers.','第 20 句说 draw on the best，意思是借鉴前人的精华。ignored 说对这些成果置之不理，动作方向相反。'),
    ('H','Its definitions were famous for their originality.','第 19 句说他并不期待完全独创，第 23 句还提到依据先例。不能由作品受到赞誉推断它凭释义的独创性闻名。')]:
        h+=item(a,'<b>'+esc(b)+'</b><br>'+esc(c))
    return [('第 1 至 3 题 · 其余五项错在哪里','八选三　/　比较主语、数量、因果和范围',h)]
def guides(d,qs,ss,folder):
    rows=d['rows']
    if d['pid'] in ('C5T3P1','C5T4P1'):
        section=None
        for r in rows:
            section=d['labels'][r['p']-1] or section
            if section:r['letter']=section
    if d['pid'] in ('C3T4P1','C1T3P2','C3T2P2','C4T2P3','C4T3P2','C2T2P3','C1T4P1','C4T3P3','C2T3P2','C2T3P3','C3T3P2','C1T3P1','C2T4P2','C5T3P3','C2T1P2','C1T2P3','C3T1P3','C4T4P3','C1T4P2'):
        for r in rows:r['letter']=d['labels'][r['p']-1]
    if d['pid']=='C3T4P1':
        for r in rows:r['part_two']=r['p']>=7
    assert [str(q['i']) for q in qs]==list(d['answers'])
    pages=p1(d) if d['pid']=='C5T1P1' else []
    if d['pid']=='C5T1P2':
        for r in rows:r['letter']=d['labels'][r['p']-1]
        intro=para('先圈出题干在问谁，再区分预测、实际结果和可能的解释。段落匹配题要找满足完整条件的一段，不能只凭一个相同的单词定位。')
        intro+=row('题号','参考答案','原文证据的主要位置')
        for question in qs:
            no=question['i'];intro+=row(str(no),d['answers'][str(no)],location(rows[question['refs'][0]-1]))
        intro+=ex('<b>先分清三种身份</b>'+para('研究者来自耶鲁大学。受试者扮演教师，来自各行各业。扮演学生的是研究者雇来的演员。医生在实验前作出预测。'))
        pages=[('先天还是后天 · 13 题速查','试卷 PDF 第 23、24 页　/　答案第 154 页',intro.replace('三种身份','四种身份'))]
    if not pages:
        intro=para('先按原题独立作答，再查找证据。编号是本篇的精读句序，视频同款 PDF 第 1 页为篇名，第 1 句从第 2 页开始。')
        intro+=row('题号','参考答案','原文证据的主要位置')
        for q in qs:
            i=str(q['i'])
            where=location(rows[q['refs'][0]-1])
            if d['pid']=='C1T1P1' and int(i) in (9,11,12,14,15):where='原卷第 27 页，见题解'
            intro+=row(i,d['answers'][i].strip('*'),where)
        if d['pid']=='C3T4P1':
            intro+=ex('<b>分部与校读</b>'+para('第 26 句起为第二部分。试卷 PDF 第 88 页两处分别按语境和对照转录校读为 trialled 和 annual stationary test。第 33 屏在 power 后断句，保留前后两组人群的对比。第 34 句依两份转录读作 as it did，用伦敦的实例印证前述风险。'))
        if d['pid']=='C1T1P3':
            intro+=ex('<b>先看表头，再辨因果</b>'+para('第 32、35 题各有多种书后答案。第 37 题留意多余装饰与全部装饰的区别。第 7 句 with 为教学补词，原卷第 28 页未印。'))
        if d['pid']=='C1T3P2':
            intro+=ex('<b>标题和填空分开检查</b>'+para('第 21、25 题按书后答案说明词形变化。第 34 句人名依对照转录校读。第 43 句看清被动关系，观察者是兔子。'))
        if d['pid']=='C2T4P3':
            intro+=ex('<b>分类题先看说话者</b>'+para('A 表示作者本人担心的事，B 表示作者转述的他人担忧，C 表示计划的事实，D 表示对计划长远成果的期待。请以原卷措辞为准。'))
        if d['pid']=='C4T4P1':
            intro+=ex('<b>三类问题分开查</b>'+para('第 1 至 6 题核对时间与范围。第 7 至 10 题要求抄写一个原文单词，保留词尾。第 11 至 13 题先找录像、模型和研究者各自说明什么。'))
        if d['pid']=='C4T2P3':
            intro+=ex('<b>第 33 至 35 题顺序不限</b>'+para('A、C、F 分别讲练习成年技能、锻炼体能和促进器官发育。原文提出某种解释与后来认可这种解释是两回事。'))
        if d['pid']=='C4T3P2':
            intro+=ex('<b>分清火山活动的三种速度</b>'+para('表格每题列一种写法。原卷答案页第 157 页还列出了其他可接受的写法，见第 18、21、22、23、24 和 26 题详解。'))
        if d['pid']=='C3T3P3':
            intro+=ex('<b>第 35 至 37 题顺序不限</b>'+para('B、D、E 分别对应雨天、较高的血清素水平和晴天。这里按答案页顺序列出。题 30 和 31 要比较原文与题干的证据强度。'))
        if d['pid']=='C1T4P1':
            intro+=ex('<b>读图先看细箭头</b>'+para('第 6 至 8 题另有可接受的写法，见各题解析。第 12 题要核查全文，证据位置列出一个容易误读的同根词。'))
        if d['pid']=='C1T3P3':
            intro+=ex('<b>四个选项不分先后</b>'+para('第 35 至 38 题按 B、D、F、G 分页讲解，原题允许任意顺序。第 29、31、34 题的解析特别区分了作者的措辞和题目采用的推论。'))
        if d['pid']=='C4T3P3':
            intro+=ex('<b>表格按行读，摘要按段读</b>'+para('第 32、34 至 37 题的其他可接受写法见逐题解析。第 30 句保留原文填空和故意给出的错误说法，后者是请受访者纠正的材料。'))
        if d['pid']=='C2T3P2':
            intro+=ex('<b>把两个“比较”分开</b>'+para('第 14 题对比不同时代如何出行和运货，第 16 题比较不同交通工具各有什么优势。第 20、22 题要进一步核实，题干要求的那种比较或比例，原文到底有没有给出。'))
        if d['pid']=='C5T3P2':
            intro+=ex('<b>跟着泥沙走一遍</b>'+para('先看原图，从南往北找到大坝、开罗和三角洲。第 7 句写大坝拦下泥沙，第 9 句写河水又带上泥沙，第 16 句写泥沙在渠底沉积。判断题要先确定问的是哪一段河道。'))
        if d['pid']=='C3T4P2':
            intro+=ex('<b>第 16 题两项都对才得一分</b>'+para('请在同一格填写 D 和 E。第 17 至 19 题的其他可接受写法见逐题解析。第 3 屏是展名，1906–14 表示 1906 至 1914 年。'))
        if d['pid']=='C4T2P2':
            intro+=ex('<b>先看数字的单位</b>'+para('第 14 句比较就诊人次，第 20 句统计受访人数。第 24 题也接受 emotional，第 25 题也接受 headache。第 26 题须保留 ill。'))
        if d['pid']=='C2T3P3':
            intro+=ex('<b>读懂设备名称和比较范围</b>'+para('第 12 句按所有应用比较，第 15 句只比较商用系统。第 19 句写筹备，第 20 句写研发。第 25–28 句按原题第 32 题标为 G 段。'))
        if d['pid']=='C3T3P2':
            intro+=ex('<b>先标明谁在说话</b>'+para('第 1–7 句写霍姆伯格的调查。第 8–12 句转述普遍看法。第 13 句开始检验这种看法。第 14 题问段意，第 16 题问作者是否认同，答案可以指向不同方向。'))
        if d['pid']=='C1T3P1':
            intro+=ex('<b>原卷说明</b>'+para('第 66 页引导语把篇号误印为 Passage 2。标题、题页和答案页均指向 Passage 1。第 8–11 题的其他写法见各题解析。第 23 句按语义校正了引号和撇号的位置。'))
        if d['pid']=='C2T4P2':
            intro+=ex('<b>对照原卷</b>'+para('第 42 页的右缘缺字，题页附有补读提示。第 16、17 题按第 74 页答案核对。第 22–25 题的字母表示段落，可直接对照精读页右上角的段落标记。'))
        if d['pid']=='C1T4P3':
            intro+=ex('<b>先看分部，再查句序</b>'+para('Part A 为第 1–7 句。Part B 内的 A、B、C、D 四段依次从第 8、12、17、20 句开始。Part C 从第 25 句开始。第 8 屏补出句界，第 32 句的卷面异文见第 38 题。'))
        if d['pid']=='C2T2P2':
            intro+=ex('<b>四项顺序不限</b>'+para('第 21–24 题按原文出现的顺序列出，实际可以互换。第 17 题有多个可接受的地区名，见该题详解。第 19 题注意区分推测和事实。'))
        if d['pid']=='C1T4P2':
            intro+=ex('<b>段落字母和人名缩写分开看</b>'+para('第 1 句是导语。第 2 句才进入 A 段。第 5 屏在 sectors 后断句。第 20 题的 A 代表 Antal，她的观点在 G 段。第 24 题另有可接受写法，见该题详解。'))
        if d['pid']=='C4T1P2':
            intro+=ex('<b>两个词各填一空</b>'+para('第 17、21 题各占一分，两空必须都对，组内顺序不限。加号仅用于区分两个答案。第 1 屏是副标题。原书脚注说明，回声定位指借助声波的回声感知物体。'))
        if d['pid']=='C4T4P3':
            intro+=ex('<b>先辨年代，再看数字</b>'+para('第 20、21 句谈论的是文章写作时所引用的统计数据。第 21 句的 current 指当时。OECD 指经济合作与发展组织，GDP 指国内生产总值。'))
        if d['pid']=='C3T1P3':
            intro+=ex('<b>第 34、35 题两项可互换</b>'+para('两题共用一个题干。下文依原文顺序先讲 B 段，再讲 F 段。第 29 至 33 题要写罗马数字，第 40 题要写选项字母。'))
        if d['pid']=='C5T1P3':
            intro+=ex('<b>先认清观点归属</b>'+para('第 1 段概括环保人士的担忧，第 2 段开始呈现作者自己的论证。以下分析只讨论文中观点和数据，文中预测不代表当前研究结论。'))
        if d['pid']=='C5T2P1':
            intro+=ex('<b>从两条线理解全文</b>'+para('第 1 至 8 题读材料特性和先后顺序。第 9、10 题选 B 和 C，顺序不限。最后三题回到专利、早期反响和颜色，分别核对延续、时间和否定范围。'))
        if d['pid']=='C3T1P1':
            intro+=ex('<b>节选阅读说明</b>'+para('按原卷保留 A 至 F 段标记，句号按节选顺序编号。第 8 题所需的一部分历史材料仅见原卷，第 8 至 10 题按历史归属作阅读提示。第 11 至 14 题为图示辨识，本册不收录。'))
        if d['pid']=='C1T1P1':intro+=para('正文沿用 28 屏历史节选。第 9 至 15 题还需对照试卷 PDF 第 27 页。各题解析单列补充依据，表内句号供定位。')
        if d['pid']=='C5T3P1':
            intro+=para('第 1 至 4 题用段落字母。第 5 至 10 题改用项目分类，C 表示两者都有，D 表示两者都不符合。第 11 题的群体比较见解析。')
        if d['pid']=='C5T4P1':
            intro+=para('第 1 至 3 题写罗马数字。第 11 题另可填 tourist 或 tour。第 13 题也接受 jewelry。表格每空只写一个词。')
        if d['pid']=='C5T2P3':
            intro+=para('第 30、31 题的两个答案可交换顺序，每空一项。第 39、40 题另有书后认可的写法，见各题末段。')
        if d['pid']=='C1T2P3':intro+=para('第 21、22 屏合读为一句。判断作者是否赞同时，先分清作者本人的判断和他转述的布尔斯廷的观点。')
        if d['pid']=='C2T1P2':intro+=para('第 20、22 题可省略冠词。第 25 题须辨别“依然重要”和“起决定作用”的区别，详见该题证据说明。')
        if d['pid']=='C2T1P3':intro+=para('SH 指 Simon Hewson。第 32、38 题的推理术语和第 39 题的尺寸用语均须辨析。表内照录本卷第 71 页答案，解析另说明正文证据的限度。')
        if d['pid']=='C4T1P3':intro+=para('第 35、36 题均指第一轮的同一组受试者。原题允许重复用词。正文图 2 的表下注明了统计对象。')
        if d['pid']=='C2T1P1':intro+=para('第 10 与 11 题的两项答案可以互换。每空只填一项，拼写按原卷词框。')
        if d['pid']=='C1T1P2':intro+=para('第 26 至 28 题共选 A、D、E，每格只写一个字母，先后顺序不限。下文按选项逐一讲解。')
        if d['pid']=='C2T3P1':intro+=para('第 8、9、11、12 题另有可接受写法，详见各题。判断题按本卷写 YES、NO 或 NOT GIVEN。')
        if d['pid']=='C4T3P1':intro+=para('第5题须同时写出 Sudan 和 India，先后不限。第7题也接受 Shoe Shine Collective。')
        if d['pid']=='C4T2P1':intro+=para('第2题也接受 economic globalization 或 socio-economic pressures。')
        pages=[(d['title_zh']+f" · {len(qs)} 题速查",'试卷 PDF 第 '+'、'.join(d['pages'])+' 页　/　答案第 '+str(d['key_page'])+' 页',intro)]
    if d.get('sheets'):pages=d['sheets']+pages
    if d['pid']=='C3T2P1':
        from beetles import exam
        pages=exam()+pages
    if d['pid']=='C3T3P1':
        from ethnography import exam
        pages=exam(d,qs)+pages
    if d['pid']=='C5T3P3':
        from artificial import exam
        pages=exam(d,qs)+pages
    if d['pid']=='C4T4P2':
        from archaeology import exam
        cap,sub,intro=pages[0]
        intro+=para('第 20、21 题与第 22、23 题各选两项。第 25、26 题填写两个学科名称。三组题均允许在各自组内交换次序。')
        pages=exam(d,qs)+[(cap,sub,intro)]
    for q in qs:
        i=q['i'];a=d['answers'][str(i)].strip('*');multi='*' in d['answers'][str(i)]
        cap=f"第 {i} 题　{q['kind']}" if not multi else '第 1 至 3 题　选项 '+a
        body=qtext(q['stem'])+key('本组选项，顺序不限' if multi else '本题答案',a)
        body+=head('01　锁定题干里的关键信息')+en(q['cue'])+para(q['mean'])
        body+=head('02　回到原文，核对判断条件')
        first,*others=q['refs']
        r=rows[first-1]
        body+='<small>首要证据　'+location(r)+'</small>'+en(r['en'])+para(r['zh'])
        if others:body+='<small>一并核对　'+'　/　'.join(f'第 {j} 句' for j in others)+'</small>'
        body+=ex('<b>03　最容易误判的地方</b>'+para(q['infer']))
        pages.append((cap,'原题定位　/　'+('一个空最多填两个原文单词' if '填空' in q['kind'] else ('TRUE　·　FALSE　·　NOT GIVEN' if '判断' in q['kind'] else ('用字母 A 至 I 对应原文段落' if '匹配' in q['kind'] else '判断每个选项与原文是否一致'))),body))
        if d['pid']=='C5T1P3':
            sub='YES　·　NO　·　NOT GIVEN' if i<33 else ('从 A 至 D 中选一项' if i<38 else '从 A 至 I 中选择最合适的词，填字母')
            pages[-1]=(cap,'原题定位　/　'+sub,body)
        if d['pid']=='C5T2P1':
            if multi:cap='第 9、10 题　双选题 · 选项 '+a
            sub='从原文抄写一个词' if i<=8 else ('从 A 至 E 选两项，顺序不限' if i<=10 else 'TRUE　·　FALSE　·　NOT GIVEN')
            pages[-1]=(cap,'原题定位　/　'+sub,body)
        if d['pid']=='C3T1P1':
            if i==8:body=body.replace('首要证据','仅供定位')
            sub='按段落大意选择标题' if i<5 else ('从 A 至 D 中选一项' if i<7 else '历史信息匹配，选项可复用')
            pages[-1]=(cap,'历史与科学史节选　/　'+sub,body)
        if d['pid']=='C3T3P1' and i>6:
            pages[-1]=(cap,'原题定位　/　AT、EC、FA、SE、TS 中选一类，可重复使用',body)
        if d['pid']=='C4T4P2':
            sub='YES　·　NO　·　NOT GIVEN' if i<20 else ('每组选两个字母，顺序不限' if i<24 else '每空最多两个原文单词')
            if multi:
                lo={20:20,21:20,22:22,23:22,25:25,26:25}[i]
                cap=f'第 {lo}、{lo+1} 题　'+('选项 '+a if i<24 else '学科名称 · '+('一' if i==25 else '二'))
                if i in (25,26):body=body.replace('本组选项，顺序不限','本组答案之一，次序不限')
            if i in (15,18):body=body.replace('首要证据','查找范围')
            pages[-1]=(cap,'原题定位　/　'+sub,body)
        if d['pid']=='C5T3P3':
            sub='段落 A 至 G，字母可重复使用' if i<32 else ('TRUE　·　FALSE　·　NOT GIVEN' if i<38 else '从 A 至 D 中选一项')
            if i in (32,34):body=body.replace('首要证据','查找范围')
            pages[-1]=(cap,'原题定位　/　'+sub,body)
        if d['pid']=='C3T2P1':
            sub='YES　·　NO　·　NOT GIVEN' if i<=5 else ('从原图方框中选标签' if i<=8 else '不超过三个原文单词或一个数字')
            if i==1:body=body.replace('首要证据','查找范围')
            pages[-1]=(cap,'原题定位　/　'+sub,body)
        if d.get('requirements'):
            if d['pid']=='C4T4P1' and i in (2,5):
                body=body.replace('首要证据','相关语句 · 核对信息缺口')
            if d['pid']=='C1T1P1' and i in (9,11,12,14,15):
                body=body.replace('首要证据','节选定位')
            if d['pid']=='C2T1P2' and i==25:body=body.replace('本题答案','本卷答案 · 见下文辨析')
            if d['pid']=='C2T1P3' and i in (32,34,38,39):body=body.replace('本题答案','本卷答案 · 证据限度见下文')
            if d['pid']=='C1T3P1' and i in (8,9,10,11):body=body.replace('本题答案','书后答案之一，其他写法见下文')
            if d['pid']=='C2T4P2' and i==17:body=body.replace('本题答案','书后答案 · 题干末尾已补读')
            if d['pid']=='C1T4P3' and i in (36,37,38):body=body.replace('本题答案','书后答案之一，其他写法见下文')
            if d['pid']=='C1T4P3' and i==29:body=body.replace('本题答案','原书答案，证据范围见下文')
            if d['pid']=='C5T2P3' and multi:
                cap='第 30、31 题　'+q['kind']
                body=body.replace('本组选项，顺序不限','本组答案之一，顺序不限')
            if d['pid']=='C5T4P1' and i in (11,13):
                body=body.replace('本题答案','书后答案之一，其他写法见下文')
            if d['pid']=='C5T3P1' and i in (6,9):
                body=body.replace('首要证据','核对范围')
            if d['pid']=='C5T2P3' and i in (39,40):
                body=body.replace('本题答案','参考答案之一，其他写法见下文')
            if d['pid']=='C2T2P3' and i==39:
                body=body.replace('首要证据','相关信息及缺失条件')
            if d['pid']=='C2T2P3' and i in (38,40):
                body=body.replace('本题答案','原书答案，证据范围见下文')
            if d['pid']=='C4T1P1' and i in (6,8):
                body=body.replace('首要证据','相关信息及缺失条件')
            if d['pid']=='C5T4P3' and 35<=i<=38:
                body=body.replace('本题答案','书后答案之一，其他写法见下文')
            if d['pid']=='C5T4P3' and i==29:
                body=body.replace('首要证据','定义及核查起点')
            if d['pid']=='C1T4P1' and 6<=i<=8:
                body=body.replace('本题答案','书后答案之一，其他写法见下文')
            if d['pid']=='C1T4P1' and i==12:body=body.replace('首要证据','排查同根词')
            if d['pid']=='C4T3P2' and i in (18,21,22,23,24,26):
                body=body.replace('本题答案','可选答案之一，其他写法见下文')
            if d['pid']=='C4T2P3' and multi:
                cap='第 33 至 35 题　'+q['kind']+' · '+a
            if d['pid']=='C3T3P3' and multi:
                cap='第 35 至 37 题　'+q['kind']+' · '+a
                body=body.replace('本组选项，顺序不限','三项中的一项，顺序不限')
            if d['pid']=='C1T3P3' and multi:
                cap='第 35 至 38 题　'+q['kind']
                body=body.replace('本组选项，顺序不限','四项中的一项，顺序不限')
            if d['pid']=='C2T2P2' and multi:
                cap='第 21 至 24 题　'+q['kind']
                body=body.replace('本组选项，顺序不限','四项中的一项，顺序不限')
            if d['pid']=='C2T2P2' and i==17:body=body.replace('本题答案','参考答案之一，其他地区见下文')
            if d['pid']=='C4T1P2' and i in (17,21):body=body.replace('本题答案','两项都要写，顺序不限')
            if d['pid']=='C4T1P2' and i in (16,18,19,20,22,23,25,26):body=body.replace('本题答案','参考答案之一')
            if d['pid']=='C1T4P2' and i==24:body=body.replace('本题答案','参考答案之一')
            if d['pid']=='C4T4P3' and i in (39,40):body=body.replace('首要证据','相关范围')
            if d['pid']=='C3T1P3' and multi:cap='第 34、35 题　直接建议 · '+a+' 段'
            if d['pid']=='C2T1P1' and multi:cap='第 10、11 题　'+q['kind']
            if d['pid']=='C1T1P2' and multi:cap='第 26 至 28 题　选项 '+a
            if d['pid']=='C2T3P1' and i in (8,9,11,12):body=body.replace('本题答案','参考答案之一，其他可接受答案见下文')
            if d['pid']=='C1T3P2' and i in (21,22,23,26):body=body.replace('本题答案','参考答案之一，见下文')
            if a=='NOT GIVEN':body=body.replace('首要证据','查找范围')
            if d['pid']=='C4T3P1' and i==7:body=body.replace('本题答案','参考答案之一，完整写法见下文')
            if d['pid']=='C3T4P2' and i in (17,18,19):body=body.replace('本题答案','参考答案之一，其他可接受答案见下文')
            if d['pid']=='C4T2P2' and i in (24,25):body=body.replace('本题答案','参考答案之一，其他可接受答案见下文')
            if d['pid']=='C4T2P1' and i==2:body=body.replace('本题答案','参考答案之一，其他可接受答案见下文')
            pages[-1]=(cap,'原题定位　/　'+d['requirements'][i],body)
        if i==3 and d['pid']=='C5T1P1':pages+=options()
    if d['pid']=='C3T3P1':
        from ethnography import commentary
        pages.append(commentary())
    if d['pid']=='C5T1P3':
        body=para('先遮住每道题的答案。第 33 至 37 题各选一个字母。第 38 至 40 题共用最后一组词。')
        for i,values in enumerate([
            ['the need to produce results','the lack of financial support','the selection of areas to research','the desire to solve every research problem'],
            ['influential the mass media can be.','effective environmental groups can be.','the mass media can help groups raise funds.','environmental groups can exaggerate their claims.'],
            ['Some are more active than others.','Some are better organised than others.','Some receive more criticism than others.','Some support more important issues than others.'],
            ['educate readers.','meet their readers’ expectations.','encourage feedback from readers.','mislead readers.'],
            ['It will increase in line with population growth.','It is not as important as we have been led to believe.','It has been reduced through public awareness of the issues.','It is only significant in certain areas of the country.'],
            'unrealistic agreed expensive right long-term usual surprising personal urgent'.split()
        ],33):
            body+=block('<b>'+('38–40' if i==38 else str(i))+'</b>　'+esc(qs[i-27]['stem'] if i!=38 else 'GLOBAL WARMING')+'<p>'+ '　'.join('<b>'+chr(65+k)+'</b> '+esc(t) for k,t in enumerate(values))+'</p>')
        pages.append(('单选与摘要 · 原题选项','原卷第 28、29 页　/　与解析分开查阅',body))
    out=[notes(d,folder,pages,'02 逐题解析')]
    pages=[]
    for s in ss:
        r=rows[s['n']-1]
        body=qtext(r['en'])+para(r['zh'])+head('先抓主干')+en(s['core'])+para(s['main'])
        for a,b in s['branches']:
            assert norm(a) in norm(r['en']),(a,r['n'])
            body+=duo(a,b)
        body+='<p><label>易误读　</label>'+esc(s['trap'])+'</p>'
        body+=ex('<b>写作迁移　·　仿写例句</b>'+en(s['s'])+para(s['z']))
        pages.append((s['title'],location(r)+'　/　对应精读 PDF 第 '+str(r['n']+1)+' 页',body))
    out+=[notes(d,folder,pages,'03 长难句与写作句式')]
    pages=[]
    start=[0,4,8,11,len(qs)] if len(qs)==13 else [round(k*len(qs)/4) for k in range(5)]
    for j in range(4):
        group=qs[start[j]:start[j+1]]
        body=para('先不看解析。写出判断或改写，再记下支持答案的英文词组。判断题沿用原卷的 TRUE、FALSE、NOT GIVEN 三种答案。')
        if d['pid'] in ('C5T1P3','C4T4P2','C3T2P1'):
            body=body.replace('TRUE、FALSE','YES、NO')
        if d['pid']=='C3T1P1':body=para('先根据题干独立作答，再查节选和原卷。证据不足时明确指出还需要哪一项信息。')
        if d.get('drill'):body=para(d['drill'])
        for q in group:
            body+=block('<b>练习 '+str(q['i']).zfill(2)+'</b>　'+esc(q['test'])+'<div class="line"></div><div class="line"></div>')
        pages.append((f'独立复练　{group[0]["i"]:02}–{group[-1]["i"]:02}','先做题　/　以下为改编练习，答案另页',body))
    for j in range(4):
        group=qs[start[j]:start[j+1]]
        body=''
        for q in group:
            place=location(rows[q['refs'][0]-1])
            if d['pid']=='C1T1P1' and q['i'] in (9,11,12,14,15):place='原卷第 27 页，见题解'
            body+=block('<b>'+str(q['i']).zfill(2)+'　'+place+'</b>'+en(q['cue'])+para(q['why']))
        pages.append((f'订正与替换　{group[0]["i"]:02}–{group[-1]["i"]:02}','再订正　/　箭头两侧可能近义，也可能存在关键差别',body))
    body=para('把做错的题用一句话写成自己的规则。复习时先遮住下方提示，隔天只看原文重新作答，再对照证据。')
    for k,c in [('范围','all、only、not all 是否扩大或缩小了原意？'),('时间','写的是准备、编写，还是出版？'),('对象','谁提出观点，谁执行动作，谁接受动作？'),('词形','空格前后已经给了哪些词，答案应当是单数还是复数？'),('证据','原文直接反驳了题干，还是压根没有交代？')]:
        body+=head(k)+para(c)+'<small>题号　　　　　我漏看的词　　　　　　　　　原文位置</small><div class="line"></div>'
    if d['pid']=='C5T1P2':
        body=body.replace('all、only、not all 是否扩大或缩小了原意？','might、may、could 是否被误读成确定事实？').replace('写的是准备、编写，还是出版？','作者讲的是事前预测，还是实际测得的比例？').replace('词形','数据').replace('空格前后已经给了哪些词，答案应当是单数还是复数？','两组数字针对的是否是相同的条件与人群？')
    if d['pid']=='C5T1P3':
        body=body.replace('写的是准备、编写，还是出版？','1972 年指书的出版，还是首次收集资料？').replace('词形','逻辑').replace('空格前后已经给了哪些词，答案应当是单数还是复数？','是作者提出的立场、引述的观点，还是为了论证而设的条件？')
    if d['pid']=='C5T2P1':
        body=body.replace('写的是准备、编写，还是出版？','作者在说刚发明时、后来流行时，还是当代的情形？').replace('谁提出观点，谁执行动作，谁接受动作？','箭头连接的两项中，哪一个是原料，哪一个是产物？').replace('词形','格式').replace('空格前后已经给了哪些词，答案应当是单数还是复数？','题面限定一词时，有没有重复写上已经印出的名称？')
    if d['pid']=='C3T1P1':
        body=body.replace('写的是准备、编写，还是出版？','所问的是最早记载，还是进展最大的时期？').replace('词形','主旨').replace('空格前后已经给了哪些词，答案应当是单数还是复数？','选中的标题概括了整段，还是只跟段中一个例子有关？')
    if d['pid']=='C3T3P1':
        body=body.replace('all、only、not all 是否扩大或缩小了原意？','mainly 描述范围还是重心？largest 有比较依据吗？').replace('写的是准备、编写，还是出版？','这是作者所处的世纪，还是今天的世纪？').replace('谁提出观点，谁执行动作，谁接受动作？','是大众的印象，还是作者在 In fact 后给出的看法？').replace('词形','分类').replace('空格前后已经给了哪些词，答案应当是单数还是复数？','类别是否要向前一句找？有没有误以为同一选项只能用一次？')
    if d['pid']=='C4T4P2':
        body=body.replace('all、only、not all 是否扩大或缩小了原意？','must 是否添加了要求？more demanding 是否添加了比较？').replace('写的是准备、编写，还是出版？','公元前 3000 年对应哪一地区？其他地方的时间如何表述？').replace('谁提出观点，谁执行动作，谁接受动作？','选项谈的是人类学、文化人类学，还是考古学的任务？')
    if d['pid']=='C5T3P3':
        body=body.replace('all、only、not all 是否扩大或缩小了原意？','a degree of 是部分成功，还是完全实现？').replace('写的是准备、编写，还是出版？','句中给出的是预测的年份、预测中的目标年，还是回顾的时点？').replace('谁提出观点，谁执行动作，谁接受动作？','这是谁的说法，研究人员、投资者还是公司？').replace('词形','比较').replace('空格前后已经给了哪些词，答案应当是单数还是复数？','原文给了比较结果，还是只把两个对象列在一起？')
    if d['pid']=='C3T2P1':
        body=body.replace('写的是准备、编写，还是出版？','提出建议、引入物种、牧场明显受益分别在什么时候？').replace('谁提出观点，谁执行动作，谁接受动作？','题干给的是滚球蜣螂还是与它共同活动的种类？').replace('空格前后已经给了哪些词，答案应当是单数还是复数？','表头已有哪些词？填入的物种名称是否超过三个词？')
    if d.get('checks'):
        body=para('每题先写下你找到的句子序号和关键词，再对照逐题解析。第二遍复习时，遮住笔记，试着解释错误答案改变了哪一处信息。')
        for k,c in d['checks']:
            body+=head(k)+para(c)+'<small>题号　　　　　我漏看的词　　　　　　　　　原文位置</small><div class="line"></div>'
    pages.append(('重做前的五个问题' ,'错题记录　/　可打印填写',body))
    out+=[notes(d,folder,pages,'04 同义替换与错题复练')]
    return out
if __name__=='__main__':
    folder=Path(sys.argv[1]);folder.mkdir(exist_ok=True,parents=True)
    save(guides(read('C5T1P1'),*example(),folder),folder.parent/'讲义核验.json')
