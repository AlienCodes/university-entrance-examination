import json
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
EXTRA_GLOSS={'a card that read':'一张卡片，上面写着'}
ART_SEQ={
    1:['station_info'],
    2:['ditch'],
    3:['tow','garage_safe'],
    4:['drive_station','wait_platform'],
    5:['train'],
    6:['reunion','christmas_dinner'],
    7:['sunny_road'],
    8:['car_ready'],
    9:['gift','card'],
    10:['hug'],
    11:['drive_away_sun'],
}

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
        for anchor in row.get('stepAnchors',[]):
            assert anchor in row['spoken'], (n, anchor)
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
    def given(c,i,detail,spoken,anchor):
        add(dict(c,kind='given',heading=('夫妻俩建议她坐火车' if i==0 else '三天后，她回来取车'),
                 locator=('题给第一段段首' if i==0 else '题给第二段段首'),
                 sourcePairs=[(source['开头语'][i],source['开头语译文'][i])],
                 marks=[dict(en=source['开头语'][i],zh=source['开头语译文'][i],anchor=anchor,at=1.2)],
                 logic=detail),spoken)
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
                    given(c,0,'暗示她坐火车走：得先知道车站在哪儿、几点发车、能否在圣诞节前赶到多伦多。',spoken,'丹尼尔和瑞秋夫妇建议艾米丽坐火车')
                else:
                    given(c,1,'过完圣诞开心归来：跟着她重走那条路，看景色与心情的变化。',spoken,'三天后，艾米丽回来取她的车')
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
            proof=dict(c,**{k:row[k] for k in ('sourceEn','sourceZh','sourceFull','locator','logic')},
                       steps=row.get('steps',[]),stepAnchors=row.get('stepAnchors',[]),
                       kind='evidence',heading=row['q'])
            proof['marks']=[]
            for en,zh,anchor in marks[str(n)]:
                assert en in row['sourceEn'] and zh in row['sourceZh'] and anchor in row['spoken']
                proof['marks'].append(dict(en=en,zh=zh,anchor=anchor,at=1.0))
            add(proof,[row['spoken']])
            add(dict(c,kind='example',artSeq=ART_SEQ[n]),'整句')
        elif kind=='build':
            add(c,spoken)
        else:
            point=points[n-1]
            for kw in point.get('whyHighlights',[]):
                assert kw in point['why'], (n, kw)
            chk_spoken=point['spoken'] if isinstance(point['spoken'],list) else [point['spoken']]
            add(dict(c,kind='check',heading=point['title'],why=point['why'],
                     whyHighlights=point.get('whyHighlights',[]),
                     chronology=bool(point.get('chronology'))),chk_spoken)
    counts=[sum(len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*",c['en']))
                for c in cues if c['chapter']==part and c['kind']=='example') for part in ('第一段','第二段')]
    assert all(75<=count<=90 for count in counts) and counts[0]!=counts[1], counts
    cues[-1]['wordCounts']=counts
    examples=[i for i,c in enumerate(cues) if c['kind']=='example']
    assert [cues[i]['num'] for i in examples]==list(range(1,12))
    assert all(cues[i-1]['kind']=='evidence' and cues[i-1]['num']==cues[i]['num'] for i in examples)
    return cues,lines
