import json
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
EXTRA_GLOSS={'a card that read':'一张卡片，上面写着'}
def evidence():
    source=json.loads((HERE.parents[2]/'讲解/2026_新课标Ⅰ卷/题目.json').read_text())
    notes=json.loads((HERE/'原文照应.json').read_text())
    paragraphs=[re.split(r'(?<=[.!?])\s+',p) for p in source['原文']]
    assert ' '.join(n['quote'] for n in notes['overview'] if 'quote' in n)==source['原文'][3]
    for n,row in enumerate(notes['sentences'],1):
        assert row['n']==n
        p,s=row['p'],row['s']
        original=source['开头语'][s-1] if not p else paragraphs[p-1][s-1]
        full=original.replace(' (沟)','')
        quote=row.get('quote',full)
        assert quote in full
        row.update(sourceEn=quote,sourceFull=full,sourceZh=row['zh'],
                   locator=(f'原文第{p}段 · 第{s}句' if p else f'题给第{s}段段首')+(' · 节选' if quote!=full else ''))
    return notes, source

def edition():
    base=json.loads((HERE.parent/'正课时间轴.json').read_text())
    scripts=json.loads((HERE/'配音稿.json').read_text())
    points=json.loads((HERE/'逐句要点.json').read_text())
    gloss=json.loads((HERE/'英汉对照.json').read_text())
    panels=json.loads((HERE/'逐句画面.json').read_text())
    marks=json.loads((HERE/'原句提示.json').read_text())
    notes,source=evidence()
    assert len(base)==len(scripts) and len(points)==len(gloss)==len(panels)==11
    cues=[]; lines=[]
    def add(c,script):
        cues.append(c);lines.append(script)
    def given(c,i,detail,spoken):
        add(dict(c,kind='given',heading=('夫妻俩建议她坐火车' if i==0 else '三天后，她回来取车'),
                 locator=('题给第一段段首' if i==0 else '题给第二段段首'),
                 sourcePairs=[(source['开头语'][i],source['开头语译文'][i])],logic=detail),spoken)
    for old,spoken in zip(base,scripts,strict=True):
        c=dict(old);n=c['num'];kind=c['kind']
        if not n:
            if kind=='intro':
                add(dict(c, kind='preface', scene='route', heading='雪夜被困', detail='先看选集下一条《原题精读》，把艾米丽的遭遇和帮助她的人物理清楚，再回来一起构思续写。'),spoken)
            elif kind=='story' and c['scene']=='route':
                add(dict(c,kind='intro',scene='ditch',heading='她要去多伦多，车却滑进了雪沟',detail='艾米丽想去见男友。暴风雪中，车滑进沟里，手机也没有信号，她只能在车里过夜。'),spoken)
            elif kind=='story' and c['scene']=='cocoa':
                add(dict(c,heading='丹尼尔和瑞秋发现了她',detail='夫妇俩在回家路上看见了困在沟里的车。瑞秋跟她说，留在车里过夜不安全，又邀她去附近的咖啡馆。车还留在原地。'),[spoken[0]])
            elif kind=='outline':
                if c['chapter']=='第一段':
                    given(c,0,'人可以坐火车走了。她得先知道车站在哪儿，哪一班车能把她送到多伦多。',[
                        '刚有人建议她坐火车。你觉得，她接下来最想知道什么？在哪儿坐，几点发车。把这两件事说清楚，她才知道该怎么走。'])
                else:
                    given(c,1,'人已经到了多伦多。三天后，她回来拿车。先写她一路上看见什么，再写她到车库看到什么。',spoken)
            elif kind=='review' and c['scene']=='echo':
                add(dict(c,heading='写到这里，人和车都有了下落',detail='她赶上了圣诞团聚，也取回了车。那杯热饮，她记在心里，回来的时候还带了一份礼物。'),spoken)
            continue
        if kind not in ('idea','build','example'):continue
        d=gloss[n-1];panel=panels[n-1];row=notes['sentences'][n-1]
        c['parts']=[[en,why] for (en,_),why in zip(c['parts'],panel['why'],strict=True)]
        c['heading']=panel['title'];c['detail']=panel['detail']
        assert ' '.join(e for e,_ in d['pairs'])==c['en']
        c['pairs']=d['pairs'];c['gloss']=d['gloss'];c['zh']=''.join(z for _,z in d['pairs'])
        c['phraseZh']={e:z for (e,_),z in zip(c['parts'],d['gloss'],strict=True)}|EXTRA_GLOSS
        if kind=='idea':
            proof=dict(c,**{k:row[k] for k in ('sourceEn','sourceZh','sourceFull','locator','logic')},kind='evidence',heading=row['q'])
            proof['marks']=[]
            for en,zh,anchor in marks[str(n)]:
                assert en in row['sourceEn'] and zh in row['sourceZh'] and anchor in row['spoken']
                proof['marks'].append(dict(en=en,zh=zh,anchor=anchor,at=1.0))
            add(proof,[row['spoken']])
            add(dict(c,kind='example'),'整句')
        elif kind=='build':
            if n==8:spoken=[s for s in spoken if s!=points[n-1]['spoken']]
            add(c,spoken)
        else:
            point=points[n-1]
            add(dict(c,kind='check',heading=point['title'],why=point['why']),[point['spoken']])
    counts=[sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*",c['en']))
                for c in cues if c['chapter']==part and c['kind']=='example') for part in ('第一段','第二段')]
    assert all(75<=count<=90 for count in counts)
    cues[-1]['wordCounts']=counts
    examples=[i for i,c in enumerate(cues) if c['kind']=='example']
    assert [cues[i]['num'] for i in examples]==list(range(1,12))
    assert all(cues[i-1]['kind']=='evidence' and cues[i-1]['num']==cues[i]['num'] for i in examples)
    return cues,lines
