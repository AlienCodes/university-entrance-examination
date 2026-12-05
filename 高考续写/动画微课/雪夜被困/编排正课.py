"""Create an audio-led, cue-aligned writing lesson. The supplied paragraph openings are never narrated."""
import argparse
import json
import math
import subprocess
import wave
from pathlib import Path
import numpy as np
from 试听 import blob, CN, LESSON, HERE, FPS, RATE

def source_audio(work):
    path=work/'voice.mp3';path.write_bytes(blob(CN+'.mp3'))
    return path

def track(source, start=None, end=None):
    args=['ffmpeg','-v','error']
    if start is not None:
        args+=['-ss',f'{max(0,start-.075):.6f}']
    args+=['-i',str(source)]
    if end is not None:args+=['-t',f'{end-start+.18:.6f}']
    raw=subprocess.check_output([*args,'-vn','-ac','1','-ar',str(RATE),'-f','f32le','-'])
    y=np.frombuffer(raw,'<f4').copy()
    edge=round(.008*RATE)
    y[:edge]*=np.linspace(0,1,edge);y[-edge:]*=np.linspace(1,0,edge)
    # Match spoken portions of each excerpt without raising the pauses.
    m=len(y)//960
    bins=np.sqrt(np.mean(y[:m*960].reshape(m,960)**2,axis=1))
    active=bins[bins>max(.008,np.max(bins)*.11)]
    gain=.101/max(.01,float(np.sqrt(np.mean(active**2))))
    y*=min(1.9,max(.52,gain))
    return y

def prepare(work):
    prompt=json.loads(blob(LESSON))
    essay=json.loads(blob('高考续写/讲解/2026_新课标Ⅰ卷/范文.json'))
    texts=[s for para in essay['paragraphs'] for s in para if not s.get('given')]
    assert [para[0]['en'] for para in essay['paragraphs']]==prompt['开头语']
    notes=json.loads((HERE/'分镜.json').read_text())
    assert len(texts)==len(notes)==11
    for n,s in enumerate(texts):
        assert all(chunk[0] in s['en'] for chunk in notes[n]['parts']), (n+1,s['en'])
    source=source_audio(work)
    records={v['id']:v for v in json.loads(blob(CN+'.timings.json'))['items']}
    cues=[];chunks=[];first=0
    def add(kind,chapter,scene,heading,detail,voice=None,num=0,active=-1,rest=0,tag=None):
        nonlocal first
        captions=[]
        if kind=='example':
            y=track(work/'english'/f'{num:02}.wav')
            captions=[dict(at=0,text=texts[num-1]['zh'])]
        elif voice:
            key,sep,number=voice.partition(':')
            item=records[key]
            units=[item['units'][int(number)]] if sep else item['units']
            start,end=units[0]['start'],units[-1]['end']
            y=track(source,start,end)
            captions=[dict(at=max(0,u['start']-start+.075),text=u['text']) for u in units]
        else:
            y=np.zeros(round(RATE*rest),dtype=np.float32)
        n=math.ceil((len(y)/RATE+(.24 if voice or kind=='example' else 0))*FPS)
        chunks.append(np.pad(y,(0,n*(RATE//FPS)-len(y))))
        cues.append(dict(kind=kind,chapter=chapter,scene=scene,heading=heading,detail=detail,
                         captions=captions,first=first,frames=n,num=num,active=active,tag=tag or '',
                         en=texts[num-1]['en'] if num else '',zh=texts[num-1]['zh'] if num else '',
                         parts=notes[num-1]['parts'] if num else [],focus=notes[num-1]['focus'] if num else ''))
        first+=n
    before='落笔之前'
    add('intro',before,'night','人坐火车走了，车呢？','写好这篇，先想清楚：谁来照看留在沟里的车？','f01')
    add('story',before,'route','先抓住人物的目标','艾米丽想去多伦多和男友过圣诞。暴风雪把车困在沟里，热心夫妇带她到了咖啡馆。','a07')
    add('story',before,'cocoa','留下一个以后能用的细节','谁给谁递了热巧克力？这个动作，后面可以用另一个动作回应。','a08')
    add('bridge',before,'route','分开追踪人和车','第一段给出火车；第二段说她回来取车。','o01:1')
    add('try',before,'ditch','先试写：两段之间缺了哪一环？','想一想：车还在沟里，三天后她凭什么能取走？',rest=3.7)
    add('bridge',before,'tow','用第二段倒推第一段','一种写法：先许诺拖车保管，后面让车在车库重新出现。','o01:2')
    add('outline','第一段','route','第一段的四步','方案落地 → 安排车辆 → 送站告别 → 赶上圣诞','l01')
    for n,(note,sent) in enumerate(zip(notes,texts,strict=True),1):
        chapter='第一段' if n<=6 else '第二段'
        if n==7:add('outline',chapter,'sun','第二段的四步','雪后归来 → 重见车辆 → 回报善意 → 照应开头','l02')
        if n in (5,8):
            add('try',chapter,note['scene'],('挥手的是谁？忍住眼泪的又是谁？' if n==5 else '先写“车库外停着”，主语放在哪里？'),
                ('用一个主语把两个动作连起来。' if n==5 else '要让读者和艾米丽同时认出：那就是她的车。'),num=n,rest=3.1)
        add('idea',chapter,note['scene'],note['q'],note['purpose'],f's{n}z',n)
        for key,index in note['grammar']:
            add('build',chapter,note['scene'],note['short'],note['purpose'],key,n,index)
        add('example',chapter,note['scene'],note['short'],note['purpose'],num=n)
    add('review','收笔自查','echo','用结尾回应开头','原文担心假期泡汤；范文结尾把这个圣诞写成最温暖的一次。','e04')
    add('review','收笔自查','tracks','把方法带到下一题','圈出第二段开头已经发生的事，再倒推第一段要提前交代的行动。','m02')
    add('try','迁移练习','book','换一道题：第二天，她来还书。','如果这是第二段开头，第一段至少要写清哪件事？',rest=4.5)
    add('answer','迁移练习','book','一条能接上的情节','第一段：有人把书借给她。第二段：她才能回来归还。先种下一个行动，再让它得到回应。',rest=6.2)
    out=work/'正课旁白.wav'
    with wave.open(str(out),'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        for data in chunks:f.writeframes(np.clip(np.rint(data*32767),-32768,32767).astype('<i2').tobytes())
    with wave.open(str(out)) as f:assert f.getnframes()==first*(RATE//FPS)
    (work/'正课时间轴.json').write_text(json.dumps(cues,ensure_ascii=False,indent=1))
    print('cues',len(cues),'duration',round(first/FPS,2),'examples',len(texts),
          'English seconds',sum(c['frames']/FPS for c in cues if c['kind']=='example'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('work',type=Path);prepare(p.parse_args().work)
