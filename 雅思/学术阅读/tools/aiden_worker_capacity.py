"""Share the 20 lesson slots between an existing production run and its recovery matrix."""
import json
import os
import re
import sys
import time
from urllib.parse import urlencode

from release_assets import read_github


LIMIT = 20
BRANCH = 'codex/ielts-academic-reading'
PRODUCTION = 'ielts-aiden-production.yml'
RECOVERY = 'ielts-aiden-available-illustrations.yml'
REPAIR = re.compile(r'repair \((C\d+T\d+P\d+)\) / master$')
FILL = re.compile(r'(?:remaster|illustrate) \((C\d+T\d+P\d+)\) \[(\d+)/(\d+)\]')


def api(path, fields, *, paginate=False):
    repo = os.environ['GITHUB_REPOSITORY']
    cmd = ['gh', 'api', f'repos/{repo}/{path}', '--jq', fields + ' | @json']
    if paginate:
        cmd.append('--paginate')
    return [json.loads(line) for line in read_github(cmd).splitlines() if line]


def unfinished(workflow):
    runs = {}
    for status in ('in_progress', 'pending', 'queued', 'waiting', 'requested'):
        query = urlencode(dict(branch=BRANCH, status=status, per_page=100))
        rows = api(f'actions/workflows/{workflow}/runs?{query}',
                   '.workflow_runs[] | {id,head_sha,status}', paginate=True)
        runs.update({r['id']: r for r in rows})
    return list(runs.values())


def jobs_for(run):
    return api(f"actions/runs/{run['id']}/jobs?per_page=100",
               '.jobs[] | {name,status,conclusion}', paginate=True)


def outstanding(config, jobs):
    requested = set(config.get('repair_lessons', []))
    if requested:
        finished = {m[1] for j in jobs if j['status'] == 'completed' and (m := REPAIR.search(j['name']))}
        remaining = requested - finished
        return min(LIMIT, len(remaining)), remaining
    # A full edition cannot pass its pilot while this supplementary workflow holds
    # the pilot lock. An edition already past that point can start its entire matrix.
    past_pilot = any(('/ pilot' in j['name'] and j['conclusion'] == 'success')
                     or 'production (' in j['name'] for j in jobs)
    return (LIMIT if past_pilot else 0), set()


def available_for_recovery():
    reserved = 0
    claimed = set()
    for run in unfinished(PRODUCTION):
        if run['id'] > int(os.environ['GITHUB_RUN_ID']):
            continue  # A later repair allocates its slots around this matrix.
        # The primary runs share a single concurrency group and cannot overlap.
        config, = api(f"contents/.github/ielts-aiden-batch.json?ref={run['head_sha']}",
                      '.content | @base64d | fromjson')
        count, lessons = outstanding(config, jobs_for(run))
        reserved = max(reserved, count)
        claimed.update(lessons)
    return LIMIT - reserved, claimed


def recovery_load(jobs):
    allocation = [(FILL.search(j['name']), j['status']) for j in jobs]
    planned = [(m, s) for m, s in allocation if m]
    if not planned:
        # Older unlabelled matrices have a hard limit of 12. During selection
        # the planned matrix size is unknown, so check again before assigning slots.
        return 12 if any(j['name'].startswith(('remaster (', 'illustrate (')) for j in jobs) else LIMIT
    width, count = map(int, planned[0][0].groups()[1:])
    completed = {m[1] for m, status in planned if status == 'completed'}
    return min(width, count - len(completed))


def available_for_production():
    run_id = int(os.environ['GITHUB_RUN_ID'])
    while True:
        older = (r for r in unfinished(RECOVERY) if r['id'] < run_id)
        occupied = max((recovery_load(jobs_for(r)) for r in older), default=0)
        if occupied < LIMIT:
            return LIMIT - occupied
        time.sleep(60)


if __name__ == '__main__' and sys.argv[1:] == ['production']:
    with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
        print('slots=' + str(available_for_production()), file=stream)
