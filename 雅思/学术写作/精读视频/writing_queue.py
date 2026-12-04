"""Hand work to the illustrated edition at a durable audio/video checkpoint."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

CONFIG=Path('.github/ielts-writing-video-edition.json')
BRANCH='codex/ielts-academic-reading'


def api(path):
    return json.loads(subprocess.check_output(['gh','api',f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/{path}']))


def finished_first(essays, previous_runs):
    ready = set()
    for run in previous_runs:
        page = 1
        while True:
            items = api(f'runs/{run}/artifacts?per_page=100&page={page}')['artifacts']
            for item in items:
                if item['name'].startswith('writing-video-') and not item['expired'] and item['size_in_bytes'] > 0:
                    ready.add(item['name'].removeprefix('writing-video-'))
            if len(items) < 100:
                break
            page += 1
    return sorted(essays, key=lambda essay: essay not in ready)


def can_handoff(job,run):
    if job['status']!='in_progress' or not job['name'].endswith('/ make'):
        return True
    steps=job.get('steps',[])
    record=next((s for s in steps if '分意群录制 Aiden 原声' in s['name']),None)
    if not record or record['status']=='queued' or record.get('conclusion')=='skipped':
        return True
    if not any('actions/cache/save@' in s['name'] and s['conclusion']=='success' for s in steps):
        return False
    essay=job['name'].split('(')[1].split(')')[0]
    key=f'writing-aiden-1-{essay}-{run}-{job["run_attempt"]}'
    caches=api('caches?key='+key)['actions_caches']
    return any(c['key']==key and c['size_in_bytes']>0 for c in caches)


def transition(run,revision):
    while True:
        row=api(f'runs/{run}')
        if (row['path']!='.github/workflows/ielts-writing-aiden.yml' or row['head_branch']!=BRANCH
                or row['head_sha']!=revision):
            raise ValueError('Unexpected workflow, branch or revision for the superseded edition')
        if row['status']=='completed':return
        jobs=api(f'runs/{run}/jobs?per_page=100')['jobs']
        if not jobs or not all(can_handoff(job,run) for job in jobs):
            time.sleep(60);continue
        # Keep all finished movies and all recordings that have already started.
        subprocess.run(['gh','run','cancel',str(run),'--repo',os.environ['GITHUB_REPOSITORY']],check=False)
        time.sleep(30)


if __name__=='__main__':
    config=json.loads(CONFIG.read_text())
    if sys.argv[1]=='handoff':
        transition(config['superseded_run'],config['superseded_revision'])
    elif sys.argv[1]=='plan':
        from translations import lessons
        essays=[r for b in range(21,9,-1) for r in lessons(b)]
        briefs=json.loads(Path(__file__).with_name('片尾配图.json').read_text())
        keys=[r['id'] for r in essays]
        if len(set(keys))!=len(keys) or len(keys)!=96 or set(keys)!=set(briefs):
            raise ValueError('Expected 96 distinct writing essays and illustrations')
        for row in essays:
            brief=briefs[row['id']]
            if (brief['essay_sha256'],brief['title'])!=(row['sha256'],row['title']):
                raise ValueError('Artwork brief does not match '+row['id'])
        keys = finished_first(keys, config['previous_video_runs'])
        with open(os.environ['GITHUB_OUTPUT'],'a') as out:
            print('essays='+json.dumps(keys,separators=(',',':')),file=out)
            print('audit_run='+str(config['translation_run']),file=out)
    else:raise ValueError('Expected handoff or plan')
