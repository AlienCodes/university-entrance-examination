"""Submit unfinished films to available runners and adopt verified work across runs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

from narrate import HERE, IDS, read
from upstream import BRANCH, REPO, api, artifact, download, output

WORKFLOW = '.github/workflows/ielts-writing-9-1-films.yml'
FILM_JOB = re.compile(r'(?:^| / )(\d+-\d+-[12]) · Aiden 4K$')


def previous_run():
    run = read(HERE / '制作请求.json')['continues_run']
    if type(run) is not int or str(run) == os.environ['GITHUB_RUN_ID']:
        raise ValueError('Invalid predecessor run')
    state = api(f'actions/runs/{run}')
    if state['head_branch'] != BRANCH or state['path'] != WORKFLOW:
        raise ValueError('Predecessor must belong to this branch and film workflow')
    return run, state['status']


def items(run, kind):
    page = 1
    while True:
        group = api(f'actions/runs/{run}/{kind}?per_page=100&page={page}')[kind]
        yield from group
        if len(group) < 100:
            return
        page += 1


def live_films(run):
    result = {}
    for job in items(run, 'jobs'):
        match = FILM_JOB.search(job['name'])
        if match and job['status'] != 'completed':
            result[match[1]] = job
    return result


def signatures():
    from course import delivery_id, lesson
    request = read(HERE / '制作请求.json')
    if request['lessons'] != IDS:
        raise ValueError('The production request must cover the 72 approved lessons')
    return {key: delivery_id(*lesson(key)) for key in IDS}


def plan():
    run, status = previous_run()
    live = live_films(run) if status != 'completed' else {}
    available = {a['name'] for a in items(run, 'artifacts')
                 if not a['expired'] and a['size_in_bytes'] and re.fullmatch(r'sha256:[0-9a-f]{64}', a.get('digest') or '')}
    ready, now, pages, held = [], [], [], {}
    for key, signature in signatures().items():
        if f'ielts91-pages-{key}-{signature}' not in available:
            pages.append(key)
        if f'ielts91-final-{key}-{signature}' in available:
            ready.append(key)
        elif key in live:
            held[key] = signature
        else:
            now.append(key)
    for label, values in [('now', now), ('pages', pages), ('held', held)]:
        output(label, json.dumps(values, separators=(',', ':')))
    output('drain', 'true' if status != 'completed' else 'false')
    print(f'{len(ready)} accepted, {len(held)} already running, {len(now)} ready for available runners, {len(pages)} PDF jobs')


def handoff():
    run, status = previous_run()
    held = json.loads(os.environ['HELD_FILMS'])
    while status != 'completed':
        live = live_films(run)
        # Let every adopted job save its finished film or its recoverable takes.
        # If a further old job has already started audio, preserve that work too.
        working = [key for key, job in live.items() if key in held or any(
            s['name'] == '录制并复听 Aiden 的每个意群' and
            (s['status'] == 'in_progress' or s['conclusion'] in ('success', 'failure'))
            for s in job['steps'])]
        if not working:
            break
        print('Finishing jobs in predecessor:', ', '.join(working), flush=True)
        time.sleep(20)
        status = api(f'actions/runs/{run}')['status']
    if status != 'completed':
        result = subprocess.run(['gh', 'run', 'cancel', str(run), '--repo', REPO], capture_output=True, text=True)
        if result.returncode and api(f'actions/runs/{run}')['status'] != 'completed':
            raise RuntimeError(result.stderr)
        while api(f'actions/runs/{run}')['status'] != 'completed':
            time.sleep(10)
    remaining = [key for key, signature in held.items() if not artifact(f'ielts91-final-{key}-{signature}')]
    output('remaining', json.dumps(remaining, separators=(',', ':')))
    print('Adopted films requiring another attempt:', remaining, flush=True)


def collect(folder):
    folder.mkdir(parents=True, exist_ok=True)
    local = {p.stem for p in folder.rglob('*.json')}
    for key, signature in signatures().items():
        if key in local:
            continue
        name = f'ielts91-final-{key}-{signature}'
        run = artifact(name)
        if not run:
            raise ValueError(f'Missing verified film {key}')
        download(run, name, folder / key)
    # deliver.py independently checks each MP4, its source signature and final audio before publication.


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest='action', required=True)
    cmds.add_parser('plan')
    cmds.add_parser('handoff')
    cmds.add_parser('collect').add_argument('folder', type=Path)
    args = parser.parse_args()
    if args.action == 'plan':
        plan()
    elif args.action == 'handoff':
        handoff()
    else:
        collect(args.folder)
