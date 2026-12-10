"""Bind the 96 close readings to the reviewed manuscripts, original prompts and charts."""
import hashlib
import json
import os
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / '范文'
IDS = [f'{book}-{test}-{task}' for book in range(21, 9, -1)
       for test in (range(5, 9) if book == 12 else range(1, 5)) for task in (1, 2)]
POS = set('n. v. adj. adv. prep. conj. pron. num. det. phr. abbr. 搭配 短语'.split())
RULES = {
    1: ('Summarise the information by selecting and reporting the main features, and make comparisons where relevant.',
        '选取并概述主要特征，在适当之处作比较。', 20, 150),
    2: ('Give reasons for your answer and include any relevant examples from your own knowledge or experience.',
        '说明理由，并结合自己的知识或经历举出相关例子。', 40, 250),
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(value, detail):
    if not value:
        raise ValueError(detail)


def lexicon_spans(part):
    offset = 0
    results = []
    for term, pos, meaning in part['words']:
        require(term and term == term.strip() and pos in POS and chinese(meaning), (term, pos, meaning))
        pattern = re.compile(r'(?<![A-Za-z])' + re.escape(term) + r'(?![A-Za-z])', re.IGNORECASE)
        found = pattern.search(part['en'], offset)
        require(found, f'{term!r} does not match the printed English in order: {part["en"]}')
        start, offset = found.span()
        results.append((start, offset, term, pos, meaning))
    return results


def chinese(text):
    return isinstance(text, str) and text == text.strip() and re.search(r'[\u3400-\u9fff]', text) and not re.search(r'待翻译|待补充|待复核|TODO|PLACEHOLDER', text, re.I)


def sources():
    questions = {f"{m['book']}-{m['test']}-{m['task']}": m for m in read(SOURCE/'双语修订/原题索引.json')}
    rows = {m['id']: m for book in range(21, 9, -1) for m in read(SOURCE/f'逐篇精评/评阅记录/{book}.json')}
    charts = read(SOURCE/'彩色题图/题号与原题复核.json')['charts']
    require(set(questions) == set(rows) == set(IDS) and len(charts) == 48, 'Index must cover all 96 prompts and 48 charts')
    for key in IDS:
        row, q = rows[key], questions[key]
        require(all(row[k] == q[k] for k in ('book', 'test', 'task', 'title', 'question')), key + ' prompt identity')
        require(sha('\n\n'.join(row['en']).encode()) == row['sha256'], key + ' English hash')
        if row['task'] == 1:
            ref = key.rsplit('-', 1)[0]
            c = charts[ref]
            paths = list((SOURCE/'彩色题图').glob('*/' + ref + '.svg'))
            require(len(paths) == 1 and not c['open_findings'] and c['question'] == row['question'] and
                    (c['book'], c['test'], c['task']) == (row['book'], row['test'], 1) and
                    sha(paths[0].read_bytes()) == c['approved_svg_sha256'] == row['chart_sha256'], key + ' chart mismatch')
            row['chart'] = paths[0]
    return rows


def check_lesson(key, row, *, signed=True):
    path = HERE/'逐句稿'/f'{key}.json'
    data = read(path)
    require(data['id'] == key and data['sha256'] == row['sha256'] and chinese(data['question_zh']), key + ' identity/translation')
    got = [' '.join(s['en'] for s in group) for group in data['paragraphs']]
    require(got == row['en'], 'Paragraph or sentence changed')
    counts = {'sentences': 0, 'parts': 0, 'entries': 0}
    for group in data['paragraphs']:
        for s in group:
            counts['sentences'] += 1
            require(s['parts'] and ' '.join(p['en'] for p in s['parts']) == s['en'], 'Split changed printed sentence: ' + s['en'])
            for part in s['parts']:
                require(part['en'] == part['en'].strip() and chinese(part['zh']), 'Missing subtitle: ' + part['en'])
                require(1 <= len(part['words']) <= 4, 'Empty or crowded vocabulary panel: ' + part['en'])
                counts['parts'] += 1
                counts['entries'] += len(lexicon_spans(part))
    fingerprint = sha(path.read_bytes())
    if signed:
        review = read(HERE/'译词复核'/f'{key}.json')
        group = 21 - 2 * ((21 - row['book']) // 2)
        owner = f'{group}-{group-1}'
        clean = lambda name: re.sub('[–—−]', '-', name.strip())
        other = group+2 if group<21 else 11
        require(clean(review['primary']) == owner and clean(review['cross']) == f'{other}-{other-1}' and
                review['id'] == key and review['reviewed_sha256'] == fingerprint and review['unresolved'] == [] and
                len(set(review['checked'])) >= 2 and all(review[k] == n for k, n in counts.items()), 'Independent review is absent or stale')
    return data, dict(id=key, reviewed_sha256=fingerprint, english_sha256=row['sha256'], **counts)


def verify():
    rows = sources()
    for folder in ['逐句稿', '译词复核']:
        require({p.stem for p in (HERE/folder).glob('*.json')} == set(IDS), f'{folder} needs exactly 96 lessons')
    proofs = []
    for key in IDS:
        try:
            _, proof = check_lesson(key, rows[key])
        except Exception as why:
            raise ValueError(f'{key}: {why}') from why
        proofs.append(proof)
    return rows, proofs


def publication_manifest(proofs):
    return {
        'lessons':len(proofs), 'narrator':'Aiden',
        'render_sha256':sha(''.join(sha((HERE/f).read_bytes()) for f in
                                    ('edition.py','film.py','word_cuts.py','package.py','release.py')).encode()),
        'sentences':sum(p['sentences'] for p in proofs), 'screens':sum(p['parts'] for p in proofs),
        'glosses':sum(p['entries'] for p in proofs),
        'scripts_sha256':sha(''.join(p['reviewed_sha256'] for p in proofs).encode()),
        'reviews_sha256':sha(''.join(sha((HERE/'译词复核'/f'{key}.json').read_bytes()) for key in IDS).encode()),
    }


if __name__ == '__main__':
    _, result = verify()
    lock = HERE.parents[3]/'.github/ielts-writing-v5-build.json'
    if lock.exists():
        require(read(lock) == publication_manifest(result),'Batch request belongs to a different bilingual edition')
    print(f"{len(result)} lessons, " + ', '.join(f'{sum(p[x] for p in result)} {x}' for x in ('sentences', 'parts', 'entries')))
    if out := os.environ.get('GITHUB_OUTPUT'):
        with open(out, 'a', encoding='utf-8') as handle:
            handle.write('lessons=' + json.dumps(IDS, separators=(',', ':')) + '\n')
