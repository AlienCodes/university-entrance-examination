"""Reuse individually accepted films from a pinned production run of this edition."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from edition import IDS, LOCK, read, require


PREVIOUS = {
    48654575607: '26c6789286329b873dfddba54671c011deb1ca86',
    48671902875: '7f4851ce38739825b1c372f3c3fefd3d7515244b',
    48675742336: '269d8ef3a5c21b18f9a6db2f594e9a2154e1bc9b',
    48680748698: '855da686bfec01a284c3251dc7c8afccfb32c64e',
}
PREFIX = 'ielts-writing-v6-final-'
CONTENT = ('edition', 'lessons', 'narrator', 'ending_art_sha256', 'charts_sha256',
           'sentences', 'screens', 'glosses', 'scripts_sha256', 'reviews_sha256')


def api(path):
    endpoint = f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"
    return json.loads(subprocess.check_output(['gh', 'api', endpoint]))


def pages(path, field):
    page = 1
    separator = '&' if '?' in path else '?'
    while True:
        items = api(f'{path}{separator}per_page=100&page={page}')[field]
        yield from items
        if len(items) < 100:
            return
        page += 1


def inventory():
    selected = {}
    current = read(LOCK)
    for run, revision in PREVIOUS.items():
        info = api(f'actions/runs/{run}')
        require(info['head_sha'] == revision and info['status'] == 'completed'
                and info['head_repository']['full_name'] == os.environ['GITHUB_REPOSITORY']
                and info['path'] == '.github/workflows/ielts-writing-bilingual-set.yml',
                f'Unverified source run {run}')
        old_lock = api(f'contents/.github/ielts-writing-v6-build.json?ref={revision}')
        previous = json.loads(base64.b64decode(old_lock['content']))
        require(all(previous[k] == current[k] for k in CONTENT), f'Content differs in run {run}')
        jobs = pages(f'actions/runs/{run}/jobs?filter=all', 'jobs')
        passed = {j['name'] for j in jobs if j['conclusion'] == 'success'}
        for art in pages(f'actions/runs/{run}/artifacts', 'artifacts'):
            name = art['name']
            if art['expired'] or not name.startswith(PREFIX):
                continue
            key = name[len(PREFIX):]
            if f'正片 {key} / {key} · Aiden' not in passed:
                continue
            require(key in IDS and art['workflow_run']['id'] == run
                    and art['workflow_run']['head_sha'] == revision and art['size_in_bytes'] > 0
                    and re.fullmatch(r'sha256:[0-9a-f]{64}', art['digest']), f'Bad artifact {name}')
            selected[key] = dict(run=run, artifact=art['id'], digest=art['digest'])
    return selected


def expected_revision(key, revision):
    item = json.loads(os.environ.get('IELTS_V6_REUSE', '{}')).get(key)
    return PREVIOUS[item['run']] if item else revision


def prior_audio_caches(queue):
    """Find the saved takes for unfinished lessons from the verified source runs."""
    ref = 'refs/heads/codex/ielts-writing-video-templates'
    selected = {}
    path = 'actions/caches?ref=refs%2Fheads%2Fcodex%2Fielts-writing-video-templates&key=writing-v6-aiden-'
    try:
        for entry in pages(path, 'actions_caches'):
            match = re.fullmatch(r'writing-v6-aiden-(\d+-\d+-[12])-[a-f0-9]{64}-(\d+)-(\d+)', entry['key'])
            if not match or entry['ref'] != ref or not entry['size_in_bytes']:
                continue
            lesson, run, attempt = match.groups()
            if lesson in queue and int(run) in PREVIOUS:
                candidate = (int(run), int(attempt), entry['key'])
                if lesson not in selected or candidate > selected[lesson]:
                    selected[lesson] = candidate
    except subprocess.CalledProcessError:
        print('Audio cache inventory unavailable; continue with the available takes.')
    return {lesson: record[2] for lesson, record in selected.items()}


def restore(item, destination):
    key, data = item
    require(key in IDS and data['run'] in PREVIOUS, 'Unknown source for ' + key)
    with tempfile.TemporaryFile() as archive:
        path = f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{int(data['artifact'])}/zip"
        subprocess.run(['gh', 'api', path], stdout=archive, check=True)
        archive.seek(0)
        digest = hashlib.file_digest(archive, 'sha256').hexdigest()
        require(data['digest'] == 'sha256:' + digest, key + ' artifact download differs')
        archive.seek(0)
        with ZipFile(archive) as bundle:
            names = bundle.namelist()
            require(len(names) == 2 and key + '.json' in names and sum(n.endswith('.mp4') for n in names) == 1
                    and all(Path(n).name == n for n in names), key + ' invalid artifact files')
            receipt = json.loads(bundle.read(key + '.json'))
            require(receipt['id'] == key and receipt['source_revision'] == PREVIOUS[data['run']]
                    and receipt['file'] in names, key + ' receipt belongs to another source')
            folder = destination / (PREFIX + key)
            folder.mkdir(parents=True)
            for name in names:
                with bundle.open(name) as src, (folder / name).open('xb') as dst:
                    shutil.copyfileobj(src, dst, length=1024*1024)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--restore', type=Path)
    args = parser.parse_args()
    if args.restore:
        items = json.loads(os.environ['IELTS_V6_REUSE'])
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(lambda entry: restore(entry, args.restore), items.items()))
    else:
        items = inventory()
        queue = [key for key in IDS if key not in items]
        with open(os.environ['GITHUB_OUTPUT'], 'a') as handle:
            for name, value in (('reuse', items), ('matrix', queue), ('caches', prior_audio_caches(queue))):
                print(name + '=' + json.dumps(value, separators=(',', ':')), file=handle)
        print(f'{len(items)} accepted films preserved, {len(queue)} to record: ' + ', '.join(queue))
