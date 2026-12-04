"""Prepare one passage's question inputs from the numbered paper key and matching question pages."""
import argparse
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re

from study_editor import PROJECT, STR, invoke, normalized_quote, obj, write

PACK = PROJECT / '配套讲义'
KINDS = ['Table Completion', 'Note Completion', 'Summary Completion', 'Sentence Completion',
         'Diagram Labeling', 'Flow Chart Completion', 'Short Answers', 'True / False / Not Given',
         'Yes / No / Not Given', 'Matching Information', 'Matching Features', 'Matching Headings',
         'Matching Sentence Endings', 'One Choice', 'Two Choices', 'Multiple Choices']
INSTRUCTION = """Transcribe the ONE numbered exam task indicated by numbers from the scanned paper. The OCR is primary, the web transcription can restore OCR spelling or order. Do not answer it. Preserve the printed English wording including negation, named people, comparison, place and time. For a completion, transcribe the clause around this number, replacing its gap with ______. Do not insert an answer in any gap. For selecting several letters, copy the complete shared question and every option verbatim. For matching headings, features, people, dates, endings or a labelled word bank, copy every offered label and text. For matching paragraph information, every printed paragraph letter refers directly to the passage; no invented option descriptions. For a table or diagram supply a short exact printed title or row in context. word_limit is the verbatim printed word or number limit if applicable, else empty. Return exactly one question. Do not conflate different numbers in the same printed group. evidence is 1–3 sentence indices from the supplied reading which establish the checked answer, or the nearest relevant context for NOT GIVEN. For a heading select only sentences from the paragraph asked about."""
SCHEMA = obj({'kind':{'type':'string','enum':KINDS}, 'question':STR, 'context':STR, 'word_limit':STR,
              'options':{'type':'array','items':obj({'label':STR,'text':STR})},
              'evidence':{'type':'array','items':{'type':'integer'}}})
def read(p):
    return json.loads(p.read_text())

def base(pid, paper):
    original=read(PROJECT/'原稿'/(pid+'.json'))
    meta=read(PROJECT/'篇目'/pid/'篇目信息.json')
    labels=original['paragraph_labels']
    paragraphs=original['paragraphs']
    rows=[s.split('\t')[:2] for s in (PROJECT/'篇目'/pid/'双语精读.tsv').read_text().splitlines() if s.strip()]
    if [r[0] for r in rows] != sum(paragraphs, []):
        raise ValueError(pid+' paper and bilingual sentence order differ')
    positions=[(i,(labels[i-1] or '') if labels else '') for i,ss in enumerate(paragraphs,1) for _ in ss]
    sentences=[dict(p=p,tag=label,en=en,zh=zh) for (p,label),(en,zh) in zip(positions,rows,strict=True)]
    title=f"{paper['book']}-{paper['printed_test']}-{meta['passage']} {meta['title_zh']}"
    return dict(lesson=pid,display_title=title,source=pid+'.json',paper_pages=meta.get('printed_pages',[]),
                paper_check=dict(book=paper['book'],pdf_answer_page=paper['pdf_answer_page'],
                                 pdf_question_pages=sorted(int(k) for k in paper['original_question_pages']),
                                 source_pdf_sha256=paper['source_pdf_sha256'],
                                 **({'answer_key_source':paper['answer_key_source']} if 'answer_key_source' in paper else {})),sentences=sentences)

def printed_form(item):
    return ' '.join(re.sub(r'\([^)]*\)','',item).split('/')[0].split()).replace(' & ', ' and ')

def anchored(text, paper):
    ws=normalized_quote(text).split()
    if not ws:
        return False
    hay=normalized_quote(paper).split()
    if ' '+' '.join(ws)+' ' in ' '+' '.join(hay)+' ':
        return True
    blocks=SequenceMatcher(None,ws,hay,autojunk=False).get_matching_blocks()
    return len(ws)>=5 and max(b.size for b in blocks)>=min(5,len(ws)) and sum(b.size for b in blocks)>=.86*len(ws)

VERDICTS = {'TRUE','FALSE','YES','NO','NOT GIVEN'}
WORD_LIMIT = re.compile(r'\b(?:NO MORE THAN )?(?:ONE|TWO|THREE) WORDS?(?: (?:AND/OR|AND|OR) (?:A |ONE )?NUMBER)?(?: ONLY)?\b', re.I)
SUMMARY_BANK = re.compile(r'(?i:complete the summary using the list of words(?: and phrases)?)[,\s]+A\s*[-–—]\s*([B-Z]|l)\b')

