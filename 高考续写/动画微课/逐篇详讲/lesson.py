"""Write each lesson against the original paper and its verified bilingual reading."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import time
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAPERS = ROOT / '高考续写/续写题汇总.json'
BILINGUAL = ROOT / '高考续写/精读/data/vocab.json'
def load(path):
    return json.loads(Path(path).read_text())
def save(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.partial')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)); tmp.replace(path)
def key(text):
    return re.sub(r'[^a-z0-9]','',text.lower())
def wordcount(text):
    return len(re.findall(r"[A-Za-z]+(?:[’'-][A-Za-z]+)*|\d+(?:[.,]\d+)*",text))
def sources(pid):
    i=int(pid[1:])-1
    p=load(PAPERS)['续写题'][i]; a=load(BILINGUAL)['passages'][i]
    assert pid==a['id']==f"x{p['编号']:02}" and 1<=i<28
    refs={}
    for j, para in enumerate(a['paras'][:-2],1):
        for k, sent in enumerate(para,1):
            if any(key(sent['en']) in key(txt) for txt in p['原文']):
                refs[f'{j}.{k}']={'en':sent['en'],'zh':sent['zh']}
    assert refs and len(p['开头语'])==2
    starts=[{'en':en,'zh':''.join(x['zh'] for x in parts)} for en,parts in zip(p['开头语'],a['paras'][-2:],strict=True)]
    return dict(id=pid,title=a['title'],paper=p['标题'],category=p['类别'],passage=p['原文'],starts=starts,refs=refs,summary=a['summary'],reference=p['范文'])
def obj(**fields):
    return dict(type='object',properties=fields,required=list(fields),additionalProperties=False)
S={'type':'string'}
def ask(instruction,payload,schema,seed=41,limit=2200):
    request={'messages':[{'role':'system','content':instruction},{'role':'user','content':json.dumps(payload,ensure_ascii=False)}],
             'response_format':{'type':'json_schema','json_schema':{'name':'lesson','strict':True,'schema':schema}},
             'temperature':0.3,'seed':seed,'max_tokens':limit,'cache_prompt':True}
    req=urllib.request.Request('http://127.0.0.1:8176/v1/chat/completions',data=json.dumps(request).encode(),headers={'Content-Type':'application/json'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=1000) as res: answer=json.load(res)['choices'][0]
            if answer['finish_reason']=='length':raise ValueError('Editor response truncated')
            return json.loads(answer['message']['content'])
        except (OSError,ValueError,KeyError):
            if attempt==2:raise
            time.sleep(3)
def spoken(text):
    return bool(re.search('[一-龥]',text)) and not re.search('[A-Za-z]',text)
TEACHING = """把镜头放在考生这一边。老师和学生一起审题和落笔，按故事顺序想：我们刚读到什么具体细节？眼下的人物最担心什么？这句英文怎样把事情往前推一步？用“我们”“咱们”或直接的短问自然带入，不必每句重复“我们要考虑”。讲到需要自己补的细节，带学生想象眼前的人物和处境，再说我们可以怎么安排。直接引出英文整句，转场由编排统一添加。回看刚写的英文时说“我们写的这句话”；谈补写的情节时说“我们根据当时的处境补出来的”。别用“范文写”“这是作者补的细节”“作者在这里”“作者选择”“阅卷人想看”等旁观口吻。讲听感时，带着学生一起听：例如“我们一听就明白了”，然后说清从哪几个词听懂了什么。原文的“我”只指故事人物；写作时的“我们”指师生。只用本题真实英文和选定的范文句，不写额外对比句。英文姓名在口头中文中用原题中译名。"""
def teaching_note(text):
    return spoken(text) and not any(term in text for term in ('读者一听','让读者听','读者一下','范文写','再看范文','范文选','范文里','范文却','作者补','作者在这里','作者选择','作者在此','作者想要','作者使用','作者运用','作者通过'))

def countable_sentences(lines,starts):
    # The printed opener is not part of the student's 75–90 new words.
    clean=[]
    for line in lines:
        line=line.strip()
        for start in starts:
            opener=start['en']
            if line.startswith(opener):
                line=line[len(opener):].strip()
        if line: clean.append(line)
    return clean

def paragraph_ok(lines,starts):
    return (4<=len(lines)<=6 and 75<=wordcount(' '.join(lines))<=90
            and len(set(lines))==len(lines)
            and all(re.search(r"""[.!?][”"'’]?$""",line) for line in lines)
            and all(key(o['en']) not in key(' '.join(lines)) for o in starts))

