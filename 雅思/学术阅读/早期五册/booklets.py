"""Make four source-linked proofs, without silently treating editorial warnings as approval."""
from study import *
from guide_draft import score,clean
from zipfile import ZipFile,ZIP_DEFLATED
import collections,traceback
def get(p):return json.loads(p.read_text())
def selected(rows):
    ranked=sorted(rows,key=lambda r:-score(r['en']))
    ids={r['n'] for r in ranked[:7]}
    ids.update(r['n'] for r in ranked if score(r['en'])>=58)
    for p in {r['p'] for r in rows}:
        r=next(r for r in ranked if r['p']==p)
        if score(r['en'])>=40:ids.add(r['n'])
    return ids
def require(p,tests):
    with fitz.open(p) as pdf:
        assert len(pdf)==len(tests)==len(pdf.get_toc())
        for i,(page,values) in enumerate(zip(pdf,tests,strict=True)):
            t=norm(page.get_text())
            assert len(t)>38 and '�' not in t and '\x00' not in t,(p,i)
            for v in values:
                assert v and norm(v) in t,(p,i,v)
            page.get_pixmap(matrix=fitz.Matrix(.3,.3))
def step(d,man,out):
    assert man['pid']==d['pid'] and d['pid']!='C3T1P1'
    rows={r['n']:r for r in d['rows']};qa=man['questions'];ss=man['syntax']
    for r in rows.values():
        if d['labels']:r['letter']=d['labels'][r['p']-1]
    assert set(qa)==set(d['answers']) and set(map(int,ss))==selected(d['rows'])
    assert all(q['key']==d['answers'][i] for i,q in qa.items())
    intro=para('第一遍按原卷独立作答。订正时先查下表，沿句号找到对应精读页，再翻到相应题号看推导。每个答案按本卷的一种可接受写法列出。')
    intro+=row('题号','答案','首要证据　/　精读页')
    order=list(d['answers'])
    for i in order:
        r=rows[qa[i]['n']]
        intro+=row(i,qa[i]['key'].strip('*'),location(r)+'　/　'+str(1+r['n']))
    if any('*' in v for v in d['answers'].values()):intro+=para('多选题同一组的正确选项可调换次序。解析按表内顺序逐一核对。')
    if any('+' in v for v in d['answers'].values()):intro+=para('加号连接同一题所需的两项信息。答题时依题目要求填写。')
    title=f"{len(qa)} 题速查与原文定位"
    pages=[(title,'试卷 PDF 第 '+'、'.join(d['pages'])+' 页　/　答案第 '+str(d['key_page'])+' 页',intro)]
    tests=[[title,*[s.strip('*') for s in d['answers'].values()]]]
    for i in order:
        q=qa[i];r=rows[q['n']];a=q['key'].strip('*')
        assert clean(q['quote']) and clean(q['quote']) in clean(r['en'])
        cap=f"第 {i} 题 · {q['kind']}"
        h=qtext(q['stem'])+key('本组选项，组内次序不限' if q['key'].startswith('*') else '参考答案',a)
        h+=head('01　题干要核实什么')+en(q['cue'])+para(q['meaning'])
        h+=head('02　回读原句')+en(r['en'])+para(r['zh'])
        h+=head('03　怎样推出答案')+para(q['infer'])
        h+=ex('<b>易错点与排除依据</b>'+para(q['trap']))
        pages.append((cap,location(r)+f"　/　精读 PDF 第 {r['n']+1} 页",h))
        tests.append([cap,a,q['stem'],q['cue'],q['meaning'],r['en'],r['zh'],q['infer'],q['trap']])
    def build(name):
        v=notes(d,out,pages,name)
        require(out/(name+'.pdf'),tests)
        return v
    stats=[build('02 逐题解析')]
    pages=[];tests=[]
    for no in sorted(ss,key=int):
        s=ss[no];r=rows[int(no)]
        cap=f"第 {int(no):02} 句 · 句子主干与成分"
        label_=location(r)+f"　/　精读 PDF 第 {r['n']+1} 页"
        h=qtext(r['en'])+para(r['zh'])+head('保留句子主干')+en(s['core'])
        h+=head('主语和中心词')+para(s['subject'])+head('谓语、时态和语态')+para(s['verb'])+head('宾语、补语与其余成分')+para(s['object'])
        pages.append((cap,label_,h));tests.append([cap,r['en'],r['zh'],s['core'],s['subject'],s['verb'],s['object']])
        cap=f"第 {int(no):02} 句 · 修饰关系与语序"
        h='';test=[cap]
        for x in s['branches']:
            assert clean(x['en']) and clean(x['en']) in clean(r['en'])
            h+=duo(x['en'],x['role']+'　'+x['link'])
            test.extend([x['en'],x['role'],x['link']])
        h+=head('从哪一层读起')+para(s['logic'])+ex('<b>容易读错的地方</b>'+para(s['trap']))
        h+=head('按中文语序重组')+para(s['rebuild'])
        if s.get('example') and s.get('translation'):
            h+=ex('<b>仿写例句</b>'+en(s['example'])+para(s['translation']))
            test.extend([s['example'],s['translation']])
        pages.append((cap,label_,h));tests.append(test+[s['logic'],s['trap'],s['rebuild']])
    stats.append(build('03 长难句与写作句式'))
    pages=[];tests=[]
    groups=[order[j:j+3] for j in range(0,len(order),3)]
    if len(groups[-1])==1:groups[-1].insert(0,groups[-2].pop())
    for answers in [False,True]:
        for g in groups:
            cap=('对照与订正' if answers else '独立复练')+f"　{g[0]}–{g[-1]}"
            h='';test=[cap]
            if not answers:h=para('以下是针对原题难点设计的练习。先独立作答，写出支持答案的英文表达或判断依据。订正集中在后半册。')
            for i in g:
                q=qa[i];r=rows[q['n']]
                if answers:
                    h+=block('<b>'+i+'　'+location(r)+'</b>'+para('题干关键表达')+en(q['cue'])+para('原文对照')+en(q['quote'])+para(q['check']))
                    test.extend([q['cue'],q['quote'],q['check']])
                else:
                    h+=block('<b>练习 '+i+'</b>'+para(q['task'])+'<div class="line"></div>'*2)
                    test.append(q['task'])
            pages.append((cap,'题干与原文的对应关系' if answers else '改编练习　/　暂不显示答案',h));tests.append(test)
    cap='我的错题与复习记录'
    h=para('只选本篇中最难确定的三道题。若重做时仍选错，用原文指出哪里改变了动作、时态、对象或程度。')
    for j in range(3):h+=block('<b>题号　　　　首次答案　　　　订正答案　　　　证据句号</b>'+para('题干中的限定词和原文对应表达')+'<div class="line"></div>'+para('当时遗漏的条件与重新判断的理由')+'<div class="line"></div>'*2)
    pages.append((cap,'遮住答案再做一次　/　复习日期　　　　　　',h));tests.append([cap])
    stats.append(build('04 同义替换与错题复练'))
    return stats