def summary_labels(key, group, scan=None):
    if len(key['numbers']) != 1 or not re.fullmatch(r'[A-Z]', key['key'][0]):
        return ''
    header = ' '.join(group['corroborating_text'].splitlines()[:4])
    match = SUMMARY_BANK.search(header)
    if not match:
        return ''
    end = match[1]
    if end == 'l':
        # A lowercase L may be an OCR substitution for I. Use the printed instruction.
        ranges = set(SUMMARY_BANK.findall(scan or ''))
        if len(ranges) != 1 or 'l' in ranges:
            return ''
        end = ranges.pop()
    return 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[:ord(end) - ord('A') + 1]

def printed_summary_bank(group, labels, scan):
    if not labels:
        return {}
    options = {}
    for line in group['corroborating_text'].splitlines():
        row = re.fullmatch(r'([A-Z])[.)]?\s+(.+)', line.strip())
        if row and row[1] == labels[len(options)]:
            options[row[1]] = row[2]
            if len(options) == len(labels):
                break
    block = normalized_quote(' '.join(f'{k} {v}' for k, v in options.items()))
    if len(options) == len(labels) and ' ' + block + ' ' in ' ' + normalized_quote(scan) + ' ':
        return options
    return {}

def transcribed_summary_question(key, group, scan):
    printed = group.get('printed_summary')
    if not printed:
        return None
    number = str(key['numbers'][0])
    labels = summary_labels(key, group, scan)
    bank = printed['options']
    stem = printed['questions'][number]
    answer = key['key'][0]
    if not labels or set(bank) != set(labels) or answer not in bank or stem.count('______') != 1:
        raise ValueError(f'Incomplete printed word bank or numbered stem for question {number}')
    question = dict(numbers=key['numbers'], kind='Summary Completion', question=stem, answer=answer,
                    word_bank=bank, chosen_text=bank[answer])
    repeat = 'you may use any letter more than once'
    if repeat in normalized_quote(group['corroborating_text']) and repeat in normalized_quote(scan or ''):
        question['marking'] = '本组允许重复使用同一字母。'
    return question

def summary_bank_matches(bank, group, labels, scan):
    if set(bank) != set(labels):
        return False
    verified = printed_summary_bank(group, labels, scan)
    if verified:
        return all(normalized_quote(bank[k]) == normalized_quote(v) for k, v in verified.items())
    primary = ' ' + normalized_quote(scan) + ' '
    witness = ' ' + normalized_quote(group['corroborating_text']) + ' '
    for label, value in bank.items():
        pair = ' ' + normalized_quote(label + ' ' + value) + ' '
        if not value or (pair not in primary and (pair not in witness or not anchored(value, scan))):
            return False
    return True

def printed_kind(key, group, scan=None):
    answer=key['key'][0]
    header=' '.join(group['corroborating_text'].splitlines()[:6]).lower()
    if answer in VERDICTS:
        if answer in ('TRUE','FALSE') or (answer=='NOT GIVEN' and re.search(r'\btrue\b',header)):
            return 'True / False / Not Given'
        if answer in ('YES','NO') or (answer=='NOT GIVEN' and re.search(r'\byes\b',header)):
            return 'Yes / No / Not Given'
    if (len(key['numbers']) == 1 and re.fullmatch(r'[A-Z]', answer)
            and re.search(r'which (?:section|paragraph) contains? (?:the following|each)', header)):
        return 'Matching Information'
    if summary_labels(key, group, scan):
        return 'Summary Completion'
    if len(key['numbers'])!=1 or re.fullmatch(r'[A-Z]|[ivx]+',answer):
        return ''
    if 'table and diagram' in header:return ''
    instructions=[
        (r'complete (?:the |these )?(?:following )?sentences?', 'Sentence Completion'),
        (r'complete (?:the |these )?(?:following )?notes', 'Note Completion'),
        (r'complete (?:the |this )?(?:following )?summary', 'Summary Completion'),
        (r'complete (?:the |this )?(?:following )?table', 'Table Completion'),
        (r'label the diagram', 'Diagram Labeling'),
        (r'complete the flow[ -]?chart', 'Flow Chart Completion'),
        (r'answer the (?:following )?questions', 'Short Answers')]
    return next((kind for pattern,kind in instructions if re.search(pattern,header)),'')

