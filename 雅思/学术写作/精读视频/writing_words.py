"""Select and review exact English spans against each complete bilingual sentence."""
import argparse
import json
from pathlib import Path
import re

from translations import apply, compare, invoke, lessons, obj, store, STR

ROOT = Path(__file__).resolve().parent
WORDS = ROOT / '逐句词汇'
REVIEWS = ROOT / '译文复核'
POS = ['n.', 'v.', 'adj.', 'adv.', 'prep.', 'conj.', 'pron.', 'num.', '搭配']
ITEM = obj({'term': STR, 'pos': {'type': 'string', 'enum': POS}, 'meaning': STR})
CHECK = obj({'words_correct': {'type': 'boolean'}, 'word_error': STR,
             'translation_correct': {'type': 'boolean'}, 'translation_error': STR, 'revised_sentence': STR})
DRAFT = """为中国雅思考生制作逐句精读视频的右栏词条。结合题目、前后文和本句全文，只选本句中最值得学的学术词、主题词、
熟词生义、比较和限制表达及完整搭配。通常选2至5项，短句可少。term 逐字复制本句中连续且不重叠的实际英文词形或短语，
保留短语中间的副词和限定词，不跨标点硬拼，不选整句，不选孤立的冠词或代词凑数。按英文出现顺序。meaning 用约2至12个汉字写出当前句义，最长18个字符。直接写释义，不附括注或解释，
搭配作为整体来译。不要抄整句翻译、罗列词典义或讲文章结构；不要混淆数量与比例、增加到与增加了、经济部门与公司、
可能与必然。词性指本处实际用法，搭配可用“搭配”。右栏要让只看这一句的人能理解。"""
REVIEW = """独立核对这一屏。先用英语和上下文判断各词在此处的词性、搭配、搭配对象与准确的中文义，
检查是否有意义偏差、词条截断、套用其他义项、遗漏本句关键难词。再逐分句审查给出的整句中译，逐项对照主体、宾语、
否定、情态、条件、比较基准、数字单位和程度，核查短语修饰的对象；不要凭文章题意增译。允许自然汉语语序。
两项分别给布尔值。准确时对应错误说明及修订原句留空。同义可通、语序或风格偏好不算错误。
如果有实质错译，请指出确切的英语依据并写完整修订译句。如果词条有错，指明哪一条以及应如何改。"""
TRIVIAL = set('a an the and of in at this that is are was were it to be for with as i'.split())


def sentences(row):
    for i, group in enumerate(row['aligned'], 1):
        for j, (en, zh) in enumerate(group, 1):
            yield f'{i}.{j}', en, zh


def spans(en, entries):
    if not 1 <= len(entries) <= 6:
        raise ValueError('每句需要1至6个可读的词条')
    found = []
    for entry in entries:
        term, pos, gloss = (entry[k].strip() for k in ('term', 'pos', 'meaning'))
        if (not term or term.casefold() in TRIVIAL or len(term.split()) > 9 or not re.search('[a-z]', term, re.I)
                or pos not in POS or not re.search(r'[\u3400-\u9fff]', gloss) or len(gloss) > 38
                or '\n' in gloss or term.rstrip('.!?') == en.rstrip('.!?')):
            raise ValueError(f'检查词形、词性及简明语境义：{entry}')
        match = re.search(r"(?<!\w)(?<!\w['’])" + re.escape(term) + r"(?!\w|['’]\w)", en, re.I)
        if not match:
            raise ValueError('原句中找不到完整词条：' + term)
        found.append((match.start(), match.end(), dict(term=match[0], pos=pos, meaning=gloss)))
    found.sort(key=lambda hit: hit[0])
    if any(left[1] > right[0] for left, right in zip(found, found[1:])):
        raise ValueError('词条重复或重叠：' + str([e['term'] for _, _, e in found]))
    return found


def draft_entries(en, candidates):
    # Nested candidates describe the same span. Review the longest expression
    # in context, then match its exact boundaries again before publication.
    hits = []
    for entry in candidates:
        term = entry['term']
        percent = re.fullmatch(r'(\d+(?:\.\d+)?) per cent', term, re.I)
        if percent and entry['meaning'].strip() in (percent[1]+'%', percent[1]+'％'):
            # A bare number repeats the prompt and offers no vocabulary gloss.
            continue
        hits.extend(spans(en, [entry]))
    chosen = []
    for start,end,entry in sorted(hits, key=lambda hit: (hit[0]-hit[1],hit[0])):
        if all(end <= other_start or start >= other_end for other_start,other_end,_ in chosen):
            chosen.append((start,end,entry))
    if not chosen:
        raise ValueError('请选择带有明确中文语境义的内容词或完整搭配')
    return [entry for _,_,entry in sorted(chosen)]


