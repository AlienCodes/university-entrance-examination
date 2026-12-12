"""Insert the exact exam regions, with a checked round trip for each item."""
from proof import *
from pairproof import prove_pairs
from archaeology import nav
TF='TRUE　·　FALSE　·　NOT GIVEN'
YN='YES　·　NO　·　NOT GIVEN'
WORDS='从原文选一个或两个单词'
SHEETS={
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
 'C5T4P2':[('说话人','谁说破裂罕见？谁指出报道可能受到压制？'),('时间','普通玻璃加热之后，哪一层先发生收缩？'),('机制','晶体发生变化时，什么条件可能加快这一过程？'),('范围','第 25 题要求比较外观。强度和碎片形状能回答这个问题吗？'),('数量','已记录的事故数量能否直接说明现实中所有事故的发生率？')],
 'C3T2P3':[('语气','作者是在介绍角色定义，还是建议把定义写得更明确？'),('对象','作者说的是容易辨认身份，还是人们本身很相似？'),('变化','婚礼仪式的变化和人们应不应该恢复传统有什么区别？'),('概念','校长的办公室和与校长交往的家长分别说明哪两个术语？'),('出处','第 40 题哪两个选项容易混淆？核对原卷答案后，写出你的依据。')],
 'C2T2P1':[('基数','管理岗位减少了多少？剩下的占原来的多少？'),('招聘','招聘广告里的职位总数与参加筛选的人数能否互换？'),('词组','第 7 题的空格后已经印出了哪个词？答案还能重复写它吗？'),('顺序','收集比较材料之后制定了什么？希望改善的又是什么？'),('时限','可以迅速落实的建议和需要研究的建议分别对应哪个时限？')],
 'C1T2P2':[('时间','夜间准备转移时，蜂箱内的蜜蜂处于什么状态？'),('付款','在哪一种果园里，农民是收费的一方？'),('部件','巢房、巢框和隔网在图中分别对应哪条标线？'),('证据','过去有记载能否证明同一做法直到今天仍在继续？'),('目的','旋转巢脾的实际目的是什么？第 27 题改动了哪一处信息？')]
}
def sheets(d,qs):
    sets=SHEETS[d['pid']]
    d.update(sheets=[],requirements={},route={},checks=CHECKS[d['pid']])
    d['drill']='先独立作答，再在旁边写出支持答案的英文短语。'+('摘要中的答案须符合原题字数限制。' if d['pid']=='C2T2P1' else '涉及原卷判断题时，请用 '+sets[0 if d['pid']=='C3T2P3' else -1][5]+'。')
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
