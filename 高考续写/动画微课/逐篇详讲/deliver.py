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
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZIP_STORED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[3]
EDITION = 'snow-final-954a2851'
TAG = 'gaokao-continuation-28-final-2026-v4'
RETAINED_VIDEO_RUN = 47548650302
SNOW_VIDEO_RUN = 47547208201
REMIX_IDS = {'x04', 'x13', 'x14'}
PRODUCTION_BRANCH = 'codex/gaokao-continuation-lessons'
PLAN = Path(__file__).resolve().parent / '全集发布来源.json'
PREFIX = 'gaokao-continuation-28'
SOURCES_ZIP = PREFIX + '-production-sources.zip'
VOLUME_LIMIT = 2_000_000_000  # Allow headroom below GitHub's 2 GiB asset limit.
CHUNK = 4 * 1024 * 1024
FPS = 24
RATE = 24000
SNOW_WORKFLOW = '.github/workflows/gaokao-snow-locked-final.yml'
SNOW_SCRIPT = '高考续写/动画微课/雪夜被困/自然配音/定稿合成.py'
SNOW_MANUSCRIPT = '高考续写/动画微课/雪夜被困/自然配音/中文讲解逐字稿.md'
SNOW_RECORDINGS = '高考续写/动画微课/雪夜被困/自然配音/定稿发音复核.json'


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
    import numpy as np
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
        pronunciations = {'得先有人':'děi', '我们得从这儿':'děi', '这几个词一加':'yì', '焦急地问':'de', '目的地':'dì'}
        wording = {'我们必须把车的去处交代清楚', '接下来就需要我们把这段情节写出来'}
        targets, edits = proof['targets'], proof.get('wording',[])
        signals = read_json(ROOT / SNOW_RECORDINGS)
        approved = {r['phrase']:r for r in signals['takes']+signals['wording']}
        manuscript = (directory / 'manuscript.md').read_text(encoding='utf-8')
        if (proof['id'] != pid or proof['video_sha256'] != report['sha256']
                or len(targets)!=len(pronunciations) or len(edits)!=len(wording)
                or report['checked_pronunciations']!=5 or report['required_pronunciations']!=5
                or report['checked_wording']!=2
                or {t['phrase']:t['expected_pinyin'] for t in targets}!=pronunciations
                or set(approved)!=set(pronunciations)|wording
                or {t['phrase'] for t in edits}!=wording
                or any(t['required'] is not True for t in targets)):
            raise ValueError('首篇必须核准最新措辞及对应的五处指定音节')
        for take in targets+edits:
            studio = approved[take['phrase']]
            if (take['matched'] is not True or studio['matched'] is not True
                    or any(take.get(k)!=studio.get(k) for k in ('text','expected_pinyin','source_sha256','start','stop'))
                    or take['phrase'] not in take['text'] or take['text'] not in manuscript
                    or not re.fullmatch('[0-9a-f]{64}',take['source_sha256'])
                    or not 0.82<=take['encoded_correlation']<=1.0001
                    or not 0<=take['at']<take['end']<=report['frames']/FPS):
                raise ValueError('雪夜本版成片与定稿录音及校准时间不符：'+take['phrase'])
        return
    if not isinstance(proof, list):
        raise ValueError(f'{pid} 的配音报告格式不符')
    readings = [r for turn in proof for r in turn['readings']]
    if (len(readings) != report['checked_pronunciations']
            or sum(r['required'] for r in readings) != report['required_pronunciations']):
        raise ValueError(f'{pid} 的实录读音数量与成片记录不符')
    for r in readings:
        required = (r['expected'] in ('děi', 'yì', 'jiā') or (r['text']=='彼得' and r['expected']=='bǐ dé')
                    or (r['text'] == '地' and r['expected'] in ('de', 'dì')))
        if r['required'] is not required or (required and r['matched'] is not True):
            raise ValueError(f'{pid} 的指定字音尚未核准：{r["text"]} {r["expected"]}')


