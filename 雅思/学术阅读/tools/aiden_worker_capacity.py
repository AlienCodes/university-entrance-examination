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
REPAIR = re.compile(r'repair \((C\d+T\d+P\d+)\)(?: \[(\d+)\])? / master$')
FILL = re.compile(r'(?:remaster|illustrate) \((C\d+T\d+P\d+)\) \[(\d+)/(\d+)\]')
EDITION = re.compile(r'production \((C\d+T\d+P\d+)\) \[(\d+)/(\d+)\]')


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
        matrix = [(m, j['status']) for j in jobs if (m := REPAIR.search(j['name']))]
        finished = {m[1] for m, status in matrix if status == 'completed'}
        width = int(matrix[0][0][2] or LIMIT) if matrix else LIMIT
        remaining = requested - finished
        return min(width, len(remaining)), remaining
    planned = [(m, j['status']) for j in jobs if (m := EDITION.search(j['name']))]
    if planned:
        width, count = map(int, planned[0][0].groups()[1:])
        finished = {m[1] for m, s in planned if s == 'completed'}
        active = {m[1] for m, s in planned if s != 'completed'}
        if len(finished | active) == count:
            return min(width, count - len(finished)), active
    # Before all matrix members are visible, an edition past its pilot may still
    # claim its full width. An edition waiting at the shared pilot cannot do so.
    past_pilot = any(('/ pilot' in j['name'] and j['conclusion'] == 'success')
                     or 'production (' in j['name'] for j in jobs)
    return (LIMIT if past_pilot else 0), set()


def available_for_recovery():
    reserved = 0
    claimed = set()
    for run in unfinished(PRODUCTION):
        # The primary runs share a single concurrency group and cannot overlap.
        config, = api(f"contents/.github/ielts-aiden-batch.json?ref={run['head_sha']}",
                      '.content | @base64d | fromjson')
        jobs = jobs_for(run)
        if (run['id'] > int(os.environ['GITHUB_RUN_ID']) and config.get('repair_lessons')
                and not any(REPAIR.search(job['name']) for job in jobs)):
            continue  # A later repair still in planning allocates around this matrix.
        count, lessons = outstanding(config, jobs)
        reserved = max(reserved, count)
        claimed.update(lessons)
    return LIMIT - reserved, claimed


def wait_for_returned_lesson(source_run, lesson, pause=time.sleep):
    """A corrected lesson may finish its old job while the rest of the edition is still busy."""
    source, = api(f'actions/runs/{source_run}', '{id,head_branch,path,head_sha}')
    if source['head_branch'] != BRANCH or source['path'] != '.github/workflows/' + PRODUCTION:
        raise ValueError('The recovery must follow a production run on the reading branch')
    config, = api(f"contents/.github/ielts-aiden-batch.json?ref={source['head_sha']}",
                  '.content | @base64d | fromjson')
    if config.get('batch') != '13-6' or lesson not in config.get('repair_lessons', ()):
        raise ValueError('The corrected lesson must belong to the independent repair matrix')
    while True:
        jobs = jobs_for(source)
        previous = next((j for j in jobs if (m := REPAIR.search(j['name'])) and m[1] == lesson), None)
        if previous and previous['status'] == 'completed':
            if previous['conclusion'] != 'failure':
                return
            slots, claimed = available_for_recovery()
            if slots > 0 and lesson not in claimed:
                return
        elif not previous:
            state, = api(f'actions/runs/{source_run}', '.status')
            if state == 'completed':
                return
        pause(90)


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
