"""Publish the 28 final continuation videos as independently downloadable ZIP volumes."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
EDITION = 'snow-final-954a2851'
TAG = 'gaokao-continuation-28-final-2026'
PREFIX = 'gaokao-continuation-28'
SOURCES_ZIP = PREFIX + '-production-sources.zip'
VOLUME_LIMIT = 2_000_000_000  # Allow headroom below GitHub's 2 GiB asset limit.
CHUNK = 4 * 1024 * 1024
FPS = 24
RATE = 24000
SNOW_WORKFLOW = '.github/workflows/gaokao-snow-locked-final.yml'
SNOW_SCRIPT = '高考续写/动画微课/雪夜被困/自然配音/定稿合成.py'
SNOW_MANUSCRIPT = '高考续写/动画微课/雪夜被困/自然配音/中文讲解逐字稿.md'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha256(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def papers():
    source = read_json(ROOT / '高考续写/续写题汇总.json')['续写题']
    vocabulary = read_json(ROOT / '高考续写/精读/data/vocab.json')['passages']
    result = {}
    for passage in vocabulary:
        pid = passage['id']
        if re.fullmatch(r'x(0[1-9]|1[0-9]|2[0-8])', pid):
            index = int(pid[1:]) - 1
            paper = source[index]
            if pid in result or paper['编号'] != index + 1:
                raise ValueError(f'篇目编号重复或原题不符：{pid}')
            result[pid] = (paper['标题'], passage['title'])
    if set(result) != {f'x{i:02}' for i in range(1, 29)}:
        raise ValueError('题库中找不到全部28篇原题')
    return result


def check_media(path, frames):
    probe = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)]))
    videos = [s for s in probe['streams'] if s['codec_type'] == 'video']
    sounds = [s for s in probe['streams'] if s['codec_type'] == 'audio']
    if len(videos) != 1 or len(sounds) != 1 or frames <= 48:
        raise ValueError(f'{path.name} 缺少完整音画')
    v, a = videos[0], sounds[0]
    if (v['width'], v['height'], Fraction(v['avg_frame_rate']), int(v['nb_frames'])) != (1920, 1080, FPS, frames):
        raise ValueError(f'{path.name} 与核验记录中的帧数、尺寸或帧率不符')
    if abs(float(a['duration']) - frames/FPS) > .06:
        raise ValueError(f'{path.name} 音画时长不一致')
    # Seek one full frame before the hold, then compare all 48 encoded hold frames.
    def decode(first_frame, *args):
        return subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', f'{first_frame/FPS:.9f}',
            '-i', str(path), *args, '-threads', '1', '-'])
    images = np.frombuffer(decode(frames-49, '-an', '-vf', 'scale=240:135,format=gray',
                                  '-frames:v', '49', '-f', 'rawvideo'), dtype=np.uint8)
    if images.size != 49 * 240 * 135:
        raise ValueError(f'{path.name} 片尾视频长度不符')
    images = images.reshape(49, 135, 240).astype(np.int16)
    if np.std(images[0]) <= 10 or np.abs(images[1:] - images[0]).mean(axis=(1,2)).max() >= .7:
        raise ValueError(f'{path.name} 片尾没有在小结画面定格两秒')
    pcm = np.frombuffer(decode(frames-48, '-vn', '-ac', '1', '-ar', str(RATE), '-f', 'f32le'), dtype='<f4')[:2*RATE]
    if len(pcm) != 2 * RATE or not np.isfinite(pcm).all() or np.abs(pcm).max() >= .001:
        raise ValueError(f'{path.name} 片尾两秒不完全静音')


def check_readings(pid, directory, report):
    certificate = directory / 'pronunciation-checked.json'
    if sha256(certificate) != report['pronunciation_sha256']:
        raise ValueError(f'{pid} 的实际配音读音报告与成片验收记录不符')
    proof = read_json(certificate)
    if pid == 'x01':
        counts = Counter(target['expected_pinyin'] for target in proof['targets'])
        # The approved first-episode script has four modal 得, plus 一加 and both readings of 地.
        if (proof['id'] != pid or proof['video_sha256'] != report['sha256']
                or any(counts[pinyin] < count for pinyin, count in {'děi':4, 'yì':1, 'de':1, 'dì':1}.items())
                or any(t['matched'] is not True for t in proof['targets'])):
            raise ValueError('雪夜成片中仍有未经实际验证的指定读音')
        return
    if not isinstance(proof, list):
        raise ValueError(f'{pid} 的配音报告格式不符')
    readings = [r for turn in proof for r in turn['readings']]
    if (len(readings) != report['checked_pronunciations']
            or sum(r['required'] for r in readings) != report['required_pronunciations']):
        raise ValueError(f'{pid} 的实录读音数量与成片记录不符')
    for r in readings:
        required = r['expected'] in ('děi', 'yì', 'jiā') or (r['text'] == '地' and r['expected'] in ('de', 'dì'))
        if r['required'] is not required or (required and r['matched'] is not True):
            raise ValueError(f'{pid} 的指定字音尚未核准：{r["text"]} {r["expected"]}')


def checked_lesson(pid, directory, paper, reference_title):
    path = directory / (pid + '.mp4')
    report = read_json(directory / 'video-checked.json')
    permitted_titles = {reference_title, '雪夜被困'} if pid == 'x01' else {reference_title}
    if (report['series_edition'] != EDITION or report['id'] != pid or report['paper'] != paper
            or report['title'] not in permitted_titles or not re.fullmatch('[0-9a-f]{64}', report['manuscript_sha256'])):
        raise ValueError(f'{pid} 的版次、原题或定稿标识不符')
    manuscript = directory / 'lesson.json'
    if pid == 'x01' and not manuscript.exists():
        manuscript = directory / 'manuscript.md'
    if not manuscript.is_file() or sha256(manuscript) != report['manuscript_sha256']:
        raise ValueError(f'{pid} 录制所用逐字稿与验收记录不符')
    if (report['held_frames'] != 48 or report['hold_seconds'] != 2
            or not 0 <= report['silent_tail_peak'] < .001 or type(report['frames']) is not int):
        raise ValueError(f'{pid} 没有有效的两秒静默定格记录')
    if path.stat().st_size != report['bytes'] or sha256(path) != report['sha256']:
        raise ValueError(f'{pid} 视频文件与音画终验记录不一致')
    check_readings(pid, directory, report)
    check_media(path, report['frames'])
    filename = f'{pid[1:]} {paper} {report["title"]}.mp4'
    for char in '<>:"/\\|?*':
        filename = filename.replace(char, ' ')
    return {key: report[key] for key in ('id', 'paper', 'title', 'manuscript_sha256', 'pronunciation_sha256', 'bytes', 'sha256', 'frames')} | {'file':filename}


def gh(*args, check=True, **kwargs):
    return subprocess.run(['gh', *map(str, args)], check=check, **kwargs)


def api(repo, path, *args):
    return json.loads(gh('api', f'repos/{repo}/{path}', *args, stdout=subprocess.PIPE).stdout)


def artifact_sources(repo, runs, ids, *, commit=None, branch=None):
    """A caller can place an approved replacement run before its older batch."""
    if not isinstance(runs, list) or not runs or any(type(run) != int or run <= 0 for run in runs):
        raise ValueError('source_runs 需要 GitHub Actions 作业编号数组')
    sources = {}
    for run in dict.fromkeys(runs):
        page = 1
        while True:
            data = api(repo, f'actions/runs/{run}/artifacts?per_page=100&page={page}')
            for art in data['artifacts']:
                pid = art['name'].removeprefix('checked-video-')
                if art['name'] == 'checked-video-' + pid and pid in ids and not art['expired']:
                    sources.setdefault(pid, art['id'])
            if page * 100 >= data['total_count']:
                break
            page += 1
    missing = sorted(ids - sources.keys())
    if missing == ['x01'] and commit and branch:
        run = find_snow_run(repo, commit, branch)
        sources.update(artifact_sources(repo, [run], {'x01'}))
    elif missing:
        raise ValueError('尚缺正式验收视频：' + '、'.join(missing))
    return sources


def find_snow_run(repo, commit, branch):
    # A queue-only update may use a first episode built on an earlier commit.
    # In that case the workflow, renderer and final manuscript must have identical Git blob IDs.
    paths = (SNOW_WORKFLOW, SNOW_SCRIPT, SNOW_MANUSCRIPT)
    local = [subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', f'{commit}:{path}'],
                                     text=True).strip() for path in paths]
    listing = f'actions/workflows/{SNOW_WORKFLOW.split("/")[-1]}/runs?branch={quote(branch, safe="")}&per_page=100'
    runs = api(repo, listing)['workflow_runs']
    candidate = next((run for run in runs if run['head_sha'] == commit), None)
    if candidate is None:
        for run in runs:
            if all(api(repo, f'contents/{quote(path)}?ref={run["head_sha"]}')['sha'] == blob
                   for path, blob in zip(paths, local)):
                candidate = run
                break
    if candidate is None:
        raise ValueError('同一生产分支未找到与本次定稿匹配的雪夜制片运行')
    rid = candidate['id']
    print(f'等待匹配的雪夜定稿成片：{candidate["html_url"]}', flush=True)
    while candidate['status'] != 'completed':
        time.sleep(60)
        candidate = api(repo, f'actions/runs/{rid}')
    if candidate['conclusion'] != 'success':
        raise ValueError(f'雪夜制片未通过：{candidate["html_url"]}')
    return rid


def receive(repo, artifact_id, pid, directory):
    archive = directory / 'artifact.zip'
    with archive.open('wb') as out:
        gh('api', f'repos/{repo}/actions/artifacts/{artifact_id}/zip', stdout=out)
    with ZipFile(archive) as zipped:
        names = zipped.namelist()
        manuscript = 'lesson.json'
        if pid == 'x01' and manuscript not in names:
            manuscript = 'manuscript.md'
        files = [pid+'.mp4', 'video-checked.json', 'pronunciation-checked.json', manuscript]
        if 'timeline.json' in names:
            files.append('timeline.json')
        for name in files:
            if names.count(name) != 1:
                raise ValueError(f'{pid} 的归档缺少或重复 {name}')
            with zipped.open(name) as source, (directory / name).open('wb') as out:
                shutil.copyfileobj(source, out, CHUNK)
    archive.unlink()


def pack(sources, output, fetch=None, limit=VOLUME_LIMIT):
    roster = papers()
    if set(roster) != set(sources):
        raise ValueError('必须提供全28篇的成片与验收记录')
    output.mkdir(parents=True, exist_ok=True)
    if list(output.iterdir()):
        raise ValueError('打包目录必须为空，以免混入上次的分卷')
    lessons = []
    volumes = []
    source_records = []
    source_bundle = ZipFile(output / SOURCES_ZIP, 'x', compression=ZIP_STORED)
    bundle = None
    predicted_size = 22
    try:
        for pid in sorted(roster):
            with tempfile.TemporaryDirectory() as temporary:
                if fetch:
                    directory = Path(temporary)
                    fetch(sources[pid], pid, directory)
                else:
                    directory = Path(sources[pid])
                row = checked_lesson(pid, directory, *roster[pid])
                if any(x['sha256'] == row['sha256'] for x in lessons):
                    raise ValueError(f'{pid} 的 MP4 与其他篇目完全相同')
                # ZIP_STORED: each file adds its payload, local and central headers, and both names.
                entry_size = row['bytes'] + 76 + 2 * len(row['file'].encode('utf-8'))
                if entry_size + 22 > limit:
                    raise ValueError(f'{pid} 单篇视频超过单个 Release 附件大小上限')
                if not bundle or predicted_size + entry_size > limit:
                    if bundle:
                        bundle.close()
                    fname = f'{PREFIX}-{len(volumes)+1:02}.zip'
                    volumes.append({'file':fname})
                    bundle = ZipFile(output / fname, 'x', compression=ZIP_STORED)
                    predicted_size = 22
                info = ZipInfo(row['file'], date_time=(2026,1,1,0,0,0))
                info.file_size = row['bytes']
                info.external_attr = 0o100644 << 16
                with (directory / (pid+'.mp4')).open('rb') as src, bundle.open(info, 'w') as dest:
                    shutil.copyfileobj(src, dest, CHUNK)
                row['volume'] = volumes[-1]['file']
                predicted_size += entry_size
                folder = Path(row['file']).stem
                manuscript_name = 'lesson.json' if (directory / 'lesson.json').is_file() else 'manuscript.md'
                files = [(manuscript_name, row['manuscript_sha256'])]
                if (directory / 'timeline.json').is_file():
                    timeline_hash = sha256(directory / 'timeline.json')
                    expected = read_json(directory / 'video-checked.json').get('timeline_sha256')
                    if expected is not None and expected != timeline_hash:
                        raise ValueError(f'{pid} 成片计时轨与验收记录不符')
                    files.append(('timeline.json', timeline_hash))
                for name, digest in files:
                    archive_name = f'{folder}/{name}'
                    info = ZipInfo(archive_name, date_time=(2026,1,1,0,0,0))
                    info.external_attr = 0o100644 << 16
                    with (directory / name).open('rb') as src, source_bundle.open(info, 'w') as dst:
                        shutil.copyfileobj(src, dst, CHUNK)
                    source_records.append({'id':pid, 'file':archive_name, 'sha256':digest})
                lessons.append(row)
    finally:
        source_bundle.close()
        if bundle:
            bundle.close()
    for volume in volumes:
        zpath = output / volume['file']
        rows = [r for r in lessons if r['volume'] == zpath.name]
        with ZipFile(zpath) as z:
            if z.namelist() != [r['file'] for r in rows] or zpath.stat().st_size > limit:
                raise ValueError(f'{zpath.name} 目录或大小不符')
            for row in rows:
                with z.open(row['file']) as stream:
                    if z.getinfo(row['file']).file_size != row['bytes'] or hashlib.file_digest(stream, 'sha256').hexdigest() != row['sha256']:
                        raise ValueError(f'{row["id"]} 压缩包与原件不符')
        volume.update(bytes=zpath.stat().st_size, sha256=sha256(zpath), lessons=len(rows))
    source_path = output / SOURCES_ZIP
    with ZipFile(source_path) as zipped:
        if zipped.namelist() != [r['file'] for r in source_records]:
            raise ValueError('制作源稿包目录不符')
        for record in source_records:
            with zipped.open(record['file']) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != record['sha256']:
                    raise ValueError(f'制作源稿打包校验失败：{record["file"]}')
    sources_asset = dict(file=SOURCES_ZIP, bytes=source_path.stat().st_size, sha256=sha256(source_path),
                         manuscripts=len(lessons), timelines=len(source_records)-len(lessons), files=source_records)
    receipt = {'edition':EDITION, 'count':len(lessons), 'volumes':volumes, 'videos':lessons,
               'production_sources':sources_asset}
    (output / 'videos.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return receipt


def get_release(repo):
    lookup = gh('release','view',TAG,'--repo',repo,'--json','apiUrl', check=False,
                capture_output=True, text=True)
    if lookup.returncode:
        if 'release not found' in lookup.stderr.lower() or '404' in lookup.stderr:
            return None
        raise RuntimeError(lookup.stderr)
    url = json.loads(lookup.stdout)['apiUrl']
    return json.loads(gh('api', url, stdout=subprocess.PIPE).stdout)


def confirm_asset(asset, record):
    if asset['state'] != 'uploaded' or asset['size'] != record['bytes'] or asset.get('digest') != 'sha256:'+record['sha256']:
        raise ValueError(f'已存在的附件与本次校验结果不符：{asset["name"]}')


def check_remote(url, record):
    for attempt in range(4):
        try:
            digest = hashlib.sha256()
            count = 0
            request = Request(url, headers={'Accept-Encoding':'identity', 'User-Agent':'gaokao-continuation-release'})
            with urlopen(request, timeout=120) as stream:
                while block := stream.read(CHUNK):
                    count += len(block)
                    digest.update(block)
            if count != record['bytes'] or digest.hexdigest() != record['sha256']:
                raise ValueError(f'正式下载与本地文件不符：{url}')
            return
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def publish(repo, commit, output, receipt):
    manifest = output / 'videos.json'
    records = {v['file']:v for v in receipt['volumes']}
    records[SOURCES_ZIP] = receipt['production_sources']
    records[manifest.name] = dict(bytes=manifest.stat().st_size, sha256=sha256(manifest))
    title = '高考英语读后续写 · 28篇逐句写作视频'
    release = get_release(repo)
    if release is None:
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / 'notes.md'
            notes.write_text('28篇高考读后续写逐句讲解视频，按照原题年份、卷别和篇名命名。\n\n'
                + ('下载视频 ZIP 即可解压全部 28 篇。' if len(receipt['volumes']) == 1 else '请下载带编号的视频 ZIP 分卷，每个分卷都可以单独解压。')
                + f'\n\n可编辑的成片逐字稿和已有计时轨单独保存在 {SOURCES_ZIP}。逐篇目录、字节数和 SHA-256 见 videos.json。\n', encoding='utf-8')
            gh('release','create',TAG,'--repo',repo,'--target',commit,'--title',title,'--notes-file',notes,'--draft')
        release = get_release(repo)
    if release is None or release['tag_name'] != TAG or release['prerelease']:
        raise ValueError('正式 Release 身份不符')
    assets = {a['name']:a for a in release['assets']}
    if len(assets) != len(release['assets']) or assets.keys() - records.keys():
        raise ValueError('同名 Release 内已存在未列入本次交付的资产')
    for name, record in records.items():
        asset = assets.get(name)
        if asset and release['draft'] and asset['state'] == 'starter' and asset['size'] == 0:
            # A failed GitHub upload can leave an empty private placeholder.
            gh('api', f'repos/{repo}/releases/assets/{asset["id"]}', '--method', 'DELETE')
            asset = None
        if asset:
            confirm_asset(asset, record)
        elif release['draft']:
            gh('release','upload',TAG,output/name,'--repo',repo)
        else:
            raise ValueError(f'同名正式版中的附件不全，不能覆盖：{name}')
    release = get_release(repo)
    if {a['name'] for a in release['assets']} != set(records):
        raise ValueError('远端附件列表不符')
    for asset in release['assets']:
        confirm_asset(asset, records[asset['name']])
    if release['draft']:
        gh('release','edit',TAG,'--draft=false','--prerelease=false','--latest=false','--repo',repo)
    public = get_release(repo)
    if public['draft'] or public['prerelease'] or {a['name'] for a in public['assets']} != set(records):
        raise ValueError('无法确认正式发布状态')
    proof = []
    for asset in public['assets']:
        record = records[asset['name']]
        confirm_asset(asset, record)
        check_remote(asset['browser_download_url'], record)
        proof.append({'name':asset['name'], 'url':asset['browser_download_url'],
                      'bytes':record['bytes'], 'sha256':record['sha256']})
    result = {'release':public['html_url'], 'count':receipt['count'], 'assets':proof}
    (output / 'release-verified.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-runs', required=True, help='GitHub run IDs, most recent approved source first')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    repo = os.environ['GITHUB_REPOSITORY']
    runs = json.loads(args.source_runs)
    sources = artifact_sources(repo, runs, papers().keys(), commit=os.environ['GITHUB_SHA'],
                               branch=os.environ['GITHUB_REF_NAME'])
    def fetch(artifact, pid, directory):
        receive(repo, artifact, pid, directory)
        if pid == 'x01':
            if sha256(directory / 'manuscript.md') != sha256(ROOT / SNOW_MANUSCRIPT):
                raise ValueError('首篇成片与当前提交中的雪夜定稿不同')
        else:
            from lesson import verify
            verify(pid, directory)
    receipt = pack(sources, args.output, fetch=fetch)
    result = publish(repo, os.environ['GITHUB_SHA'], args.output, receipt)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(summary, 'a', encoding='utf-8') as file:
            file.write('已回下载全部28部成片和逐篇清单。\n\n')
            for a in result['assets']:
                file.write(f'- [{a["name"]}]({a["url"]})　{a["bytes"]:,} 字节　`{a["sha256"]}`\n')


if __name__ == '__main__':
    main()
