"""Write each lesson against the original paper and its verified bilingual reading."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import time
import urllib.request

import editorial
import human_review
import narration_wording
import writing

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAPERS = ROOT / '高考续写/续写题汇总.json'
BILINGUAL = ROOT / '高考续写/精读/data/vocab.json'
RECAPS = HERE / '原题回顾.json'
PAPER_QUOTES = HERE / '原题引句.json'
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
def standalone_quote(text):
    # The reading keeps quotations open between sentences. Each video card stands alone.
    balance=text.count('“')-text.count('”')
    if balance==1:
        return text+'”'
    if balance==-1:
        return '“'+text
    return text

def sources(pid):
    i=int(pid[1:])-1
    p=load(PAPERS)['续写题'][i]; a=load(BILINGUAL)['passages'][i]
    assert pid==a['id']==f"x{p['编号']:02}" and 1<=i<28
    refs={}
    full_text=key(' '.join(p['原文']))
    originals=load(PAPER_QUOTES).get(pid,{})
    for j, para in enumerate(a['paras'][:-2],1):
        for k, sent in enumerate(para,1):
            address=f'{j}.{k}'
            en=originals.get(address,sent['en'])
            if j==k==1 and pid in ('x22','x24'):
                continue  # These papers number the title as their first paragraph.
            if key(en) in full_text:
                refs[address]={'en':standalone_quote(en),'zh':standalone_quote(sent['zh'])}
    if not set(originals)<=refs.keys():
        raise ValueError(f'{pid}: 原题引句无法在卷面正文中找到')
    starts=[]
    for en,parts in zip(p['开头语'],a['paras'][-2:],strict=True):
        paired=' '.join(part['en'] for part in parts)
        if key(paired)!=key(en):
            raise ValueError(f'{pid}: 题给段首与中译所对应的英文不一致：{en}')
        starts.append({'en':en,'zh':''.join(part['zh'] for part in parts)})
    assert refs and len(starts)==2
    recap=load(RECAPS)[pid]
    if editorial.opening_problem(recap):
        raise ValueError(f'{pid}: 手写开场需要核对')
    return dict(id=pid,recap=recap,title=a['title'],paper=p['标题'],category=p['类别'],passage=p['原文'],starts=starts,refs=refs,summary=a['summary'],reference=p['范文'])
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
    return editorial.natural_speech(text) and not any(term in text for term in ('读者一听','让读者听','读者一下','范文写','再看范文','范文选','范文里','范文却','作者补','作者在这里','作者选择','作者在此','作者想要','作者使用','作者运用','作者通过'))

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

def review_reference(pid):
    current=ROOT/'高考续写/动画微课/雪夜被困/自然配音/中文讲解逐字稿.md'
    receipt=HERE/'人工复核'/f'{pid}.json'
    if not receipt.is_file():
        return current
    expected=load(receipt)['binding']['sample_sha256']
    for path in (current, HERE/'审定样章/雪夜被困.md'):
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==expected:
            return path
    raise ValueError(f'{pid}: 找不到通过逐句审核时实际使用的雪夜样章')


def human_material(pid):
    src=sources(pid)
    hand=HERE/'逐篇底稿'/f'{pid}.json'; frozen=HERE/'定稿'/f'{pid}.json'
    source=load(hand if hand.is_file() else frozen)
    d=human_review.draft(src,source,not hand.is_file(),paragraph_ok,wordcount)
    paper=load(PAPERS)['续写题'][int(pid[1:])-1]
    style=review_reference(pid)
    hashes=human_review.binding(d,source,paper,style)
    roles=load(HERE/'编审分工.json')[pid]
    return src,d,hashes,roles


def review_packet(pid,stage):
    src,d,hashes,roles=human_material(pid)
    save(stage/'review-request.json',dict(id=pid,binding=hashes,original=src['passage'],draft=d,
            model_style=editorial.examples(ROOT,review_reference(pid)),pages=human_review.storyboard(d)))
    path=stage/'review-form.json'
    if path.exists():
        old=load(path)
        if old.get('binding')==hashes:return
        save(stage/('review-form-'+editorial.digest(old)[:12]+'.json'),old)
    save(path,human_review.form_for(d,hashes,roles))


def certify(pid,receipt):
    src,d,hashes,roles=human_material(pid)
    sample=editorial.examples(ROOT,review_reference(pid))
    result=human_review.signed_result(d,receipt,hashes,roles,src,sample)
    if not editorial.proof_ok(result,src,sample,paragraph_ok):
        raise ValueError('人工审稿的结构、字数或原文引用未能通过最终检查')
    return narration_wording.revise(result,load(HERE/'录音措辞'/f'{pid}.json'))


def apply_review(pid,stage):
    result=certify(pid,load(HERE/'人工复核'/f'{pid}.json'))
    save(stage/'editor-review.json',result['editorial'])
    save(stage/'lesson.json',result)


def sign_review(pid,stage,form):
    receipt=load(form);result=certify(pid,receipt)
    save(HERE/'人工复核'/f'{pid}.json',receipt)
    save(stage/'editor-review.json',result['editorial']); save(stage/'lesson.json',result)


def prepare(pid,stage):
    src=sources(pid);stage.mkdir(parents=True,exist_ok=True)
    sample=editorial.examples(ROOT)
    receipt=HERE/'人工复核'/f'{pid}.json'
    if (HERE/'录音措辞'/f'{pid}.json').is_file():
        # The recording wording is bound to the independent sign-off. Rebuild it without a model.
        apply_review(pid,stage)
        return
    if receipt.is_file():
        try:
            signed=certify(pid,load(receipt))
        except (ValueError,KeyError) as error:
            save(stage/'stale-human-review.json',dict(reason=str(error),receipt_sha256=editorial.digest(load(receipt))))
        else:
            save(stage/'editor-review.json',signed['editorial']); save(stage/'lesson.json',signed);return
    result_path=stage/'lesson.json'
    hand=HERE/'逐篇底稿'/f'{pid}.json'
    manuscript=load(hand) if hand.is_file() else None
    if manuscript and (manuscript.get('id')!=pid or len(manuscript['paragraphs'])!=2
                       or not all(paragraph_ok(lines,src['starts']) for lines in manuscript['paragraphs'])):
        raise ValueError(f'{pid}: 逐篇底稿的篇号、题给起句或新增字数需要校订')
    frozen=HERE/'定稿'/f'{pid}.json'
    authoritative=manuscript or (load(frozen) if frozen.is_file() else None)
    input_sha=editorial.digest(authoritative) if authoritative else None
    hand_teaching=(manuscript or {}).get('teaching',{})
    hand_story=(manuscript or {}).get('story',{})
    hand_ending=(manuscript or {}).get('ending',{})
    if result_path.exists():
        restored=load(result_path)
        if (restored.get('editorial',{}).get('mode')!='independent-human' and restored.get('input_sha256')==input_sha
                and editorial.proof_ok(restored,src,sample,paragraph_ok)):
            return
        # A previous final without the latest proof is a draft, never a release artifact.
        result_path.replace(stage/'restored-draft.json')
    previous=stage/'restored-draft.json'
    draft=load(previous) if previous.is_file() else None
    # Preserve already reviewed row edits when only the bilingual source was corrected.
    if draft is None or draft.get('input_sha256')!=input_sha:
        draft=load(frozen) if not manuscript and frozen.is_file() else None
    if draft is not None:
        if (draft.get('id')!=pid or [o['en'] for o in draft['starts']]!=[o['en'] for o in src['starts']]
                or not all(paragraph_ok([r['en'] for r in group],src['starts']) for group in editorial.count_parts(draft))):
            raise ValueError(f'{pid}: 保存的稿子与原题或题给起句不匹配')
        draft['refs']=src['refs']
        draft['starts']=src['starts']
        draft['story']=writing.finish_outline(draft['story'],hand_story,src,
            dict(paper=src['passage'],model=[[r['en'] for r in group] for group in editorial.count_parts(draft)]),
            ask,obj,teaching_note,lambda state:save(stage/'story.json',state))
        draft['input_sha256']=input_sha
        editorial.approve(draft,src,sample,stage,ask,load,save,paragraph_ok,wordcount)
        return
    base={k:src[k] for k in ('title','passage','starts','refs','recap')}
    teaching=TEACHING+editorial.DIRECTION
    if manuscript:
        base['拟写的续写']=manuscript['paragraphs']
        base['教学建议_并非原文事实']=manuscript['notes']
    # Cache only against the same paper, approved English candidate, and teacher sample.
    cache=stage/'writing-input.json'
    fingerprint=editorial.digest([editorial.EDITION,input_sha,base,sample])
    if not cache.is_file() or load(cache)!=fingerprint:
        if manuscript:
            # Prior-run partials can be reused when the exact English lines already agree.
            previous=[load(stage/f'paragraph-{j}.json') if (stage/f'paragraph-{j}.json').is_file() else []
                      for j in (1,2)]
            if previous!=manuscript['paragraphs']:
                for name in ('story.json','ending.json'):
                    (stage/name).unlink(missing_ok=True)
                for j,old_paragraph in enumerate(previous,1):
                    for i,new_line in enumerate(manuscript['paragraphs'][j-1],1):
                        if i>len(old_paragraph) or old_paragraph[i-1]!=new_line:
                            (stage/f'teach-{j}-{i}.json').unlink(missing_ok=True)
        save(cache,fingerprint)
    extras=stage/'story.json'
    if not extras.exists() and hand_story:
        save(extras,dict(hand_story,intro=src['recap']))
    if not extras.exists():
        for attempt in range(4):
            outline=ask(teaching+editorial.OPENING+'recap 是已经手工校订的开场，直接承接它的末句。first、second 分别用一两句话讲这段已给了什么、还需要解决什么。提供三幅该故事的无字英文场景插画描述，第一幅原文困境，第二幅第一段转折，第三幅第二段收束。三幅反复使用一致的人物外形；每幅单独写清地点、人物和动作。',base,
                        obj(first=S,second=S,scenes={'type':'array','items':S,'minItems':3,'maxItems':3}),seed=41+attempt)
            outline['intro']=src['recap']
            if all(teaching_note(outline[k]) for k in ('first','second')):break
        else:raise ValueError('Chinese outline still requires editing')
        save(extras,outline)
    story=load(extras)
    story=writing.finish_outline(story,hand_story,src,base,ask,obj,teaching_note,lambda x:save(extras,x))
    save(extras,story)
    paragraphs=[]
    for j,start in enumerate(src['starts']):
        dest=stage/f'paragraph-{j+1}.json'
        if manuscript:
            lines=manuscript['paragraphs'][j]
            save(dest,lines)
        elif not dest.exists():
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
            cached=load(dest) if dest.exists() else {}
            human=hand_teaching.get(f'{j}.{i}',{})
            record=stage/f'edit-{j}-{i}.json'
            stamp=editorial.digest([en,human])
            session=load(record) if record.is_file() else {}
            if session.get('stamp')!=stamp:
                session={'stamp':stamp,'accepted':{},'last':{},'rejections':[]}
            accepted={k:v for k,v in session['accepted'].items() if not writing.field_issue(k,v,en,src['refs'],teaching_note)}
            existing=cached if cached.get('en',en)==en else {}
            candidate=dict(existing,**session['last']);candidate.update(human)
            for field in human:
                accepted.pop(field,None)
            previous=rows[-1]['credit'] if i>1 else story['first' if j==1 else 'second']
            context=dict(previous=previous, target=en, next_sentence=para[i] if i<len(para) else '',
                         planning=(manuscript or {}).get('notes',''), original=src['refs'])
            if not candidate and not accepted:
                inp=dict(base,paragraph=j,sentence=i,target=en,previous=previous,final_style_example=sample[(i+j)%len(sample)])
                candidate=ask(teaching+'给这一句写一张教学卡。question 为短问句。why 从上一步写到本句的动机，lead 简短提示落笔；zh 是整句准确中译。phrase 选英文原句内连续原词，phrase_zh 只用几个字给其语境义。craft 用完整中文解释一个能从本句看出的具体用词、动作或语法。credit 落在本情节的作用。人名用中文译名，中文口播不夹英文。',
                              inp,obj(**{k:({'type':'string','enum':list(src['refs'])} if k=='source' else S) for k in writing.FIELDS}),seed=535+i)
            def keep(good,last,errors):
                session['accepted']=dict(good);session['last'].update(last)
                if errors:
                    session['rejections'].append({'reasons':dict(errors),'candidate':dict(last)})
                save(record,session)
            row=writing.repair_card(accepted,candidate,en,src['refs'],context,ask,obj,teaching_note,keep)
            save(dest,dict(row,en=en))
            rows.append(dict(load(dest),paragraph=j,number=i,en=en))
    end=stage/'ending.json'
    if hand_ending and all(teaching_note(hand_ending.get(k,'')) for k in editorial.ENDING):
        save(end,{k:hand_ending[k] for k in editorial.ENDING})
    if not end.exists():
        for attempt in range(3):
            ending=ask(teaching+'为这一篇写一段温和、自然的老师收尾。四个口语意群：回想本题的具体难处；用第一段的具体动作和第二段一个可见的结果把情节接起来；点明开头某个细节到结尾有什么变化；最后留一个学生下次写续写能自己问的短问题。总共约90至145个汉字。每个字段只写实际要念的话，用纯中文，不用套话、祝福、评分口号，不读英文。不得增加范文未写的事实。',dict(base,model=paragraphs,final_decision=rows[-1]['credit']),obj(problem=S,action=S,echo=S,question=S),seed=615+attempt)
            if all(teaching_note(t) for t in ending.values()) and len(set(ending.values()))==4:break
        else:raise ValueError('Incomplete Chinese closing')
        save(end,ending)
    result=dict(id=pid,title=src['title'],paper=src['paper'],story=story,starts=src['starts'],refs=src['refs'],rows=rows,ending=load(end),word_counts=[wordcount(' '.join(p)) for p in paragraphs])
    result['input_sha256']=input_sha
    if manuscript:
        result['planning_note']=manuscript['notes']
    editorial.approve(result,src,sample,stage,ask,load,save,paragraph_ok,wordcount)


def verify(pid,stage):
    src=sources(pid)
    result=load(stage/'lesson.json')
    if (HERE/'录音措辞'/f'{pid}.json').is_file() or result.get('editorial',{}).get('mode')=='independent-human':
        receipt=HERE/'人工复核'/f'{pid}.json'
        if not receipt.is_file() or certify(pid,load(receipt))!=result:
            raise ValueError(f'{pid}: 独立人工审核的签收与当前成稿不符')
        return
    hand=HERE/'逐篇底稿'/f'{pid}.json'
    frozen=HERE/'定稿'/f'{pid}.json'
    authoritative=hand if hand.is_file() else frozen
    expected=editorial.digest(load(authoritative)) if authoritative.is_file() else None
    if result.get('input_sha256')!=expected or not editorial.proof_ok(result,src,editorial.examples(ROOT),paragraph_ok):
        raise ValueError(f'{pid}: 本稿未按最新原题、逐篇底稿及定稿样章通过审核')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--verify',action='store_true')
    mode.add_argument('--apply-review',action='store_true')
    mode.add_argument('--review-packet',action='store_true')
    mode.add_argument('--sign-review',type=Path,metavar='FORM')
    ap.add_argument('id');ap.add_argument('stage',type=Path);args=ap.parse_args()
    if args.apply_review:apply_review(args.id,args.stage)
    elif args.sign_review:sign_review(args.id,args.stage,args.sign_review)
    else:(review_packet if args.review_packet else verify if args.verify else prepare)(args.id,args.stage)
