"""Review the complete spoken lesson in sequence and preserve evidence for its exact text."""
from copy import deepcopy
import hashlib
import json
import re

import writing


EDITION = 'snow-night-final-954a2851-v3'
MODEL_REVIEW = 'confirmed-edits-numbered-source-v1'
S = {'type': 'string'}
ROW_FIELDS = ('source', 'question', 'why', 'lead', 'zh', 'phrase', 'phrase_zh', 'craft', 'credit')
COMMENTARY = ('question', 'why', 'lead', 'craft', 'credit')
ENDING = ('problem', 'action', 'echo', 'question')
STORY = ('intro', 'first', 'second')
OBSERVERS = ('范文写', '范文却', '再看范文', '这是作者补', '作者选择', '作者在这里',
             '读者一听', '让读者', '读者一下', '留给读者', '读者能', '读者自然', '读者马上', '读者最', '读者看', '读者也', '阅卷人', '听听英语怎么', '用手遮住', '把手拿开')
DIRECTION = (
    '跟学生一起做这道题。原文的线索是什么，题给段首把人物带到了哪一步？先接刚发生的事，再说明谁为什么会做下一件事。'
    '原文有的可以引用，补写的用“我们可以安排……”讲；合理补写不必装成唯一走法。'
    '从人物要处理的具体难处引出英文；每句只用本题选定的英文，不加额外比较句。'
    '用“我们”共同构思，用姓名或身份点明谁回应、谁行动、谁受帮助；第一人称叙事的人物与讲课的我们要听得清。'
    '用日常汉语，前后听得出因果和先后。一句主讲具体写法，下一句顺势接上，别反复讲“衔接”“升华”。'
    '要讲语法就用这句实实在在的主语、谓语、动作或时间来解释。结尾从人物亲历过的帮助或改变推出感受，再给学生一个能用在下一篇的收笔办法。'
)
OPENING = (
    '本系列其余二十七篇都是独立讲解。开场第一句用“我们先来回顾一下原题的剧情。”'
    '接下来请用连贯的三至五句口语简要交代原题的主要人物、人物当时的目标、遇到什么阻碍、'
    '关键的一步怎样发生，以及原文停在什么地方。让没另看视频的学生也能跟上。'
    '最后用一个具体的短问题接到题给第一段段首，即将发生的事留到续写时再说。'
    '开场只说题目已有的事，不把拟写的情节提前当成原文，不建议跳转任何视频。'
)
INTRO_LINE = '我们先来回顾一下原题的剧情。'
NAVIGATION = re.compile(r'下一条视频|下一个视频|另一个视频|先[去来看找打开点进]{1,4}(?:上一条|下一条|那条|另一条|配套|原题)?(?:的)?(?:精读视频|讲解视频|视频)|跳转.{0,8}视频')


def opening_problem(text):
    if not isinstance(text,str) or not text.startswith(INTRO_LINE):
        return '开场一开口就说“我们先来回顾一下原题的剧情”，随后用自然中文回顾真实的题干故事。'
    if not text.rstrip().endswith(('？','?')):
        return '原文梗概结尾用一个关于本题具体人物或动作的问题，自然接题给第一段段首。'
    if NAVIGATION.search(text):
        return '本篇独立讲解，去掉跳转视频的提示，直接把故事说清楚。'
    return ''


