"""Plan the illustrated edition once the preceding GitHub matrix has finished."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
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
    art = {}
    accepted = {}
    completed_editions = config.get('accepted_video_runs', [])
    for run in dict.fromkeys([*completed_editions, *config['previous_video_runs']]):
        names = {item['name'] for item in list_artifacts(run) if not item['expired'] and item['size_in_bytes'] > 0}
        for key in keys:
            has_art = 'writing-end-art-' + key in names
            if has_art:
                art.setdefault(key, str(run))
            if (key not in ready and 'writing-video-' + key in names
                    and key in current and current[key] == previous.get(key)):
                ready[key] = str(run)
                if has_art:
                    # Prefer the exact illustration that was accepted with this movie.
                    art[key] = str(run)
                    if run in completed_editions:
                        accepted[key] = str(run)
    pending = [{'essay': key, 'previous_run': ready.get(key, ''), 'art_run': art.get(key, '')}
               for key in keys if key not in accepted]
    return pending, accepted


def restore_accepted(accepted, videos, artwork):
    videos.mkdir(parents=True, exist_ok=True)
    artwork.mkdir(parents=True, exist_ok=True)
    for run in sorted(set(accepted.values())):
        essays = [key for key, source in accepted.items() if source == run]
        names = [prefix + key for key in essays for prefix in ('writing-video-', 'writing-end-art-')]
        with tempfile.TemporaryDirectory(dir=videos.parent) as temporary:
            root = Path(temporary)
            subprocess.run(['gh', 'run', 'download', run, '--repo', os.environ['GITHUB_REPOSITORY'],
                            '--dir', temporary, *(arg for name in names for arg in ('--name', name))], check=True)
            for key in essays:
                folder = 'writing-video-' + key
                (root / folder).rename(videos / folder)
                for name in (key + '.webp', key + '.art.json'):
                    source, target = root / ('writing-end-art-' + key) / name, artwork / name
                    if target.exists() and target.read_bytes() != source.read_bytes():
                        raise ValueError(f'Conflicting accepted artwork: {name}')
                    shutil.move(source, target)


if __name__ == '__main__':
    if sys.argv[1:] == ['plan']:
        matrix, accepted = plan(json.loads(CONFIG.read_text()))
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            for key, value in [('essays', matrix), ('accepted', accepted)]:
                print(key + '=' + json.dumps(value, separators=(',', ':')), file=out)
    elif len(sys.argv) == 4 and sys.argv[1] == 'restore':
        restore_accepted(json.loads(os.environ['ACCEPTED']), Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit('Expected plan or restore VIDEOS ARTWORK')
