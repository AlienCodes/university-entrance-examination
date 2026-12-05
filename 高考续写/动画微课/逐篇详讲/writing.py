"""Keep the usable parts of a spoken teaching card, including across interrupted edits."""
import re


FIELDS = ('source', 'question', 'why', 'lead', 'zh', 'phrase', 'phrase_zh', 'craft', 'credit')
GUIDE = {
    'source': '择一个在本题原文中真实存在、对这一步最有帮助的引句编号。',
    'question': '写一句本屏的小问题，点出本题人物眼前的难处。',
    'why': '接刚刚发生的事，解释本题人物为什么现在会这样做。用两三句中文，交代原文线索和我们补的动作。',
    'lead': '用一句简短的课堂口语，提醒学生我们现在就要写出屏幕上的英文。',
    'zh': '只把 target 整句译成自然完整的中文，不加分析。人名用原文中文译名，注意动作是谁做的。',
    'phrase_zh': '只给 chosen_phrase 在这句里的中文意思，几个字就够。不要翻译整句，不写英文。',
    'craft': '用两句中文说明这个具体英文句子怎样用词或组织动作。说到词组时直接说它的中文意思，用中文说明主语、动作或先后。',
    'credit': '用一句话说清这个动作怎样回答前面的某个问题，或怎样引出下一步。',
}
EN_WORD = re.compile(r"[a-z]+(?:[’'-][a-z]+)*", re.I)
LATIN = re.compile(r'[A-Za-z]+')


def field_issue(field, value, en, refs, chinese_ok):
    if not isinstance(value,str) or not value.strip():
        return '字段为空。'
    if field=='source':
        return '' if value in refs else '编号不在这道题的原文引句中。'
    if field=='phrase':
        whole=r'(?<![a-zA-Z])'+re.escape(value)+r'(?![a-zA-Z])'
        return '' if EN_WORD.search(value) and re.search(whole,en) else '必须是本句中连续且逐字相同的英文。'
    if not chinese_ok(value):
        words=LATIN.findall(value)
        if words:
            return '下列英文不要出现在中文口播：'+'、'.join(dict.fromkeys(words))+'。人名写中文译名，英语用中文解释。'
        return '用自然的中文讲解，避免旁观口吻。'
    minimum={'why':22,'craft':16}.get(field,0)
    if len(value)<minimum:
        return '说明本句的一个具体动作和它的原因，用完整的中文表达。'
    return ''


def phrase_options(sentence):
    # Only offer literal, whole-word spans. Never join tokens across sentence punctuation.
    options=[]
    for segment in re.split(r'[,;:“”"!?—.]',sentence):
        words=list(EN_WORD.finditer(segment))
        for size in range(2,6):
            for index in range(len(words)-size+1):
                start=words[index].start();end=words[index+size-1].end()
                options.append(segment[start:end])
    if not options:
        options=EN_WORD.findall(sentence)
    return list(dict.fromkeys(options))


