"""Assemble the locked classroom cut from authenticated recordings and verify the encoded movie."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import numpy as np
import soundfile as sf
from 重配 import HERE, ROOT, clip_id, edition, sentences
sys.path.insert(0, str(HERE.parent.parent / '逐篇详讲'))
sys.path.insert(0, str(ROOT / 'tools/tts'))
from audio import clipkey, profile
from 去呼吸 import clean_teacher_audio, audit_teacher_audio
from 讲课变调 import pronunciation_targets

CHAPTER_TITLES = {
    '落笔之前': '读题与倒推情节',
    '第一段': '第一段 · 安排车，再上火车',
    '第二段': '第二段 · 取车、道谢与照应',
    '收笔自查': '回到全篇核对',
    '迁移练习': '换一道题独立试写',
}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def build_manuscript_md():
    cues, lines = edition()
    md = ['# 雪夜被困 · 中文讲解逐字稿', '', '2026 新课标Ⅰ卷读后续写｜原男老师讲解，Aiden 示范英文。斜体中文供看字幕时对照。', '']
    previous = None
    for c, seq in zip(cues, lines, strict=True):
        chapter = c['chapter']
        n = c['num']
        key = (chapter, n)
        if key != previous:
            label = chapter if not n else f'{chapter} · 第{n if n < 7 else n - 6}句'
            head = label + ('　' + c['heading'] if n else '')
            md += ['## ' + head, '']
            previous = key
        if c['kind'] == 'evidence':
            md += ['> ' + c['locator'] + '　' + c['sourceEn'], '>', '> ' + c['sourceZh'], '']
        elif c['kind'] in ('sourceOverview', 'given'):
            for en, zh in c['sourcePairs']:
                md += ['> ' + c['locator'] + '　' + en, '>', '> ' + zh, '']
        u = [c['en']] if seq == '整句' else seq
        for part in u:
            if not isinstance(part, str):
                continue
            if re.search('[a-zA-Z]', part):
                zh = c['zh'] if seq == '整句' else c['phraseZh'][part]
                md += ['**Aiden**　' + part, '', '*' + zh + '*', '']
            else:
                md += [part, '']
    return '\n'.join(md)


def export_docx(timeline_path, docx_path):
    from docx import Document

    cues = read(timeline_path)
    doc = Document()
    doc.add_heading('雪夜被困 · 同步逐字稿', level=0)

    def fmt_ts(frame):
        sec = int(frame // 24)
        return f'{sec // 60:02d}:{sec % 60:02d}'

    last_chapter = None
    last_num = None
    for c in cues:
        ch = c['chapter']
        n = c['num']
        if ch != last_chapter:
            if ch != '落笔之前':
                doc.add_heading(f"{fmt_ts(c['first'])}　{CHAPTER_TITLES.get(ch, ch)}", level=1)
            last_chapter = ch
            last_num = None
        if n and n != last_num:
            label = f'第{n if n < 7 else n - 6}句　{c["heading"]}'
            doc.add_heading(f"{fmt_ts(c['first'])}　{label}", level=2)
            last_num = n
        for tr in c.get('turns', []):
            text = tr['text']
            if tr['lang'] == 'en':
                doc.add_paragraph(f'Aiden：{text}')
            else:
                doc.add_paragraph(text)
    doc.save(str(docx_path))


def download_archived(target):
    repo = os.environ['GITHUB_REPOSITORY']

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {47474419768: 'snow-voice-', 47474810232: 'snow-evidence-voice-',
              47475594638: 'snow-reviewed-english', 47477417061: 'snow-polished-zh-',
              47540980303: 'snow-final-new-'}
    runs = api('workflows/gaokao-continuation-pickups.yml/runs?branch=codex%2Fgaokao-continuation-lessons&per_page=100')
    for item in sorted(runs['workflow_runs'], key=lambda row: row['id']):
        if 47535626156 <= item['id'] <= 47539362280 and item['conclusion'] == 'success':
            pinned[item['id']] = 'snow-male-pronunciation-pickups'

    def get_run(entry):
        run, prefix = entry
        artifacts = api(f'runs/{run}/artifacts?per_page=100')['artifacts']
        count = 0
        for item in artifacts:
            if item['expired'] or not item['name'].startswith(prefix) or item['size_in_bytes'] < 1000:
                continue
            folder = target / f'{run:012d}' / item['name']
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryFile() as tmp:
                subprocess.run(['gh', 'api', f"repos/{repo}/actions/artifacts/{item['id']}/zip"], stdout=tmp, check=True)
                with ZipFile(tmp) as z:
                    for name in z.namelist():
                        if re.fullmatch('[a-f0-9]{20,24}\\.(wav|json)', Path(name).name):
                            (folder / Path(name).name).write_bytes(z.read(name))
            count += 1
        return run, count

    with ThreadPoolExecutor(4) as pool:
        for run, count in pool.map(get_run, pinned.items()):
            print('recording archive', run, count, flush=True)


def manuscript():
    cues, _ = edition()
    return cues


def prepare(archive, clips):
    manuscript()
    clips.mkdir(parents=True, exist_ok=True)
    desired = sentences()
    identities = {lang: profile(lang) for lang in ['zh', 'en']}
    chosen = {}
    paths = sorted(archive.rglob('*.json')) + sorted((HERE / '定稿录音').glob('*.json'))
    for path in paths:
        wav = path.with_suffix('.wav')
        if not wav.is_file():
            continue
        m = read(path)
        text = m.get('text')
        lang = desired.get(text)
        if not lang or identities[lang] != m.get('profile') or m.get('lang') != lang:
            continue
        if sha(wav) != m['sha256']:
            raise ValueError('Voice file checksum mismatch: ' + str(wav))
        if path.stem not in (clip_id(text), clipkey(lang, text)):
            continue
        chosen[text] = (wav, m)
    absent = []
    for text, lang in desired.items():
        if text not in chosen:
            if lang == 'en':
                raise ValueError('Missing approved Aiden recording: ' + text)
            absent.append(text)
            continue
        original, metadata = chosen[text]
        dest = clips / (clip_id(text) + '.wav')
        if lang == 'zh':
            x, rate = sf.read(original, dtype='float32')
            assert rate == 24000 and x.ndim == 1
            if metadata.get('cleaning') == 'locked-mandarin-1':
                y = x
            else:
                y, _ = clean_teacher_audio(x, rate)
            if audit_teacher_audio(y, rate):
                raise ValueError('Unresolved studio breath: ' + text)
            sf.write(dest, y, rate, subtype='PCM_16')
        else:
            shutil.copyfile(original, dest)
        save(dest.with_suffix('.json'), dict(lang=lang, text=text, profile=identities[lang],
             speaker='原讲解男声' if lang == 'zh' else 'Aiden', sha256=sha(dest),
             source_sha256=metadata.get('source_sha256', metadata['sha256']),
             cleaning='locked-mandarin-1' if lang == 'zh' else None,
             pronunciation_targets=pronunciation_targets(text) if lang == 'zh' else []))
    save(clips / '待补录.json', absent)
    if not absent:
        save(clips / '定稿复用.json', {'utterances': len(desired)})
    print('Matched', len(chosen), 'Remaining', len(absent), flush=True)
    for t in absent:
        print(t, flush=True)


def record(missing_file, output):
    missing = read(missing_file)
    count = int(os.environ.get('CLIP_SHARDS', '1'))
    part = int(os.environ.get('CLIP_SHARD', '0'))
    output.mkdir(parents=True, exist_ok=True)
    if missing[part::count]:
        from audio import synth
        synth({}, 'zh', output, selected=missing)
    save(output / 'recording-shard.json', {'part': part, 'count': len(missing[part::count])})


def encoded_pronunciations(cues, pcm, clips, video_hash):
    from scipy.signal import correlate

    approved = read(HERE / '定稿发音复核.json')
    turns = {t['text']: (c, t) for c in cues for t in c['turns'] if t['lang'] == 'zh'}
    targets = []
    for take in approved['takes']:
        text = take['text']
        if text not in turns:
            continue
        c, t = turns[text]
        wav = clips / (clip_id(text) + '.wav')
        m = read(wav.with_suffix('.json'))
        if m['source_sha256'] != take['source_sha256'] or sha(wav) != m['sha256']:
            continue
        orig, sr = sf.read(wav, dtype='float32')
        assert sr == 24000 and take['matched'] is True
        i, j = [round(take[k] * sr) for k in ('start', 'stop')]
        assert 0 <= i < j <= len(orig)
        front = max(0, np.flatnonzero(np.abs(orig) > .0025)[0] - 1100)
        anchor = round((c['first'] / 24 + t['at']) * sr) + i - front
        trim = round(.025 * sr)
        a, b = max(0, anchor - trim), min(len(pcm), anchor + j - i + trim)
        ref = orig[i:j].astype('float64')
        ref -= ref.mean()
        segment = pcm[a:b].astype('float64')
        weight = np.ones(j - i)
        energy = correlate(segment ** 2, weight, 'valid', method='fft') - correlate(segment, weight, 'valid', method='fft') ** 2 / (j - i)
        scores = correlate(segment, ref, 'valid', method='fft') / np.maximum(np.sqrt(np.maximum(0, energy)) * np.linalg.norm(ref), 1e-12)
        offset = int(np.argmax(scores))
        score = float(scores[offset])
        if score < .82:
            raise ValueError(f'Encoded sound no longer matches reviewed studio take ({score:.3f}): ' + text)
        start = (a + offset) / sr
        targets.append(dict(take, required=True, at=round(start, 4), end=round(start + (j - i) / sr, 4),
                            encoded_correlation=round(score, 4)))
    return dict(id='x01', video_sha256=video_hash, method=approved['method'], targets=targets)


def verify(work, clips=None):
    clips = clips or work.parent / 'clips'
    manuscript()
    mp4 = work / 'x01.mp4'
    cues = read(work / 'timeline.json')
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-of', 'json', str(mp4)]))
    video = next(x for x in info['streams'] if x['codec_type'] == 'video')
    audio = next(x for x in info['streams'] if x['codec_type'] == 'audio')
    frames = int(video['nb_frames'])
    assert frames == sum(c['frames'] for c in cues) and cues[-1]['silentHoldFrames'] == 48
    assert (video['width'], video['height'], video['avg_frame_rate']) == (1920, 1080, '24/1')
    assert int(audio['sample_rate']) == 48000 and abs(float(audio['duration']) - frames / 24) < .045
    hashes = subprocess.check_output(['ffmpeg', '-v', 'error', '-xerror', '-ss', str((frames - 60) / 24), '-i', str(mp4), '-an', '-f', 'framemd5', '-'], text=True)
    tail = [v.rsplit(',', 1)[-1].strip() for v in hashes.splitlines() if not v.startswith('#')]
    if len(tail) < 49 or len(set(tail[-49:])) != 1:
        raise ValueError(f'Last 48 frames differ from last content frame: {len(set(tail[-49:]))}')
    decoded = subprocess.check_output(['ffmpeg', '-v', 'error', '-xerror', '-i', str(mp4), '-vn', '-ar', '24000', '-ac', '1', '-f', 's16le', '-'])
    y = np.frombuffer(decoded, dtype='<i2').astype(np.float32) / 32768
    ending = round(frames / 24 * 24000)
    silent = y[ending - 48000:ending]
    assert silent.size == 48000 and not silent.any()
    checks = 0
    for c in cues:
        for tr in c['turns']:
            if tr['lang'] != 'zh':
                continue
            begin, end = [round((c['first'] / 24 + tr[key]) * 24000) for key in ('at', 'end')]
            flags = audit_teacher_audio(y[begin:end], 24000)
            if flags:
                raise ValueError(f"Breath in final AAC at {begin / 24000:.2f}: {flags} {tr['text']}")
            checks += 1
    assert checks and [c['num'] for c in cues if c['kind'] == 'example'] == list(range(1, 12))
    video_hash = sha(mp4)
    preport = encoded_pronunciations(cues, y, clips, video_hash)
    pronunciations = work / 'pronunciation-checked.json'
    save(pronunciations, preport)
    (work / 'manuscript.md').write_text(build_manuscript_md(), encoding='utf-8')
    export_docx(work / 'timeline.json', work / 'x01-transcript.docx')
    docx_hash = sha(work / 'x01-transcript.docx')
    head_end = cues[0]['first'] + cues[0]['frames']
    p1_start = next(c['first'] for c in cues if c['chapter'] == '第一段')
    report = dict(
        id='x01', title='雪夜被困', paper='2026年 新课标Ⅰ卷', bytes=mp4.stat().st_size,
        sha256=video_hash, word_sha256=docx_hash, pronunciation_sha256=sha(pronunciations),
        checked_pronunciations=len(preport['targets']), required_pronunciations=len(preport['targets']),
        frames=frames, head_frames=head_end, tail_frames=p1_start,
        held_frames=48, hold_seconds=2, silent_tail_peak=0,
        manuscript_sha256=sha(work / 'manuscript.md'), series_edition='snow-final-v2', zh_turns_checked=checks,
    )
    save(work / 'video-checked.json', report)
    print('VIDEO_CHECKED_SUMMARY=' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'prepare', 'record', 'verify', 'export-docx'])
    parser.add_argument('files', type=Path, nargs='+')
    args = parser.parse_args()
    {'download': download_archived, 'prepare': prepare, 'record': record, 'verify': verify, 'export-docx': export_docx}[args.action](*args.files)