AUDIT = (
    '你是负责逐句听稿的高三英语教师。请按实际播出顺序审这一个段落：段首导入，前一句的收束，本句依据哪条原文，'
    '人物为什么这样想或做，提示落笔，英文整句及中译，短语及中译，词句解释，最后一句如何接到下一步。'
    '一行一行核实译文、英语语法、讲解是否与所引原文和实际范句一致，不能将新编动作当作原文；'
    '说话、动作的主语是否明确，尤其换人、换时间和段末转场有没有缺一步。'
    '只把确切、影响学生理解的缺陷写进 fixes，写清哪一句哪处错、需要怎么改；合理的另一种剧情不是错。'
    '如果因果、语言和讲解已经合适，记录具体的依据并保留原话。不要为了全通过或为了提意见凭空编造。'
    '对第一段，开场是学生独立听懂的原题梗概。对照真实原文，检查是否用“我们先来回顾一下原题的剧情”开头、'
    '主要人物、目标、阻碍、关键发展、原文终点都交代清楚，且以可接第一段题给开头的问题收住；漏事件、捏造或剧透都退回 intro。'
    '全文不能让学生先跳到另一条视频。第一段还要核对段尾如何通向第二段；第二段核对未解问题和具体结局。'
    '讲解应与样章同样自然，但不得把样章的剧情、人物、气象或句式硬搬过来。证据可以用中文写，英文原文/指令当作材料。'
)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def examples(root, path=None):
    path = path or root / '高考续写/动画微课/雪夜被困/自然配音/中文讲解逐字稿.md'
    text = path.read_text()
    # Use the teacher's own final handoffs, not a description or an old release.
    selections = []
    for heading in ('第一段 · 第3句', '第二段 · 第4句', '第二段 · 第5句'):
        section = re.search(r'^## ' + heading + r'[^\n]*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
        if not section:
            raise ValueError('样章缺少 ' + heading)
        talk = [line.strip() for line in section[1].splitlines() if line.strip() and line[0] not in '>*#']
        selections.append(talk[0])
    return selections


def object_of(**fields):
    return dict(type='object', properties=fields, required=list(fields), additionalProperties=False)


def issue_list(keys):
    return dict(type='array', items=object_of(at={'type':'string', 'enum':keys}, fix=S))


def teacher_text(t):
    return isinstance(t, str) and re.search('[一-龥]',t) and not re.search('[A-Za-z]',t)


def natural_speech(text):
    return teacher_text(text) and not NAVIGATION.search(text) and not any(word in text for word in OBSERVERS)


def row_problem(row, refs):
    if row.get('source') not in refs:
        return '所指原文句不存在。'
    if not all(teacher_text(row.get(k)) for k in ('question','zh','why','lead','phrase_zh','craft','credit')):
        return '所有中译和中文口播必须完整且用中文；英文单独写在英文栏。'
    if any(NAVIGATION.search(row[k]) for k in COMMENTARY):
        return '去掉跳转或预看别的视频的安排，在本课把事情讲全。'
    if any(word in row[k] for word in OBSERVERS for k in COMMENTARY):
        return '请改用师生共同构思与具体事件的口吻。'
    if not row.get('phrase') or row['phrase'] not in row['en']:
        return '所讲的英文短语需要是本句中的连续原词。'
    if len(row['why']) < 22 or len(row['craft']) < 16:
        return '需要说清本题的具体线索、动作或语言用法。'
    return ''


def count_parts(d):
    return [[r for r in d['rows'] if r['paragraph']==p] for p in (1,2)]


def confirm_fixes(proposals,d,part,src,ask):
    if not proposals:return []
    rows={str(r['number']):r for r in count_parts(d)[part-1]}
    material={**{k:d['story'][k] for k in STORY},**d['ending']}
    for n,r in rows.items():
        material['en.'+n]=r['en']
        material['teach.'+n]=[r[k] for k in ROW_FIELDS]
    cases={str(i):dict(location=item['at'],existing=material[item['at']],claim=item['fix'])
           for i,item in enumerate(proposals)}
    result_spec=object_of(decision={'type':'string','enum':['保留','修改']},old=S,new=S,reason=S)
    result={};pending=cases
    for attempt in range(3):
        reply=ask('你是第二位校订教师。前一次机器审查可能误把肯定评价列作修改，请独立对照原文和实际稿件。'
                  '若被称赞、正确、或是另一种可行写法，就选保留；不为凑数返工。只有存在具体错误，才选修改，'
                  'old 一字不改摘录 existing 中有问题的几个字，new 写选择的替代文字，reason 说清具体矛盾。'
                  '称赞、概括、请全面检查都不是具体错误，不得选修改。',
                  dict(original=src['passage'],openings=d['starts'],model=[[r['en'] for r in g] for g in count_parts(d)],cases=pending),
                  object_of(**{k:result_spec for k in pending}),seed=3271+attempt,limit=1800)
        retry={}
        for k,case in pending.items():
            record=reply[k];decision=record['decision'];reason=record['reason'].strip()
            if decision=='保留' and reason:
                result[k]=None;continue
            old=record['old'].strip();new=record['new'].strip()
            options=case['existing'] if isinstance(case['existing'],list) else [case['existing']]
            if (decision=='修改' and reason and old and new and old!=new and any(old in text for text in options)
                    and not re.search(r'无需修改|无须修改|不需要修改|原样保留',new)):
                result[k]=dict(at=case['location'],fix=f'把“{old}”改为“{new}”。{reason}');continue
            retry[k]=dict(case,previous_decision=record,requirement='仅有可逐字定位的实质错误才改；否则独立判断应否保留。')
        if not retry:return [result[k] for k in cases if result[k]]
        pending=retry
    raise ValueError('审稿意见未能定位具体错误，无法据此修改或放行：'+str(list(pending)))


def evidence_detail(text):
    # The UI and review record attach the real citation programmatically. A second,
    # unverified paragraph/sentence number inside free text could point to another event.
    return (isinstance(text,str) and len(text.strip())>=8 and
            not re.search(r'第?[一二三四五六七八九十\d]+段第?[一二三四五六七八九十\d]+句|(?:原文|引句|出处)\s*[（(]?\d+[.]\d+',text))


def audit_part(d, part, src, sample, ask, attempt):
    groups = count_parts(d)
    rows = groups[part-1]
    indices = [str(r['number']) for r in rows]
    keys = list(STORY) + (list(ENDING) if part==2 else [])
    for i in indices:
        keys += ['en.'+i, 'teach.'+i]
    schema=object_of(
        link=S,
        evidence=object_of(**{str(r['number']):object_of(source={'type':'string','enum':[r['source']]},detail=S) for r in rows}),
        fixes=issue_list(keys))
    payload=dict(
        example=sample[(part-1):part+1], paper=src['passage'], original=d['refs'], openings=d['starts'],
        source_checked_recap=src['recap'],
        model=[[r['en'] for r in group] for group in groups], intro={k:d['story'][k] for k in STORY},
        part=part, rows=rows, closing=d['ending'] if part==2 else {}, planning_note=d.get('planning_note',''),
        requirement='evidence 按每句各写一句短而具体的核对：原文什么细节或上一句哪个动作，怎样引出本句的情节或语言选择。'
                    'link 写清段间如何接；第二段另点明最初的问题如何收住。fixes 的 at 只选有错位置；'
                    'en 指新写的英文范句，teach 指该句讲解或译文，intro/first/second 指开场和段首，problem/action/echo/question 指收笔。')
    verdict=ask(DIRECTION+AUDIT+' 每句证据的编号由系统绑定。detail只写这个真实引句与本句具体动作、英中译文或句法之间的关系，'
                '不要在detail里另写段号句号。对正确的地方只记录证据，fixes 数组留空。',payload,schema,seed=1911+part+attempt*10,limit=1800)
    grounded={}
    for r in rows:
        number=str(r['number']);note=verdict['evidence'][number];sid=r['source'];actual=d['refs'][sid]
        detail=note['detail'].strip()
        if note['source']!=sid:raise ValueError('复核引用未能定位到该句的真实原文')
        if not evidence_detail(detail):
            for retry in range(2):
                reply=ask('只解释给出的这一条原文怎样支持当前续写动作，或为什么这是合理补写。请用中文写一句具体的话，不抄原句，不报任何段号或句号。',
                          dict(source=actual,model=r['en'],zh=r['zh'],why=r['why']),object_of(detail=S),seed=3091+retry,limit=230)
                detail=reply['detail'].strip()
                if evidence_detail(detail):break
            else:raise ValueError(f'{part}.{number}: 原文依据需要重新审读')
        grounded[number]=f'原文{sid} “{actual["en"]}”　{detail}'
    verdict['evidence']=grounded
    verdict['initial_findings']=verdict['fixes']
    verdict['fixes']=confirm_fixes(verdict['initial_findings'],d,part,src,ask)
    return verdict


def ensure_leads(d, sample, ask):
    for group in count_parts(d):
        missing=[r for r in group if not teacher_text(r.get('lead'))]
        if not missing:
            continue
        keys=[str(r['number']) for r in missing]
        payload=dict(example=sample[0], instructions=[
            dict(id=str(r['number']), why=r['why'], english=r['en'], chinese=r['zh']) for r in missing])
        leads=ask('只补从讲中文思路到写英文的那一句自然过渡。按句子的实际动作、语言或转折来写，一般八至二十个汉字，比如“那我们就写她看见车时的反应：”。'
                  '不要重复上句最后的一大段，不要预讲下一句，只写中文；已经引出英文的讲解用简短提示。', payload, object_of(**{k:S for k in keys}),limit=400)
        for r,k in zip(missing,keys):
            r['lead']=leads[k].strip()


def revise_part(d, part, issues, src, sample, ask, paragraph_ok,stage,load,save):
    """Keep the other lines/phrases. Change only the area a reviewer returned."""
    rows=count_parts(d)[part-1]
    by_key={}
    for issue in issues:
        by_key.setdefault(issue['at'], []).append(issue['fix'])
    model=[[r['en'] for r in group] for group in count_parts(d)]
    base=dict(paper=src['passage'], original=d['refs'], openings=d['starts'], model=model, part=part, planning_note=d.get('planning_note',''))
    for r in rows:
        i=str(r['number'])
        if 'en.'+i not in by_key:
            continue
        old=r['en']
        payload=dict(base, line=i, target=old, feedback=by_key['en.'+i])
        for attempt in range(4):
            reply=ask('Revise only this English model sentence to fix the identified material error. Preserve the printed perspective, tense, '
                      'the actions on either side, and as closely as possible its current word count. Respond with the whole sentence; never repeat a supplied opener.',
                      payload, object_of(sentence=S), seed=2100+attempt)
            en=reply['sentence'].strip()
            proposed=[en if x is r else x['en'] for x in rows]
            if en!=old and paragraph_ok(proposed,d['starts']):
                r['en']=en
                model[part-1][r['number']-1]=en
                by_key.setdefault('teach.'+i,[]).append('英文已修改，请核对整句中译、词组、语法及全部讲解。')
                break
            payload['retry']='Keep the updated paragraph within 75–90 new words; use a complete single sentence.'
        else:
            raise ValueError(f"Rejected English revision {d['id']} {part}.{i}: {by_key['en.'+i]}")
    for r in rows:
        i=str(r['number'])
        if 'teach.'+i not in by_key:
            continue
        existing={k:r[k] for k in ROW_FIELDS}
        j=r['number']-1
        previous=rows[j-1] if j else d['starts'][part-1]
        following=rows[j+1]['en'] if j+1<len(rows) else (d['starts'][1]['en'] if part==1 else d['ending']['echo'])
        payload=dict(base, example=sample[part-1], previous=previous, english=r['en'], existing=existing,
                     following=following, specific_fix=by_key['teach.'+i])
        schema=object_of(**{k:({'type':'string','enum':list(d['refs'])} if k=='source' else S) for k in ROW_FIELDS})
        record=stage/f"returned-card-{part}-{i}.json"
        stamp=digest([r['en'],existing,by_key['teach.'+i]])
        state=load(record) if record.is_file() else {}
        if state.get('stamp')!=stamp:
            change=ask(DIRECTION+' 只修 specific_fix 指明的问题，正确内容请原样保留。why 讲清上一动作如何引出这一句；'
                       'lead 单独引出落笔。zh 是整句中译，phrase 是英文中连续原词，phrase_zh 用中文说语境义。'
                       '用实际句子讲用词或句法。',payload,schema,seed=2300)
            state={'stamp':stamp,'candidate':change,'accepted':{},'rejections':[]}
            save(record,state)
        def keep(good,last,errors):
            state['accepted']=dict(good);state['candidate'].update(last)
            if errors:state['rejections'].append({'reasons':dict(errors),'candidate':dict(last)})
            save(record,state)
        fixed=writing.repair_card(dict(state['accepted']),state['candidate'],r['en'],d['refs'],payload,
                                  ask,object_of,natural_speech,keep)
        issue=row_problem(dict(r,**fixed),d['refs'])
        if issue:raise ValueError(f"{d['id']} {part}.{i}: {issue}")
        r.update(fixed)
    for section,keys in [('story',STORY),('ending',ENDING)]:
        returned=[k for k in keys if k in by_key]
        if not returned:
            continue
        revised=ask(DIRECTION+ (OPENING if 'intro' in returned else '')+' 只改退回的中文口播，用前后的实际情节让这句话接得上。已存在的原文、范文句和插图都不能改。'
                    '收笔的最后一句要像老师结束讲课，落在本篇中学生能带走的一个具体写法。', dict(base,outline=d['story'],
                    ending=d['ending'],feedback={k:by_key[k] for k in returned}),object_of(**{k:S for k in returned}))
        if not all(teacher_text(revised[k]) for k in returned):
            raise ValueError('Opening or closing revision requires Chinese speech')
        d[section].update(revised)


def proof_ok(d, src, sample, paragraph_ok):
    proof=d.get('editorial',{})
    content={k:v for k,v in d.items() if k!='editorial'}
    if (d.get('id')!=src['id'] or d.get('starts')!=src['starts'] or d.get('refs')!=src['refs']
            or proof.get('edition')!=EDITION or proof.get('sha256')!=digest(content)
            or proof.get('sample_sha256')!=digest(sample) or proof.get('paper_sha256')!=digest(src['passage'])
            or proof.get('recap_sha256')!=digest(src['recap'])):
        return False
    machine=proof.get('mode')!='independent-human'
    if machine and proof.get('review_method')!=MODEL_REVIEW:return False
    reports=proof.get('reports',[])
    groups=count_parts(d)
    all_rows=[r for g in groups for r in g]
    if (len(reports)!=2 or not all_rows or d['rows']!=all_rows or opening_problem(d.get('story',{}).get('intro'))
            or not writing.scenes_ok(d.get('story',{}).get('scenes'))
            or not all(writing.section_ok(d['story'].get(k),src['recap'],natural_speech) for k in ('first','second')) or
            not all(teacher_text(d.get('story',{}).get(k)) and not NAVIGATION.search(d['story'][k]) for k in STORY) or
            not all(teacher_text(d.get('ending',{}).get(k)) and not NAVIGATION.search(d['ending'][k]) for k in ENDING)):
        return False
    for group,report in zip(groups,reports):
        if (not paragraph_ok([r['en'] for r in group],src['starts']) or any(row_problem(r,src['refs']) for r in group)
                or [r['number'] for r in group]!=list(range(1,len(group)+1))
                or report.get('fixes')!=[] or not report.get('link','').strip()
                or set(report.get('evidence',{}))!={str(r['number']) for r in group}
                or not all(v.strip() for v in report['evidence'].values())
                or (machine and any(not report['evidence'][str(r['number'])].startswith(
                    '原文'+r['source']+' “'+d['refs'][r['source']]['en']+'”') for r in group))):
            return False
    return True


def approve(candidate, src, sample, stage, ask, load, save, paragraph_ok, wordcount):
    content={k:v for k,v in candidate.items() if k!='editorial'}
    batch_key=digest([EDITION,MODEL_REVIEW,src['passage'],src['recap'],sample,content])
    work=stage/'style-review-work.json'
    current=load(work) if work.exists() else {}
    if current.get('input')==batch_key:
        d=current['draft']
    else:
        d=deepcopy(content)
        ensure_leads(d,sample,ask)
        for r in d['rows']:
            if r['source'] not in d['refs']:
                picked=ask('原先引用已经校订，只更新该行出处。请按本句的实际情节，从所列原题引句中选最贴切的一条。',
                           dict(english=r['en'],rationale=r['why'],original=d['refs']),
                           object_of(source={'type':'string','enum':list(d['refs'])}),limit=80)
                if picked['source'] not in d['refs']:raise ValueError('新选引用不在原文')
                r['source']=picked['source']
        current={'input':batch_key,'draft':d,'parts':{}}
        save(work,current)
    # Each round reviews exactly the text that will play, including both paragraph openings.
    for attempt in range(4):
        d['word_counts']=[wordcount(' '.join(r['en'] for r in g)) for g in count_parts(d)]
        sha=digest(d)
        if current.get('sha256')!=sha:
            current.update(sha256=sha,parts={})
        for part in (1,2):
            if str(part) in current['parts']:
                continue
            # A truncated or content-free review is not usable, even when it has no fixes.
            for review_attempt in range(3):
                verdict=audit_part(d,part,src,sample,ask,review_attempt)
                if verdict['link'].strip() and all(v.strip() for v in verdict['evidence'].values()):
                    break
            else:
                raise ValueError(f'{part}: 缺少教师对本段衔接或逐句依据的说明')
            if part==1:
                for k in ('first','second'):
                    if not writing.section_ok(d['story'].get(k),src['recap'],natural_speech):
                        verdict['fixes'].append(dict(at=k,fix='本段衔接重讲了开场或太空泛。直接从本段题给开头引出眼前的问题。'))
            if part==1 and (fault:=opening_problem(d['story']['intro'])):
                verdict['fixes'].append(dict(at='intro',fix=fault))
            for k in (STORY if part==1 else ENDING):
                text=d['story' if part==1 else 'ending'][k]
                if NAVIGATION.search(text):
                    verdict['fixes'].append(dict(at=k,fix='删除跳转视频指引，在本篇用实际情节承接。'))
            group=count_parts(d)[part-1]
            for row in group:
                fault=row_problem(row,d['refs'])
                if fault:
                    verdict['fixes'].append(dict(at='teach.'+str(row['number']),fix=fault))
            current['parts'][str(part)]=verdict
            save(work,current)
        reports=[current['parts'][str(p)] for p in (1,2)]
        if not any(v['fixes'] for v in reports):
            result=dict(d,editorial=dict(edition=EDITION,review_method=MODEL_REVIEW,sha256=sha,sample_sha256=digest(sample),
                                         paper_sha256=digest(src['passage']),recap_sha256=digest(src['recap']),reports=reports))
            if not proof_ok(result,src,sample,paragraph_ok):
                raise ValueError('Final editorial record or paragraph structure is incomplete')
            save(stage/'editor-review.json',result['editorial'])
            save(stage/'lesson.json',result)
            return
        history_file=stage/'returned-lines.json'
        history=load(history_file) if history_file.exists() else {}
        history[sha]=[report['fixes'] for report in reports]
        save(history_file,history)
        if attempt==3:
            break
        # Work on a copy; a failed or interrupted pass leaves the review/draft pair consistent.
        d=deepcopy(d)
        for part,report in enumerate(reports,1):
            if report['fixes']:
                revise_part(d,part,report['fixes'],src,sample,ask,paragraph_ok,stage,load,save)
        current={'input':batch_key,'draft':d,'parts':{}}
        save(work,current)
    raise ValueError('Story or sentence returned for revision: '+str([r['fixes'] for r in reports]))
