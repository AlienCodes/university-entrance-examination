"""Archive the finished master and the two voice auditions, then verify the downloads."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

TAG = 'gaokao-continuation-snow-night-lesson-v1'
ROOT = Path(__file__).resolve().parent
REPO = os.environ['GITHUB_REPOSITORY']


def api(endpoint, *args):
    return subprocess.check_output(['gh', 'api', f'repos/{REPO}/{endpoint}', *args])


def verify(path, entry):
    with path.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    if path.stat().st_size != entry['size'] or digest != entry['sha256']:
        raise ValueError(f"File differs from verified master: {entry['name']}")


def publish():
    manifest = json.loads((ROOT / '发布清单.json').read_text())
    entries = manifest['assets']
    if [e['name'] for e in entries] != ['snow-night-writing-lesson.mp4', 'audition-A.mp3', 'audition-B.mp3']:
        raise ValueError('Unexpected release assets')
    release = json.loads(api(f"releases/{manifest['release_id']}"))
    if release['tag_name'] != TAG:
        raise ValueError('Release tag does not match the teaching master')
    assets = {a['name']: a for a in release['assets']}
    with TemporaryDirectory() as directory:
        for entry in entries:
            name = entry['name']
            path = Path(directory) / name
            if name not in assets:
                with path.open('wb') as out:
                    for sha in entry['blobs']:
                        out.write(api(f'git/blobs/{sha}', '-H', 'Accept: application/vnd.github.raw+json'))
                verify(path, entry)
                subprocess.run(['gh', 'release', 'upload', TAG, str(path), '--repo', REPO], check=True)
                assets = {a['name']: a for a in json.loads(api(f"releases/{release['id']}/assets"))}
            asset = assets[name]
            if asset['size'] != entry['size']:
                raise ValueError(f'Remote length differs: {name}')
            with path.open('wb') as downloaded:
                subprocess.run(['gh', 'api', f"repos/{REPO}/releases/assets/{asset['id']}",
                                '-H', 'Accept: application/octet-stream'], stdout=downloaded, check=True)
            verify(path, entry)
            print(f"Verified {name}: {entry['size']} bytes, SHA-256 {entry['sha256']}", flush=True)
    if release['draft']:
        api(f"releases/{release['id']}", '--method', 'PATCH', '-F', 'draft=false', '-f', 'make_latest=false',
            '-f', f"target_commitish={os.environ['GITHUB_SHA']}")


if __name__ == '__main__':
    publish()
