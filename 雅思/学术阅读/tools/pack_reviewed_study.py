"""Verify the printed question key and finished PDFs before publishing reading handouts."""
import argparse
import hashlib
import json
import re
import shutil
import unicodedata
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile

from build_study_pack import inspect_guides
from check_study_notes import audit
from study_shared_choices import audit as shared_choices

PROJECT = Path(__file__).resolve().parents[1]
PACK = PROJECT / '配套讲义'
STAGE = PACK / '13-6'
SLIDES = '视频逐屏讲义.pdf'
GUIDES = ('逐题解析.pdf', '长难句与写作句式.pdf')
FILE_NAMES = (SLIDES, *GUIDES)


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def spelling(text):
    text = unicodedata.normalize('NFKC', text).casefold().replace('’', "'").replace('&', ' and ')
    return ' '.join(text.split())


def accepted_answers(entry):
    # A slash outside parentheses separates complete answers. Inside parentheses it
    # gives choices for an optional word or fragment, e.g. (the/only) rich, mosquito(e)s.
    forms = set()
    for alternative in re.split(r'/(?![^()]*\))', entry):
        optional = re.search(r'\(([^()]*)\)', alternative)
        if optional:
            for value in ['', *optional[1].split('/')]:
                expanded = alternative[:optional.start()] + value + alternative[optional.end():]
                forms.update(accepted_answers(expanded))
        else:
            forms.add(spelling(alternative))
    return forms


def verify_answers(source, paper):
    official = {tuple(q['numbers']): q['key'] for q in paper['official_answers']}
    rows = source['questions']
    if len(rows) != len(official) or set(official) != {tuple(q['numbers']) for q in rows}:
        raise ValueError(f"{source['lesson']}: missing or duplicate question group")
    for question in rows:
        printed = official[tuple(question['numbers'])]
        expected = [accepted_answers(entry) for entry in printed]
        answers = [spelling(value) for value in question['answer'].split('、')]
        if len(answers) != len(expected) or any(value not in choices for value, choices in zip(answers, expected)):
            raise ValueError(f"{source['lesson']} {question['numbers']}: {answers} disagrees with {printed}")
        variants = question.get('accepted_variants')
        if variants and len(printed) == 1 and not accepted_answers(variants) <= expected[0]:
            raise ValueError(f"{source['lesson']} {question['numbers']}: unsupported alternate answer {variants}")


def verify_manuscript(pid):
    source_file = PACK / '题目与证据' / f'{pid}.json'
    note_file = PACK / '教学讲解' / f'{pid}.json'
    source, notes = read(source_file), read(note_file)
    if pid != source['lesson'] or pid != notes['lesson']:
        raise ValueError(f'{pid}: wrong manuscript')
    verify_answers(source, read(STAGE / '逐题纸本' / f'{pid}.json'))
    counts, warnings = audit(note_file.parent, [pid])
    if warnings:
        raise ValueError((pid, warnings))
    movie = read(PROJECT / '审校/Aiden/13-6/篇目' / pid / '插图成片核验.json')
    return source, notes, movie, counts


def verify_previous(baseline, arc, pid):
    source, notes, movie, _ = verify_manuscript(pid)
    receipt = STAGE / '版式核验' / f'{pid}-定稿.json'
    proof = read(receipt) if receipt.is_file() else {}
    known = proof.get('files') or proof.get('printed_files') or {}
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        for name in GUIDES:
            path = folder / name
            path.write_bytes(baseline.read(f'{arc}/{name}'))
            if name in known and sha(path) != known[name]['sha256']:
                raise ValueError(f'{pid}: original release and print receipt differ for {name}')
        inspect_guides(folder, source, notes, movie)


