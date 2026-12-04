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
REFILL = 'ielts-aiden-corrected-reads.yml'
REPAIR = re.compile(r'repair \((C\d+T\d+P\d+)\)(?: \[(\d+)(?:/(\d+))?\])? / master$')
FILL = re.compile(r'(?:remaster|illustrate) \((C\d+T\d+P\d+)\) \[(\d+)/(\d+)\]')
EDITION = re.compile(r'production \((C\d+T\d+P\d+)\) \[(\d+)/(\d+)\]')


def api(path, fields, *, paginate=False):
    repo = os.environ['GITHUB_REPOSITORY']
    cmd = ['gh', 'api', f'repos/{repo}/{path}', '--jq', fields + ' | @json']
    if paginate:
        cmd.append('--paginate')
    return [json.loads(line) for line in read_github(cmd).splitlines() if line]


def unfinished():
    runs = {}
    for status in ('in_progress', 'pending', 'queued', 'waiting', 'requested'):
        query = urlencode(dict(branch=BRANCH, status=status, per_page=100))
        rows = api(f'actions/runs?{query}', '.workflow_runs[] | {id,head_sha,status,path,check_suite_id}', paginate=True)
        for row in rows:
            workflow = row['path'].rsplit('/', 1)[-1]
            if workflow in (PRODUCTION, RECOVERY, REFILL):
                runs[row['id']] = dict(row, workflow=workflow)
    return sorted(runs.values(), key=lambda run: run['id'])


def jobs_for(run):
    return api(f"check-suites/{run['check_suite_id']}/check-runs?filter=latest&per_page=100",
               '.check_runs[] | {name,status,conclusion}', paginate=True)


def outstanding(config, jobs):
    requested = set(config.get('repair_lessons', []))
    if requested:
        matrix = [(m, j['status']) for j in jobs if (m := REPAIR.search(j['name']))]
        if matrix and matrix[0][0][3]:
            actual = {m[1] for m, _ in matrix}
            if len(actual) == int(matrix[0][0][3]):
                requested = actual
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
    primary_has_jobs = False
    waiting_on_lesson = set()
    runs = unfinished()
    correction = os.getenv('IELTS_REFILL', '').lower() == 'true'
    for run in (r for r in runs if r['workflow'] == PRODUCTION):
        # The primary runs share a single concurrency group and cannot overlap.
        config, = api(f"contents/.github/ielts-aiden-batch.json?ref={run['head_sha']}",
                      '.content | @base64d | fromjson')
        jobs = jobs_for(run)
        if not jobs and (run['status'] == 'pending' or primary_has_jobs):
            # GitHub is holding this later run at workflow concurrency; it owns no runner.
            continue
        primary_has_jobs |= any(j['status'] != 'completed' for j in jobs)
        if (run['id'] > int(os.environ['GITHUB_RUN_ID']) and config.get('repair_lessons')
                and not any(REPAIR.search(job['name']) for job in jobs)):
            continue  # A later repair still in planning allocates around this matrix.
        count, lessons = outstanding(config, jobs)
        if correction and not config.get('repair_lessons') and not any(EDITION.search(j['name']) for j in jobs):
            count = LIMIT  # The edition has not passed its pilot yet.
        reserved = max(reserved, count)
        if correction and any(REPAIR.search(j['name']) for j in jobs):
            # GitHub exposes each matrix member when it assigns it a slot.
            # A second matrix can advance a later, undispatched lesson without
            # competing for the per-lesson lock of any visible member.
            visible = [(m[1], j['status']) for j in jobs if (m := REPAIR.search(j['name']))]
            claimed.update(pid for pid, status in visible if status != 'completed')
            waiting_on_lesson.update(pid for pid, status in visible if status == 'pending')
        else:
            claimed.update(lessons)
    used, peers, last_workers = other_recoveries(runs)
    # A pending copy occupies a primary slot while the same lesson finishes in
    # a supplemental matrix. When that matrix has no replacement queued, the
    # handoff can use only one runner before and after the lock changes hands.
    shared = len(waiting_on_lesson & last_workers)
    return max(0, LIMIT - reserved - used + shared), claimed | peers


def validate_correction(source_run, lesson):
    """Confirm the source. The shared planner exits promptly when all slots are occupied."""
    source, = api(f'actions/runs/{source_run}', '{id,head_branch,path,head_sha}')
    if source['head_branch'] != BRANCH or source['path'] != '.github/workflows/' + PRODUCTION:
        raise ValueError('The recovery must follow a production run on the reading branch')
    config, = api(f"contents/.github/ielts-aiden-batch.json?ref={source['head_sha']}",
                  '.content | @base64d | fromjson')
    if config.get('batch') != '13-6' or lesson not in config.get('repair_lessons', ()):
        raise ValueError('The corrected lesson must belong to the independent repair matrix')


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


def recovery_request(run):
    config = ('ielts-aiden-corrected-reads.json' if run['workflow'] == REFILL
              else 'ielts-aiden-available-illustrations.json')
    spec, = api(f"contents/.github/{config}?ref={run['head_sha']}", '.content | @base64d | fromjson')
    return spec


def other_recoveries(runs):
    own = int(os.environ['GITHUB_RUN_ID'])
    used = 0
    claimed = set()
    last_workers = set()
    for run in runs:
        if run['workflow'] == PRODUCTION or run['id'] == own:
            continue
        jobs = jobs_for(run)
        matrix = [(m, j) for j in jobs if (m := FILL.search(j['name']))]
        if matrix:
            load = recovery_load(jobs)
            used += load
            unfinished_lessons = {m[1] for m, j in matrix if j['status'] != 'completed'}
            claimed.update(unfinished_lessons)
            complete_listing = len({m[1] for m, _ in matrix}) == int(matrix[0][0][3])
            if complete_listing and len(unfinished_lessons) == load:
                last_workers.update(m[1] for m,j in matrix if j['status'] == 'in_progress')
            if not complete_listing:
                # GitHub may temporarily list only some of the accepted matrix.
                spec = recovery_request(run)
                if spec.get('continue_edition'):
                    from editions import lesson_ids
                    claimed.update(set(lesson_ids(range(13, 5, -1))) - {m[1] for m, j in matrix if j['status'] == 'completed'})
                else:
                    claimed.update(spec['lessons'])
        elif (run['id'] < own or any(j['name'].endswith('select') and j['conclusion'] == 'success' for j in jobs)) and not (run['status'] == 'pending' and not jobs):
            if not any('edition_ready' in j['name'] or 'delivery' in j['name'] for j in jobs):
                # An earlier selection has first choice for its requested lessons.
                # Only an edition-wide run can expand beyond that list.
                spec = recovery_request(run)
                if spec.get('continue_edition'):
                    used += LIMIT
                else:
                    lessons = set(spec['lessons'])
                    used += min(LIMIT, len(lessons))
                    claimed.update(lessons)
    return used, claimed, last_workers


def production_allocation():
    while True:
        occupied, claimed, _ = other_recoveries(unfinished())
        if occupied < LIMIT:
            return LIMIT - occupied, claimed
        time.sleep(60)


if __name__ == '__main__' and sys.argv[1:] == ['production']:
    slots, claimed = production_allocation()
    with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
        print('slots=' + str(slots), file=stream)
        if requested := os.getenv('IELTS_REPAIR_LESSONS'):
            lessons = sorted(json.loads(requested), key=claimed.__contains__)
            print('lessons=' + json.dumps(lessons, separators=(',', ':')), file=stream)