def check_pacing(pid, directory, report):
    """Verify each timed pause against both the scene timeline and the decoded final audio when available."""
    certificate=directory/'pacing-checked.json'
    timeline=directory/'timeline.json'
    proof=read_json(certificate)
    if (sha256(certificate)!=report['pacing_sha256'] or proof['video_sha256']!=report['sha256']
            or proof['timeline_sha256']!=sha256(timeline) or proof['timeline_sha256']!=report['timeline_sha256']
            or (proof.get('schema'),proof.get('method'),proof.get('sample_rate'))!=(1,'mandarin-anchored-pauses-v1',RATE)):
        raise ValueError(f'{pid} 的成片、计时轨或实际停顿核验报告不一致')
    pages=read_json(timeline)
    content_frames=pages[-1]['first']+pages[-1]['frames']
    if content_frames+48!=report['frames']:
        raise ValueError(f'{pid} 停顿计时轨没有覆盖全片及两秒尾缓冲')
    midpoint=content_frames*(RATE//FPS)/2
    groups={part:{'turns':0, 'observations':0} for part in ('first','second')}
    events=[]
    for page in pages:
        base=page['first']*(RATE//FPS)
        for turn in page['turns']:
            if turn['lang']=='zh':
                if turn['pacing_risks']:
                    raise ValueError(f'{pid} 有尚未解决的连续急读')
                part='first' if base+(turn['start']+turn['stop'])/2<midpoint else 'second'
                groups[part]['turns']+=1
            for anchor in turn['pacing']:
                center=base+turn['start']+anchor['center']
                part='first' if center<midpoint else 'second'
                groups[part]['observations']+=1
                events.append((center,part,anchor))
    if (groups!=proof['parts'] or any(min(g.values())<=0 for g in groups.values())
            or len(events)!=len(proof['events'])):
        raise ValueError(f'{pid} 前半段或后半段的实际中文停顿与时间轴不对应')
    total=report['frames']*(RATE//FPS)
    for (center,part,anchor),event in zip(events,proof['events']):
        a,b=event['quiet_start'],event['quiet_end']
        if (part!=event['part'] or round(event['at']*RATE)!=center
                or any(event.get(k)!=anchor.get(k) for k in ('kind','index','added_ms','target_ms'))
                or event['kind'] not in ('comma','sentence','transition')
                or not 0<=a<=center<=b<=total or round((b-a)*1000/RATE,2)!=event['quiet_ms']
                or ((event['kind']=='transition' or event['added_ms']) and event['quiet_ms']+12<event['target_ms'])):
            raise ValueError(f'{pid} 第{center/RATE:.2f}秒处的停顿测量、位置或所需时长不符')
    media=directory/(pid+'.mp4')
    if media.is_file():
        import numpy as np
        from pacing import measure
        pcm=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(media),'-vn','-ac','1',
                          '-ar',str(RATE),'-f','f32le','-']), dtype='<f4')
        measured,failed=measure(pcm,RATE,pages,FPS)
        if failed or any(measured[k]!=proof[k] for k in measured):
            raise ValueError(f'{pid} 对最终MP4前后半段重新解码测得的停顿与报告不同')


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
    filename = video_name(pid, paper, report['title'])
    row={key: report[key] for key in ('id','paper','title','manuscript_sha256','pronunciation_sha256','bytes','sha256','frames')}
    row['file']=filename
    if pid!='x01':
        check_pacing(pid,directory,report)
        row['pacing_sha256']=report['pacing_sha256']
        row['timeline_sha256']=report['timeline_sha256']
    return row


def video_name(pid, paper, title):
    filename=f'{pid[1:]} {paper} {title}.mp4'
    for char in '<>:"/\\|?*':
        filename=filename.replace(char,' ')
    return filename


def gh(*args, check=True, **kwargs):
    return subprocess.run(['gh', *map(str, args)], check=check, **kwargs)


def api(repo, path, *args):
    return json.loads(gh('api', f'repos/{repo}/{path}', *args, stdout=subprocess.PIPE).stdout)


def artifact_sources(repo, runs, ids, *, commit=None, branch=None, allow_incomplete=False):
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
    elif missing and not allow_incomplete:
        raise ValueError('尚缺正式验收视频：' + '、'.join(missing))
    return sources


