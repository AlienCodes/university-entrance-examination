"""Bind the 96 close readings to the reviewed manuscripts, original prompts and charts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SOURCE = HERE.parents[1] / '范文'
EDITION = 'enriched-panels-v6'
ART = HERE / '片尾照片'
LOCK = ROOT / '.github/ielts-writing-v6-build.json'
IDS = [f'{book}-{test}-{task}' for book in range(21, 9, -1)
       for test in (range(5, 9) if book == 12 else range(1, 5)) for task in (1, 2)]
POS = set('n. v. adj. adv. prep. conj. pron. num. det. phr. abbr. 搭配 短语'.split())
RULES = {
    1: ('Summarise the information by selecting and reporting the main features, and make comparisons where relevant.',
        '概述所给信息，选取并说明主要特征，并在适当之处作比较。', 20, 150),
    2: ('Give reasons for your answer and include any relevant examples from your own knowledge or experience.',
        '说明你的回答有何依据，并结合自己的知识或经历举出相关例子。', 40, 250),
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


def evidence_terms(text):
    """Usable names, figures, English terms and Chinese phrases from the actual lesson."""
    english = set(re.findall(r'[a-z]{4,}|\d+', text.casefold()))
    english.difference_update('from with that this they your each have were also than these those their which show shows some below should opinion extent think discuss both give reason views people other what agree disagree'.split())
    chinese_phrases = {run[i:i+3] for run in re.findall(r'[\u3400-\u9fff]+', text) for i in range(len(run)-2)}
    return english | chinese_phrases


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
                require(part['words'], 'Missing vocabulary panel: ' + part['en'])
                counts['parts'] += 1
                counts['entries'] += len(lexicon_spans(part))
    fingerprint = sha(path.read_bytes())
    question_hash = sha(row['question'].encode())
    translation_hash = sha(data['question_zh'].encode())
    if signed:
        review = read(HERE/'译词复核'/f'{key}.json')
        group = 21 - 2 * ((21 - row['book']) // 2)
        owner = f'{group}-{group-1}'
        clean = lambda name: re.sub('[–—−]', '-', name.strip())
        other = group+2 if group<21 else 11
        require(clean(review['primary']) == owner and clean(review['cross']) == f'{other}-{other-1}' and
                review['id'] == key and review['reviewed_sha256'] == fingerprint and review['unresolved'] == [] and
                len(set(review['checked'])) >= 2 and all(review[k] == n for k, n in counts.items()), 'Independent review is absent or stale')
        require(review.get('edition') == EDITION and review.get('question_sha256') == question_hash and
                review.get('question_zh_sha256') == translation_hash, key + ' original or translated prompt was not signed for v6')
        panels = [p for group in data['paragraphs'] for sentence in group for p in sentence['parts']]
        context = ' '.join(text for p in panels for text in (p['en'], p['zh'], *(w[2] for w in p['words'])))
        for field, source in [('prompt_check', row['question'] + ' ' + data['question_zh']), ('panel_check', context)]:
            note = review.get(field)
            require(chinese(note) and evidence_terms(note) & evidence_terms(source),
                    f'{key} {field} must identify evidence in this lesson')
        require(review['prompt_check'] != review['panel_check'], key + ' checks must address the prompt and the panels individually')
    return data, dict(id=key, edition=EDITION, reviewed_sha256=fingerprint, english_sha256=row['sha256'],
                      question_sha256=question_hash, question_zh_sha256=translation_hash, **counts)


def verify():
    rows = sources()
    for folder in ['逐句稿', '译词复核']:
        require({p.stem for p in (HERE/folder).glob('*.json')} == set(IDS), f'{folder} needs exactly 96 lessons')
    proofs = []
    comments = {'prompt_check': set(), 'panel_check': set()}
    for key in IDS:
        try:
            _, proof = check_lesson(key, rows[key])
            review = read(HERE/'译词复核'/f'{key}.json')
            for field, seen in comments.items():
                require(review[field] not in seen, f'{field} repeats another lesson’s review')
                seen.add(review[field])
        except Exception as why:
            raise ValueError(f'{key}: {why}') from why
        proofs.append(proof)
    return rows, proofs


def file_fingerprint(paths):
    digest = hashlib.sha256()
    for path in sorted(set(paths)):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b'\0')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def publication_manifest(proofs):
    from chart_page import geometry_options
    from ending import verified_art
    require([p['id'] for p in proofs] == IDS and all(p['edition'] == EDITION for p in proofs),
            'A production request must cover all 96 reviewed v6 lessons')
    rows = sources()
    chart_ids = {k for k in IDS if rows[k]['task'] == 1}
    require(set(read(HERE/'chart_geometry.json')['charts']) == chart_ids, 'Incomplete chart geometry certificates')
    artworks = []
    original_photos, final_photos = set(), set()
    for key in IDS:
        if rows[key]['task'] == 2:
            photo = verified_art(rows[key])
            original_photos.add(photo['original_sha256'])
            final_photos.add(photo['sha256'])
            artworks.extend((ART/f'{key}.webp', ART/f'{key}.json'))
        else:
            geometry_options(rows[key])
    require(len(original_photos) == len(final_photos) == 48,
            'Each Task 2 lesson needs a distinct source photograph and a distinct final image')
    require(set(ART.glob('*.webp')) | set(ART.glob('*.json')) == set(artworks),
            'Expected one credited closing photograph for each of the 48 Task 2 lessons')
    renderer = [HERE/f for f in ('edition.py', 'film.py', 'ending.py', 'chart_page.py', 'chart_geometry.json',
                                  'word_cuts.py', 'package.py', 'release.py', 'recovery.py')]
    renderer.extend([HERE.parent/'writing_video.py', ROOT/'专八/tools/make_video.py', ROOT/'专八/tools/字号.json',
                     ROOT/'专八/tools/人名.json', ROOT/'中考/tools/画面核查/zh_bind.py', ROOT/'中考/tools/画面核查/分词补充.txt',
                     ROOT/'中考/tools/画面核查/layoutcheck.py',
                     ROOT/'tools/video/themes/themes.py', ROOT/'tools/video/themes/themes.json'])
    for filename in ('1_晴空校园.css', '2_手账笔记本.css'):
        renderer.extend([ROOT/'tools/video/themes/css'/filename, ROOT/'专八/tools/样式'/filename])
    for folder in ('四级/tools/fonts', '专八/tools/fonts', 'tools/video/themes/fonts'):
        fonts = list((ROOT/folder).rglob('*.css')) + list((ROOT/folder).rglob('*.woff2'))
        require(any(p.suffix == '.woff2' for p in fonts), 'Missing render fonts in ' + folder)
        renderer.extend(fonts)
    return {
        'edition': EDITION, 'lessons':len(proofs), 'narrator':'Aiden',
        'render_sha256':file_fingerprint(renderer),
        'narration_sha256':file_fingerprint([HERE.parent/'writing_video.py', ROOT/'雅思/学术阅读/声音试听/sample.py',
            *(ROOT/'雅思/学术阅读/tools'/f for f in ('aiden_profile.py', 'audio_lesson.py', 'aiden_encoded_audio.py',
              'aiden_boundaries.py', 'aiden_word_review.py', 'aiden_audio.py', 'aiden-model-lock.json'))]),
        'ending_art_sha256':file_fingerprint(artworks),
        'charts_sha256':file_fingerprint(row['chart'] for row in rows.values() if row['task'] == 1),
        'sentences':sum(p['sentences'] for p in proofs), 'screens':sum(p['parts'] for p in proofs),
        'glosses':sum(p['entries'] for p in proofs),
        'scripts_sha256':sha(''.join(p['reviewed_sha256'] for p in proofs).encode()),
        'reviews_sha256':sha(''.join(sha((HERE/'译词复核'/f'{key}.json').read_bytes()) for key in IDS).encode()),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--require-lock', action='store_true', help='require the approved production build request')
    args = parser.parse_args()
    _, result = verify()
    if args.require_lock or LOCK.exists():
        require(LOCK.is_file() and read(LOCK) == publication_manifest(result),
                'Missing v6 build request or request belongs to another edition')
    print(f"{len(result)} lessons, " + ', '.join(f'{sum(p[x] for p in result)} {x}' for x in ('sentences', 'parts', 'entries')))
    if out := os.environ.get('GITHUB_OUTPUT'):
        with open(out, 'a', encoding='utf-8') as handle:
            handle.write('lessons=' + json.dumps(IDS, separators=(',', ':')) + '\n')