def panel_schema(en):
    # Constrain generation to continuous English surface forms. This also keeps an
    # intervening adverb, negation or modifier from silently disappearing.
    tokens = list(re.finditer(r"\d+(?:[.,]\d+)+|[^\W_]+(?:[’'-][^\W_]+)*", en))
    choices = []
    for i, token in enumerate(tokens):
        for j in range(i, min(len(tokens), i+8)):
            if j>i and en[tokens[j-1].end():tokens[j].start()].strip():
                break
            term = en[token.start():tokens[j].end()]
            if (term.casefold() not in TRIVIAL and re.search('[A-Za-z]',term)
                    and term.rstrip('.!?') != en.rstrip('.!?')):
                choices.append(term)
    if not choices:
        raise ValueError('No contextual word or phrase in '+en)
    fields = dict(ITEM['properties'], term={'type':'string','enum':list(dict.fromkeys(choices))},
                  meaning={'type':'string','minLength':1,'maxLength':18})
    return obj({'entries': {'type':'array','items':obj(fields),'minItems':1,'maxItems':5}})


def validate(en, zh, item):
    if item['en'] != en or zh not in (item['zh'], item['source_zh']):
        raise ValueError('词条对应的英汉原句已改动')
    if not item['zh'].strip() or (item['source_zh'] != item['zh'] and not item['translation_note'].strip()):
        raise ValueError('中译不完整或缺少具体修订依据')
    if not re.search(r'[\u3400-\u9fff]', item['zh']):
        raise ValueError('整句中译缺失')
    found = spans(en, item['entries'])
    if [e for _, _, e in found] != item['entries']:
        raise ValueError('词条顺序、大小写或文字与原句不符')
    return found


def load_words(row, path):
    data = json.loads(path.read_text())
    units = list(sentences(row))
    if set(data) != {key for key, _, _ in units}:
        raise ValueError(row['id'] + ' 缺少逐句词汇')
    for key, en, zh in units:
        validate(en, zh, data[key])
    return data


def prepare(row, destination):
    units = list(sentences(row))
    prior = json.loads(destination.read_text()) if destination.exists() else {}
    corrections = json.loads((ROOT/'退回句校订.json').read_text()).get(row['id'], {})
    if corrections:
        for key, en, zh in units:
            if key in corrections:
                validate(en, zh, corrections[key])
        if not set(corrections) <= {key for key, _, _ in units}:
            raise ValueError(row['id'] + ' 校订记录与正文不符')
        prior.update(corrections)
        store(destination, prior)
    for n, (key, en, original) in enumerate(units):
        if key in prior:
            validate(en, original, prior[key])
            continue
        context = [e for _, e, _ in units[max(0,n-1):n+2]]
        payload = dict(topic=row['title'], context=context, english=en, chinese=original)
        schema = panel_schema(en)
        draft_input = dict(topic=row['title'], english=en, chinese=original)
        feedback = ''
        for attempt in range(5):
            try:
                draft = invoke(DRAFT, dict(draft_input, prior_issue=feedback), schema, max_tokens=700, seed=781+n+attempt)
                entries = draft_entries(en, draft['entries'])
                audit = invoke(REVIEW, dict(payload, entries=entries), CHECK, max_tokens=730, seed=1021+n+attempt)
                if not audit['words_correct']:
                    raise ValueError(audit['word_error'] or '重新核对每条词义')
                final, note = original, ''
                if not audit['translation_correct']:
                    candidate, reason = audit['revised_sentence'].strip(), audit['translation_error'].strip()
                    if not reason or not candidate or not re.search(r'[\u3400-\u9fff]', candidate):
                        raise ValueError('需要给出确切错因和完整中文候选译句')
                    a, b = (original, candidate) if n % 2 else (candidate, original)
                    judge = compare(en, context, a, b, 1371+n+attempt)
                    if judge['choice'] == 'neither':
                        raise ValueError('两种中译均退回：' + judge['reason'])
                    if judge['choice'] in ('A', 'B') and {'A':a, 'B':b}[judge['choice']] != original:
                        final, note = candidate, reason
                item = dict(en=en, source_zh=original, zh=final, translation_note=note, entries=entries)
                validate(en, original, item)
                break
            except ValueError as exc:
                feedback = str(exc)
                print(f"{row['id']} {key}: {feedback}", flush=True)
        else:
            raise ValueError(f"{row['id']} {key}: {feedback}")
        prior[key] = item
        store(destination, prior)
    return load_words(row, destination)


def sync_review(row, data, path):
    receipt = json.loads(path.read_text())
    changed = False
    for key, en, original in sentences(row):
        part = data[key]
        validate(en, original, part)
        audit = receipt[key]
        if audit['en'] != en or audit['final'] not in (part['source_zh'], part['zh']):
            raise ValueError('The stored translation no longer matches this review')
        if audit['final'] != part['zh']:
            audit.update(final=part['zh'], vocabulary_edition_review=part['translation_note'])
            changed = True
    if changed:
        store(path, receipt)
    return changed


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode', choices=('prepare','check'))
    parser.add_argument('key')
    parser.add_argument('file', type=Path)
    args=parser.parse_args()
    row=next(r for r in lessons(int(args.key.split('-')[0])) if r['id']==args.key)
    apply(row, REVIEWS/(args.key+'.json'))
    (prepare if args.mode=='prepare' else load_words)(row,args.file)