def bundle(pid,base,aligned,man):
    assert pid!='C3T1P1'
    d=read(pid,aligned)
    code='-'.join(pid[1::2])
    folder=base/(code+' '+d['title_zh'])
    folder.mkdir(exist_ok=True,parents=True)
    p=folder/'01 视频同款精读.pdf'
    board(d,p)
    require(p,[[d['title']]]+[[r['en'],r['zh'],*(a+b for a,b in r['v'])] for r in d['rows']])
    stats=step(d,man,folder)
    result={'id':pid,'source_sha256':d['source_sha256'],'files':[]}
    for p in sorted(folder.glob('*.pdf')):
        with fitz.open(p) as pdf:result['files'].append(dict(file=p.name,sha256=sha(p),size=p.stat().st_size,pages=len(pdf)))
    assert len(result['files'])==4
    target=base/('IELTS-'+code+'-Reading-PDF.zip')
    with ZipFile(target,'w',ZIP_DEFLATED) as z:
        for p in sorted(folder.glob('*.pdf')):z.write(p,folder.name+'/'+p.name)
    with ZipFile(target) as z:
        assert z.testzip() is None and len(z.namelist())==4
        for f in result['files']:assert hashlib.sha256(z.read(folder.name+'/'+f['file'])).hexdigest()==f['sha256']
    result['archive']=dict(size=target.stat().st_size,sha256=sha(target))
    save(result,base/(pid+'-check.json'))
    return result