def repair_card(accepted, candidate, en, refs, context, ask, obj, chinese_ok, keep):
    """Persist each accepted field; a failed retry never overwrites a good translation or cue."""
    errors={}
    for field in FIELDS:
        if field in accepted:
            continue
        if field=='phrase_zh' and accepted.get('phrase') and candidate.get('phrase','').strip('“”\" ').casefold()!=accepted['phrase'].casefold():
            errors[field]='单独核对此译文是否对应选定词组。'
            continue
        value=candidate.get(field,'')
        if isinstance(value,str):value=value.strip()
        issue=field_issue(field,value,en,refs,chinese_ok)
        if not issue:
            accepted[field]=value
        else:
            errors[field]=issue
    keep(accepted,candidate,errors)
    if 'phrase' not in accepted:
        choices=phrase_options(en)
        if not choices:raise ValueError('目标英文没有可引用的词组。')
        old=str(candidate.get('phrase','')).strip().strip('“”"')
        literal=next((p for p in choices if p.casefold()==old.casefold()),None)
        if literal is None:
            schema=obj(phrase={'type':'string','enum':choices})
            selected=ask('从枚举中选最值得用来解释这个句子的一个连续英文词组。只能返回原句中的选项。',
                         dict(target=en,translation=accepted.get('zh','')),schema,seed=914,limit=120)['phrase']
            if selected not in choices:raise ValueError('词组选项不在原句中。')
            literal=selected
        accepted['phrase']=literal
        # A gloss written for a different English phrase is an unverified candidate.
        if old.casefold()!=literal.casefold():
            if 'phrase_zh' in accepted:
                candidate=dict(candidate,phrase_zh=accepted.pop('phrase_zh'))
            errors['phrase_zh']='核对这条候选翻译是否确实对应新选的英文词组，适合即可原样保留。'
        errors.pop('phrase',None)
        keep(accepted,candidate,errors)
    for field in FIELDS:
        if field in accepted:
            continue
        issue=errors.get(field,'')
        last=candidate.get(field,'')
        schema=obj(**{field:({'type':'string','enum':list(refs)} if field=='source' else {'type':'string'})})
        for attempt in range(3):
            payload=dict(context,target=en,chosen_phrase=accepted['phrase'],chosen_source=accepted.get('source',''),
                         sentence_zh=accepted.get('zh',''),previous_candidate=last,feedback=issue)
            value=ask('只修改这一个字段，其余稿件已经保留。'+GUIDE[field],payload,schema,
                      seed=946+FIELDS.index(field)*7+attempt,limit=420)[field].strip()
            issue=field_issue(field,value,en,refs,chinese_ok)
            last=value
            if not issue:
                accepted[field]=value
                errors.pop(field,None)
            else:
                errors[field]=issue
            keep(accepted,{field:value},errors)
            if not issue:break
        else:
            raise ValueError(f'{field} 局部返修仍未通过：{issue}')
    return accepted


def section_ok(text,recap,chinese_ok):
    if not isinstance(text,str) or not chinese_ok(text) or len(text)<11:
        return False
    return not any(text[i:i+18] in recap for i in range(len(text)-17)) and '先来回顾一下原题' not in text


def scenes_ok(value):
    return (isinstance(value,list) and len(value)==3 and len(set(value))==3 and
            all(isinstance(v,str) and len(EN_WORD.findall(v))>=8 and not re.search('[一-龥]',v) for v in value))


def finish_outline(initial,manual,src,base,ask,obj,chinese_ok,keep):
    outline=dict(initial,**manual,intro=src['recap'])
    fields={k:{'type':'string'} for k in ('first','second') if not section_ok(outline.get(k),src['recap'],chinese_ok)}
    if not scenes_ok(outline.get('scenes')):
        fields['scenes']={'type':'array','minItems':3,'maxItems':3,'items':{'type':'string'}}
    for field,spec in fields.items():
        if field=='scenes':
            instruction='Write three distinct naturalistic illustration prompts entirely in English. Scene one shows the original predicament, scene two an action from continuation paragraph one, scene three its outcome in paragraph two. Use consistent characters and no captions, words, dialogue or visible lettering.'
        else:
            instruction=('开场已经念过，只补题给第'+('一' if field=='first' else '二')+'段的过渡。用一两句简短中文：根据这个段首刚确定的事，提出这一段还要做的具体动作。不要再讲原题梗概，不要照抄开场。')
        for attempt in range(3):
            new=ask(instruction,dict(base,old=outline.get(field),opener=src['starts'][1 if field=='second' else 0]),
                    obj(**{field:spec}),seed=1127+attempt,limit=600)[field]
            valid=scenes_ok(new) if field=='scenes' else section_ok(new,src['recap'],chinese_ok)
            if valid:
                outline[field]=new;keep(outline);break
        else:raise ValueError(f'段首衔接或画面未校好：{field}')
    return outline