def planned_sources(repo, plan, *, wait_seconds=0):
    runs = plan['video_runs']
    snow = plan['snow_run']
    if (not isinstance(runs, list) or len(runs) < 2 or snow != SNOW_VIDEO_RUN or type(snow) is not int
            or any(type(r) is not int or r <= 0 for r in runs) or snow in runs
            or runs[-1] != RETAINED_VIDEO_RUN or any(r <= RETAINED_VIDEO_RUN for r in runs[:-1])
            or len(set(runs)) != len(runs)):
        raise ValueError('请依次登记三篇重混的新版运行、原24篇的正式运行和雪夜定稿编号')
    ids = {f'x{i:02}' for i in range(2, 29)}
    scopes = {rid: REMIX_IDS for rid in runs[:-1]}
    scopes[RETAINED_VIDEO_RUN] = ids - REMIX_IDS
    scopes[snow] = {'x01'}
    repair_origins = []
    for rid in scopes:
        job = api(repo, f'actions/runs/{rid}')
        expected = SNOW_WORKFLOW if rid == snow else '.github/workflows/gaokao-continuation-manuscripts.yml'
        if (job['head_branch'] != PRODUCTION_BRANCH or job['path'] != expected
                or job['head_repository']['full_name'].lower() != repo.lower()):
            raise ValueError(f'第{rid}次运行的仓库、生产分支或制片流程与计划不符')
        if rid in runs[:-1]:
            repair_origins.append(job)
    deadline = time.monotonic()+wait_seconds
    previous = None
    while True:
        sources = {}
        for rid, authorized in scopes.items():
            needed = authorized - sources.keys()
            if needed:
                sources.update(artifact_sources(repo, [rid], needed, allow_incomplete=True))
        missing = sorted((ids|{'x01'})-sources.keys())
        if missing:
            # Rerun-failed-jobs retains its run ID. A separately dispatched retry may also
            # contribute only if workflow, repository, branch and immutable commit are identical.
            for origin in repair_origins:
                missing_ids = REMIX_IDS - sources.keys()
                if not missing_ids:
                    continue
                workflow=origin['path'].rsplit('/',1)[-1]
                query=(f'actions/workflows/{workflow}/runs?branch={quote(PRODUCTION_BRANCH,safe="")}'
                       f'&head_sha={origin["head_sha"]}&per_page=100')
                repeats=[r['id'] for r in api(repo,query)['workflow_runs']
                         if r['id']>origin['id'] and r['path']==origin['path'] and r['head_sha']==origin['head_sha']
                         and r['head_branch']==PRODUCTION_BRANCH and r['head_repository']['full_name'].lower()==repo.lower()]
                if repeats:
                    sources.update(artifact_sources(repo,repeats,missing_ids,allow_incomplete=True))
            missing = sorted((ids|{'x01'})-sources.keys())
        if not missing:
            return sources
        if missing != previous:
            print('等待指定新版运行验收：'+'、'.join(missing),flush=True)
            previous=missing
        remaining = deadline-time.monotonic()
        if remaining<=0:
            if wait_seconds:
                return None
            raise ValueError('指定运行尚未交付全部28部成片')
        time.sleep(min(60,remaining))


def snow_render_ready(repo, rid):
    """Only the optional individual publication may fail after the checked artifact exists."""
    data = api(repo, f'actions/runs/{rid}/artifacts?name=checked-video-x01&per_page=100')
    artifacts = [a for a in data['artifacts'] if a['name'] == 'checked-video-x01' and not a['expired']]
    if len(artifacts) != 1:
        return False
    jobs = api(repo, f'actions/runs/{rid}/jobs?filter=latest&per_page=100')['jobs']
    render = next((job for job in jobs if job['name'] == 'render'), None)
    if not render or any(j['conclusion'] not in ('success', 'skipped') for j in jobs if j is not render):
        return False
    steps = render['steps']
    quality = next((s for s in steps if s['name'] == '渲染全片并逐帧核对结尾和音轨'), None)
    release = next((s for s in steps if s['name'] == '发布首篇定稿并回下载复核'), None)
    if not quality or quality['conclusion'] != 'success' or not release:
        return False
    uploaded = any(quality['number'] < s['number'] < release['number'] and s['conclusion'] == 'success'
                   and 'actions/upload-artifact@' in s['name'] for s in steps)
    return uploaded and all(s['conclusion'] in (None, 'success', 'skipped') or s is release for s in steps)