def targeted_revision(draft,starts,context):
    # Keep the other sentences; give the editor an attainable budget for one sentence.
    lines=countable_sentences(draft,starts)
    if not 4<=len(lines)<=6: return lines
    for attempt in range(6):
        if paragraph_ok(lines,starts): break
        sizes=[wordcount(line) for line in lines]
        total=sum(sizes)
        idx=min(range(len(lines)),key=sizes.__getitem__) if total<75 else max(range(len(lines)),key=sizes.__getitem__)
        target=max(8,min(30,sizes[idx]+82-total))
        # Constrain space-separated English words in the response, not the lesson on screen.
        pattern=r"^[A-Za-z][A-Za-z'’,;:—-]*( [A-Za-z][A-Za-z'’,;:—-]*){"+str(target-1)+r"}[.!?]$"
        reply=ask('Revise ONLY the selected English sentence. Use the given word budget and coherent, natural English. Keep narrative person and tense. Preserve the action and the connections to the sentences on either side. Change the detail only if needed to respect the printed story. Output only the one revised sentence in the requested field.',
                  dict(passage=context['passage'],openings=starts,paragraph=lines,selected=idx+1,words=target),
                  obj(sentence=dict(type='string',pattern=pattern)),seed=814+attempt)
        lines[idx]=reply['sentence'].strip()
    return lines

