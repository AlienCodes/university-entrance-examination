"""Audit the same final texts used in the books and in the video subtitles."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

EDITION = Path(__file__).resolve().parents[1] / '范文/双语修订'
sys.path.insert(0, str(EDITION.parents[2] / '学术阅读/tools'))
from study_editor import STR, invoke, obj

CHECK = """你是英汉双语审校。逐句检查英译中能否用于精读。以英文为唯一内容依据，上下文只用来消除歧义。
逐项对照施事与受事、主句和从句及修饰范围、转折/让步/因果、情态/否定、比较对象、数量单位和时间。可保留自然语序；
只报告会让学生学错的具体增译、漏译、错译。不要把合理同义或风格视为错误，不要揣测图表或添加原文没有的因果。
明确用布尔字段 faithful=true 表示原译忠实。忠实时无需给建议。有错时 english 照抄出错处英文片段，issue 写明确错因，fix 给完整、准确且自然的中文。"""
RECHECK = """作为第二位英汉校对，独立比较附带语境的原句与两个匿名译法。仅选唯一忠实的一个；两者同样准确选 both，两者均不够准确选 neither。
逐个核对施事、从句修饰、比较范围、数字、否定和语气，拒绝凭空增添的解释。简短说明决定性的词句。"""
FIELDS = obj({'faithful': {'type':'boolean'}, 'english': STR, 'issue': STR, 'fix': STR})
PICK = obj({'choice': {'type':'string','enum':['A','B','both','neither']}, 'reason': STR})

def compare(english, context, a, b, seed):
    pair = dict(english=english, context=context, A=a, B=b)
    try:
        return invoke(RECHECK + ' 理由用一句话，最多四十字。', pair, PICK, max_tokens=360, seed=seed)
    except ValueError as exc:
        if str(exc) != 'Incomplete editor response':
            raise
    # A long rationale may fill the response buffer. Ask for the verdict alone,
    # without changing the passages, the order or the four possible judgments.
    verdict = invoke(RECHECK.split('简短说明')[0] + ' 只输出选择。', pair,
                     obj({'choice': PICK['properties']['choice']}), max_tokens=100, seed=seed)
    return dict(choice=verdict['choice'], reason='复核逐项比较了同一原句的两种译法，判定为 ' + verdict['choice'])


def lessons(book):
    return json.loads((EDITION / '审校数据' / f'{book}.json').read_text())


def units(row):
    yield 'prompt', row['question'], row['question_zh']
    for i, group in enumerate(row['aligned'], 1):
        for j, (en, zh) in enumerate(group, 1):
            yield f'{i}.{j}', en, zh
    for i, example in enumerate(row['syntax'], 1):
        yield f'example-{i}', example['example'], example['zh']


def store(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
    tmp.replace(path)


def review(row, path):
    entries = list(units(row))
    receipt = json.loads(path.read_text()) if path.exists() else {}
    for n,(key,en,zh) in enumerate(entries):
        prior = receipt.get(key, {})
        if (prior.get('en'), prior.get('original')) == (en, zh) and prior.get('accepted'):
            continue
        context = [i[1] for i in entries[max(0,n-1):n+2]] if key[0].isdigit() else []
        data = dict(english=en, chinese=zh, context=context, topic=row['title'])
        for attempt in range(3):
            note = invoke(CHECK, data, FIELDS, max_tokens=600, seed=711+attempt)
            if note['faithful'] is True:
                item = dict(en=en, original=zh, final=zh, accepted=True)
                break
            quote, fix = note['english'].strip(), note['fix'].strip()
            if not quote or quote not in en or not fix or not note['issue'].strip():
                data['prior_problem']='错处必须能精确定位；没有具体错误就保留原译。'
                continue
            reverse = bool(hashlib.sha256(en.encode()).digest()[0]%2)
            a,b = (fix,zh) if reverse else (zh,fix)
            judge = compare(en,context,a,b,891+attempt)
            choice = judge['choice']
            if choice == 'neither':
                data['prior_problem']=judge['reason']
                continue
            final = zh if choice=='both' else {'A':a,'B':b}[choice]
            item = dict(en=en,original=zh,final=final,accepted=True,anchor=quote,
                        issue=note['issue'],comparison=judge['reason'])
            break
        else:
            # Resolve a formatting dispute by asking directly about the existing translation.
            plain = invoke('独立核对原句与译文。若内容忠实则准确为真，即使语序有差别。若确有错，给出准确完整译文及错因。',
                           dict(english=en,chinese=zh,context=context),
                           obj({'accurate':{'type':'boolean'},'translation':STR,'reason':STR}),seed=1651,max_tokens=450)
            if plain['accurate']:
                item=dict(en=en,original=zh,final=zh,accepted=True,comparison=plain['reason'])
            else:
                revised=plain['translation'].strip()
                judge=compare(en,context,zh,revised,1721)
                if not revised or judge['choice']=='neither':
                    raise ValueError(f"{row['id']} {key}: {plain['reason']} / {judge['reason']}")
                item=dict(en=en,original=zh,final=revised if judge['choice']=='B' else zh,accepted=True,
                          issue=plain['reason'],comparison=judge['reason'])
        receipt[key] = item
        store(path, receipt)
    assert set(receipt) == {u[0] for u in entries}


def apply(row, path):
    receipt = json.loads(path.read_text())
    entries = list(units(row))
    if set(receipt) != {k for k,_,_ in entries}:
        raise ValueError('不完整的复核记录 '+row['id'])
    for key,en,zh in entries:
        item=receipt[key]
        if not item.get('accepted') or item['en']!=en or zh not in (item['original'],item['final']) or not item['final'].strip():
            raise ValueError(f"{row['id']} {key}: 译文与当前定稿不符")
        if key=='prompt':
            row['question_zh']=item['final']
        elif key.startswith('example-'):
            row['syntax'][int(key.split('-')[1])-1]['zh']=item['final']
        else:
            i,j=map(int,key.split('.'))
            row['aligned'][i-1][j-1][1]=item['final']
    return row


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['audit','apply'])
    p.add_argument('subject')
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    if args.action=='audit':
        for row in lessons(int(args.subject)):
            review(row, args.folder/(row['id']+'.json'))
    else:
        for book in range(21,9,-1):
            rows=lessons(book)
            for row in rows:
                apply(row,args.folder/(row['id']+'.json'))
            store(EDITION/'审校数据'/f'{book}.json',rows)
        store_zh=EDITION/'题目中译.txt'
        store_zh.write_text(''.join(f"{r['id']}|{r['question_zh']}\n" for b in range(21,9,-1) for r in lessons(b)))