def find_snow_run(repo, commit, branch):
    # A queue-only update may use a first episode built on an earlier commit.
    # In that case the workflow, renderer and final manuscript must have identical Git blob IDs.
    paths = (SNOW_WORKFLOW, SNOW_SCRIPT, SNOW_MANUSCRIPT)
    local = [subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', f'{commit}:{path}'],
                                     text=True).strip() for path in paths]
    listing = f'actions/workflows/{SNOW_WORKFLOW.split("/")[-1]}/runs?branch={quote(branch, safe="")}&per_page=100'
    runs = api(repo, listing)['workflow_runs']
    compatible = {commit: True}
    pending = None
    for candidate in sorted(runs, key=lambda r: r['head_sha'] != commit):
        sha = candidate['head_sha']
        if sha not in compatible:
            compatible[sha] = all(api(repo, f'contents/{quote(path)}?ref={sha}')['sha'] == blob
                                  for path, blob in zip(paths, local))
        if not compatible[sha]:
            continue
        rid = candidate['id']
        if candidate['conclusion'] == 'success' or snow_render_ready(repo, rid):
            print(f'采用与当前定稿匹配的雪夜成片：{candidate["html_url"]}', flush=True)
            return rid
        if pending is None and candidate['status'] != 'completed':
            pending = candidate
    if pending is None:
        raise ValueError('同一生产分支未找到与本次定稿匹配且已完成音画验收的雪夜成片')
    rid = pending['id']
    print(f'等待匹配的雪夜定稿成片：{pending["html_url"]}', flush=True)
    while True:
        record = api(repo, f'actions/runs/{rid}')
        if record['conclusion'] == 'success' or snow_render_ready(repo, rid):
            return rid
        if record['status'] == 'completed':
            raise ValueError(f'雪夜制片未通过：{record["html_url"]}')
        time.sleep(60)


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
        if pid!='x01':
            files.append('pacing-checked.json')
        if 'timeline.json' in names:
            files.append('timeline.json')
        for name in files:
            if names.count(name) != 1:
                raise ValueError(f'{pid} 的归档缺少或重复 {name}')
            with zipped.open(name) as source, (directory / name).open('wb') as out:
                shutil.copyfileobj(source, out, CHUNK)
    archive.unlink()


def check_peter(path, row, artifact_id):
    proof=read_json(path)
    occurrences=proof['occurrences']
    if (proof.get('id')!='x20' or proof.get('media_sha256')!=row['sha256']
            or proof.get('timeline_sha256')!=row['timeline_sha256']
            or proof.get('source_artifact_id')!=str(artifact_id) or proof.get('ok') is not True
            or (proof.get('count'),proof.get('passed'),len(occurrences))!=(18,18,18)):
        raise ValueError('彼得的十八处实录读音与选定的第20篇正式视频不一致')
    previous=0
    for i,item in enumerate(occurrences,1):
        at,stop=item['start'],item['stop']
        where=item['character_index']
        if (item['index']!=i or item['matched'] is not True or item['expected']!=['bǐ','dé'] or type(where) is not int or where<0
                or item['turn_text'][where:where+2]!='彼得' or at is None or stop is None
                or not 0<=item['turn_start']<=at or not previous<=at<stop<=row['frames']/FPS):
            raise ValueError(f'彼得第{i}处的人名、时码或实录读音尚未核准')
        previous=stop