def printed_bullet_gap(number, group, scan):
    """Restore a numbered gap inside one printed bullet when the second text agrees."""
    if not re.search(r'complete the (?:following )?notes', group['corroborating_text'][:250], re.I):
        return ''
    gap = re.compile(rf'(?<!\w)\(?{number}\)?\s*(?:[.…·]{{2,}}|…)(?!\d)')
    marker = f' printedblank{number} '
    witness = ' ' + normalized_quote(gap.sub(marker, group['corroborating_text'])) + ' '
    for bullet in re.split(r'(?m)^[ \t]*[\uf06c•●▪][ \t]*', scan)[1:]:
        # A scanned spread can include the facing page at the bottom of a column.
        bullet = re.split(r'(?im)^\s*(?:READING PASSAGE\s+\d|Questions?\s+\d|You should spend\b)', bullet)[0]
        text = ' '.join(bullet.split())
        matches = list(gap.finditer(text))
        if len(matches) != 1:
            continue
        match = matches[0]
        if match.end() != len(text) and not text.endswith(('.', '?', '!')):
            continue
        if re.search(r'\d\)?\s*[.…·]{2,}', text[:match.start()] + text[match.end():]):
            continue
        marked = text[:match.start()] + marker + text[match.end():]
        if ' ' + normalized_quote(marked) + ' ' not in witness:
            continue
        punctuation = '.' if match[0].endswith('….') else ''
        tail = text[match.end():]
        if tail and tail[0].isalnum():
            tail = ' ' + tail
        return text[:match.start()] + '______' + punctuation + tail
    return ''

def printed_stem(number,group,scan):
    bullet = printed_bullet_gap(number, group, scan)
    if bullet:
        return bullet
    # Use the corroborating line only when the numbered statement also occurs on the paper.
    prefix=rf'^\s*{number}[.)]?\s+'
    for line in group['corroborating_text'].splitlines():
        if not re.match(prefix,line):continue
        text=re.sub(prefix,'',line,count=1)
        text=re.sub(r'(?:[.·…]\s*){2,}|…', '______ ',text).strip()
        text=re.sub(r'\s+([,.?!])',r'\1',text)
        words=normalized_quote(text)
        body=' '+normalized_quote(scan)+' '
        if words and ' '+words+' ' in body:
            return text
        # Prefer the primary page for small spelling changes such as 'Stamp collecting'.
        numbered=re.search(rf'(?m)^{number}[.)]?\s+(.*?)(?=\n\s*(?:\d+[.)]?\s|Questions?\b)|\Z)',scan,re.S)
        if numbered:
            candidate=' '.join(numbered[1].split())
            candidate=re.sub(r'(?:[.·…]\s*){2,}|…','______ ',candidate)
            candidate=re.sub(r'\s+([,.?!])',r'\1',candidate).strip()
            cw=normalized_quote(candidate).split()
            tw=words.split()
            # An article can merge with the next word in the primary OCR (e.g. 'areference').
            # Restore that space only when the complete numbered statement matches.
            if (len(tw) >= 2 and (tw[0] in ('a', 'an', 'the') or tw[:2] == ['it', 'was']) and
                    cw == [tw[0] + tw[1], *tw[2:]] and '____' not in text and '____' not in candidate):
                return text
            if (len(cw)==len(tw) and ('____' in text)==('____' in candidate)
                    and SequenceMatcher(None,tw,cw,autojunk=False).ratio()>=.92):
                return candidate
    return ''

