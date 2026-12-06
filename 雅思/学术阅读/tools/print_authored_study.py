"""Print signed-off manuscripts on the runner, using the illustration and slides of the published film."""
import argparse
import json
import os
import shutil
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from build_study_pack import inspect_guides
from pack_reviewed_study import GUIDES, PACK, PROJECT, SLIDES, STAGE, read, sha, verify_manuscript
from study_pdfs import render


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def print_manuscripts(original, cache):
    records = sorted((STAGE / '内容定稿').glob('*.json'))
    if not records:
        return
    index = read(PROJECT / '审校/Aiden/13-6/第13至6册视频成品核验.json')
    videos = {entry['lesson']: entry for entry in index['lessons']}
    with ZipFile(original) as baseline, sync_playwright() as pw:
        slides = {PurePosixPath(name).parent.name: name for name in baseline.namelist() if name.endswith('/' + SLIDES)}
        chrome = os.getenv('CHROMIUM_PATH') or shutil.which('google-chrome') or shutil.which('chromium')
        browser = pw.chromium.launch(executable_path=chrome, args=['--no-sandbox', '--disable-dev-shm-usage'])
        for record in records:
            pid, content = record.stem, read(record)
            source, notes, movie, counts = verify_manuscript(pid)
            signatures = {name: sha(PACK / dirname / f'{pid}.json') for name, dirname in (
                ('source_sha256', '题目与证据'), ('notes_sha256', '教学讲解'))}
            if content.get('lesson') != pid or any(content.get(k) != v for k, v in signatures.items()):
                raise ValueError(f'{pid}: source changed after content approval')
            video_receipt = PROJECT / '审校/Aiden/13-6/篇目' / pid / '插图成片核验.json'
            if sha(video_receipt) != videos[pid]['illustrated_receipt_sha256'] or movie['video_sha256'] != videos[pid]['sha256']:
                raise ValueError(f'{pid}: companion film mismatch')
            title = source['display_title']
            output = STAGE / '已排版' / title
            output.mkdir(parents=True, exist_ok=True)
            entry = cache / pid / sha(record)
            cached = entry / '核验.json'
            if cached.is_file():
                proof = read(cached)
                for name in GUIDES:
                    if sha(entry / name) != proof['files'][name]:
                        raise ValueError(f'{pid}: damaged print cache')
                    shutil.copyfile(entry / name, output / name)
            else:
                with TemporaryDirectory() as temp:
                    slide = Path(temp) / SLIDES
                    slide.write_bytes(baseline.read(slides[title]))
                    cover = render(browser, pid, PACK / '教学讲解', output.parent, movie, slide)
                    pages = inspect_guides(output, source, notes, movie)
                    files = {name: sha(output / name) for name in GUIDES}
                    files[SLIDES] = sha(slide)
                proof = {**content, 'counts': counts, 'cover': cover, 'pages': pages, 'files': files}
                entry.mkdir(parents=True, exist_ok=True)
                for name in GUIDES:
                    shutil.copyfile(output / name, entry / name)
                save(cached, proof)
            save(STAGE / '逐篇内容复核' / record.name, proof)
            print(pid, title, proof['pages'], flush=True)
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original_zip', type=Path)
    parser.add_argument('cache', type=Path)
    args = parser.parse_args()
    print_manuscripts(args.original_zip, args.cache)
