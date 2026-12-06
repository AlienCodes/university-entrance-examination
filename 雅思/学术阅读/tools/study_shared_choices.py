"""Check a shared answer bank against each numbered matching question and the printed answer key."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
PACK = PROJECT / '配套讲义'
STAGE = PACK / '13-6'

def load(file):
    return json.loads(file.read_text())

def normal(text):
    return ' '.join(re.findall(r"[a-z0-9]+",text.casefold()))

def endings(group):
    text = group['corroborating_text']
    if not re.search(r'correct (?:sentence )?ending|list of (?:sentence )?endings',text,re.I):
        return {}
    blocks = re.findall(r'^\s*([A-Z])(?:[.)])?\s+(.+?)\s*$',text,re.M)
    labels=[k for k,_ in blocks]
    if len(labels)<3 or labels != [chr(ord('A')+n) for n in range(len(labels))]:
        return {}
    return dict(blocks)

def audit():
    counts = Counter()
    result=[]
    for book in range(13,5,-1):
        for test in range(1,5):
            test_numbers=[]
            for passage in range(1,4):
                pid=f'C{book}T{test}P{passage}'
                paper=load(STAGE/'逐题纸本'/f'{pid}.json')
                source=PACK/'题目与证据'/f'{pid}.json'
                draft=PACK/'教学讲解'/f'{pid}.json'
                key={int(n):row for row in paper['official_answers'] for n in row['numbers']}
                test_numbers.extend(key)
                counts['questions']+=len(key)
                issues=[]
                if source.is_file():
                    rows=load(source)['questions']
                    for group in paper['groups']:
                        bank=endings(group)
                        if not bank:continue
                        for q in rows:
                            no=q['numbers'][0]
                            if not group['first']<=no<=group['last']:continue
                            if no not in key:continue
                            actual=q.get('options') or q.get('word_bank') or {}
                            diff=[k for k,v in bank.items() if normal(v)!=normal(actual.get(k,''))]
                            answer=key[no]['key']
                            if len(answer)!=1 or answer[0] not in bank:continue
                            counts['shared_endings_checked']+=1
                            if diff or set(actual)!=set(bank) or normal(q.get('chosen_text',''))!=normal(bank[answer[0]]):
                                issues.append({'question':no,'issue':'shared endings differ','labels':diff,'printed_key':answer[0],'printed_ending':bank[answer[0]],'source_chosen_text':q.get('chosen_text')})
                if source.is_file():counts['sources']+=1
                if draft.is_file():counts['drafts']+=1
                proofs=STAGE/'逐篇内容复核'/f'{pid}.json'
                if proofs.is_file():counts['newly_reviewed']+=1
                counts['flagged_pages']+=bool(issues)
                result.append({'lesson':pid,'printed_test':paper['printed_test'],'question_count':len(key),'has_transcribed_questions':source.is_file(),'has_editable_notes':draft.is_file(),'content_reviewed_since_dec_5':proofs.is_file(),'findings':issues})
            if sorted(test_numbers)!=list(range(1,41)):
                raise ValueError(f'Unexpected question numbering in C{book}T{test}: {sorted(test_numbers)}')
    if len(result)!=96 or counts['questions']!=1280:
        raise ValueError(f'Unexpected book/printed answer coverage: {len(result)} and {counts}')
    return {'counts':dict(counts),'lessons':result}

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('output',type=Path)
    out=cli.parse_args().output
    data=audit()
    out.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
    print(json.dumps(data['counts'],ensure_ascii=False))