def printed_choices(key, group, scan):
    """Read a single shared choice task only when the whole block matches the primary page."""
    numbers = key['numbers']
    if numbers != list(range(group['first'], group['last'] + 1)):
        return None
    lines = [line.strip() for line in group['corroborating_text'].splitlines() if line.strip()]
    instructions = ' '.join(lines[:4])
    if len(numbers) == 1 and re.search(r'choose the correct letter', instructions, re.I):
        kind = 'One Choice'
    elif len(numbers) == 2 and re.search(r'choose two letters', instructions, re.I):
        kind = 'Two Choices'
    else:
        return None
    first = next((i for i, line in enumerate(lines) if re.match(r'^A[.)]?\s+', line)), None)
    if first is None:
        return None
    boundary = max((i for i, line in enumerate(lines[:first]) if 'answer sheet' in line.lower()), default=-1)
    if boundary < 0 or boundary + 1 == first:
        return None
    stem = ' '.join(lines[boundary + 1:first])
    options = {}
    for line in lines[first:]:
        match = re.fullmatch(r'([A-Z])[.)]?\s+(.+)', line)
        if not match:
            break
        label, wording = match.groups()
        if ord(label) != ord('A') + len(options):
            return None
        options[label] = wording
    ranges = re.findall(r'\bA\s*[-–—]\s*([D-Z])\b', instructions)
    end = 'D' if kind == 'One Choice' else (ranges[0] if ranges else None)
    if not end or set(options) != {chr(i) for i in range(ord('A'), ord(end) + 1)}:
        return None
    if not set(key['key']) <= options.keys():
        return None
    block = ' '.join([stem, *(f'{label} {wording}' for label, wording in options.items())])
    if ' ' + normalized_quote(block) + ' ' not in ' ' + normalized_quote(scan) + ' ':
        return None
    return dict(numbers=numbers, kind=kind, question=stem, answer='、'.join(key['key']),
                options=options, chosen_text=' / '.join(options[k] for k in key['key']))


def printed_feature_match(key, group, scan):
    """Recover a statement and its feature labels from the two printed witnesses."""
    if len(key['numbers']) != 1 or not re.fullmatch(r'[A-Z]', key['key'][0]):
        return None
    match = re.search(r'(?im)^list of (researchers|people|companies|dates|descriptions)\s*$', group['corroborating_text'])
    if not match:
        return None
    title = 'list of ' + match[1].lower()
    role = {'researchers': 'researcher', 'people': 'person', 'companies': 'company',
            'dates': 'date', 'descriptions': 'description'}[match[1].lower()]
    direction = (r'match each city with the correct description\b' if role == 'description' else
                 rf'match each (?:research finding|finding|idea|statement) with the correct {role}\b')
    primary = normalized_quote(scan)
    if not re.search(direction, normalized_quote(group['corroborating_text'][:match.start()])) or not re.search(direction, primary):
        return None
    options = {}
    rows = group['corroborating_text'][match.end():].strip().splitlines()
    if rows and re.fullmatch(r'Cambridge IELTS Test \d+ to \d+',rows[-1].strip()):
        rows.pop()
    for line in rows:
        row = re.fullmatch(r'([A-Z])[.)]?\s+(.+)', line.strip())
        if not row or row[1] != chr(ord('A') + len(options)):
            return None
        options[row[1]] = row[2]
    answer = key['key'][0]
    if len(options) < 2 or answer not in options or title not in primary:
        return None
    if role == 'description':
        # The scan can put all letters in one column. Require the printed A–F range as well as every row in order.
        offered = re.search(direction + r' a ([b-z])\b', primary)
        if not offered or offered[1].upper()!=next(reversed(options)):
            return None
    listed = primary.rsplit(title, 1)[1]
    for label, name in options.items():
        if role in ('date', 'company'):
            # A two-column date table may be read row by row. Check each label-value pair.
            pair = normalized_quote(label + ' ' + name)
            if ' ' + pair + ' ' not in ' ' + listed + ' ':
                return None
            continue
        # OCR may put the label column after the names. Require every name in printed order.
        found = re.search(r'(?:^| )' + re.escape(normalized_quote(name)) + r'(?= |$)', listed)
        if not found:
            return None
        listed = listed[found.end():]
    stem = printed_stem(key['numbers'][0], group, scan)
    if not stem:
        return None
    return dict(numbers=key['numbers'], kind='Matching Features', question=stem, answer=answer,
                options=options, chosen_text=options[answer])


