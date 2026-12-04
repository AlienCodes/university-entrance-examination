"""Draft per-question reasoning and writing transfers against the checked Cambridge lesson."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import time
import unicodedata
import urllib.request

import illustrated_answers

PROJECT = Path(__file__).resolve().parents[1]
CJK = re.compile(r'[\u3400-\u9fff]')
QUESTION_SYSTEM = """你是给中国考生写雅思学术阅读解析的编辑。每题有原书答案与题目，材料含本题的核定答案、定位原句和上下文。以原文事实为准，自己写两到三句简洁具体的中文推理，约70至130字。第一步指出题干究竟问的是哪件事；第二步把原文的具体事实或对应短语与题干比较，说明为什么应当作此判断。比如一项没查地点的购买记录不能证明是在法国画廊购买，不要只说“未提及”三个字。选择题点出一个实际出现的干扰项为何不合，双选分别解释两个正确选项。填空说明语法位置、同义改写或单复数中真正关键的一点。段落标题要概括段落，不以例子替代主旨。所引英文必须是题目或原文中真实出现的短片段。不要补写文中未给的事实，不要改变答案，不要重复大段原句。给出1到3个实际原文句号（材料索引），每个序号选准确。全文都可查。每次只解析当前这一个题目。保留题目给出的人名拼写，不能自拟译名。已知答案和定位均列在材料。证据不足以判断时，指出原文谈到了什么、缺少哪项信息。返回 reasoning（中文，可含对应英文词组），quote（从定位原句逐字复制一个连续的短语）。不要在讲解里另编句号。"""
GRAMMAR_SYSTEM = """你是中国学生的雅思阅读与写作老师。每次给你一个完整的原文长句及其中译。为每个原句写一条细读讲解和一条写作迁移。heading 是本句具体结构，analysis 用中文清楚指出真实主句主语、完整谓语、主要从句或非谓语修饰谁，说明连接词或指代如何改变意思。pattern 是能复用的英文骨架。task 为一个具体的 IELTS Writing Task 1 或 Task 2 写作情境，如“Task 2 · 城市是否应增加低价出租房”。example 为针对该场景的一个原创、语法自然的英文句子，真正用到所讲结构。example_zh 译得准确流畅。usage 用中文说清这个写法在示例中表达什么、使用时一个具体限制。不可给未经提供的研究数字或杜撰的事实，不用空泛的万能句。subject 和 verb 从原句主句中逐字摘出主语核心及谓语核心，各取连续的英文词，不加省略号。所有场景和例句都针对这一个句子的结构。"""

DETAILED_QUESTION_SYSTEM = """你为中国考生编写剑桥雅思学术阅读逐题解析。依据所给原书题干、正式答案和通篇原文，写一条学生可以复做的解题过程。各字段不要复述彼此。focus 指出本题问的对象、关系以及影响判断的限定词。locate 说明用哪个题干线索在文章何处找到对应内容。evidence 填实际支持讲解的原文句号（含给定证据）；quote 从其中一句逐字抄一个关键短语。logic 逐步连起题干说法、原文的同义改写或关键区别和答案；需要两个条件时分开论证，涉及数量、时间、否定或比较时交代其作用。check 按题型做最后核对：填空把原文词放回完整句，核对字数、词形和限制；判断说明是同义、矛盾还是原文未提供哪一项必要信息；段落标题区分主旨与局部细节；匹配题说明最容易混的段落、人物或结尾哪里对不上；选择题指出容易漏读的条件。单项和双项选择在 distractors 中逐个标出实际错误选项及可以核对的不符之处，双选同时解释两个入选项；其他题型只有确有印出的易混选项时才列。不要凭插图、常识或答案倒编原文，尤其不要把“没说”解释为“相反”。answer 复制正式答案。输出简洁、自然的中文，英文引语保持原意，篇幅由题目决定。"""


def obj(fields):
 return {'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}
STR={'type':'string'}
def invoke(instruction,payload,schema,max_tokens=2400,seed=721):
 url=os.environ.get('STUDY_EDITOR_URL','http://127.0.0.1:8176/v1/chat/completions')
 data={'messages':[{'role':'system','content':instruction},{'role':'user','content':json.dumps(payload,ensure_ascii=False,separators=(',',':'))}],'temperature':.12,'seed':seed,'max_tokens':max_tokens,'response_format':{'type':'json_schema','json_schema':{'name':'study','strict':True,'schema':schema}},'cache_prompt':True}
 for attempt in range(3):
  try:
   req=urllib.request.Request(url,data=json.dumps(data,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=950) as h:choice=json.load(h)['choices'][0]
   if choice.get('finish_reason')=='length':raise ValueError('Incomplete editor response')
   return json.loads(choice['message']['content'])
  except (OSError,ValueError,KeyError):
   if attempt==2: raise
   data['seed']+=1
   time.sleep(2+attempt)
def write(path,data):
 tmp=path.with_suffix('.partial');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n');os.replace(tmp,path)
def sentences_for(lesson):
 return [{'n':i,'p':s['tag'] or s['p'],'en':s['en'],'zh':s['zh']} for i,s in enumerate(lesson['sentences'],1)]
def normalized_quote(s):
    s=unicodedata.normalize('NFKC',s).casefold()
    return ' '.join(re.findall(r"[a-z0-9]+",s))

def select_verbatim_quote(lesson,question,note):
    candidates=[]
    for index in note['evidence']:
        sentence=lesson['sentences'][index-1]['en']
        phrases=[*re.split(r'[,;:–—]',sentence),sentence]
        for phrase in phrases:
            phrase=phrase.strip()
            if len(normalized_quote(phrase).split())>=2 and phrase not in candidates:
                candidates.append(phrase)
    if not candidates:return ''
    request=dict(question=question['question'],answer=question['answer'],reasoning=note['logic'],
                 candidates=dict(enumerate(candidates,1)))
    schema=obj({'index':{'type':'integer','minimum':0,'maximum':len(candidates)}})
    result=invoke('选择最能直接支持本题推导的一段原文。只给所选编号；如果没有片段支持推导，选 0。',
                  request,schema,max_tokens=55)
    index=result['index']
    return candidates[index-1] if type(index) is int and 1<=index<=len(candidates) else ''


def write_detailed_question(lesson, question, feedback=None):
    source=sentences_for(lesson)
    payload={'title':lesson['display_title'],'question':question,'passage':source}
    if feedback:
        payload['specific_correction']=feedback
    fields = {k: STR for k in ('focus', 'locate', 'quote', 'logic', 'check')}
    fields['additional_evidence'] = {'type': 'array', 'maxItems': 3, 'items': {
        'type': 'integer', 'minimum': 1, 'maximum': len(source)}}
    options = question.get('options') or question.get('word_bank', {})
    if question['kind'] in ('One Choice', 'Two Choices', 'Multiple Choices'):
        approved = set(re.split(r'\s*[、,]\s*', question['answer']))
        fields['rejected_options'] = obj({k: STR for k in options if k not in approved})
    schema = obj(fields)
    payload['source_evidence'] = [source[n-1] for n in question['evidence']]
    payload['response_instructions'] = ('从核定证据逐字摘取 quote。如需其他原句解释干扰项，可把该句索引填入 additional_evidence，否则填空数组。'
                                        '原文记录的 n 是句号索引，p 才是段落。使用原文短语定位；如写“第几句”，按 n 填。'
                                        '选择题按 rejected_options 中每个字母解释排除原因；其他匹配题在 check 说明易混项。')
    for attempt in range(3):
        note=invoke(DETAILED_QUESTION_SYSTEM,payload,schema,max_tokens=1900,seed=721+attempt)
        note['answer'] = question['answer']
        note['evidence'] = list(dict.fromkeys([*question['evidence'], *note.pop('additional_evidence')]))
        # A draft can quote the right sentence verbatim while omitting its index.
        # Add the source only for a unique substantial quotation, before the content review.
        quote = normalized_quote(note['quote'])
        if len(quote.split()) >= 5 and len(set(note['evidence']) - set(question['evidence'])) < 3:
            hits = [row['n'] for row in source
                    if ' ' + quote + ' ' in ' ' + normalized_quote(row['en']) + ' ']
            if len(hits) == 1 and hits[0] not in note['evidence']:
                note['evidence'].append(hits[0])
        note['distractors'] = [dict(option=label, why=why) for label, why in note.pop('rejected_options', {}).items()]
        try:
            illustrated_answers.check_reasoning(lesson,question,note)
            return note
        except (ValueError,KeyError,TypeError) as err:
            if 'key quotation does not occur' in str(err):
                try:
                    exact=select_verbatim_quote(lesson,question,note)
                except ValueError:
                    exact=''
                if exact:
                    note['quote']=exact
                    try:
                        illustrated_answers.check_reasoning(lesson,question,note)
                        return note
                    except (ValueError,KeyError,TypeError) as other:
                        err=other
            if attempt==2:
                raise ValueError(f"{lesson['lesson']} Q{question['numbers'][0]}: {err}") from err
            payload['verification']=str(err)


def write_question(lesson,q):
    sentences=sentences_for(lesson)
    anchors=q['evidence']
    paragraphs={lesson['sentences'][n-1]['p'] for n in anchors}
    row={k:v for k,v in q.items() if k not in {'accepted_variants','evidence','logic'}}
    original=[s for s in sentences if s['n'] in anchors]
    nearby=[s for s in sentences if s['n'] not in anchors and lesson['sentences'][s['n']-1]['p'] in paragraphs]
    # Keep only this question in the context and in its schema. Adjacent papers can share names or options.
    payload={'passage':lesson['display_title'],'question':row,'source_evidence':original,'paragraph_context':nearby}
    schema=obj({'reasoning':STR,'quote':STR})
    for attempt in range(3):
        result=invoke(QUESTION_SYSTEM,payload,schema,max_tokens=560,seed=721+attempt)
        logic=result['reasoning'].strip()
        quote=result['quote'].strip().strip('“”"').strip()
        fragment=normalized_quote(quote)
        anchored=any(fragment and ' '+fragment+' ' in ' '+normalized_quote(line['en'])+' ' for line in original)
        evidence=list(anchors)
        if not anchored and len(fragment.split())>=4:
            extra=next((line['n'] for line in nearby if ' '+fragment+' ' in ' '+normalized_quote(line['en'])+' '),None)
            if extra is not None:
                anchored=True
                evidence=sorted([*anchors,extra])
        if len(CJK.findall(logic))>=26 and anchored and len(fragment.split())>=2:
            return {'logic':logic,'evidence':evidence,'quote':quote}
        payload['verification']='请重写本题。quote 只复制 source_evidence 中一句话内连续的至少两个英文单词，不加省略号。'
    raise ValueError(f"{lesson['lesson']} question {q['numbers']} failed source verification")

PATTERNS=[
 ('concessive',r'\b(?:[Aa]lthough|[Ww]hile|[Ee]ven though|[Ww]hereas|[Ww]hatever|[Dd]espite)\b'),
 ('conditional',r'\b(?:[Ii]f|[Uu]nless|[Pp]rovided that|[Ww]hether)\b'),
 ('relative',r',\s*(?:which|who|whose|where)\b|\b(?:some|many|one|most) of (?:whom|which)\b'),
 ('object',r'\b(?:show(?:s|ed)?|suggest(?:s|ed)?|found|believe[ds]?|argue[ds]?|examined|asked|recognise[ds]?|concluded)\s+(?:that|what|whether|how)\b'),
 ('time',r'\b(?:[Ww]hen|[Oo]nce|[Bb]efore|[Aa]fter|[Uu]ntil|[Aa]s soon as)\b'),
 ('result',r'\b(?:[Bb]ecause|[Ss]ince|so that|resulting in|leading to|which means)\b'),
 ('modifier',r',\s*(?:[a-z]+ing|(?:a|an) [a-z]+)\b')]
def select(lesson):
 items=sentences_for(lesson);picked=[];paragraphs=set()
 for group,pattern in PATTERNS:
  candidates=[s for s in items if s['n'] not in picked and len(s['en'].split())>=23 and len(s['en'].split())<=58 and re.search(pattern,s['en'])]
  candidates.sort(key=lambda s:(s['p'] in paragraphs,abs(len(s['en'].split())-34),s['n']))
  if candidates:
   s=candidates[0];picked.append(s['n']);paragraphs.add(s['p'])
  if len(picked)==3:break
 if len(picked)<3:
  candidates=sorted((s for s in items if s['n'] not in picked and 20<=len(s['en'].split())<=70),key=lambda s:abs(len(s['en'].split())-35))
  picked.extend(s['n'] for s in candidates[:3-len(picked)])
 if len(picked)!=3:raise ValueError(lesson['lesson'])
 return sorted(picked)
def write_grammar_entry(lesson, index, previous_topics, feedback=None):
    original = sentences_for(lesson)[index - 1]
    source = ' ' + normalized_quote(original['en']) + ' '
    fields = ['heading', 'subject', 'verb', 'analysis', 'pattern', 'task', 'example', 'example_zh', 'usage']
    schema = obj({k: STR for k in fields})
    payload = dict(passage=lesson['display_title'], original=original, previous_topics=previous_topics)
    if feedback:
        payload['specific_correction'] = feedback
    for attempt in range(3):
        entry = invoke(GRAMMAR_SYSTEM, payload, schema, max_tokens=850, seed=721 + attempt)
        anchored = all(normalized_quote(entry[k]) and ' ' + normalized_quote(entry[k]) + ' ' in source
                       for k in ('subject', 'verb'))
        complete = (len(CJK.findall(entry['analysis'])) >= 22 and CJK.search(entry['example_zh'])
                    and len(entry['example'].split()) >= 8 and not CJK.search(entry['example'])
                    and CJK.search(entry['usage']))
        if anchored and complete:
            return dict(sentence=index, **entry)
        payload['verification'] = 'subject、verb 必须是本句中实际出现、连续、不含省略号的英文词。example 和 example_zh 必须组成完整的一组。'
    raise ValueError(f"{lesson['lesson']} grammar {index} failed source verification")


def grammar(lesson, finished, checkpoint):
    rows = list(finished)
    for index in select(lesson):
        if any(row['sentence'] == index for row in rows):
            continue
        rows.append(write_grammar_entry(lesson, index, [r['task'] for r in rows]))
        rows.sort(key=lambda row: row['sentence'])
        checkpoint(rows)
    return rows


def generate(pid,folder):
 src=PROJECT/'配套讲义/题目与证据'/(pid+'.json');lesson=json.loads(src.read_text());folder.mkdir(parents=True,exist_ok=True);f=folder/(pid+'.json')
 key=hashlib.sha256(src.read_bytes()).hexdigest()
 draft=json.loads(f.read_text()) if f.is_file() else {}
 detailed=illustrated_answers.applies(pid)
 version=3 if detailed else 2
 if draft.get('input_sha256')!=key or draft.get('version')!=version:
  draft={'lesson':pid,'input_sha256':key,'version':version,'questions':{}}
 if 'grammar' in lesson:
  draft['grammar']=lesson['grammar']
 failed=[]
 for q in lesson['questions']:
  name=str(q['numbers'][0])
  if detailed:
   if name in draft['questions']:
    try:
     illustrated_answers.check_reasoning(lesson,q,draft['questions'][name])
     continue
    except (ValueError,KeyError,TypeError):
     del draft['questions'][name]
   try:
    draft['questions'][name]=write_detailed_question(lesson,q)
   except ValueError as exc:
    print(exc,flush=True)
    failed.append(name)
  elif 'logic' in q:
   draft['questions'][name]={'logic':q['logic'],'evidence':q['evidence']}
  elif name not in draft['questions']:
   try:
    draft['questions'][name]=write_question(lesson,q)
   except ValueError as exc:
    print(exc,flush=True)
    failed.append(name)
  write(f,draft)
 if len(draft.get('grammar',[]))<3:
  def checkpoint(rows):
   draft['grammar']=rows
   write(f,draft)
  draft['grammar']=grammar(lesson,draft.get('grammar',[]),checkpoint)
 write(f,draft)
 if failed:raise ValueError(f'{pid}: unresolved questions {failed}')
 print(pid,len(draft['questions']),'question analyses;',len(draft['grammar']),'writing transfers',flush=True)
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('folder',type=Path);ap.add_argument('ids',nargs='+')
 args=ap.parse_args()
 for pid in args.ids:generate(pid,args.folder)
