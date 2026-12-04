"""Locate the printed questions and answer keys in the eight source editions."""
import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import pymupdf

from lesson import PROJECT
from editions import lesson_ids


def words(text):
    return re.findall(r"[a-z]+", text.lower())


def page_text(page):
    text = page.get_text(sort=True)
    if len(words(text)) >= 65:
        return text
    scale = 1800 / max(page.rect.width, page.rect.height)
    image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY, alpha=False)
    return subprocess.check_output(['tesseract', 'stdin', 'stdout', '-l', 'eng'],
                                   input=image.tobytes('png'), stderr=subprocess.DEVNULL).decode()


def shingles(tokens):
    return set(zip(tokens, tokens[1:], tokens[2:]))


def first_question_page(opening_page, passage_number, pages):
    previous = pages.get(opening_page - 1, '')
    # Some Cambridge tests print the heading-matching task before the reading itself.
    if (re.search(rf'\bpassage\s+{passage_number}\b', previous, re.I)
            and re.search(r'list\s+of\s+headings', previous, re.I)):
        return opening_page - 1
    return opening_page


def locate(paper, book, dest):
    sources = json.loads((PROJECT/'配套讲义/13-6/纸本来源.json').read_bytes())
    with paper.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != sources[str(book)]['sha256']:
            raise ValueError('Paper differs from the stored edition')
    with pymupdf.open(paper) as pdf:
        pages = {page.number+1: page_text(page) for page in pdf}
    indexed = {n: shingles(words(text)) for n,text in pages.items()}
    found = {}
    for pid in lesson_ids([book]):
        source = json.loads((PROJECT/'原稿'/f'{pid}.json').read_bytes())
        opening = shingles(words(' '.join(sum(source['paragraphs'], [])))[:60])
        ranked = Counter({n: len(opening & spans) for n,spans in indexed.items()})
        (page, count), (_, second) = ranked.most_common(2)
        if count < 7 or count <= second+2:
            raise ValueError(f'{pid}: ambiguous printed opening {ranked.most_common(2)}')
        found[pid] = page
    if list(found.values()) != sorted(set(found.values())):
        raise ValueError('Printed passages are out of order')
    dest.mkdir(parents=True, exist_ok=True)
    ids = list(found)
    index = {}
    first_pages = {pid: first_question_page(found[pid], int(pid[-1]), pages) for pid in ids}
    for i,pid in enumerate(ids):
        start = found[pid]
        limit = min(start+7, first_pages[ids[i+1]] if i+1 < len(ids) else len(pages)+1)
        selections = []
        for number in range(first_pages[pid],limit):
            text = pages[number]
            if number > start and re.search(r'writing\s+task\s+(?:1|one)\b', text, re.I):
                break
            selections.append({'pdf_page':number,'ocr':text})
        (dest/f'{pid}.json').write_text(json.dumps(selections,ensure_ascii=False))
        index[pid] = [row['pdf_page'] for row in selections]
    # Keys can occupy two facing columns, or share a page with Listening.
    # Keep OCR as editorial input only; printed answers are checked on the scan.
    keys = {n:text for n,text in pages.items() if n>found[ids[-1]]+2 and
            re.search(r'(?:answer\s*key|reading\s+passage\s+[123]|academic\s+reading)',text,re.I)}
    if not keys:
        raise ValueError('No answer key pages located')
    (dest/'key-pages.json').write_text(json.dumps(keys,ensure_ascii=False))
    (dest/'page-index.json').write_text(json.dumps({'book':book,'paper':sources[str(book)],
        'passages':index,'key_candidates':list(keys)},ensure_ascii=False,indent=1)+'\n')
    print(f'Book {book}: {len(found)} passage openings, {len(keys)} possible answer-key pages')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('book', type=int, choices=range(6,14))
    parser.add_argument('paper', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    locate(args.paper, args.book, args.dest)