def write_archive(path, folders, replacements, baseline):
    with ZipFile(path, 'w', compression=ZIP_STORED) as archive:
        for folder in sorted(folders):
            for name in FILE_NAMES:
                member = f'{folder}/{name}'
                if name in GUIDES and folder in replacements:
                    archive.write(replacements[folder] / name, member)
                else:
                    with baseline.open(member) as src, archive.open(member, 'w') as dst:
                        shutil.copyfileobj(src, dst)
    with ZipFile(path) as archive:
        if len(archive.namelist()) != len(folders) * 3 or archive.testzip() is not None:
            raise ValueError(f'Damaged or incomplete ZIP: {path}')


def main(old_path, output):
    output.mkdir(parents=True, exist_ok=True)
    inventory = shared_choices()
    if any(row['findings'] for row in inventory['lessons']):
        raise ValueError('A shared printed answer bank needs editorial review.')
    reviewed, replacements = [], {}
    with ZipFile(old_path) as baseline:
        members = {name for name in baseline.namelist() if name.endswith('.pdf')}
        folders = {str(PurePosixPath(name).parent) for name in members}
        if len(members) != 130 or len(folders) != 96:
            raise ValueError('The original 13–6 release has changed.')
        by_title = {PurePosixPath(arc).name: arc for arc in folders}
        for receipt in sorted((STAGE / '逐篇内容复核').glob('*.json')):
            pid, proof = receipt.stem, read(receipt)
            source, notes, movie, counts = verify_manuscript(pid)
            if (sha(PACK / '题目与证据' / f'{pid}.json') != proof['source_sha256']
                    or sha(PACK / '教学讲解' / f'{pid}.json') != proof['notes_sha256']
                    or counts != proof['counts']):
                raise ValueError(f'{pid}: manuscript changed after review')
            title = source['display_title']
            folder, arc = STAGE / '已排版' / title, by_title[title]
            if list(inspect_guides(folder, source, notes, movie)) != proof['pages']:
                raise ValueError(f'{pid}: printed content differs')
            hashes = {name: sha(folder / name) for name in GUIDES}
            with baseline.open(f'{arc}/{SLIDES}') as material:
                hashes[SLIDES] = hashlib.file_digest(material, 'sha256').hexdigest()
            if hashes != proof['files']:
                raise ValueError(f'{pid}: PDF checksum mismatch')
            reviewed.append(pid)
            replacements[arc] = folder
        bundle = output / 'reviewed-reading-handouts.zip'
        write_archive(bundle, replacements, replacements, baseline)
        complete = {arc for arc in folders if all(f'{arc}/{name}' in members for name in FILE_NAMES)} | replacements.keys()
        books = {}
        for book in range(13, 5, -1):
            in_book = {arc for title, arc in by_title.items() if title.startswith(f'{book}-')}
            if len(in_book) != 12:
                raise ValueError(f'Book {book}: missing or duplicate passage folders')
            if in_book <= complete:
                for arc in sorted(in_book - replacements.keys()):
                    coordinate = PurePosixPath(arc).name.split(' ', 1)[0]
                    _, printed_test, passage = map(int, coordinate.split('-'))
                    test = printed_test - 4 if book == 12 else printed_test
                    verify_previous(baseline, arc, f'C{book}T{test}P{passage}')
                path = output / f'Cambridge-IELTS-{book}-Reading-36-PDFs.zip'
                write_archive(path, in_book, replacements, baseline)
                books[str(book)] = {'file': path.name, 'passages': 12, 'pdfs': 36, 'sha256': sha(path)}
        report = {'reviewed_this_round': reviewed, 'all_passages': len(folders), 'complete_passages': len(complete),
                  'outstanding': len(folders - complete), 'bundle_sha256': sha(bundle), 'complete_books': books,
                  'printed_key_count': inventory['counts']['questions']}
        if len(complete) == len(folders):
            collection = output / 'Cambridge-IELTS-13-6-Reading-288-PDFs.zip'
            write_archive(collection, folders, replacements, baseline)
            report['full_collection'] = {
                'file': collection.name, 'pdfs': len(folders) * len(FILE_NAMES),
                'bytes': collection.stat().st_size, 'sha256': sha(collection),
            }
        (output / 'reviewed-reading-progress.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    main(args.old, args.out)