def prepare(pid,stage):
    src=sources(pid);stage.mkdir(parents=True,exist_ok=True)
    if (HERE/'定稿'/f'{pid}.json').is_file():
        final=load(HERE/'定稿'/f'{pid}.json')
        assert all(paragraph_ok([r['en'] for r in final['rows'] if r['paragraph']==part],src['starts']) for part in (1,2))
        save(stage/'lesson.json',final);return
    base={k:src[k] for k in ('title','passage','starts','refs')}
    extras=stage/'story.json'
    if not extras.exists() or not all(teaching_note(load(extras)[k]) for k in ('intro','first','second')):
        for attempt in range(4):
            outline=ask(TEACHING+'你是高三英语老师。用自然中文写本题开场、两段各自需要解决的问题，分别一两句话，说清楚具体人物事件。提供三幅该故事的无字英文场景插画描述，第一幅原文困境，第二幅第一段转折，第三幅第二段收束。三幅反复使用一致的人物外形；每幅单独写清地点、人物和动作。',base,
                        obj(intro=S,first=S,second=S,scenes={'type':'array','items':S,'minItems':3,'maxItems':3}),seed=41+attempt)
            if all(teaching_note(outline[k]) for k in ('intro','first','second')):break
        else:raise ValueError('Chinese outline still requires editing')
        save(extras,outline)
    story=load(extras)
    paragraphs=[]
    for j,start in enumerate(src['starts']):
        dest=stage/f'paragraph-{j+1}.json'
        if not dest.exists():
            inp=dict(base,paragraph=j+1,opening=start,plan=story,previous=paragraphs,
                     reference=(src['reference'] or [None,None])[j])
            for attempt in range(3):
                reply=ask('Write an original natural English model continuation for this particular paragraph. Exactly 75–90 NEW English words, excluding the supplied opener; aim for 82. Return four to six complete sentences as separate strings. Do not repeat the opening. Stay in the original narrative person and tense, respect both given openings. Show feelings through specific actions. Distinguish the original obstacle and the resolution, make the next paragraph possible. Avoid grand speeches, a gratuitous moral and a list of clichés. End paragraph two on a concrete detail from the story. The optional reference gives context; write your own. If feedback is supplied, adjust the exact count requested.',inp,
                          obj(sentences={'type':'array','minItems':4,'maxItems':6,'items':S}),seed=411+attempt)
                lines=countable_sentences(reply['sentences'],src['starts']); count=wordcount(' '.join(lines))
                save(stage/f'candidate-{j+1}.json',lines)
                if attempt==1 and not paragraph_ok(lines,src['starts']):
                    lines=targeted_revision(lines,src['starts'],base)
                    save(stage/f'candidate-{j+1}.json',lines)
                if paragraph_ok(lines,src['starts']):
                    save(dest,lines);break
                inp['last_attempt']=lines;inp['adjust']=f'Previous count {count}; target 82. Each sentence must end in punctuation. Omit both supplied openings.'
            else:raise ValueError(f'{pid} paragraph {j+1}: word count or opener')
        paragraphs.append(load(dest))
    rows=[]
    for j,para in enumerate(paragraphs,1):
        for i,en in enumerate(para,1):
            dest=stage/f'teach-{j}-{i}.json'
            if not dest.exists() or not all(teaching_note(load(dest)[k]) for k in ('question','why','craft','credit')):
                inp=dict(base,continuation=paragraphs,paragraph=j,sentence=i,target=en)
                for attempt in range(4):
                    row=ask(TEACHING+'给中国高中生口头讲解这一句范文。只教这一种写法，不能编一个差句对比。按时间顺序：先从原文本题的具体事实，说清前面给人物留下什么问题、为什么这时让谁做什么（why，约70至110个汉字）；辨清原文与合理补写。zh为完整准确的自然中译。phrase必须是目标句里连续原样出现的短语，phrase_zh给语境义。craft用大白话解释这个短语或句法怎样把动作、时间或态度写清，约55至90个汉字；credit用约35至65字解释这个具体细节在哪一处衔接、如何让阅卷人看懂，不保证分数。why、craft、credit、zh、phrase_zh 全部用纯中文；英语由另一人读。source从提供的refs中选最相关真实编号。question用一句口语化短问句作为本屏标题。各字段各讲一件事，不重复。',inp,obj(source={'type':'string','enum':list(src['refs'])},question=S,why=S,zh=S,phrase=S,phrase_zh=S,craft=S,credit=S),seed=535+attempt)
                    if (row['phrase'].strip() and row['phrase'] in en and all(teaching_note(row[k]) for k in ('question','why','zh','phrase_zh','craft','credit')) and len(row['why'])>=24 and len(row['craft'])>=18):break
                    inp['correction']='所有中文字段用中文。英语短语必须是目标句中连续、逐字相同的一段。'
                else:raise ValueError(f'{pid} {j}.{i}: language, exact phrase or incomplete explanation')
                save(dest,row)
            rows.append(dict(load(dest),paragraph=j,number=i,en=en))
    end=stage/'ending.json'
    if not end.exists():
        for attempt in range(3):
            ending=ask(TEACHING+'为这一篇写一段温和、自然的老师收尾。四个口语意群：回想本题的具体难处；用第一段的具体动作和第二段一个可见的结果把情节接起来；点明开头某个细节到结尾有什么变化；最后留一个学生下次写续写能自己问的短问题。总共约90至145个汉字。每个字段只写实际要念的话，用纯中文，不用套话、祝福、评分口号，不读英文。不得增加范文未写的事实。',dict(base,model=paragraphs),obj(problem=S,action=S,echo=S,question=S),seed=615+attempt)
            if all(teaching_note(t) for t in ending.values()) and len(set(ending.values()))==4:break
        else:raise ValueError('Incomplete Chinese closing')
        save(end,ending)
    result=dict(id=pid,title=src['title'],paper=src['paper'],story=story,starts=src['starts'],refs=src['refs'],rows=rows,ending=load(end),word_counts=[wordcount(' '.join(p)) for p in paragraphs])
    approval=stage/'editor-review.json'
    digest=hashlib.sha256(json.dumps(result,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if not approval.is_file() or load(approval).get('sha256')!=digest:
        verdict=ask('Audit this lesson against the actual paper, both given starts and each other. Check chronology, original evidence versus added details, translations, sentence-level instruction, and the closing. Report ONLY material factual or linguistic errors that actually appear, with paragraph/sentence and a concrete fix. Do not demand the same ending as another writer. A reasonable invention is allowed. Return an empty errors array for a sound teaching draft.',dict(paper=base,lesson=result),obj(errors={'type':'array','items':S}),limit=1200)
        save(approval,dict(sha256=digest,**verdict))
    if load(approval)['errors']:raise ValueError('Editorial return: '+str(load(approval)['errors']))
    save(stage/'lesson.json',result)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('id');ap.add_argument('stage',type=Path);args=ap.parse_args()
    prepare(args.id,args.stage)
