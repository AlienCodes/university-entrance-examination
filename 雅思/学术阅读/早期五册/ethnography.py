"""A two-way exercise/answer edition, anchored to Cambridge 3 Test 3 pp.60–63."""
from proof import *
PID='C3T3P1'
def exam(d,qs):
    text=' '.join((' '.join(d['pages'].values())).split())
    assert all(q['stem'] in text for q in qs)
    a=para('Do the following statements agree with the information given in Reading Passage 1?')
    a+=para('与原文相符填 TRUE，相反填 FALSE，文中没有足够信息填 NOT GIVEN。先圈出表示范围、程度或排名的成分，再查原文。')
    b=para('Match each exhibit with the collection type with which it is associated in Reading Passage 1.')
    b+=para('写出相应的两个字母。同一类可重复选择。先定位展品，再向前找类别名称。')
    for code,name,meaning in [('AT','Artefact Types','器物类型'),('EC','Evolution of Ceremony','仪式的演变'),('FA','Field Assemblages','实地成套采集的藏品'),('SE','Social Experience','社会生活经历'),('TS','Technical Series','按工艺组成的系列')]:
        assert code+' '+name in text
        b+=row(code,name,meaning)
    for q in qs:
        i=q['i']
        jump=f'<a href="#sheet{i+3}" style="color:#166559;text-decoration:none">{i:02}　{esc(q["stem"])}　________</a>'
        if i<=6:a+=block(jump)
        else:b+=block(jump)
    return [('信息判断　01–06','独立练习　/　原书第 62 页　/　点题干查看解析',a),
            ('展品与类别　07–12','独立练习　/　原书第 63 页　/　点题干查看解析',b)]
def commentary():
    x=head('01　为什么译成“20 世纪”？')
    x+=para('第 6 句的 the present century 以作者写作时为参照。前文明确提到 the twentieth century，同一段话今天重读也不能按读者所在的 21 世纪来算。第 24 句的 after 1945 是“1945 年以后”，不等于就在这一年。')
    x+=head('02　什么叫 airport art？')
    x+=para('这里说的是面向游客销售的工艺美术品。“机场艺术品”为原词直译。做第 9 题时，无须猜这类物品的产地，回看 This 指代哪一组藏品就能判断。')
    x+=head('03　为什么第 6 题要连读第 24–26 句？')
    x+=para('先找 was assumed 的内容，再看 This attitude altered 指向谁的看法。最后读出 in spite of 后的限制。预测消失、发现能适应、只部分融入，三层信息不能相互替代。')
    x+=head('04　原书电子文本的排字说明')
    x+=para('第 2、11、13、15、32 句按句意和题面校读为 It is、reed boats、an Arabian farmer、if not、not merely … but。第 26 句合读误断开的让步短语。第 29 句按原书把 trade and exchange 与 attitudes 连读。未改变题号和参考答案。')
    return ('四处容易读偏的地方','考后核对　/　词义、年代、指代与底本',x)
def make(root):
    d=read(PID)
    folder=Path(root)/('3-3-1 '+d['title_zh'])
    folder.mkdir(parents=True,exist_ok=True)
    q,s=example(PID)
    assert len(d['rows'])==34 and len(q)==12
    assert {r['n'] for r in d['rows'] if len(r['en'].split())>=23} <= {a['n'] for a in s}
    assert len({a['n'] for a in s})==len(s)
    assert all(1<=n<=34 for a in q for n in a['refs'])
    assert not any(a['en'].count(en)!=1 or a['zh'].count(zh)!=1 for a in d['rows'] for en,zh in a['v'])
    board(d,folder/'01 视频同款精读.pdf')
    guides(d,q,s,folder)
    with fitz.open(folder/'02 逐题解析.pdf') as pdf:
        for i in (0,1):
            assert {link['page'] for link in pdf[i].get_links()}==set(range(3+i*6,9+i*6))
        for i in range(3,15):
            assert [link['page'] for link in pdf[i].get_links()]==[int(i>=9)]
    prove(folder)
if __name__=='__main__':make(sys.argv[1])
