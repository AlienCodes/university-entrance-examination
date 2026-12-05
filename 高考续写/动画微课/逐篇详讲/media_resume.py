"""Restore earlier lesson media by artifact name. Text, voice, art and movie checks run before reuse."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from lesson import HERE, ROOT, load

EDITION = 'snow-final-954a2851'
BASELINE_RUN = 47534691466


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def production_stamp():
    project = HERE.relative_to(ROOT)
    paths = [str(project / filename) for filename in ('audio.py', 'cards.html', 'render.py', 'scenes.py', 'pacing.py', 'media_resume.py')]
    paths.extend(('高考续写/动画微课/雪夜被困/自然配音/讲课变调.py', '高考续写/动画微课/雪夜被困/自然配音/字幕切分.py',
                  '高考续写/动画微课/雪夜被困/自然配音/成片响度.py', 'tools/tts/去呼吸.py', 'tools/tts/续写读音.py', 'tools/tts/续写韵母.py', 'tools/tts/续写得字语流.py',
                  'tools/tts/续写彼得核音.py', 'tools/tts/续写配音复听.py', 'tools/tts/续写男声_义务得.wav', '高考语法填空/tts/音色/用户本人_2.json',
                  '高考语法填空/tools/挑参考.py', '雅思/学术阅读/tools/aiden_profile.py', '雅思/学术阅读/tools/aiden-model-lock.json',
                  '雅思/学术阅读/声音试听/sample.py', '.github/workflows/gaokao-continuation-video-entry.yml'))
    tree = subprocess.check_output(['git', '-C', str(ROOT), 'ls-tree', '-rz', 'HEAD', '--', *paths])
    if tree.count(b'\0') != len(paths):
        raise ValueError('Missing production input in this checkout')
    return hashlib.sha256(tree).hexdigest()


def artifacts(repo, name):
    result = subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/artifacts?name={name}&per_page=20'])
    for item in json.loads(result)['artifacts']:
        run = item.get('workflow_run') or {}
        if (item['name'] == name and not item['expired'] and run.get('head_branch') == 'codex/gaokao-continuation-lessons'
                and run.get('repository_id') == run.get('head_repository_id')):
            yield item


def unpack(repo, item, target, allowed):
    # gh follows temporary signed ZIP URLs. Never execute source carried by an artifact.
    with tempfile.TemporaryDirectory() as tmp:
        bundle = Path(tmp) / 'source.zip'
        with bundle.open('wb') as out:
            subprocess.run(['gh', 'api', f"repos/{repo}/actions/artifacts/{item['id']}/zip"], stdout=out, check=True)
        digest = item.get('digest')
        if digest and digest != 'sha256:' + sha(bundle):
            raise ValueError('Artifact hash mismatch: ' + item['name'])
        target.mkdir(parents=True, exist_ok=True)
        with ZipFile(bundle) as z:
            for entry in z.infolist():
                if re.fullmatch(allowed, entry.filename):
                    path = target / entry.filename
                    if not path.exists():
                        path.parent.mkdir(parents=True, exist_ok=True)
                        with z.open(entry) as source, path.open('wb') as dest:
                            shutil.copyfileobj(source, dest)


def checked(directory, lesson_path):
    lesson = load(lesson_path)
    report = directory / 'video-checked.json'
    timeline = directory / 'timeline.json'
    video = directory / (lesson['id'] + '.mp4')
    pacing = directory / 'pacing-checked.json'
    if not pacing.is_file():
        return False
    pronunciation = directory / 'pronunciation-checked.json'
    manifest = directory / 'de-context-review/manifest.json'
    if not all(f.is_file() for f in (report, timeline, video, pronunciation, manifest)):
        return False
    turns = load(manifest)['turns']
    if any(not re.fullmatch(r'de-[0-9]+\.wav', turn['file']) or not (manifest.parent / turn['file']).is_file() for turn in turns):
        return False
    r = load(report)
    checks = dict(series_edition=EDITION, production_sha256=production_stamp(), manuscript_sha256=sha(lesson_path),
                  id=lesson['id'], paper=lesson['paper'], title=lesson['title'], held_frames=48, hold_seconds=2)
    return (all(r.get(k) == v for k, v in checks.items()) and r.get('bytes') == video.stat().st_size
            and r.get('sha256') == sha(video) and r.get('timeline_sha256') == sha(timeline)
            and r.get('pacing_sha256') == sha(pacing)
            and load(pacing).get('video_sha256') == sha(video)
            and load(pacing).get('timeline_sha256') == sha(timeline)
            and r.get('pronunciation_sha256') == sha(pronunciation) and r.get('context_review_sha256') == sha(manifest))


def prepare(pid, manuscript, dest):
    lesson = load(manuscript)
    if lesson['id'] != pid or not lesson['rows'] or not lesson['ending']:
        raise ValueError('Missing or incorrect manuscript for ' + pid)
    repo = os.environ['GITHUB_REPOSITORY']
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(manuscript, dest / 'lesson.json')
    done = dest / 'checked'
    for item in artifacts(repo, 'checked-video-' + pid):
        # The original x02 film predates the new teaching edition. Its recordings and art remain useful.
        if item['workflow_run']['id'] == BASELINE_RUN:
            continue
        unpack(repo, item, done, rf'{pid}\.mp4|timeline\.json|video-checked\.json|pacing-checked\.json|pronunciation-checked\.json|de-context-review/(?:manifest\.json|de-[0-9]+\.wav)')
        if checked(done, manuscript):
            shutil.copyfile(manuscript, done / 'lesson.json')
            print(f"Reusing verified {pid} from {item['workflow_run']['id']}")
            return True
        shutil.rmtree(done)
        break
    names = [f'voice-{pid}-{lang}-{i}' for lang,count in [('zh',6),('en',2)] for i in range(count)]
    for name in names:
        for n, item in enumerate(artifacts(repo, name)):
            if n >= 2:
                break
            unpack(repo, item, dest / 'clips', r'[0-9a-f]{24}\.(?:wav|json)')
    for item in artifacts(repo, 'scenes-' + pid):
        unpack(repo, item, dest / 'art', r'scene-[012]\.png|scenes\.json')
        break
    print(f'{pid}: {len(list((dest / "clips").glob("*.wav")))} previous recordings available')
    return False


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('pid')
    parser.add_argument('manuscript', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    ready = prepare(args.pid, args.manuscript, args.dest)
    with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
        print('finished=' + str(ready).lower(), file=f)
