import json
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
EXTRA_GLOSS={'a card that read':'一张上面写着这些话的卡片'}
SCORING=[
 '这一处在内容上的价值，是让一个笼统的建议变得可行。具体时间可以不同，读者必须看得出她有机会到达。',
 '这一问既符合人物当时的处境，又给丹尼尔下一句承诺找到了理由。这就是句子之间的衔接。',
 '这句在语言上写准了动作关系，在情节上提前交代了车辆的去处。两件事，是同一句话完成的。',
 '这里靠两件看得见的事写出了人物，两件事还按时间先后排列。动作多，不等于内容乱。',
 '这里值得学的是动作和主语配得准。更长或者更复杂的句子，如果主语接错了，反而会妨碍理解。',
 '第一段到这里，只收住去多伦多这条线。让读者带着对那辆车的牵挂进入下一段，就是段落安排的价值。',
 '要检查的，是人物此刻看见什么，什么事已经发生。景物、心情、时态，讲的是同一次归来。',
 '倒装在这里有个具体用途：先呈现位置，再揭晓车。即使选正常语序，只要逻辑和语法准确，同样能写好。',
 '这叫细节呼应：前一次是收下，后一次是送出。一个小动作，把两段故事连在了一起。',
 '这句的作用，是让人物说出像她自己会说的话。少讲一句道理，留下一个动作，读者反而感受得更清楚。',
 '主题落在她自己的圣诞节上，和原文吻合，视角也没有跳出故事。这才是这个结尾在整篇里的作用。'
]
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
    script=json.loads((HERE/'配音稿.json').read_text())
    comparisons=json.loads((HERE/'逐句推敲.json').read_text())
    gloss=json.loads((HERE/'英汉对照.json').read_text())
    assert len(base)==len(script) and len(comparisons)==len(gloss)==len(SCORING)==11
    notes,source=evidence()
    cues=[]; lines=[]
    def add(c,text):
        cues.append(c);lines.append(text)
    for old,spoken in zip(base,script,strict=True):
        c=dict(old);n=c['num'];kind=c['kind']
        c['heading']=c['heading'].replace('比一句 Thank you 更具体的是什么？','除了说谢谢，还能做什么？')
        if n:
            d=gloss[n-1]
            assert len(c['parts'])==len(d['gloss'])==3 and ' '.join(e for e,z in d['pairs'])==c['en'],c['en']
            c['gloss']=d['gloss'];c['pairs']=d['pairs']
            c['phraseZh']={e:z for (e,_),z in zip(c['parts'],d['gloss'],strict=True)}|EXTRA_GLOSS
        if kind=='idea':
            row=notes['sentences'][n-1]
            add(dict(c,**{k:row[k] for k in ('sourceEn','sourceZh','sourceFull','locator','logic')},kind='evidence',heading=row['q']),[row['spoken']])
        add(c,spoken)
        if kind=='story' and c['scene']=='cocoa':
            for ix,r in enumerate(notes['overview']):
                pairs=list(zip(source['开头语'],source['开头语译文'],strict=True)) if r.get('given') else [(r['quote'],r['zh'])]
                label='题给的两个段首' if r.get('given') else '原文第4段 · 第1句 · '+('冒号前' if ix==0 else '冒号后')
                add(dict(c,kind='sourceOverview',heading=r['question'],sourcePairs=pairs,locator=label,logic=r['answer']),[r['spoken']])
        if kind=='intro':
            add(dict(c,kind='method',heading='拿到题，先想清楚三件事',detail='先接住原文线索，再理顺两段情节，最后选准确的英语。',rules=['原文留下了哪件未解决的事？','两个段首要求哪些事情先发生？','人物、动作和时态能逐一对上吗？']),
                ['这道续写满分二十五分，题目要求写两段，续写词数一百五十左右。怎样往高分靠？先看故事能不能从原文接下来，再看人物的行动合不合理，最后才是怎么把它写准确。','今天咱们拿一篇教学范文从头推一遍。每写一句，都问三个问题：这里为什么需要它，还有别的写法吗，写完以后，它给下一句留下了什么？评分看整篇，下面讲的是这些选择为什么有价值。'])
        if kind=='example':
            ex=comparisons[n-1]
            add(dict(c,kind='contrast',heading=ex['title'],before=ex['before'],after=ex['after'],axis=ex['axis'],ask=ex['ask'],test=ex['test'],payoff=ex['payoff']),ex['spoken'])
            add(dict(c,kind='check',heading=ex['title'],axis=ex['axis'],test=ex['test'],payoff=ex['payoff']),[SCORING[n-1]])
    return cues,lines
