"""Advance undispatched lessons into spare GitHub runners while one repair matrix drains."""
import argparse
from base64 import b64encode
from functools import lru_cache
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time

from aiden_worker_capacity import BRANCH, FILL, PRODUCTION, REPAIR, REFILL, available_for_recovery
from release_assets import read_github

SPEC = '.github/ielts-aiden-corrected-reads.json'
READ_STEPS = {'恢复同篇已核验的完整录音', '核对本篇的原稿版本和现成视频', 'Run ./.github/actions/ielts-verified-master'}


def api(path, query='.'):
    route = 'repos/' + os.environ['GITHUB_REPOSITORY'] + '/' + path
    return json.loads(read_github(['gh','api',route,'--jq',query]))


def jobs(number):
    return api(f'actions/runs/{number}/jobs?per_page=100',
               '[.jobs[] | {name,status,conclusion,failed:[.steps[]? | select(.conclusion=="failure") | .name]}]')


@lru_cache(maxsize=None)
def spec_at(path, sha):
    return api(f'contents/{path}?ref={sha}', '.content | @base64d | fromjson')


@lru_cache(maxsize=None)
def completed_jobs(number, attempt):
    return jobs(number)


def known_repairs(source, run):
    if run['id'] < source or spec_at(SPEC,run['head_sha'])['source_run'] != source:
        return set(), False
    rows = completed_jobs(run['id'],run['run_attempt']) if run['status']=='completed' else jobs(run['id'])
    assigned = {m[1] for j in rows if (m := FILL.search(j['name']))}
    selecting = not assigned and run['status']!='completed'
    return assigned, selecting


def submit(spec, sha, lessons, recording_runs):
    recordings = sorted(set(spec.get('recording_runs', [])) | recording_runs, reverse=True)
    data = dict(spec, revision=int(spec.get('revision',0))+1, lessons=lessons, recording_runs=recordings)
    content = b64encode((json.dumps(data,indent=2)+'\n').encode()).decode()
    body = dict(sha=sha,branch=BRANCH,content=content,message='在空闲 GitHub runner 上接续 '+', '.join(lessons))
    route = 'repos/'+os.environ['GITHUB_REPOSITORY']+'/contents/'+SPEC
    reply = subprocess.check_output(['gh','api','--method','PUT',route,'--input','-','--jq','.commit.sha'],
                                    text=True,input=json.dumps(body))
    return reply.strip()


def follow(source, active, *, apply):
    parent = api(f'actions/runs/{source}')
    if (parent['path'] != '.github/workflows/'+PRODUCTION or parent['head_branch'] != BRANCH
            or parent['status'] != 'completed'):
        raise ValueError('Expected a finished production run on the reading branch')
    original = spec_at('.github/ielts-aiden-batch.json',parent['head_sha'])
    if original['batch']!='13-6' or original.get('pilot_only') or not original.get('repair_lessons'):
        raise ValueError('Expected a 13–6 repair matrix')
    failed = {m[1] for row in jobs(source) if row['conclusion']=='failure' and READ_STEPS.intersection(row['failed'])
              and (m := REPAIR.search(row['name']))}
    candidates = [p for p in reversed(original['repair_lessons']) if p in failed]
    own_commit = None
    issued = set()
    while True:
        main = api(f'actions/runs/{active}')
        if main['head_branch']!=BRANCH or main['path']!='.github/workflows/'+PRODUCTION:
            raise ValueError('Expected the current repair matrix on the reading branch')
        if main['status']=='completed':
            return
        runs = api(f'actions/workflows/{REFILL}/runs?branch=codex%2Fielts-academic-reading&per_page=100',
                   '[.workflow_runs[] | {id,status,head_sha,run_attempt}]')
        if own_commit and not any(r['head_sha']==own_commit for r in runs):
            if time.monotonic()-issued_at>300:
                raise RuntimeError('GitHub has not created the requested run; no additional dispatch was sent')
        else:
            own_commit = None
            claimed = {m[1] for row in jobs(active) if (m := REPAIR.search(row['name']))}
            selecting = False
            recordings = set()
            for run in runs:
                lessons, planning = known_repairs(source,run)
                claimed.update(lessons)
                if lessons:
                    recordings.add(run['id'])
                selecting |= planning
            pending = [p for p in candidates if p not in claimed and p not in issued]
            if not pending:
                return
            if not selecting:
                slots, reserved = available_for_recovery()
                ready = [p for p in pending if p not in reserved][:slots]
                if ready:
                    current = api(f'contents/{SPEC}?ref={BRANCH}', '{sha,spec:(.content|@base64d|fromjson)}')
                    if current['spec']['source_run']!=source:
                        return
                    print(f'{slots} available; advancing {ready}',flush=True)
                    if not apply:
                        return
                    own_commit = submit(current['spec'],current['sha'],ready,recordings)
                    print('GitHub commit',own_commit,flush=True)
                    issued.update(ready)
                    issued_at = time.monotonic()
        if not apply:
            return
        time.sleep(65)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source',type=int)
    parser.add_argument('active',type=int)
    parser.add_argument('--apply',action='store_true')
    args = parser.parse_args()
    os.environ.setdefault('GITHUB_REPOSITORY','AlienCodes/university-entrance-examination')
    # An external observer has no runner of its own, and allocates after every real run.
    os.environ.update(IELTS_REFILL='true',GITHUB_RUN_ID=str(2**63-1))
    if args.apply:
        lock_path = Path('/tmp') / f'ielts-aiden-refill-{args.source}.lock'
        with lock_path.open('a') as lock:
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit('This production run already has a capacity observer')
            follow(args.source,args.active,apply=True)
    else:
        follow(args.source,args.active,apply=False)
