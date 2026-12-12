"""Insert the exact exam regions, with a checked round trip for each item."""
from proof import *
from pairproof import prove_pairs
from archaeology import nav
TF='TRUE　·　FALSE　·　NOT GIVEN'
YN='YES　·　NO　·　NOT GIVEN'
WORDS='从原文选一个或两个单词'
SHEETS={
 'C1T1P2':[
 (32,(35,46,506,365),16,22,'广告、名录与保护成效',YN,'示例判断的是广告呈现方式。正式第一题换了判断对象，请重新寻找作者的评价。'),
 (32,(35,371,496,605),23,24,'文件目的与举例作用','从 A 至 D 中选一项','把举例前的假设和举例后的反思连起来读，再看公园的例子支持哪一项。'),
 (33,(34,44,497,149),25,25,'作者的态度','从 A 至 D 中选一项','先找到提出预测的人，再找作者对这一预测的回应。'),
 (33,(33,154,497,532),26,28,'作者提出的质疑','从 A 至 F 中选三项，每格一个字母，顺序不限','找出影响总数估计、核心名单及目标可信度的三项因素。其他选项即使出现过，也要看它们在文中起什么作用。')],
 'C2T3P1':[
 (30,(27,42,362,419),1,7,'研究对象与管理措施',YN,'这份试卷要求用 YES 或 NO。先按研究者、时间和医院区分调查，再核实每项结论的范围。'),
 (30,(425,42,764,322),8,13,'三项措施及实施结果','从原文选一至两个词，数量按原卷答案可用数字','沿着三项措施依次找证据，再分清最初的降幅和一年后的降幅。')],

 'C4T3P1':[
 (68,(22,19,470,493),1,4,'引语与项目目的','从 A 至 D 中选一项','先分清参与者的经历、机构的目的与文章的写作目的。'),
 (69,(23,24,474,367),5,8,'国家、项目与支持方式','每题不超过三个原文单词','沿着表格的同一行读，先核对国家与组织，再看空格所在列。第5题需写出两个国家。'),
 (70,(29,22,469,265),9,12,'作者观点',YN,'依次检查适用范围、资助对象、贷款金额是否固定，以及还款是否含有利息。'),
 (70,(29,271,469,445),13,13,'结论中的必要条件','从 A 至 D 中选一项','把四个选项依次接回题干，判断哪一项是作者明确强调的放贷条件。')],
 'C4T2P1':[
 (45,(28,24,469,273),1,4,'濒危语言摘要','从原文取词，每空不超过两个单词','先区分语言多样性出现的原因、语言衰退的原因以及保护语言的办法。'),
 (45,(28,284,469,622),5,9,'人物与主张','从 A 至 E 中选字母，字母可重复','同一段里可能有几位学者发言。把引语与姓名对应好，再找同义表达。'),
 (46,(28,25,463,269),10,13,'作者观点',YN,'注意区分作者的预言和学者的主张。把条件与结果分别圈出。')],
 'C3T1P2':[
 (25,(43,76,355,291),15,17,'疾病与烟雾成分','从 A 至 D 中选一项','以原文为依据，分别核对联系、机制和结果。文中的研究与统计数据均出自原题所引资料。'),
 (25,(43,298,365,465),18,21,'作者观点',YN,'检查所给百分比对应的范围，并判断题干是否增加了新的行为或经费来源。'),
 (26,(43,76,371,294),22,24,'句尾配对','从 A 至 J 中选合适的句尾','先认清主语，再核对两组人受到影响的程度及机构的立场。'),
 (26,(43,295,371,486),25,28,'研究结论与观点','从 A 至 D 中选字母，字母可重复','先确认哪一方提出这项说法，再区分研究发现、研究者主张和顾问假设。')],
 'C5T4P2':[
 (92,(29,30,457,450),14,17,'人物与观点','从 A 至 H 中选相应字母','先找出是谁在说话，再核对判断的对象及程度。'),
 (93,(28,35,456,509),18,23,'钢化过程与破裂原因','从词表 A 至 P 选词，填写字母','留意冷却先后、内外两层的变化以及空格前后的限定词。'),
 (94,(28,35,476,271),24,26,'信息判断',TF,'依次核对事故原因、玻璃外观和可查资料的多少。')],
 'C3T2P3':[
 (53,(42,76,315,245),29,35,'作者观点',YN,'先分清作者是在描述现象，还是在判断这样做是否可取。'),
 (54,(41,76,378,189),36,39,'术语与实例',WORDS,'根据每个实例的作用确认术语，再把答案放回空格检查单复数。'),
 (54,(41,190,338,290),40,40,'文章出处','从 A 至 D 中选一项','比较全文讨论的范围与各类读物的用途，注意区分文章举例和全文主旨。')],
 'C2T2P1':[
 (18,(61,47,420,424),1,5,'酒店改革与招聘','从 A 至 D 中选一项','先确定问题针对酒店集团还是单家酒店。把岗位数、录取人数和管理岗位所占比例分开记录。'),
 (18,(427,86,778,324),6,13,'项目实施摘要','从最后四段取词，每空一至两词','先读摘要，标出比较对象、项目名称以及两类建议的处理时限。')],
 'C1T2P2':[
 (52,(34,49,504,646),13,19,'转地养蜂流程','从原题下方词表选词填空','按箭头阅读，区分养蜂人、果农和蜜蜂各自的动作。'),
 (53,(34,48,497,392),20,23,'蜂箱剖面图',WORDS,'先看标线终点。右侧圆圈放大了局部结构，左侧和下方的线指向不同部件。'),
 (53,(34,396,504,608),24,27,'信息判断',YN,'按本卷要求用 YES 或 NO 作答。证据不足时写 NOT GIVEN。')]
}
CHECKS={
 'C1T1P2':[('广告','第 16 题与示例用的是同一句主语。两个谓语各在评价什么？'),('范围','东欧的例子谈到当地人是否读过这份文件了吗？'),('假设','第 11 句中，哪个词引出作者原先的设想？转折后还剩什么标准？'),('归属','2,000 是谁提出的？作者引用哪两个数字来检验这种乐观态度？'),('证据','举例、补充困难和直接质疑文件的依据，三者在第 26 至 28 题中如何区分？')],
 'C2T3P1':[('研究','把 1986 年的调查、加拿大研究和本院的研究分开。每项结论来自哪一项？'),('否定','轮班问题中，认为资方不了解情况的护士占多大比例？'),('目的','找出写明研究目标的动词。它和列举缺勤原因有什么区别？'),('词形','第 10、11 题共享一个动词。两处空格各需什么词性？'),('数据','20% 和约 5% 各对应哪段时间？3.6% 到 3.43% 相差多少个百分点？')],

 'C4T3P1':[('引语','把两位参与者的经历分别概括成一句话。'),('项目','同属快递服务的两个国家是哪两个？哪个项目借钱给孩子买工具箱？'),('限定','文中用哪个词说明至少六个月的条件属于理想情形？'),('对象','让家长参与和向家长提供资金有什么区别？'),('贷款','先借小额款、以后可以增额与收取少量利息分别对应哪几道题？')],
 'C4T2P1':[('原因','隔绝和经济全球化分别解释了什么变化？'),('条件','使用人数很多和语言能够延续之间是否有必然关系？'),('人物','把语言比作罐中水果的人和谈双语使用的人分别是谁？'),('例子','编篮子是学习内容还是教学媒介？'),('程度','语言多样性减少与最坏预言成真是不是一回事？')],
 'C3T1P2':[('分母','第6句中的30%限定了哪一类死亡？第11句的30%表示什么？'),('对象','哪组句子比较两类人？哪几句比较两种烟雾？'),('因果','血小板被激活是否等于血小板数量增加？'),('机构','研究由谁开展？谁的会刊发表了它？能否判断经费来源？'),('归类','关于公共场所的建议与心血管系统的适应属于同一类信息吗？')],
 'C5T4P2':[('说话人','谁说破裂罕见？谁指出报道可能受到压制？'),('时间','普通玻璃加热之后，哪一层先发生收缩？'),('机制','晶体发生变化时，什么条件可能加快这一过程？'),('范围','第 25 题要求比较外观。强度和碎片形状能回答这个问题吗？'),('数量','已记录的事故数量能否直接说明现实中所有事故的发生率？')],
 'C3T2P3':[('语气','作者是在介绍角色定义，还是建议把定义写得更明确？'),('对象','作者说的是容易辨认身份，还是人们本身很相似？'),('变化','婚礼仪式的变化和人们应不应该恢复传统有什么区别？'),('概念','校长的办公室和与校长交往的家长分别说明哪两个术语？'),('出处','第 40 题哪两个选项容易混淆？核对原卷答案后，写出你的依据。')],
 'C2T2P1':[('基数','管理岗位减少了多少？剩下的占原来的多少？'),('招聘','招聘广告里的职位总数与参加筛选的人数能否互换？'),('词组','第 7 题的空格后已经印出了哪个词？答案还能重复写它吗？'),('顺序','收集比较材料之后制定了什么？希望改善的又是什么？'),('时限','可以迅速落实的建议和需要研究的建议分别对应哪个时限？')],
 'C1T2P2':[('时间','夜间准备转移时，蜂箱内的蜜蜂处于什么状态？'),('付款','在哪一种果园里，农民是收费的一方？'),('部件','巢房、巢框和隔网在图中分别对应哪条标线？'),('证据','过去有记载能否证明同一做法直到今天仍在继续？'),('目的','旋转巢脾的实际目的是什么？第 27 题改动了哪一处信息？')]
}
def sheets(d,qs):
    sets=SHEETS[d['pid']]
    d.update(sheets=[],requirements={},route={},checks=CHECKS[d['pid']])
    d['drill']='先独立作答，再在旁边写出支持答案的英文短语。'+('摘要中的答案须符合原题字数限制。' if d['pid']=='C2T2P1' else '涉及原卷判断题时，请用 '+next(x[5] for x in sets if x[5] in (YN,TF))+'。')
    first=qs[0]['i']
    for j,(n,_,a,b,t,instruction,hint) in enumerate(sets,1):
        links=[]
        for k in range(a,b+1):
            pg=len(sets)+2+k-first
            d['route'][pg]=j
            d['requirements'][k]=instruction
            links.append(nav(pg,f'第 {k} 题'))
        head=f'第 {a}–{b} 题' if a!=b else f'第 {a} 题'
        links='<br>'.join('　'.join(links[i:i+4]) for i in range(0,len(links),4))
        d['sheets'].append((head+' · '+t,f'原题　/　试卷 PDF 第 {n} 页',para(hint)+block('作答后查解析　'+links)))
    assert list(d['requirements'])==[q['i'] for q in qs]