def paper_cache_valid(question,key,group,lesson=None,scan=None):
    if (question.get('numbers')!=key['numbers'] or
            question.get('answer')!='、'.join(printed_form(value) for value in key['key'])):
        return False
    if lesson is not None:
        ids = question.get('evidence', [])
        if not 1 <= len(ids) <= 3 or any(type(i) != int or not 1 <= i <= len(lesson['sentences']) for i in ids):
            return False
        if len(set(ids)) != len(ids):
            return False
    if scan is not None:
        choice = transcribed_summary_question(key, group, scan)
        if choice and (question.get('options') or question.get('word_limit')):
            return False
        choice = choice or printed_choices(key, group, scan) or printed_feature_match(key, group, scan)
        if choice:
            return all(question.get(field) == value for field, value in choice.items())
    headings=group.get('printed_headings')
    if headings:
        number=str(key['numbers'][0])
        answer=key['key'][0]
        return (question.get('kind')=='Matching Headings' and question.get('answer')==answer and
                question.get('question')==headings['questions'][number] and
                question.get('options')==headings['options'] and question.get('chosen_text')==headings['options'][answer])
    expected=printed_kind(key,group,scan)
    labels = summary_labels(key, group, scan)
    if labels:
        bank = question.get('word_bank') or {}
        if (question.get('kind') != expected or set(bank) != set(labels) or question.get('options')
                or question.get('word_limit') or not bank.get(key['key'][0])
                or question.get('chosen_text') != bank[key['key'][0]]
                or question.get('question', '').count('______') != 1):
            return False
        if scan is not None:
            return summary_bank_matches(bank, group, labels, scan)
        return True
    if expected == 'Matching Information':
        if question.get('word_limit') or question.get('answer') != key['key'][0]:
            return False
        if lesson is not None:
            candidates = section_sentences(lesson, key['key'][0])
            if not candidates or not question.get('evidence') or not set(question['evidence']) <= candidates.keys():
                return False
    return (not expected or question.get('kind')==expected and
            not question.get('options') and not question.get('word_bank') and
            (key['key'][0] not in VERDICTS or not question.get('word_limit')))

def outdated_questions(lesson,paper):
    keys=paper['official_answers']
    expected=[k['numbers'] for k in keys]
    questions=lesson['questions']
    check=lesson.get('paper_check',{})
    if ([q['numbers'] for q in questions]!=expected or
            check.get('source_pdf_sha256')!=paper['source_pdf_sha256'] or
            check.get('pdf_question_pages')!=sorted(map(int,paper['original_question_pages'])) or
            check.get('pdf_answer_page')!=paper['pdf_answer_page']):
        return [numbers[0] for numbers in expected]
    outdated=[]
    for q,key in zip(questions,keys):
        n=key['numbers'][0]
        group=next(g for g in paper['groups'] if g['first']<=n<=g['last'])
        scan='\n'.join(paper['original_question_pages'][str(i)] for i in group['pdf_pages'])
        if not paper_cache_valid(q,key,group,lesson,scan):outdated.append(n)
    return outdated

def paper_checkpoint(paper,digest,cached):
    if cached.get('paper_sha256')==digest:
        return cached
    retained={}
    if paper.get('previous_paper_sha256') and cached.get('paper_sha256')==paper['previous_paper_sha256']:
        corrected = paper.get('answer_key_source', {}).get('corrected_numbers', [])
        for group in paper['groups']:
            if 'printed_headings' in group or 'printed_summary' in group:
                continue
            for n in range(group['first'],group['last']+1):
                if n not in corrected and str(n) in cached['questions']:
                    retained[str(n)]=cached['questions'][str(n)]
    return dict(paper_sha256=digest,questions=retained)

def section_sentences(lesson, label):
    sentences = {}
    current = None
    for i, sentence in enumerate(lesson['sentences'], 1):
        current = sentence['tag'] or current
        if current == label:
            sentences[i] = sentence['en']
    return sentences


def select_evidence(paragraph, target):
    choices = list(paragraph)
    schema = obj({'evidence': {'type': 'array', 'minItems': 1, 'maxItems': min(3, len(choices)),
                               'items': {'type': 'integer', 'enum': choices}}})
    result = invoke('Choose one to three sentence numbers that directly support the specified heading '
                    'or support the verified answer to the question. Use only the supplied passage text.',
                    dict(paragraph=paragraph, target=target), schema, max_tokens=85)
    evidence = list(dict.fromkeys(result['evidence']))
    if not 1 <= len(evidence) <= 3 or any(type(i) != int or i not in paragraph for i in evidence):
        raise ValueError('Evidence must come from the specified printed section.')
    return evidence


def heading_question(lesson,key,headings):
    number=key['numbers'][0]
    stem=headings['questions'][str(number)]
    label=stem.split()[-1]
    paragraph=section_sentences(lesson, label)
    if not paragraph:
        raise ValueError(f'{stem} is absent from the reading')
    answer=key['key'][0]
    title=headings['options'][answer]
    evidence = select_evidence(paragraph, title)
    return dict(numbers=key['numbers'],kind='Matching Headings',question=stem,answer=answer,evidence=evidence,
                options=headings['options'],chosen_text=title)

