"""Monitor only the specified course runs and retry failed jobs through GitHub Actions."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

HERE = Path(__file__).resolve().parent
MAX_ATTEMPTS = 3
BRANCH = 'codex/gaokao-continuation-lessons'
RELEASE_TAG = 'gaokao-continuation-28-final-2026-v2'
WORKFLOWS = {
    'gaokao-continuation-manuscripts.yml', 'gaokao-continuation-videos.yml',
    'gaokao-snow-locked-final.yml', 'gaokao-continuation-delivery.yml',
}


def api(repo, path, method='GET'):
    retry_count = 4 if method == 'GET' else 1
    for index in range(retry_count):
        try:
            result = subprocess.run(['gh', 'api', '--method', method, f'repos/{repo}/{path}'],
                                    capture_output=True, text=True, timeout=90)
        except subprocess.TimeoutExpired:
            if index + 1 == retry_count:
                raise
        else:
            if result.returncode == 0:
                return json.loads(result.stdout) if result.stdout.strip() else None
            if index + 1 == retry_count or not re.search(r'HTTP (429|5[0-9]{2})|timed? out|connection reset|unexpected EOF', result.stderr, re.I):
                raise RuntimeError(re.sub(r'https?://\S+', '[URL]', result.stderr.strip())[:600])
        time.sleep(5 * (2 ** index))


def monitor(repo, ids, duration, interval, audit_only=False):
    until = time.monotonic() + duration
    last = {}
    submitted = set()
    while True:
        state = {}
        retryable = {}
        for rid in ids:
            current = api(repo, f'actions/runs/{rid}')
            workflow = current['path'].split('@')[0].rsplit('/', 1)[-1]
            accepted_refs = {RELEASE_TAG} if workflow == 'gaokao-continuation-delivery.yml' else {BRANCH}
            if (current['repository']['full_name'] != repo or workflow not in WORKFLOWS
                    or current['head_branch'] not in accepted_refs):
                raise ValueError(f'{rid}: unexpected repository, workflow or branch')
            attempt = current['run_attempt']
            if current['status'] != 'completed':
                state[rid] = 'running'
            elif current['conclusion'] == 'success':
                state[rid] = 'passed'
            elif current['conclusion'] in {'failure', 'timed_out', 'startup_failure'} and attempt < MAX_ATTEMPTS:
                state[rid] = 'running'
                retryable[rid] = attempt
            else:
                state[rid] = 'blocked'
            observation = (current['status'], current['conclusion'], attempt)
            if last.get(rid) != observation:
                print(rid, *observation, current['html_url'], flush=True)
                last[rid] = observation
        if audit_only:
            return state
        for rid, attempt in retryable.items():
            if (rid, attempt) not in submitted:
                api(repo, f'actions/runs/{rid}/rerun-failed-jobs', method='POST')
                submitted.add((rid, attempt))
                print(f'{rid}: requested a rerun of failed jobs after attempt {attempt}', flush=True)
        if 'running' not in state.values() or time.monotonic() >= until:
            return state
        time.sleep(min(interval, max(0, until - time.monotonic())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true', help='Report current states without sending a rerun request')
    args = parser.parse_args()
    ids = json.loads((HERE/'云端巡检.json').read_text())['runs']
    if not ids or any(type(r) != int or r < 1 for r in ids) or len(ids) != len(set(ids)):
        raise ValueError('Invalid course run list')
    state = monitor(os.environ['GITHUB_REPOSITORY'], ids, duration=5*3600, interval=300, audit_only=args.once)
    progress = 'running' if 'running' in state.values() else ('blocked' if 'blocked' in state.values() else 'passed')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as file:
            print(f'state={progress}', file=file)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as file:
            for rid, status in state.items():
                print(f'- [{rid}](https://github.com/{os.environ["GITHUB_REPOSITORY"]}/actions/runs/{rid}) {status}', file=file)
    if progress == 'blocked' and not args.once:
        raise SystemExit('A course run needs a correction. Its completed artifacts remain available.')


if __name__ == '__main__':
    main()
