"""Download the signed video-frame PDFs, including the corrected six-option question."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from sources import IDS, require, sha

REPO = 'AlienCodes/university-entrance-examination'
BRANCH = 'codex/ielts-writing-9-1-models'
RUN = 48848716255
OVERRIDES = {'4-1-2': 48852913155}


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{REPO}/{path}'], text=True))


def hosted_artifacts(run):
    origin = api(f'actions/runs/{run}')
    require(origin['head_branch'] == BRANCH, ('Unexpected PDF source branch', run))
    page = 1
    while True:
        group = api(f'actions/runs/{run}/artifacts?per_page=100&page={page}')['artifacts']
        yield from group
        if len(group) < 100:
            return
        page += 1


def retrieve(folder, lesson, signature, artifact):
    archive = folder / f'{lesson}-artifact.zip'
    with archive.open('wb') as dest:
        subprocess.run(['gh', 'api', f"repos/{REPO}/actions/artifacts/{artifact['id']}/zip"],
                       stdout=dest, check=True)
    digest = 'sha256:' + sha(archive)
    require(digest == artifact['digest'], (lesson, 'Hosted artifact SHA-256'))
    names = [lesson + '.pdf', lesson + '-pages.json']
    with ZipFile(archive) as bundle:
        for name in names:
            found = [e for e in bundle.infolist() if e.filename.rsplit('/',1)[-1] == name]
            require(len(found) == 1, (lesson, name))
            (folder/name).write_bytes(bundle.read(found[0]))
    proof = json.loads((folder/names[1]).read_text())
    require((proof['id'], proof['content_sha256'], proof['pdf_sha256']) ==
            (lesson, signature, sha(folder/names[0])), (lesson, 'Signed PDF and page evidence'))
    archive.unlink()
    return digest


def download(folder, lessons):
    require(len(set(lessons)) == len(lessons) and set(lessons) <= set(IDS), 'Unknown or duplicate lesson')
    folder.mkdir(parents=True, exist_ok=True)
    wanted = {key:OVERRIDES.get(key, RUN) for key in lessons}
    records = {}
    for run in sorted(set(wanted.values())):
        for item in hosted_artifacts(run):
            match = re.fullmatch(r'ielts91-pages-(\d+-\d+-[12])-([a-f0-9]{64})', item['name'])
            if not match or wanted.get(match[1]) != run or item['expired']:
                continue
            lesson, signature = match.groups()
            require(lesson not in records, (lesson, 'Duplicate original PDF'))
            digest = retrieve(folder, lesson, signature, item)
            records[lesson] = dict(run=run, artifact=item['name'], artifact_id=item['id'],
                                   content_signature=signature, artifact_digest=digest)
            print(lesson, 'verified original video pages', flush=True)
    require(set(records)==set(wanted), ('Missing original PDFs',set(wanted)-set(records)))
    (folder/'来源.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--ids',default=','.join(IDS))
    args=parser.parse_args()
    download(args.out,args.ids.split(','))