def insert(d,folder,qs):
    sets=SHEETS[d['pid']]
    src=Path(os.environ['SRC'])/(d['pid'][1]+'.pdf')
    assert sha(src)==d['source_sha256']
    f=folder/'02 逐题解析.pdf'
    with fitz.open(src) as paper:
        for n in dict.fromkeys(z[0] for z in sets):
            for w in paper[n-1].get_text('words'):
                count=sum(fitz.Rect(c).contains(fitz.Rect(w[:4])) for page,c,*_ in sets if page==n)
                assert count==1 or (count==0 and (w[4] in ('Reading','Practice','Test') or w[4].isnumeric()) and (w[1]<73 or w[1]>paper[n-1].rect.height*.81)),(n,w[:5],count)
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)/'out.pdf'
        with fitz.open(f) as pdf,fitz.open(src) as paper:
            assert len(pdf)==1+len(qs)+len(sets)
            for i,(n,clip,*_) in enumerate(sets):
                pg=pdf[i]
                bottom=max(b[3] for b in pg.get_text('blocks') if b[1]<740)
                assert bottom<303,bottom
                box=fitz.Rect(38,bottom+18,pg.rect.width-38,pg.rect.height-64)
                rect=fitz.Rect(clip)
                words=paper[n-1].get_text('words')
                partial=[w[4] for w in words if rect.intersects(fitz.Rect(w[:4])) and not rect.contains(fitz.Rect(w[:4]))]
                assert not partial,(d['pid'],n,i,partial)
                pg.show_pdf_page(box,paper,n-1,clip=rect)
            pdf.save(tmp,garbage=3,deflate=True)
        shutil.copyfile(tmp,f)
    with fitz.open(f) as pdf,fitz.open(src) as paper:
        for i,(n,clip,a,b,*_) in enumerate(sets):
            pg=pdf[i]
            objects=[j[0] for j in pg.get_xobjects() if j[1]=='fullpage']
            assert len(objects)==1 and pdf.xref_stream(objects[0])==paper[n-1].read_contents()
            expected=[j-1 for j,back in d['route'].items() if back==i+1]
            assert len(expected)==b-a+1
            assert sorted({q['page'] for q in pg.get_links()})==expected
            for j in expected:assert [q['page'] for q in pdf[j].get_links()]==[i]
def make(base,pid):
    from booklets import selected
    d=read(pid);q,s=example(pid)
    assert len(s)==len({x['n'] for x in s}) and selected(d['rows'])<={x['n'] for x in s}
    sheets(d,q)
    folder=Path(base)/('-'.join(pid[1::2])+' '+d['title_zh']);folder.mkdir(parents=True,exist_ok=True)
    board(d,folder/'01 视频同款精读.pdf')
    pairs=prove_pairs(d,folder/'01 视频同款精读.pdf')
    assert not pairs['疑似不同色'] and not pairs['同形位置'],pairs
    guides(d,q,s,folder)
    insert(d,folder,q)
    prove(folder,len(SHEETS[pid]))
if __name__=='__main__':
    for pid in sys.argv[2:] or SHEETS:make(sys.argv[1],pid)
