import json
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
EXTRA_GLOSS={'a card that read':'一张卡片，上面写着'}
SCORING=[
 '你可以用一个办法检查这句：如果你就是艾米丽，听完能动身了吗？能说清到哪儿乘车、赶哪一班车，这个建议就写具体了。',
 '读一遍这两句对话。她问的是自己的车，丹尼尔答的也是这辆车。前后说的是同一件事，读者就能跟上。',
 '你看，要是漏掉“替她保管”，读者只知道车从沟里拖出来了，还是不知道三天后她去哪儿取车。后半句说清了车停在哪儿、要停多久，第二段才接得上。',
 '试着把“等到火车进站”这几个字遮住。夫妇俩也许只陪了她一分钟，也许陪了很久，咱们都说不准。把这几个字放回去，读者才知道，他们一直陪她等到了最后。',
 '分词放在句首，有一点要特别留意。这里，艾米丽向他们挥手，她也几乎忍不住自己的眼泪。挥手的是艾米丽，眼泪也快忍不住了，所以逗号后面该接的主语就是她。',
 '现在可以从头看看第一段。人怎么走、有没有赶上圣诞，都说清楚了。还没写完的是车的事，正好留给下一段。',
 '检查时，先问自己：哪件事先发生？她先被困，三天后才回来。弄清楚这个顺序，再看动词的时态，就容易多了。',
 '倒装在这里有什么用？它让读者和艾米丽一起，先看到停车的位置，再认出那辆车。要是你更习惯正常语序，照样可以把同一件事写清楚。',
 '这叫细节呼应：前一次是收下，后一次是送出。一个小动作，把两段故事连在了一起。',
 '看一个人物写得像不像，可以把她的话大声念一遍。刚才那位耐心听艾米丽诉苦的瑞秋，现在说“换了谁都会这么做”，前后听起来还是同一个人。',
 '把开头和结尾连起来读。开头她想赶上圣诞，结尾她回想的是这个圣诞最值得记住的事。一路上，你看到的、感受到的，始终都是艾米丽自己的经历。'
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
    panels=json.loads((HERE/'逐句画面.json').read_text())
    cues=[]; lines=[]
    def add(c,text):
        cues.append(c);lines.append(text)
    for old,spoken in zip(base,script,strict=True):
        c=dict(old);n=c['num'];kind=c['kind']
        c['heading']=c['heading'].replace('比一句 Thank you 更具体的是什么？','除了说谢谢，还能做什么？')
        if kind=='outline' and c['chapter']=='第一段':c['detail']='找到车站，安排好汽车，再写送站和团聚。'
        if kind=='answer':c['detail']='第一段写她怎么借到书，第二段她才有书可还。'
        if n:
            d=gloss[n-1]; panel=panels[n-1]
            c['parts']=[[en,why] for (en,_),why in zip(c['parts'],panel['why'],strict=True)]
            c['detail']=panel['detail']
            if kind in ('build','example'):c['heading']=panel['title']
            c['zh']=''.join(zh for en,zh in d['pairs'])
            if n==5 and kind=='try':c['heading']='谁在挥手？谁又几乎忍不住自己的眼泪？'
            if n==5 and kind=='idea':c['heading']='这两个动作都是谁做的？'
            if n==10 and kind=='idea':c['heading']='听到艾米丽道谢，瑞秋会怎么说？'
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
                ['这道续写满分二十五分，要求写两段，一共一百五十词左右。阅卷时看的是整篇：故事接得上原文吗？人物的反应合情合理吗？你能用准确的英语，把这些事讲清楚吗？','咱们就拿艾米丽的故事来试。每写一句，先问问自己：她现在遇到了什么事？为什么要在这里写这句？等你想明白了，再来选英语怎么说。'])
        if kind=='example':
            ex=comparisons[n-1]
            add(dict(c,kind='contrast',heading=ex['title'],before=ex['before'],after=ex['after'],axis=ex['axis'],ask=ex['ask'],test=ex['test'],payoff=ex['payoff']),ex['spoken'])
            add(dict(c,kind='check',heading=ex['title'],axis=ex['axis'],test=ex['test'],payoff=ex['payoff']),[SCORING[n-1]])
    marks=json.loads((HERE/'原句提示.json').read_text())
    overview=0
    for c,spoken in zip(cues,lines,strict=True):
        if c['kind'] not in ('sourceOverview','evidence'):continue
        if c['kind']=='sourceOverview':
            overview+=1;key=f'overview{overview}';pairs=c['sourcePairs']
        else:
            key=str(c['num']);pairs=[(c['sourceEn'],c['sourceZh'])]
        assert len(marks[key])==len(pairs)
        c['marks']=[]
        for (en,zh,anchor),(english,chinese) in zip(marks[key],pairs,strict=True):
            assert en in english and zh in chinese and anchor in spoken[0],(key,en,zh,anchor)
            c['marks'].append(dict(en=en,zh=zh,anchor=anchor,at=1.0))
    return cues,lines
