"""Bind the two essay readings to the paper edition and exact English submitted for publication."""
import hashlib
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parent
IDS = [f'{b}-{t}-{k}' for b in range(9, 0, -1) for t in range(1, 5) for k in (1,2)]
RUBRIC = json.loads((ROOT/'评分依据.json').read_text())
SOURCES = json.loads((ROOT/'原卷依据.json').read_text())
PAGES = json.loads((ROOT/'题号与页码.json').read_text())
BASELINE = json.loads((ROOT/'上版公开核查索引.json').read_text())
WORDS = re.compile(r"[A-Za-z0-9]+(?:[’'\-‑.,][A-Za-z0-9]+)*")


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def answer_text(row):
    return '\n\n'.join(' '.join(sentence['en'] for sentence in group) for group in row['paragraphs'])


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def norm(text):
    return ' '.join(unicodedata.normalize('NFKC', text).split())


def quote_position(row, quote):
    needle = norm(quote)
    for i, group in enumerate(row['paragraphs'], 1):
        for j, sentence in enumerate(group, 1):
            if needle in norm(sentence['en']):
                return f'第{i}段第{j}句'
        if needle in norm(' '.join(s['en'] for s in group)):
            return f'第{i}段'
    raise ValueError((row['id'], 'quote outside its English passage', quote))


def review(key, *, need_peer=True):
    row = load(ROOT/'范文'/f'{key}.json')
    book, test, task = map(int, key.split('-'))
    require(key in IDS and row['id']==key, (key,'paper ID'))
    for name in ('title_zh','prompt_en','prompt_zh'):
        require(isinstance(row[name],str) and row[name].strip(),(key,name))
    require(row['pdf_pages'] and all(isinstance(n,int) and 0<n<190 for n in row['pdf_pages']), (key,'physical page'))
    require(PAGES[key] in row['pdf_pages'],(key,'different physical page than the paper index',row['pdf_pages'],PAGES[key]))
    g = row['paragraphs']
    require(len(g)>=2 and all(p for p in g) and all(s.get('en','').strip() and s.get('zh','').strip() for p in g for s in p), (key,'sentence pairs'))
    require(all(re.search(r'[\u3400-\u9fff]',s['zh']) for p in g for s in p), (key,'missing Chinese'))
    require(len(row['checks'])>=4 and len(set(row['checks']))==len(row['checks']),(key,'primary evidence'))
    en = answer_text(row)
    word_count = len(WORDS.findall(en))
    require(word_count >= (150 if task==1 else 250), (key,'under minimum',word_count))
    criteria = ['TA' if task==1 else 'TR','CC','LR','GRA']
    def marks(values):
        require(isinstance(values,list) and len(values)==4,(key,'criterion count'))
        for code, v in zip(criteria, values, strict=True):
            require(isinstance(v.get('band'),(int,float)) and 0<=v['band']<=9 and v.get('quote','').strip() and v.get('why','').strip(),(key,code,'incomplete assessment'))
            quote_position(row,v['quote'])
    marks(row['primary'])
    peer = None
    if need_peer:
        peer = load(ROOT/'复核'/f'{key}.json')
        require(peer['id']==key and peer['manuscript_sha256']==digest(en),(key,'peer reviewed a different revision'))
        marks(peer['criteria'])
        require(len(peer['fact_checks'])>=4 and len(set(peer['fact_checks']))==len(peer['fact_checks']) and isinstance(peer['changes'],list) and isinstance(peer['unresolved'],list),(key,'independent review'))
    return row, peer, word_count


def verify_reassessment(row, peer):
    key = row['id']
    evidence = peer['reassessment']
    original = BASELINE['essays'][key]
    require(evidence['base_english_sha256'] == original, (key, 'wrong public starting text'))
    before = evidence['before']
    final = evidence['after']
    trial = evidence.get('intermediate')
    rounds = [before, final]
    if trial:
        require(digest(trial['english']) == trial['sha256'] and trial['excerpt'] in trial['english']
                and trial['note'].strip(), (key,'intermediate assessment needs the actual text and evidence'))
        rounds.append(trial['bands'])
    for scores in rounds:
        require(len(scores) == 4 and all(type(n) is int and 1 <= n <= 9 for n in scores),
                (key, 'four whole-band criterion judgements required'))
    require(final == [v['band'] for v in peer['criteria']], (key, 'scores in report differ'))
    require(evidence['note'].strip() and evidence['excerpts'], (key, 'missing comparison evidence'))
    for excerpt in evidence['excerpts']:
        quote_position(row, excerpt)
    # Reverse the edits against the previous public release, independently of the marks.
    groups = [[s['en'] for s in g] for g in row['paragraphs']]
    positions = []
    for change in evidence['changes']:
        i, j = change['final_position']
        lines = change['after_en']
        require(type(i) is int and type(j) is int and 0 <= i < len(groups) and 0 <= j < len(groups[i]),
                (key, 'invalid revised-sentence address'))
        require(lines and groups[i][j:j+len(lines)] == lines, (key, 'edited sentence differs', i, j))
        translations=[s['zh'] for s in row['paragraphs'][i][j:j+len(lines)]]
        require(change['before_zh'].strip() and change['after_zh']==translations,
                (key, 'revised translation differs from the bilingual manuscript', i, j))
        require(change['before_en'].strip() and lines != [change['before_en']], (key, 'empty edit'))
        require(change['reason'].strip(), (key, 'missing reason for edit', i, j))
        positions.append((i, j, lines, change['before_en']))
    require([(i,j) for i,j,_,_ in positions] == sorted({(i,j) for i,j,_,_ in positions}), (key,'edit order'))
    require((not positions and evidence['example'] is None) or
            (positions and type(evidence['example']) is int and 0 <= evidence['example'] < len(positions)),
            (key,'report comparison does not select a recorded edit'))
    for i,j,lines,old in reversed(positions):
        groups[i][j:j+len(lines)] = [old]
    previous = '\n\n'.join(' '.join(g) for g in groups)
    require(digest(previous) == original, (key, 'edits do not explain the difference from the previous edition'))
    return evidence


def inventory(keys, *, complete=True):
    proof = []
    for key in keys:
        r,p,w=review(key)
        peer_bands=[v['band'] for v in p['criteria']]
        assessment = verify_reassessment(r, p)
        if complete:
            require(not p['unresolved'], (key,'pending editorial work',p['unresolved']))
        sentences=sum(map(len,r['paragraphs']))
        book=str(int(key.split('-')[0]))
        proof.append(dict(id=key,title=r['title_zh'],paper_sha256=SOURCES['books'][book]['sha256'],pdf_pages=r['pdf_pages'],
                          manuscript_sha256=digest(answer_text(r)),bilingual_file_sha256=hashlib.sha256((ROOT/'范文'/f'{key}.json').read_bytes()).hexdigest(),
                          independent_file_sha256=hashlib.sha256((ROOT/'复核'/f'{key}.json').read_bytes()).hexdigest(),
                          sentences=sentences,words=w,previous_edition_reassessed_bands=assessment['before'],current_bands=peer_bands,
                          reassessment=assessment))
    require(len({r['manuscript_sha256'] for r in proof})==len(proof),'duplicate essays')
    return proof