def bind(entry, key, group, lesson, scan):
    kind,stem=entry['kind'],entry['question'].strip()
    numbers=key['numbers']
    expected=printed_kind(key,group,scan)
    bank_labels = summary_labels(key, group, scan)
    if expected:
        kind=expected
        number_prefix=rf'^\s*{numbers[0]}[.)]?\s+'
        stem=re.sub(number_prefix,'',stem,count=1)
        actual=printed_stem(numbers[0],group,scan)
        if actual and (not bank_labels or actual.count('______') == 1) and ('Completion' not in kind and kind!='Diagram Labeling' or '____' in actual):
            stem=actual
    accepted=[printed_form(v) for v in key['key']]
    note=dict(numbers=numbers,kind=kind,question=stem,answer='、'.join(accepted),evidence=entry['evidence'])
    printed=scan
    if group.get('verified_transcription'):
        printed+='\n'+group['corroborating_text']
    if not anchored(stem.replace('______',' '),printed):
        raise ValueError('Copy the printed stem verbatim, including relevant qualifiers; focus only on this number.')
    evidence=note['evidence']
    if not 1<=len(evidence)<=3 or len(set(evidence))!=len(evidence) or any(type(n)!=int or not 1<=n<=len(lesson['sentences']) for n in evidence):
        raise ValueError('Select one to three actual reading sentence numbers.')
    if expected == 'Matching Information' and not set(evidence) <= section_sentences(lesson, accepted[0]).keys():
        raise ValueError('Use sentence numbers from the section specified in the printed answer key.')
    if kind=='Matching Headings':
        match=re.search(r'\b(?:Paragraph|Section)\s+([A-Z])\b',stem)
        if match and any(s['tag']==match[1] for s in lesson['sentences']) and any(lesson['sentences'][n-1]['tag']!=match[1] for n in evidence):
            raise ValueError('Use the particular paragraph asked for in this heading question.')
    labels={item['label'].strip().rstrip(').'):item['text'].strip() for item in entry['options']} if not expected or bank_labels else {}
    if (not expected or bank_labels) and (len(labels)!=len(entry['options']) or any(not v or not anchored(v,printed) for v in labels.values())):
        raise ValueError('Printed option labels and wording must match the question page.')
    if bank_labels and (not summary_bank_matches(labels, group, bank_labels, scan) or stem.count('______') != 1):
        raise ValueError('Use the complete printed word bank and only the numbered blank in this clause.')
    bank=bool(re.fullmatch('[A-Z]',note['answer']) and ('Completion' in kind))
    if bank or kind in ('One Choice','Two Choices','Multiple Choices','Matching Headings','Matching Features','Matching Sentence Endings'):
        if not set(accepted)<=set(labels):raise ValueError('Include the entire printed option list with its actual labels.')
        if bank:note['word_bank']=labels
        else:note['options']=labels
        note['chosen_text']=' / '.join(labels[v] for v in accepted)
    if kind in ('One Choice','Two Choices','Multiple Choices'):
        if len(labels)<=len(accepted) or kind=='One Choice' and (len(numbers)!=1 or len(labels)!=4):
            raise ValueError('Transcribe all the original choice alternatives.')
        enums=re.findall(r'\bA\s*[-–—]\s*([D-Z])\b',group['corroborating_text'])
        if enums and max(enums) in printed and set(labels)!=set(chr(i) for i in range(65,ord(max(enums))+1)):
            raise ValueError('One or more printed option labels are absent.')
    if 'Completion' in kind or kind in ('Diagram Labeling','Flow Chart Completion'):
        if '____' not in stem:raise ValueError('Insert ______ at the numbered blank.')
    limit=entry['word_limit'].strip()
    if note['answer'] in VERDICTS or kind == 'Matching Information' or bank_labels:
        limit=''
    elif expected:
        match=WORD_LIMIT.search(group['corroborating_text'])
        if match and anchored(match[0],printed):limit=match[0].upper()
    if limit:
        if not anchored(limit,printed):raise ValueError('Copy the word limit exactly or leave it empty when inapplicable.')
        note['word_limit']=limit
    if ('Completion' in kind or kind in ('Short Answers','Diagram Labeling')) and not bank and not limit:
        raise ValueError('This question needs the printed word limit.')
    if entry['context'] and anchored(entry['context'],printed):
        note['table_section']=entry['context'] if kind=='Table Completion' else ''
        if not note['table_section']:del note['table_section']
    printed_keys='、'.join(key['key'])
    if any(' & ' in v or ' (and) ' in v for v in key['key']):
        note['marking']='两项均须写出才得一分，顺序不限。'
    if printed_keys!=note['answer']:note['accepted_variants']=printed_keys
    return note