def pack(sources, output, fetch=None, limit=VOLUME_LIMIT, commit=None, peter_audit=None):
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
                files = [(manuscript_name, row['manuscript_sha256']),
                         ('video-checked.json', sha256(directory/'video-checked.json')),
                         ('pronunciation-checked.json', row['pronunciation_sha256'])]
                if pid!='x01':
                    files.append(('pacing-checked.json',row['pacing_sha256']))
                if pid=='x20':
                    if not peter_audit:
                        raise ValueError('第20篇缺少独立复核最终MP4的姓名读音报告')
                    check_peter(peter_audit,row,sources[pid])
                    shutil.copyfile(peter_audit,directory/'x20-pronunciation.json')
                    files.append(('x20-pronunciation.json',sha256(peter_audit)))
                expected = read_json(directory/'video-checked.json').get('timeline_sha256')
                if expected and not (directory/'timeline.json').is_file():
                    raise ValueError(f'{pid} 缺少成片验收对应的计时轨')
                if (directory / 'timeline.json').is_file():
                    timeline_hash = sha256(directory / 'timeline.json')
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
                         manuscripts=len(lessons), timelines=sum(r['file'].endswith('/timeline.json') for r in source_records),
                         quality_reports=3*len(lessons), files=source_records)
    receipt = {'edition':EDITION, 'count':len(lessons), 'volumes':volumes, 'videos':lessons,
               'production_sources':sources_asset}
    if commit:
        receipt['commit'] = commit
    (output / 'videos.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return receipt


def verify_existing(output):
    """Reopen the recovery manifest and each ZIP before releasing the unchanged checked bytes."""
    receipt = read_json(output / 'videos.json')
    rows, volumes = receipt['videos'], receipt['volumes']
    roster = papers()
    if (receipt.get('edition') != EDITION or receipt['count'] != 28
            or [r['id'] for r in rows] != sorted(roster) or not volumes or len(volumes)>28
            or not re.fullmatch(r'[0-9a-f]{40}', receipt.get('commit', ''))):
        raise ValueError('恢复清单中的版次、生产提交或28篇目录不符')
    names = [f'{PREFIX}-{i:02}.zip' for i in range(1, len(volumes)+1)]
    if [v['file'] for v in volumes] != names or {r['volume'] for r in rows} != set(names):
        raise ValueError('恢复清单缺少分卷或分卷编号有误')
    if {path.name for path in output.glob('*.zip')} != set(names) | {SOURCES_ZIP}:
        raise ValueError('恢复目录的压缩包与清单不一致')
    if len({r['file'] for r in rows}) != 28 or len({r['sha256'] for r in rows}) != 28:
        raise ValueError('恢复清单中的视频名称或内容重复')
    for row in rows:
        pid = row['id']
        paper, title = roster[pid]
        titles = {title, '雪夜被困'} if pid == 'x01' else {title}
        if (row['paper'] != paper or row['title'] not in titles or row['frames'] <= 48
                or row['file'] != video_name(pid,paper,row['title'])
                or not re.fullmatch(r'[0-9a-f]{64}',row['pronunciation_sha256'])):
            raise ValueError(f'{pid} 的恢复清单与篇目原题不符')
    def open_record(record):
        path=output/record['file']
        if (not path.is_file() or path.is_symlink() or path.stat().st_size != record['bytes']
                or not 0 < path.stat().st_size <= VOLUME_LIMIT or sha256(path) != record['sha256']):
            raise ValueError(f'待发布附件大小或摘要不符：{path.name}')
        return ZipFile(path)
    for volume in volumes:
        group = [row for row in rows if row['volume'] == volume['file']]
        with open_record(volume) as z:
            if z.namelist() != [r['file'] for r in group] or volume['lessons'] != len(group):
                raise ValueError(f'分卷中所含篇目与清单不符：{volume["file"]}')
            for row in group:
                name=row['file']
                if row['bytes'] <= 0 or z.getinfo(name).file_size != row['bytes']:
                    raise ValueError(f'分卷内视频大小与原成片不符：{name}')
    sources=receipt['production_sources']
    if sources['file']!=SOURCES_ZIP or sources['manuscripts']!=28 or sources['quality_reports']!=84:
        raise ValueError('制作源稿包标识或份数不符')
    records=sources['files']
    by_id={row['id']:row for row in rows}
    if set(r['id'] for r in records)!=set(roster):
        raise ValueError('制作源稿包没有覆盖28篇')
    with open_record(sources) as z:
        if z.namelist()!=[r['file'] for r in records] or len(set(z.namelist()))!=len(records):
            raise ValueError('制作源稿包目录不符')
        timeline_count=0
        for pid,row in by_id.items():
            folder=Path(row['file']).stem
            group={r['file']:r for r in records if r['id']==pid}
            manuscript='manuscript.md' if pid=='x01' else 'lesson.json'
            expected={f'{folder}/{name}' for name in (manuscript,'video-checked.json','pronunciation-checked.json')}
            if pid!='x01':
                expected.add(f'{folder}/pacing-checked.json')
            if pid=='x20':
                expected.add(f'{folder}/x20-pronunciation.json')
            timeline=f'{folder}/timeline.json'
            if timeline in group:
                expected.add(timeline)
                timeline_count+=1
            if set(group)!=expected or group[f'{folder}/{manuscript}']['sha256']!=row['manuscript_sha256']:
                raise ValueError(f'{pid} 的制作源稿或计时轨与成片清单不符')
            with tempfile.TemporaryDirectory() as temp:
                dest=Path(temp)
                for name,record in group.items():
                    target=dest/Path(name).name
                    with z.open(name) as stream, target.open('wb') as local:
                        shutil.copyfileobj(stream,local,CHUNK)
                    if sha256(target)!=record['sha256']:
                        raise ValueError(f'源稿包内文件摘要不符：{name}')
                # Run the original manuscript, AAC, freeze and pronunciation checks on the saved bytes.
                with ZipFile(output/row['volume']) as video_zip, video_zip.open(row['file']) as src, (dest/(pid+'.mp4')).open('wb') as out:
                    shutil.copyfileobj(src,out,CHUNK)
                check_current_script(pid,dest)
                certified=checked_lesson(pid,dest,*roster[pid])
                if pid=='x20':
                    check_peter(dest/'x20-pronunciation.json',certified,receipt['video_artifact_ids'][pid])
                if any(certified[k]!=v for k,v in row.items() if k!='volume'):
                    raise ValueError(f'{pid} 的恢复内容与原成片验收不一致')
                timeline_hash=read_json(dest/'video-checked.json').get('timeline_sha256')
                if timeline_hash and (timeline not in group or group[timeline]['sha256']!=timeline_hash):
                    raise ValueError(f'{pid} 恢复后的计时轨与成片验收不符')
        if timeline_count!=sources['timelines']:
            raise ValueError('制作源稿包中的计时轨数量不符')
    return receipt


def check_current_script(pid, directory):
    if pid=='x01':
        if sha256(directory/'manuscript.md')!=sha256(ROOT/SNOW_MANUSCRIPT):
            raise ValueError('首篇成片与当前提交中的雪夜定稿不同')
    else:
        from lesson import verify
        verify(pid, directory)


def get_release(repo,tag=TAG):
    lookup = gh('release','view',tag,'--repo',repo,'--json','apiUrl', check=False,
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
    artifact_ids=receipt.get('video_artifact_ids',{})
    if (receipt.get('approved_sources')!=read_json(PLAN) or set(artifact_ids)!=set(papers())
            or any(type(a) is not int or a<=0 for a in artifact_ids.values()) or len(set(artifact_ids.values()))!=28):
        raise ValueError('待发布附件没有绑定本次定稿提交中指定的实际制片运行')
    # Tags are pushed by the authorized publisher. The workflow may publish only that exact Git commit.
    if api(repo, f'commits/{TAG}')['sha']!=commit:
        raise ValueError('合集可信 Git 标签与已核验附件中的定稿提交不一致')
    manifest = output / 'videos.json'
    records = {v['file']:v for v in receipt['volumes']}
    records[SOURCES_ZIP] = receipt['production_sources']
    records[manifest.name] = dict(bytes=manifest.stat().st_size, sha256=sha256(manifest))
    title = '高考英语读后续写 · 28篇逐句写作视频'
    message = ('28篇高考读后续写逐句讲解视频，按照原题年份、卷别和篇名命名。\n\n'
               + ('下载视频 ZIP 即可解压全部 28 篇。' if len(receipt['volumes'])==1 else '请下载带编号的视频 ZIP 分卷，每个分卷都可以单独解压。')
               + f'\n\n可编辑的逐字稿、已有计时轨和逐篇音画验收记录保存在 {SOURCES_ZIP}。逐篇目录、字节数和 SHA-256 见 videos.json。\n')
    return publish_assets(repo,TAG,title,message,output,records,receipt['count'])


def publish_assets(repo,tag,title,message,output,records,count):
    release = get_release(repo,tag)
    if release is None:
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / 'notes.md'
            notes.write_text(message, encoding='utf-8')
            gh('release','create',tag,'--repo',repo,'--verify-tag','--title',title,'--notes-file',notes,'--draft')
        release = get_release(repo,tag)
    if release is None or release['tag_name'] != tag or release['prerelease']:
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
            gh('release','upload',tag,output/name,'--repo',repo)
        else:
            raise ValueError(f'同名正式版中的附件不全，不能覆盖：{name}')
    release = get_release(repo,tag)
    if {a['name'] for a in release['assets']} != set(records):
        raise ValueError('远端附件列表不符')
    for asset in release['assets']:
        confirm_asset(asset, records[asset['name']])
    if release['draft']:
        gh('release','edit',tag,'--draft=false','--prerelease=false','--latest=false','--repo',repo)
    public = get_release(repo,tag)
    if public['draft'] or public['prerelease'] or {a['name'] for a in public['assets']} != set(records):
        raise ValueError('无法确认正式发布状态')
    proof = []
    for asset in public['assets']:
        record = records[asset['name']]
        confirm_asset(asset, record)
        check_remote(asset['browser_download_url'], record)
        proof.append({'name':asset['name'], 'url':asset['browser_download_url'],
                      'bytes':record['bytes'], 'sha256':record['sha256']})
    result = {'release':public['html_url'], 'count':count, 'assets':proof}
    (output / 'release-verified.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--print-x20', action='store_true', help='Print the exact selected checked-video-x20 artifact ID')
    mode.add_argument('--approved-plan', action='store_true', help='Use only the production runs signed into the tagged commit')
    mode.add_argument('--await-plan', type=int, metavar='SECONDS', help='Wait for the approved runs without rendering any video')
    mode.add_argument('--source-runs', help='GitHub run IDs, most recent approved source first')
    mode.add_argument('--publish-existing', action='store_true', help='Recheck and publish a recovered ZIP set and videos.json')
    parser.add_argument('--pack-only', action='store_true', help='Prepare and verify ZIPs for a separate publication step')
    parser.add_argument('--x20-audit', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.await_plan is None and not args.print_x20 and args.output is None:
        parser.error('--output is required')
    if args.publish_existing and args.pack_only:
        parser.error('--pack-only requires --source-runs')
    repo = os.environ.get('GITHUB_REPOSITORY') or gh('repo','view','--json','nameWithOwner','--jq','.nameWithOwner',
            cwd=ROOT,stdout=subprocess.PIPE,text=True).stdout.strip()
    if args.print_x20:
        print(planned_sources(repo,read_json(PLAN))['x20'])
        return
    if args.await_plan is not None:
        planned_sources(repo,read_json(PLAN),wait_seconds=args.await_plan)
        return
    if args.source_runs or args.approved_plan:
        commit = os.environ.get('GITHUB_SHA') or subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
        branch = os.environ.get('GITHUB_REF_NAME') or subprocess.check_output(['git','-C',str(ROOT),'branch','--show-current'],text=True).strip()
        plan = read_json(PLAN) if args.approved_plan else None
        sources = planned_sources(repo,plan) if plan else artifact_sources(repo,json.loads(args.source_runs),papers().keys(),commit=commit,branch=branch)
        def fetch(artifact, pid, directory):
            receive(repo, artifact, pid, directory)
            check_current_script(pid,directory)
        receipt=pack(sources,args.output,fetch=fetch,commit=commit,peter_audit=args.x20_audit)
        if plan:
            receipt['approved_sources']=plan
            receipt['video_artifact_ids']=sources
            (args.output/'videos.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        if args.pack_only:
            print(f'28 部成片、制作源稿和 {len(receipt["volumes"])} 个视频分卷已核验。',flush=True)
            return
    else:
        receipt=verify_existing(args.output)
    result = publish(repo,receipt['commit'],args.output,receipt)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(summary, 'a', encoding='utf-8') as file:
            file.write('已回下载全部28部成片和逐篇清单。\n\n')
            for a in result['assets']:
                file.write(f'- [{a["name"]}]({a["url"]})　{a["bytes"]:,} 字节　`{a["sha256"]}`\n')


if __name__ == '__main__':
    main()
