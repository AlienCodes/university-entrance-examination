"""Share twenty production slots with the two recordings already in flight."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path


PILOTS = ['21-1-1', '12-8-2']
BRANCH = 'codex/ielts-academic-reading'


def api(path):
    data = subprocess.check_output(['gh', 'api', f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/runs/{path}'])
    return json.loads(data)


def old_run(run):
    row = api(str(run))
    if row['path'] != '.github/workflows/ielts-writing-aiden.yml' or row['head_branch'] != BRANCH:
        raise ValueError('Unexpected workflow or branch for the two existing recordings')
    return row


def divide(essays, active):
    if len(essays) != 96 or len(set(essays)) != 96 or not set(PILOTS) <= set(essays):
        raise ValueError('Expected all 96 distinct essays')
    if not active:
        return essays, [], 20
    others = [essay for essay in essays if essay not in PILOTS]
    # Give the two slots their share of later essays as well, so they keep working.
    reserved = PILOTS + others[10::11]
    return [essay for essay in essays if essay not in reserved], reserved, 18


def handoff(run):
    while old_run(run)['status'] != 'completed':
        jobs = api(f'{run}/jobs?per_page=100')['jobs']
        pilots = [job for job in jobs if job['name'] in {f'pilot ({key}) / make' for key in PILOTS}]
        if len(pilots) != 2:
            raise ValueError('The existing pilot jobs could not be identified')
        # A failed recording also runs cache/save. Do not interrupt the save.
        def saved(job):
            if job['status'] == 'completed':
                return True
            done = any(
                'actions/cache/save@' in step['name'] and step['conclusion'] == 'success'
                for step in job.get('steps', []))
            if not done:
                return False
            essay = next(key for key in PILOTS if f'({key})' in job['name'])
            key = f'writing-aiden-1-{essay}-{run}-{job["run_attempt"]}'
            cached = subprocess.check_output(['gh', 'api',
                f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/caches?key={key}'])
            return any(item['key']==key and item['size_in_bytes']>0
                       for item in json.loads(cached)['actions_caches'])
        if all(saved(job) for job in pilots):
            if any(job['name'].startswith('remaining (') and job['status']=='in_progress' for job in jobs):
                raise ValueError('The legacy bulk run has already started; check its saved work before switching')
            print('The original pilot jobs reached their checkpoints.', flush=True)
            result = subprocess.run(['gh','run','cancel',str(run),'--repo',os.environ['GITHUB_REPOSITORY']])
            if result.returncode and old_run(run)['status'] != 'completed':
                raise RuntimeError('Could not retire the original pilot workflow')
            while old_run(run)['status'] != 'completed':
                time.sleep(30)
            return
        time.sleep(45)


if __name__ == '__main__':
    config = json.loads(Path('.github/ielts-writing-video-edition.json').read_text())
    previous = config.get('previous_pilot_run')
    if sys.argv[1] == 'handoff':
        handoff(previous)
    elif sys.argv[1] == 'plan':
        from translations import lessons
        essays = [row['id'] for book in range(21,9,-1) for row in lessons(book)]
        main, reserved, width = divide(essays, bool(previous and old_run(previous)['status'] != 'completed'))
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            for key, value in dict(main=main, reserved=reserved, width=width, audit_run=config['translation_run']).items():
                print(f'{key}={json.dumps(value, separators=(",", ":"))}', file=out)
    else:
        raise ValueError('Expected plan or handoff')