def prepare(pid,destination,progress):
    source=PACK/'13-6/逐题纸本'/(pid+'.json')
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    paper=read(source)
    lesson=base(pid,paper)
    existing=read(destination) if destination.is_file() else {}
    fallback={q['numbers'][0]:q for q in existing.get('questions',[])} if existing.get('sentences')==lesson['sentences'] else {}
    cached=read(progress) if progress.is_file() else {}
    cached=paper_checkpoint(paper,digest,cached)
    missing=[]
    for key in paper['official_answers']:
        number=key['numbers'][0];label=str(number)
        group=next(g for g in paper['groups'] if g['first']<=number<=g['last'])
        scan='\n'.join(paper['original_question_pages'][str(n)] for n in group['pdf_pages'])
        saved=cached['questions'].get(label)
        if saved and paper_cache_valid(saved,key,group,lesson,scan):continue
        cached['questions'].pop(label,None)
        saved=fallback.get(number)
        if saved and paper_cache_valid(saved,key,group,lesson,scan):
            cached['questions'][label]=saved
            write(progress,cached)
            continue
        if group.get('printed_headings'):
            cached['questions'][label]=heading_question(lesson,key,group['printed_headings'])
            write(progress,cached)
            continue
        choice = transcribed_summary_question(key, group, scan) or printed_choices(key, group, scan) or printed_feature_match(key, group, scan)
        if choice:
            reading = {i: s['en'] for i, s in enumerate(lesson['sentences'], 1)}
            choice['evidence'] = select_evidence(reading, choice)
            cached['questions'][label] = choice
            write(progress, cached)
            continue
        payload=dict(numbers=key['numbers'],official_key=key['key'],question_block=group['corroborating_text'],
                     printed_pages=scan,reading=[(n,s['tag'] or s['p'],s['en']) for n,s in enumerate(lesson['sentences'],1)])
        expected=printed_kind(key,group,scan)
        bank_labels = summary_labels(key, group, scan)
        bank = printed_summary_bank(group, bank_labels, scan)
        if expected == 'Matching Information':
            stem = printed_stem(number, group, scan)
            section = section_sentences(lesson, key['key'][0])
            if stem and section:
                cached['questions'][label] = dict(numbers=key['numbers'], kind=expected, question=stem,
                                                  answer=key['key'][0], evidence=select_evidence(section, stem))
                write(progress, cached)
                continue
            if section:
                payload['reading'] = list(section.items())
        schema=obj(dict(SCHEMA['properties'], evidence={'type':'array','minItems':1,'maxItems':3,
                    'items':{'type':'integer','minimum':1,'maximum':len(lesson['sentences'])}}))
        if expected:
            schema['properties']['kind']={'type':'string','enum':[expected]}
            if not bank_labels or bank:
                del schema['properties']['options']
                schema['required'].remove('options')
            if bank_labels:
                payload['required_bank_labels'] = bank_labels
            payload['printed_task_type']=expected
            payload['numbered_stem']=printed_stem(number,group,scan)
        for retry in range(2):
            entry=invoke(INSTRUCTION,payload,schema,max_tokens=1300,seed=346+retry)
            if expected and 'options' not in schema['properties']:
                entry['options'] = [dict(label=k, text=v) for k, v in bank.items()]
            try:
                question=bind(entry,key,group,lesson,scan)
            except (ValueError,KeyError,TypeError) as exc:
                payload['correction']=str(exc)
                continue
            cached['questions'][label]=question
            write(progress,cached)
            break
        else:
            missing.append(number)
            print(pid,'question',number,payload['correction'],flush=True)
    if missing:raise ValueError(f'{pid}: printed inputs still outstanding {missing}')
    lesson['questions']=[cached['questions'][str(k['numbers'][0])] for k in paper['official_answers']]
    destination.parent.mkdir(parents=True,exist_ok=True)
    write(destination,lesson)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('lesson');p.add_argument('dest',type=Path);p.add_argument('progress',type=Path)
    args=p.parse_args(); prepare(args.lesson,args.dest,args.progress)
