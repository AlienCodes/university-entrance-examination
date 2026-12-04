"""Plan the illustrated edition once the preceding GitHub matrix has finished."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from translations import apply, lessons

CONFIG = Path('.github/ielts-writing-video-edition.json')
REVIEWS = Path('雅思/学术写作/精读视频/译文复核')


def list_artifacts(run):
    for page in range(1, sys.maxsize):
        endpoint = f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/runs/{run}/artifacts?per_page=100&page={page}'
        for attempt in range(4):
            response = subprocess.run(['gh', 'api', endpoint], capture_output=True, text=True)
            if response.returncode == 0:
                break
            if attempt == 3 or not re.search(r'HTTP (?:429|5\d\d)\b|connection reset|timed? out|unexpected EOF', response.stderr, re.I):
                raise RuntimeError(response.stderr.strip())
            time.sleep(2 ** (attempt + 1))
        items = json.loads(response.stdout)['artifacts']
        yield from items
        if len(items) < 100:
            return


def review_blobs(revision):
    tree = subprocess.check_output(['git', 'ls-tree', f'{revision}:{REVIEWS.as_posix()}'], text=True)
    return {Path(name).stem: meta.split()[2] for meta, name in
            (line.split('\t', 1) for line in tree.splitlines()) if name.endswith('.json')}


def plan(config):
    rows = [row for book in range(21, 9, -1) for row in lessons(book)]
    briefs = json.loads(Path(__file__).with_name('片尾配图.json').read_text())
    keys = [row['id'] for row in rows]
    if len(keys) != 96 or len(set(keys)) != 96 or set(briefs) != set(keys):
        raise ValueError('Expected 96 distinct essays and matching illustration briefs')
    for row in rows:
        key = row['id']
        if (briefs[key]['essay_sha256'], briefs[key]['title']) != (row['sha256'], row['title']):
            raise ValueError('Artwork brief does not match ' + key)
        apply(row, REVIEWS / (key + '.json'))

    # Both sources of subtitles in the old movies were checked against this revision.
    # Reuse a body only while its own bilingual review still matches the published books.
    baseline = config['body_translation_revision']
    if subprocess.run(['git', 'cat-file', '-e', f'{baseline}^{{commit}}'], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(['git', 'fetch', '--no-tags', '--filter=blob:none', '--depth=1', 'origin', baseline], check=True)
    previous, current = review_blobs(baseline), review_blobs('HEAD')
    ready = {}
    for run in config['previous_video_runs']:
        for item in list_artifacts(run):
            name = item['name']
            if name.startswith('writing-video-') and not item['expired'] and item['size_in_bytes'] > 0:
                key = name.removeprefix('writing-video-')
                if key in current and current[key] == previous.get(key):
                    ready.setdefault(key, str(run))
    return [{'essay': key, 'previous_run': ready.get(key, '')}
            for key in sorted(keys, key=lambda key: key not in ready)]


if __name__ == '__main__':
    if sys.argv[1:] != ['plan']:
        raise SystemExit('Expected plan')
    matrix = plan(json.loads(CONFIG.read_text()))
    with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
        print('essays=' + json.dumps(matrix, separators=(',', ':')), file=out)
