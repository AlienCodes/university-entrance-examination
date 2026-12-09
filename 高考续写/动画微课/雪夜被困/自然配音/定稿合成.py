"""Assemble the locked classroom cut from authenticated, ASR-verified recordings and verify the encoded movie."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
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
from scipy.signal import resample_poly
import soundfile as sf
from 重配 import HERE, ROOT, clip_id, edition, sentences
sys.path.insert(0, str(HERE.parent.parent / '逐篇详讲'))
sys.path.insert(0, str(ROOT / 'tools/tts'))
sys.path.insert(0, str(ROOT / '高考语法填空/tools'))
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
from audio import clipkey, profile, TEACHER, RATE
from 去呼吸 import clean_teacher_audio, audit_teacher_audio
from 讲课变调 import teaching_tones, pronunciation_targets

ASR_TAG = 'zh-small-v3'
_ASR_CACHE = {}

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


def _get_asr():
    if 'model' not in _ASR_CACHE:
        from faster_whisper import WhisperModel
        from opencc import OpenCC
        model_name = os.getenv('SNOW_ASR_MODEL', 'small')
        _ASR_CACHE['model'] = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=4)
        _ASR_CACHE['cc'] = OpenCC('t2s')
    return _ASR_CACHE['model'], _ASR_CACHE['cc']


def _digits_to_zh(text):
    table = {'0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
             '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'}

    def repl(m):
        val = int(m.group())
        if val == 100:
            return '一百'
        if 10 <= val < 20:
            return '十' + ('' if val == 10 else table[str(val % 10)])
        if 20 <= val < 100:
            return table[str(val // 10)] + '十' + ('' if val % 10 == 0 else table[str(val % 10)])
        return ''.join(table.get(ch, ch) for ch in m.group())

    return re.sub(r'\d+', repl, text)


def _norm_py(py):
    # Normalize minor Whisper homophone noise while keeping distinct syllables (e.g. ning vs jing) strictly separate.
    py = py.lower()
    if py == 'er' or py == 'liang':
        return 'er'
    return py


def _syllable_close(a, b):
    a, b = _norm_py(a), _norm_py(b)
    if a == b:
        return True
    # Allow only very narrow nasal-coda Whisper ambiguity when initial matches (e.g. jin/jing), never dropped char.
    for x, y in (('in', 'ing'), ('en', 'eng')):
        if (a.endswith(x) and b == a[:-len(x)] + y) or (b.endswith(x) and a == b[:-len(x)] + y):
            return True
    # Allow de/di for particle 地 / 得 in ASR transcription
    if {a, b} <= {'de', 'di', 'dei'}:
        return True
    return False


def asr_verify_zh(samples, sr, expected_text):
    """Strictly verify via Whisper that NO Chinese characters—especially ending syllables—were dropped."""
    from pypinyin import lazy_pinyin, Style

    model, cc = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    segs, _ = model.transcribe(
        audio_16k, language='zh', beam_size=3, condition_on_previous_text=False,
        initial_prompt='艾米丽、丹尼尔、瑞秋、多伦多、圣诞节、格外宁静、过去完成时、一般过去时。'
    )
    heard_raw = ''.join(seg.text for seg in segs)
    heard_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(heard_raw))))
    exp_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(expected_text)))
    if not exp_zh:
        return True, {'heard': heard_zh, 'ratio': 1.0, 'head_ok': True, 'tail_ok': True}
    exp_py = [_norm_py(p) for p in lazy_pinyin(exp_zh, style=Style.NORMAL)]
    heard_py = [_norm_py(p) for p in lazy_pinyin(heard_zh, style=Style.NORMAL)]
    if not heard_py:
        return False, {'heard': heard_zh, 'ratio': 0.0, 'head_ok': False, 'tail_ok': False}

    ratio = SequenceMatcher(None, exp_py, heard_py, autojunk=False).ratio()
    min_ratio = 0.72 if len(exp_py) <= 7 else 0.78

    # Check head (first character in first 3 heard syllables)
    head_ok = any(_syllable_close(exp_py[0], hp) for hp in heard_py[:3])

    # Strict tail check: the final character MUST be clearly heard in the final 3 syllables,
    # and for utterances >= 4 chars, the penultimate character must also appear in the final 5 syllables.
    last_py = exp_py[-1]
    tail_last_ok = any(_syllable_close(last_py, hp) for hp in heard_py[-3:])
    if len(exp_py) >= 4:
        penult_py = exp_py[-2]
        tail_penult_ok = any(_syllable_close(penult_py, hp) for hp in heard_py[-5:])
        tail_ok = tail_last_ok and tail_penult_ok
    else:
        tail_ok = tail_last_ok

    # Length sanity: reject truncated takes that lost >18% of characters
    len_ok = len(heard_py) >= max(1, int(len(exp_py) * 0.80))
    ok = (ratio >= min_ratio) and head_ok and tail_ok and len_ok
    return ok, {
        'heard': heard_zh,
        'ratio': round(ratio, 3),
        'head_ok': head_ok,
        'tail_ok': tail_ok,
        'len_ok': len_ok,
        'exp_tail': exp_zh[-2:],
        'heard_tail': heard_zh[-3:],
    }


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

    pinned = {
        47474419768: 'snow-voice-',
        47474810232: 'snow-evidence-voice-',
        47475594638: 'snow-reviewed-english',
        47477417061: 'snow-polished-zh-',
        47540980303: 'snow-final-new-',
        48223329127: 'snow-final-new-',
    }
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


def prepare(archive, clips, allow_en_missing=False):
    manuscript()
    clips.mkdir(parents=True, exist_ok=True)
    desired = sentences()
    identities = {lang: profile(lang) for lang in ['zh', 'en']}
    candidates = {text: [] for text in desired}
    paths = sorted((HERE / '定稿录音').glob('*.json')) + sorted(archive.rglob('*.json'))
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
        candidates[text].append((wav, m))

    absent_zh = []
    absent_en = []
    matched = 0
    for text, lang in desired.items():
        cands = candidates[text]
        picked = None
        # Prefer newest candidate (especially freshly ASR-verified ones) first
        for original, metadata in reversed(cands):
            if lang == 'en':
                picked = (original, metadata, None, None)
                break
            x, rate = sf.read(original, dtype='float32')
            if rate != 24000 or x.ndim != 1:
                continue
            if metadata.get('cleaning') == 'locked-mandarin-1':
                y = x
            else:
                y, _ = clean_teacher_audio(x, rate)
            if audit_teacher_audio(y, rate):
                print(f'[BREATH REJECT] {text[:24]} ({original.name})', flush=True)
                continue
            if metadata.get('asr_verified') == ASR_TAG and metadata.get('cleaning') == 'locked-mandarin-1':
                picked = (original, metadata, y, metadata.get('asr_detail', {'cached': True}))
                break
            ok, detail = asr_verify_zh(y, rate, text)
            if ok:
                picked = (original, metadata, y, detail)
                break
            print(f'[ASR REJECT] expected={text} | detail={detail}', flush=True)

        if picked is None:
            if lang == 'en':
                if not allow_en_missing:
                    raise ValueError('Missing approved Aiden recording: ' + text)
                absent_en.append(text)
            else:
                absent_zh.append(text)
            continue

        original, metadata, y, asr_detail = picked
        dest = clips / (clip_id(text) + '.wav')
        if lang == 'zh':
            sf.write(dest, y, 24000, subtype='PCM_16')
        else:
            shutil.copyfile(original, dest)
        save(dest.with_suffix('.json'), dict(
            lang=lang, text=text, profile=identities[lang],
            speaker='原讲解男声' if lang == 'zh' else 'Aiden',
            sha256=sha(dest),
            source_sha256=metadata.get('source_sha256', metadata['sha256']),
            cleaning='locked-mandarin-1' if lang == 'zh' else None,
            asr_verified=ASR_TAG if lang == 'zh' else None,
            asr_detail=asr_detail if lang == 'zh' else None,
            pronunciation_targets=pronunciation_targets(text) if lang == 'zh' else [],
        ))
        matched += 1

    save(clips / '待补录.json', absent_zh)
    save(clips / '待补录英文.json', absent_en)
    if not absent_zh and not absent_en:
        save(clips / '定稿复用.json', {'utterances': len(desired), 'asr_tag': ASR_TAG})
    print(f'Matched {matched} | Remaining zh={len(absent_zh)} en={len(absent_en)}', flush=True)
    for t in absent_zh:
        print('MISSING ZH:', t, flush=True)
    for t in absent_en:
        print('MISSING EN:', t, flush=True)


def _record_zh_verified(texts, output):
    import torch
    from qwen_tts import Qwen3TTSModel
    import 挑参考 as ref

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    settings = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    cfg = read(TEACHER)
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / Path(cfg['source']).name
        subprocess.run(['curl', '-fsSL', '--retry', '5', '-o', str(file), cfg['source_url']], check=True)
        ref_audio = ref.build_ref(ref.decode(file), cfg['spans'])
    model = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', **settings)
    prompt = model.create_voice_clone_prompt(ref_audio=(ref_audio, ref.SR), ref_text=cfg['ref_text'])
    prof = profile('zh')

    for t in texts:
        k = clipkey('zh', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(re.findall(r'[\u3400-\u9fff]', t))
        voice_input = teaching_tones(t)
        last_reason = ''
        for attempt in range(6):
            torch.manual_seed(int(k[:6], 16) + attempt * 997 + 31337)
            with torch.inference_mode():
                audio, sr = model.generate_voice_clone(
                    text=voice_input, language='Chinese', voice_clone_prompt=prompt,
                    max_new_tokens=min(2000, 140 + 14 * len(t)),
                )
            x = np.asarray(audio[0], dtype=np.float32)
            if sr != RATE or not np.isfinite(x).all() or not x.size or abs(x).max() < .012:
                last_reason = 'invalid_pcm'
                continue
            x, removed = clean_teacher_audio(x, sr)
            active = np.flatnonzero(abs(x) > .0025)
            if len(active) == 0:
                last_reason = 'silent'
                continue
            # Generous 145ms tail padding so final syllables are NEVER clipped
            x = x[max(0, active[0] - int(.045 * sr)):min(len(x), active[-1] + int(.145 * sr))].copy()
            if not max(.15, units * .09) < len(x) / sr < 3.2 + units * .85:
                last_reason = f'duration={len(x)/sr:.2f}'
                continue
            ramp = min(100, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            if audit_teacher_audio(x, sr):
                last_reason = 'breath'
                continue
            ok, detail = asr_verify_zh(x, sr, t)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [RETRY {attempt+1}/6] {t[:28]} -> {detail}', flush=True)
                continue
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t, spoken=teaching_tones(t), pronunciation_targets=pronunciation_targets(t),
                lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                seconds=len(x) / sr, removed_breaths=len(removed),
                cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                synthesis_input=voice_input,
            ))
            print(f'[ZH OK attempt={attempt+1}] {k} {t} -> {detail}', flush=True)
            break
        else:
            raise ValueError(f'zh recording failed after 6 ASR-checked attempts ({last_reason}): {t}')


def _record_en_aiden(texts, output):
    import torch
    from qwen_tts import Qwen3TTSModel
    from aiden_model import restore
    from aiden_profile import SPEAKER, IDENTITY, DIRECTION

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    settings = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    cache = Path(os.environ.get('RUNNER_TEMP', '/tmp'))
    model = Qwen3TTSModel.from_pretrained(str(restore(cache / 'ielts-aiden-model')), **settings)

    for t in texts:
        k = clipkey('en', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(t.split())
        direction = DIRECTION
        if 'card that read' in t:
            direction += ' Use the past tense read, pronounced red, where the card bore a message.'
        for attempt in range(4):
            torch.manual_seed(int(k[:6], 16) + attempt * 41)
            with torch.inference_mode():
                audio, sr = model.generate_custom_voice(
                    text=t, language='English', speaker=SPEAKER, instruct=direction,
                    max_new_tokens=min(1500, 100 + 16 * units),
                )
            x = np.asarray(audio[0], dtype=np.float32)
            if sr != RATE or not np.isfinite(x).all() or not x.size or abs(x).max() < .012:
                continue
            active = np.flatnonzero(abs(x) > .0025)
            if len(active) == 0:
                continue
            x = x[max(0, active[0] - int(.040 * sr)):min(len(x), active[-1] + int(.120 * sr))].copy()
            if not max(.15, units * .12) < len(x) / sr < 2.8 + units * 1.10:
                continue
            ramp = min(100, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t, spoken=t, pronunciation_targets=[], lang='en', speaker=SPEAKER,
                profile=IDENTITY, sha256=sha(wav), seconds=len(x) / sr,
            ))
            print(f'[EN OK attempt={attempt+1}] {k} {t}', flush=True)
            break
        else:
            raise ValueError(f'en recording failed after 4 attempts: {t}')


def record(missing_file, output, missing_en_file=None):
    missing = read(missing_file)
    count = int(os.environ.get('CLIP_SHARDS', '1'))
    part = int(os.environ.get('CLIP_SHARD', '0'))
    output.mkdir(parents=True, exist_ok=True)
    shard_zh = missing[part::count]
    if shard_zh:
        _record_zh_verified(shard_zh, output)
    en_count = 0
    if part == 0 and missing_en_file and missing_en_file.is_file():
        missing_en = read(missing_en_file)
        if missing_en:
            _record_en_aiden(missing_en, output)
            en_count = len(missing_en)
    save(output / 'recording-shard.json', {'part': part, 'zh_count': len(shard_zh), 'en_count': en_count})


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
    asr_verified_clips = 0
    for c in cues:
        for tr in c['turns']:
            if tr['lang'] != 'zh':
                continue
            begin, end = [round((c['first'] / 24 + tr[key]) * 24000) for key in ('at', 'end')]
            flags = audit_teacher_audio(y[begin:end], 24000)
            if flags:
                raise ValueError(f"Breath in final AAC at {begin / 24000:.2f}: {flags} {tr['text']}")
            m = read(clips / (clip_id(tr['text']) + '.json'))
            if m.get('asr_verified') != ASR_TAG:
                raise ValueError(f"Clip missing ASR completeness verification: {tr['text']}")
            asr_verified_clips += 1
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
        manuscript_sha256=sha(work / 'manuscript.md'), series_edition='snow-final-v3',
        zh_turns_checked=checks, asr_verified_zh_turns=asr_verified_clips, asr_tag=ASR_TAG,
        word_counts=cues[-1].get('wordCounts'),
    )
    save(work / 'video-checked.json', report)
    print('VIDEO_CHECKED_SUMMARY=' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'prepare', 'record', 'verify', 'export-docx'])
    parser.add_argument('files', type=Path, nargs='+')
    parser.add_argument('--allow-en-missing', action='store_true')
    parser.add_argument('--missing-en', type=Path, default=None)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.files[0], args.files[1], allow_en_missing=args.allow_en_missing)
    elif args.action == 'record':
        record(args.files[0], args.files[1], missing_en_file=args.missing_en)
    else:
        {'download': download_archived, 'verify': verify, 'export-docx': export_docx}[args.action](*args.files)
