"""Find checked films and their PDFs on this production branch, or reuse the two pilot masters."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import urlencode

from narrate import HERE, read

BRANCH = 'codex/ielts-writing-9-1-models'
REPO = 'AlienCodes/university-entrance-examination'
# A separate check of the final AAC heard Torley Wood at the station in this archive.
REJECTED_FILM_DIGESTS = {'sha256:f2dd0153cf99abfcefb757caffbf07d6fdf7836746ec2a56a26547af42b34c7e'}


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{REPO}/{path}'], text=True))


def artifact(name, run=None):
    params = urlencode(dict(name=name, per_page=100))
    path = f'actions/runs/{run}/artifacts' if run else 'actions/artifacts'
    for item in api(path + '?' + params)['artifacts']:
        source = item.get('workflow_run', {})
        if (item['name'] != name or item['expired'] or not item['size_in_bytes']
                or item.get('digest') in REJECTED_FILM_DIGESTS):
            continue
        if run or source.get('head_branch') == BRANCH:
            return run or source['id']
    return None


def download(run, name, folder):
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run(['gh', 'run', 'download', str(run), '--repo', REPO, '--name', name, '--dir', str(folder)], check=True)


def output(label, value):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
        print(f'{label}={value or ""}', file=out)


def lookup(key, signature):
    for kind in ['final', 'pages']:
        name = f'ielts91-{kind}-{key}-{signature}'
        output(kind, artifact(name))


def pilot(key, work):
    if key not in ('9-1-1', '9-1-2'):
        return
    run = read(HERE / '制作规格.json')['pilot_run']
    name = 'ielts91-master-' + key
    while True:
        state = api(f'actions/runs/{run}')
        if state['head_branch'] != BRANCH or not state['path'].endswith('/ielts-writing-9-1-pilot-audio.yml'):
            raise ValueError('Pilot source is not the dedicated recording workflow on this branch')
        if artifact(name, run):
            work.mkdir(parents=True, exist_ok=True)
            subprocess.run(['gh', 'run', 'download', str(run), '--repo', REPO, '--name', name, '--dir', str(work)], check=True)
            print(f'{key}: received the original master from {run}', flush=True)
            return
        if state['status'] == 'completed':
            print(f'{key}: pilot ended without a master; use its reviewed partial takes and complete recording here', flush=True)
            return
        print(f'{key}: waiting for its existing recording job {run}', flush=True)
        time.sleep(35)


def pages(key, signature, folder):
    name = f'ielts91-pages-{key}-{signature}'
    run = os.environ['GITHUB_RUN_ID']
    deadline = time.monotonic() + 5400
    while time.monotonic() < deadline:
        source = artifact(name, run) or artifact(name)
        if source:
            download(source, name, folder)
            return
        time.sleep(40)
    raise RuntimeError(f'{key} 的正式 PDF 画页尚未交付，查看当前运行的该篇 PDF 作业。')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    subs = ap.add_subparsers(dest='action', required=True)
    look = subs.add_parser('lookup')
    look.add_argument('key')
    look.add_argument('signature')
    master = subs.add_parser('pilot')
    master.add_argument('key')
    master.add_argument('work', type=Path)
    media = subs.add_parser('pages')
    media.add_argument('key'); media.add_argument('signature'); media.add_argument('folder',type=Path)
    args = ap.parse_args()
    if args.action == 'lookup':
        lookup(args.key, args.signature)
    elif args.action=='pilot':
        pilot(args.key, args.work)
    else:
        pages(args.key,args.signature,args.folder)
