"""Synthesize, dual-language Whisper ASR-verify (anti-drop/anti-tail-clip/zero-breath),
mix, audit, verify, and export: 2026 全国新课标Ⅰ卷 语法填空（第 56—65 题 · 大集）.

Voice Engine (identical to the Gaokao Continuation Writing Gold Pipeline):
- Mandarin Teacher ('原讲解男声'): Qwen/Qwen3-TTS-12Hz-1.7B-Base cloning
  高考语法填空/tts/音色/用户本人_2.json + 去呼吸.py zero-breath gate + 讲课变调.py
  polyphone lock + 100% faster-whisper (small) completeness verification.
- English Reader ('Aiden'): Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice pinned via
  雅思/学术阅读/tools/aiden_model.py + aiden_profile.py + 100% faster-whisper (small)
  English completeness verification + zero-breath check.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
import gc
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from 合轨 import HERE, ROOT, REFERENCE, clip_id, sentences
from 原文与脚本 import ANSWERS, CHAPTER_TITLES, PAPER_META, build_cues, validate_lesson

sys.path.insert(0, str(ROOT / 'tools/tts'))
sys.path.insert(0, str(ROOT / '高考语法填空/tools'))
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
sys.path.insert(0, str(HERE))

from 去呼吸 import clean_teacher_audio, audit_teacher_audio, breath_check, debreath
from aiden_profile import IDENTITY, SPEAKER, DIRECTION
import 讲课变调 as _tone_mod
assert Path(_tone_mod.__file__).resolve().parent == HERE, _tone_mod.__file__
from 讲课变调 import teaching_tones, pronunciation_targets

RATE = 24000
ASR_TAG_ZH = 'zh-small-grammar-v1'
ASR_TAG_EN = 'en-small-grammar-v1'
WORKFLOW_FILE = 'gaokao-grammar-2026-nmt1.yml'
ARTIFACT_PREFIX = 'grammar-2026-nmt1-'

FORCE_RERECORD_SEEDS = {
    'The exact dates and, blank, of daji vary from region to region.': 918273,
}
_ASR_CACHE = {}

ZH_INITIAL_PROMPT = (
    '二零二六年全国新课标一卷、高考英语语法填空、第五十六题到第六十五题、大集、'
    '露天集市、农历、春节、中秋节、汉朝、唐朝、明朝、日常必需品、剩余物品、街头美食、'
    '热气腾腾的饺子、热汤面、当地农民、动身回家、有提示词、无提示词、不定式被动、'
    '词性转换、定冠词、一般过去时、主谓一致、可数名词复数、固定搭配、过去分词作状语、'
    '句首大写、限制性定语从句、先行词、关系代词、动名词、现在分词、形容词比较级。'
)

EN_INITIAL_PROMPT = (
    'Daji, or big open-air fairs, lunar calendar, Spring Festival, Mid-Autumn Festival, '
    'frequency, Han Dynasty, Tang Dynasty, Ming Dynasty, underdeveloped, households, '
    'obtain daily necessities, surplus items, trade A for B, exchange A for B, '
    'venues, socializing, entertainment, Drawn by the aroma of street food, '
    'stands that serve steaming dumplings and hot noodle soup, Before heading home, '
    'significantly cheaper than those found in supermarkets, blank, '
    'Hold, Frequent, Necessity, Draw, Head, Cheap, the verb be, to be held, draw, drew, drawn.'
)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def profile(lang):
    return IDENTITY if lang == 'en' else sha(REFERENCE)


def _get_asr():
    if 'model' not in _ASR_CACHE:
        from faster_whisper import WhisperModel
        from opencc import OpenCC
        model_name = os.getenv('GRAMMAR_ASR_MODEL', 'small')
        _ASR_CACHE['model'] = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=4)
        _ASR_CACHE['cc'] = OpenCC('t2s')
    return _ASR_CACHE['model'], _ASR_CACHE['cc']


def _digits_to_zh(text):
    table = {'0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
             '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'}

    def repl(m):
        raw = m.group()
        if raw in ('2020', '2021', '2022', '2023', '2024', '2025', '2026'):
            return ''.join(table[ch] for ch in raw)
        val = int(raw)
        if val == 100:
            return '一百'
        if 10 <= val < 20:
            return '十' + ('' if val == 10 else table[str(val % 10)])
        if 20 <= val < 100:
            return table[str(val // 10)] + '十' + ('' if val % 10 == 0 else table[str(val % 10)])
        return ''.join(table.get(ch, ch) for ch in raw)

    return re.sub(r'\d+', repl, text)


def _norm_py(py):
    py = py.lower()
    if py in ('er', 'liang'):
        return 'er'
    return py


def _syllable_close(a, b):
    a, b = _norm_py(a), _norm_py(b)
    if a == b:
        return True
    for x, y in (('in', 'ing'), ('en', 'eng')):
        if (a.endswith(x) and b == a[:-len(x)] + y) or (b.endswith(x) and a == b[:-len(x)] + y):
            return True
    if {a, b} <= {'de', 'di', 'dei'}:
        return True
    if {a, b} <= {'chong', 'zhong'}:
        return True
    if {a, b} <= {'kong', 'gong'}:
        return True
    return False


def asr_verify_zh(samples, sr, expected_text):
    """Strictly verify via Whisper that NO Chinese characters—especially ending syllables—were dropped."""
    from pypinyin import lazy_pinyin, Style

    model, cc = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    segs, _ = model.transcribe(
        audio_16k,
        language='zh',
        beam_size=3,
        condition_on_previous_text=False,
        initial_prompt=ZH_INITIAL_PROMPT,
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
    min_ratio = 0.76 if len(exp_py) <= 8 else 0.80
    head_ok = any(_syllable_close(exp_py[0], hp) for hp in heard_py[:3])

    last_py = exp_py[-1]
    tail_last_ok = any(_syllable_close(last_py, hp) for hp in heard_py[-3:])
    if len(exp_py) >= 4:
        penult_py = exp_py[-2]
        tail_penult_ok = any(_syllable_close(penult_py, hp) for hp in heard_py[-5:])
        tail_ok = tail_last_ok and tail_penult_ok
    else:
        tail_ok = tail_last_ok

    len_lo = max(1, int(len(exp_py) * 0.84))
    len_hi = int(len(exp_py) * 1.25) + 3
    len_ok = len_lo <= len(heard_py) <= len_hi
    ok = (ratio >= min_ratio) and head_ok and tail_ok and len_ok
    return ok, {
        'heard': heard_zh,
        'ratio': round(ratio, 3),
        'head_ok': head_ok,
        'tail_ok': tail_ok,
        'len_ok': len_ok,
        'exp_len': len(exp_py),
        'heard_len': len(heard_py),
        'exp_tail': exp_zh[-2:],
        'heard_tail': heard_zh[-3:],
    }


def _norm_en_words(text):
    s = text.lower().replace("’", "'").replace('-', ' ')
    s = re.sub(r"[^a-z0-9'\s]", ' ', s)
    words = [w.strip("'") for w in s.split() if w.strip("'")]
    # Normalize common Whisper homophones/splits for our exact vocabulary
    joined = ' '.join(words)
    joined = re.sub(r'\bda\s+ji\b', 'daji', joined)
    joined = re.sub(r'\bda\s+gee\b', 'daji', joined)
    joined = re.sub(r'\bmid\s*autumn\b', 'mid autumn', joined)
    joined = re.sub(r'\bopen\s*air\b', 'open air', joined)
    return joined.split()


def _en_word_close(exp, heard):
    if exp == heard:
        return True
    if exp == 'daji':
        # Whisper may spell Chinese pinyin loanword Daji slightly differently
        return heard in ('daji', 'dajie', 'dagi', 'dachi', 'dashi', 'dodgy', 'taji', 'tajie', 'darcy', 'dazi', 'dajiang') or (
            heard.startswith(('da', 'ta', 'do')) and len(heard) <= 7
        )
    homophones = [
        {'be', 'bee', 'b'},
        {'for', 'four'},
        {'to', 'too', 'two'},
        {'a', 'uh'},
        {'b', 'be', 'bee'},
        {'draw', 'drawer'},
        {'drawn', 'drone'},
        {'hold', 'holed'},
        {'head', 'had'},
        {'han', 'hahn', 'hon', 'hun', 'khan'},
        {'tang', 'tong', 'tangh'},
        {'ming', 'meng'},
        {'5', 'five'},
        {'7', 'seven'},
    ]
    for grp in homophones:
        if exp in grp and heard in grp:
            return True
    if len(exp) >= 5 and SequenceMatcher(None, exp, heard).ratio() >= 0.80:
        return True
    return False


def asr_verify_en(samples, sr, expected_text):
    """Strictly verify via Whisper that Aiden spoke every English word clearly without dropping or clipping."""
    model, _ = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    segs, _ = model.transcribe(
        audio_16k,
        language='en',
        beam_size=3,
        condition_on_previous_text=False,
        initial_prompt=EN_INITIAL_PROMPT,
    )
    heard_raw = ' '.join(seg.text.strip() for seg in segs).strip()
    exp_w = _norm_en_words(expected_text)
    heard_w = _norm_en_words(heard_raw)
    if not heard_w:
        return False, {'heard': heard_raw, 'ratio': 0.0, 'head_ok': False, 'tail_ok': False}

    # Build canonicalized comparison where close words match
    matched = 0
    j = 0
    for ew in exp_w:
        found = False
        for look in range(j, min(len(heard_w), j + 4)):
            if _en_word_close(ew, heard_w[look]):
                matched += 1
                j = look + 1
                found = True
                break
        if not found:
            # Also check anywhere within +/- 2 window
            for look in range(max(0, j - 2), min(len(heard_w), j + 4)):
                if _en_word_close(ew, heard_w[look]):
                    matched += 1
                    break

    coverage = matched / max(1, len(exp_w))
    head_ok = any(_en_word_close(exp_w[0], hw) for hw in heard_w[:2])
    tail_last_ok = any(_en_word_close(exp_w[-1], hw) for hw in heard_w[-2:])
    if len(exp_w) >= 3:
        tail_penult_ok = any(_en_word_close(exp_w[-2], hw) for hw in heard_w[-4:])
        tail_ok = tail_last_ok and tail_penult_ok
    else:
        tail_ok = tail_last_ok

    if len(exp_w) == 1:
        ok = head_ok and tail_ok and (1 <= len(heard_w) <= 2)
    elif len(exp_w) <= 5:
        ok = (coverage >= 0.80) and head_ok and tail_ok and (len(exp_w) - 1 <= len(heard_w) <= len(exp_w) + 2)
    else:
        ok = (coverage >= 0.95) and head_ok and tail_ok and (int(len(exp_w) * 0.88) <= len(heard_w) <= int(len(exp_w) * 1.15) + 2)

    return ok, {
        'heard': heard_raw,
        'coverage': round(coverage, 3),
        'head_ok': head_ok,
        'tail_ok': tail_ok,
        'exp_words': len(exp_w),
        'heard_words': len(heard_w),
    }


def download_archived(target):
    """Download reusable verified recordings from prior runs of this workflow."""
    target.mkdir(parents=True, exist_ok=True)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {}
    cur_run = str(os.environ.get('GITHUB_RUN_ID', ''))
    try:
        runs = api(f'workflows/{WORKFLOW_FILE}/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if str(item['id']) == cur_run:
                continue
            if item.get('conclusion') in ('success', 'failure', 'cancelled') or item.get('status') == 'in_progress':
                pinned[item['id']] = ARTIFACT_PREFIX
    except Exception as exc:
        print('No prior grammar runs yet:', exc, flush=True)

    def get_run(entry):
        run, prefix = entry
        try:
            artifacts = api(f'runs/{run}/artifacts?per_page=100')['artifacts']
        except Exception:
            return run, 0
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
                        if re.fullmatch(r'[a-f0-9]{20,24}\.(wav|json)', Path(name).name):
                            (folder / Path(name).name).write_bytes(z.read(name))
            count += 1
        return run, count

    with ThreadPoolExecutor(4) as pool:
        for run, count in pool.map(get_run, pinned.items()):
            print('recording archive', run, count, flush=True)


def prepare(archive, clips, allow_missing=False):
    validate_lesson()
    clips.mkdir(parents=True, exist_ok=True)
    desired = sentences()
    identities = {lang: profile(lang) for lang in ('zh', 'en')}
    candidates = {text: [] for text in desired}

    for path in sorted(archive.rglob('*.json')):
        wav = path.with_suffix('.wav')
        if not wav.is_file():
            continue
        m = read(path)
        text = m.get('text')
        lang = desired.get(text)
        if not lang or identities[lang] != m.get('profile') or m.get('lang') != lang:
            continue
        if sha(wav) != m.get('sha256'):
            raise ValueError('Voice file checksum mismatch: ' + str(wav))
        if path.stem != clip_id(text):
            continue
        candidates[text].append((wav, m))

    absent_zh, absent_en = [], []
    matched = 0
    for text, lang in desired.items():
        picked = None
        for original, metadata in reversed(candidates[text]):
            x, rate = sf.read(original, dtype='float32')
            if rate != RATE or x.ndim != 1:
                continue
            if lang == 'zh':
                y = x if metadata.get('cleaning') == 'locked-mandarin-1' else clean_teacher_audio(x, rate)[0]
                if audit_teacher_audio(y, rate):
                    print(f'[ZH BREATH REJECT] {text[:28]}', flush=True)
                    continue
                if text in FORCE_RERECORD_SEEDS and metadata.get('rerecord_rev') != 2:
                    continue
                expected_spoken = teaching_tones(text)
                recorded_spoken = metadata.get('synthesis_input') or metadata.get('spoken') or text
                if expected_spoken != text and recorded_spoken != expected_spoken:
                    print(f'[TONE STALE] {text[:28]}', flush=True)
                    continue
                if metadata.get('asr_verified') == ASR_TAG_ZH and metadata.get('cleaning') == 'locked-mandarin-1':
                    picked = (original, metadata, y, metadata.get('asr_detail', {'cached': True}))
                    break
                ok, detail = asr_verify_zh(y, rate, text)
                if ok:
                    picked = (original, metadata, y, detail)
                    break
                print(f'[ZH ASR REJECT] {text[:28]} | {detail}', flush=True)
            else:
                if breath_check(x, rate):
                    print(f'[EN BREATH REJECT] {text[:32]}', flush=True)
                    continue
                if text in FORCE_RERECORD_SEEDS and metadata.get('rerecord_rev') != 2:
                    continue
                if metadata.get('asr_verified') == ASR_TAG_EN:
                    picked = (original, metadata, x, metadata.get('asr_detail', {'cached': True}))
                    break
                ok, detail = asr_verify_en(x, rate, text)
                if ok:
                    picked = (original, metadata, x, detail)
                    break
                print(f'[EN ASR REJECT] {text[:32]} | {detail}', flush=True)

        if picked is None:
            if lang == 'en':
                if not allow_missing:
                    raise ValueError('Missing ASR-verified Aiden recording: ' + text)
                absent_en.append(text)
            else:
                if not allow_missing:
                    raise ValueError('Missing ASR-verified Chinese recording: ' + text)
                absent_zh.append(text)
            continue

        original, metadata, y, asr_detail = picked
        dest = clips / (clip_id(text) + '.wav')
        if lang == 'zh':
            sf.write(dest, y, RATE, subtype='PCM_16')
        else:
            shutil.copyfile(original, dest)
        save(dest.with_suffix('.json'), dict(
            lang=lang,
            text=text,
            profile=identities[lang],
            speaker='原讲解男声' if lang == 'zh' else SPEAKER,
            sha256=sha(dest),
            source_sha256=metadata.get('source_sha256', metadata['sha256']),
            cleaning='locked-mandarin-1' if lang == 'zh' else None,
            asr_verified=ASR_TAG_ZH if lang == 'zh' else ASR_TAG_EN,
            asr_detail=asr_detail,
            spoken=metadata.get('spoken') if lang == 'zh' else text,
            synthesis_input=metadata.get('synthesis_input') if lang == 'zh' else text,
            pronunciation_targets=pronunciation_targets(text) if lang == 'zh' else [],
            rerecord_rev=metadata.get('rerecord_rev'),
        ))
        matched += 1

    save(clips / '待补录.json', absent_zh)
    save(clips / '待补录英文.json', absent_en)
    if not absent_zh and not absent_en:
        save(clips / '定稿复用.json', {
            'utterances': len(desired),
            'zh_asr_tag': ASR_TAG_ZH,
            'en_asr_tag': ASR_TAG_EN,
        })
    print(f'PREPARE_OK matched={matched} remaining_zh={len(absent_zh)} remaining_en={len(absent_en)}', flush=True)


def _record_zh_verified(texts, output):
    import torch
    from qwen_tts import Qwen3TTSModel
    import 挑参考 as ref

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    settings = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    cfg = read(REFERENCE)
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / Path(cfg['source']).name
        subprocess.run(['curl', '-fsSL', '--retry', '5', '-o', str(file), cfg['source_url']], check=True)
        ref_audio = ref.build_ref(ref.decode(file), cfg['spans'])

    for dl_try in range(5):
        try:
            model = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', **settings)
            break
        except Exception as exc:
            if dl_try == 4:
                raise
            wait_s = 12 * (dl_try + 1)
            print(f'[HF RETRY {dl_try + 1}/5] {exc}; sleeping {wait_s}s', flush=True)
            time.sleep(wait_s)

    prompt = model.create_voice_clone_prompt(ref_audio=(ref_audio, ref.SR), ref_text=cfg['ref_text'])
    prof = profile('zh')

    for t in texts:
        k = clip_id(t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(re.findall(r'[\u3400-\u9fff]', t))
        voice_input = teaching_tones(t)
        last_reason = ''
        for attempt in range(8):
            base_seed = FORCE_RERECORD_SEEDS.get(t, 10101 if t.startswith('同学们好') else (int(k[:6], 16) + 51521))
            torch.manual_seed(base_seed + attempt * 997)
            with torch.inference_mode():
                audio, sr = model.generate_voice_clone(
                    text=voice_input,
                    language='Chinese',
                    voice_clone_prompt=prompt,
                    max_new_tokens=min(1300, 140 + 7 * len(t)),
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
            x = x[max(0, active[0] - int(.045 * sr)):min(len(x), active[-1] + int(.205 * sr))].copy()
            if not max(.25, units * .09) < len(x) / sr < 3.4 + units * .85:
                last_reason = f'duration={len(x)/sr:.2f}'
                continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * 1.6, -1.0, 1.0), sr):
                last_reason = 'breath'
                continue
            ok, detail = asr_verify_zh(x, sr, t)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [ZH RETRY {attempt + 1}/8] {t[:28]} -> {detail}', flush=True)
                continue
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t,
                spoken=voice_input,
                pronunciation_targets=pronunciation_targets(t),
                lang='zh',
                speaker='原讲解男声',
                profile=prof,
                sha256=sha(wav),
                seconds=round(len(x) / sr, 3),
                removed_breaths=len(removed),
                cleaning='locked-mandarin-1',
                asr_verified=ASR_TAG_ZH,
                asr_detail=detail,
                synthesis_input=voice_input,
                rerecord_rev=2 if t in FORCE_RERECORD_SEEDS else None,
            ))
            print(f'[ZH OK attempt={attempt + 1} breaths={len(removed)}] {k} {t} -> {detail}', flush=True)
            gc.collect()
            break
        else:
            raise ValueError(f'zh recording failed after 8 ASR-checked attempts ({last_reason}): {t}')


def _record_en_aiden(texts, output):
    import torch
    from qwen_tts import Qwen3TTSModel
    from aiden_model import restore

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    settings = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    cache = Path(os.environ.get('RUNNER_TEMP', '/tmp'))
    model = Qwen3TTSModel.from_pretrained(str(restore(cache / 'ielts-aiden-model')), **settings)

    for t in texts:
        k = clip_id(t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(t.split())
        last_reason = ''
        for attempt in range(6):
            base_seed = FORCE_RERECORD_SEEDS.get(t, int(k[:6], 16) + 33107)
            torch.manual_seed(base_seed + attempt * 71)
            with torch.inference_mode():
                audio, sr = model.generate_custom_voice(
                    text=t,
                    language='English',
                    speaker=SPEAKER,
                    instruct=DIRECTION,
                    max_new_tokens=min(1500, 110 + 18 * units),
                )
            x = np.asarray(audio[0], dtype=np.float32)
            if sr != RATE or not np.isfinite(x).all() or not x.size or abs(x).max() < .012:
                last_reason = 'invalid_pcm'
                continue
            active = np.flatnonzero(abs(x) > .0025)
            if len(active) == 0:
                last_reason = 'silent'
                continue
            x = x[max(0, active[0] - int(.040 * sr)):min(len(x), active[-1] + int(.150 * sr))].copy()
            dur_s = len(x) / sr
            if not max(.22, units * .12) < dur_s < 3.0 + units * 1.15:
                last_reason = f'duration={dur_s:.2f}'
                continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            if breath_check(x, sr):
                x, _ = debreath(x, sr)
                if breath_check(x, sr):
                    last_reason = 'breath'
                    print(f'  [EN BREATH RETRY {attempt + 1}/6] {t[:36]}', flush=True)
                    continue
            ok, detail = asr_verify_en(x, sr, t)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [EN ASR RETRY {attempt + 1}/6] {t[:36]} -> {detail}', flush=True)
                continue
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t,
                spoken=t,
                pronunciation_targets=[],
                lang='en',
                speaker=SPEAKER,
                profile=IDENTITY,
                sha256=sha(wav),
                seconds=round(dur_s, 3),
                asr_verified=ASR_TAG_EN,
                asr_detail=detail,
                rerecord_rev=2 if t in FORCE_RERECORD_SEEDS else None,
            ))
            print(f'[EN OK attempt={attempt + 1}] {k} {t} -> {detail}', flush=True)
            gc.collect()
            break
        else:
            raise ValueError(f'en recording failed after 6 ASR-checked attempts ({last_reason}): {t}')


def record(missing_file, output, missing_en_file=None):
    missing_zh = read(missing_file)
    missing_en = read(missing_en_file) if (missing_en_file and missing_en_file.is_file()) else []
    count = int(os.environ.get('CLIP_SHARDS', '1'))
    part = int(os.environ.get('CLIP_SHARD', '0'))
    output.mkdir(parents=True, exist_ok=True)
    shard_zh = missing_zh[part::count]
    shard_en = missing_en[part::count]
    print(f'SHARD {part}/{count}: zh={len(shard_zh)} en={len(shard_en)}', flush=True)
    # Process in small subprocess batches (<=8 clips) so OS reclaims Qwen3-TTS RAM completely (zero OOM).
    batch_size = int(os.environ.get('TTS_BATCH_SIZE', '8'))
    for lang, items in (('zh', shard_zh), ('en', shard_en)):
        for i in range(0, len(items), batch_size):
            chunk = items[i:i + batch_size]
            with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as tf:
                json.dump(chunk, tf, ensure_ascii=False)
                chunk_path = Path(tf.name)
            try:
                subprocess.run(
                    [sys.executable, '-u', str(Path(__file__).resolve()), f'record-batch-{lang}', str(chunk_path), str(output)],
                    check=True,
                )
            finally:
                chunk_path.unlink(missing_ok=True)
    save(output / 'recording-shard.json', {'part': part, 'zh_count': len(shard_zh), 'en_count': len(shard_en)})


def export_docx(timeline_path, docx_path):
    from docx import Document

    cues = read(timeline_path)
    doc = Document()
    doc.add_heading(f"{PAPER_META['year']} {PAPER_META['paper']} 高考英语语法填空 · 同步精讲逐字稿", level=0)
    doc.add_paragraph(f"篇目：《{PAPER_META['title']}》第 {PAPER_META['questions']} 题 ｜ 配音：原讲解男声 + 英文 Aiden")

    def fmt_ts(frame):
        sec = int(frame // 24)
        return f'{sec // 60:02d}:{sec % 60:02d}'

    last_chapter = None
    for c in cues:
        ch = c['chapter']
        if ch != last_chapter:
            doc.add_heading(f"{fmt_ts(c['first'])}　{CHAPTER_TITLES.get(ch, ch)}", level=1)
            last_chapter = ch
        if c['kind'] == 'q_read':
            doc.add_heading(f"{fmt_ts(c['first'])}　第 {c['q']} 题（{c['tag']}）", level=2)
            doc.add_paragraph(f"原句：{c['sentenceRaw']}")
            doc.add_paragraph(f"已知框架：{c['sentenceZh']}")
        elif c['kind'] == 'q_answer':
            doc.add_paragraph(f"【答案锁定】第 {c['q']} 题：{c['answerText']}　｜　{c['mnemonic']}")
            doc.add_paragraph(f"完整译文：{c['sentenceZh']}")
        elif c['kind'] in ('context', 'method', 'summary', 'fullread'):
            doc.add_heading(f"{fmt_ts(c['first'])}　{c['heading']}", level=2)

        for tr in c.get('turns', []):
            text = tr['text']
            if tr['lang'] == 'en':
                zh = c.get('phraseZh', {}).get(text, '')
                doc.add_paragraph(f'Aiden：{text}')
                if zh:
                    doc.add_paragraph(f'　　↳ 中文：{zh}')
            else:
                doc.add_paragraph(text)
    doc.save(str(docx_path))


def audit_audio(work):
    """Fail-fast check on master.m4a BEFORE 4K video encoding to catch any post-AAC breath."""
    cues = read(work / 'timeline.json')
    m4a = work / 'master.m4a'
    decoded = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', str(m4a), '-vn', '-ar', '24000', '-ac', '1', '-f', 's16le', '-']
    )
    y = np.frombuffer(decoded, dtype='<i2').astype(np.float32) / 32768
    bad = []
    for c in cues:
        for tr in c['turns']:
            begin, end = [round((c['first'] / 24.0 + tr[key]) * 24000) for key in ('at', 'end')]
            seg = y[begin:end]
            if tr['lang'] == 'zh':
                flags = audit_teacher_audio(seg, 24000)
                if flags:
                    bad.append(f"[ZH] at {begin / 24000:.2f}s: {flags} | {tr['text']}")
            else:
                flags = breath_check(seg, 24000)
                if flags:
                    bad.append(f"[EN] at {begin / 24000:.2f}s: {flags} | {tr['text']}")
    if bad:
        raise ValueError('Pre-render master.m4a breath(s) detected:\n' + '\n'.join(bad))
    print('PRE_RENDER_AUDIO_AUDIT_OK (0 breaths across master.m4a zh+en)', flush=True)


def verify(work, clips=None):
    clips = clips or work.parent / 'clips'
    validate_lesson()
    mp4 = work / '01-2026-nmt1-grammar-daji-4k.mp4'
    cues = read(work / 'timeline.json')
    info = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-of', 'json', str(mp4)]
    ))
    video = next(x for x in info['streams'] if x['codec_type'] == 'video')
    audio = next(x for x in info['streams'] if x['codec_type'] == 'audio')
    frames = int(video['nb_frames'])
    assert frames == sum(c['frames'] for c in cues) and cues[-1]['silentHoldFrames'] == 48
    assert (video['width'], video['height'], video['avg_frame_rate']) == (3840, 2160, '24/1')
    assert int(audio['sample_rate']) == 48000 and abs(float(audio['duration']) - frames / 24.0) < .045

    # Check zero black frames + broadcast loudness
    ebur = subprocess.run(
        ['ffmpeg', '-hide_banner', '-nostats', '-xerror', '-i', str(mp4),
         '-vf', 'blackdetect=d=0.4:pix_th=0.07', '-af', 'ebur128=peak=true', '-threads', '2', '-f', 'null', '-'],
        capture_output=True, text=True, check=True,
    ).stderr
    if 'black_start:' in ebur:
        raise ValueError('Black frames detected in final MP4')
    summary = ebur.rsplit('Summary:', 1)[1]
    lufs = float(re.search(r'I:\s*([-\d.]+)\s*LUFS', summary)[1])
    peak = float(re.search(r'Peak:\s*([-\d.]+)\s*dB', summary)[1])
    assert -16.7 <= lufs <= -15.3 and peak <= -1.0, (lufs, peak)

    # Check exact 48-frame frozen visual tail
    hashes = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-ss', str((frames - 60) / 24.0), '-i', str(mp4), '-an', '-f', 'framemd5', '-'],
        text=True,
    )
    tail = [v.rsplit(',', 1)[-1].strip() for v in hashes.splitlines() if not v.startswith('#')]
    if len(tail) < 49 or len(set(tail[-49:])) != 1:
        raise ValueError(f'Last 48 frames differ from last content frame: {len(set(tail[-49:]))}')

    # Decode final MP4 audio and audit EVERY single turn (zh + en) + silent lead & tail!
    decoded = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', str(mp4), '-vn', '-ar', '24000', '-ac', '1', '-f', 's16le', '-']
    )
    y = np.frombuffer(decoded, dtype='<i2').astype(np.float32) / 32768
    lead_samples = round(1.42 * 24000)
    assert float(np.max(np.abs(y[:lead_samples]))) < 5e-4, 'Cover lead-in silence is not silent'
    ending = round(frames / 24.0 * 24000)
    silent = y[ending - 48000:ending]
    assert silent.size == 48000 and not silent.any(), 'Final 2.0s tail is not digital zero silence'

    zh_checks = 0
    en_checks = 0
    mp4_asr_rechecks = 0
    for c in cues:
        for tr in c['turns']:
            begin, end = [round((c['first'] / 24.0 + tr[key]) * 24000) for key in ('at', 'end')]
            seg = y[begin:end]
            m = read(clips / (clip_id(tr['text']) + '.json'))
            if tr['lang'] == 'zh':
                flags = audit_teacher_audio(seg, 24000)
                if flags:
                    raise ValueError(f"Breath in final AAC at {begin / 24000:.2f}s: {flags} {tr['text']}")
                if m.get('asr_verified') != ASR_TAG_ZH:
                    raise ValueError(f"Clip missing Chinese ASR verification: {tr['text']}")
                expected_spoken = teaching_tones(tr['text'])
                actual_spoken = m.get('synthesis_input') or m.get('spoken') or tr['text']
                if expected_spoken != tr['text'] and actual_spoken != expected_spoken:
                    raise ValueError(f"Clip missing tone correction: {tr['text']} | got={actual_spoken} want={expected_spoken}")
                zh_checks += 1
            else:
                flags = breath_check(seg, 24000)
                if flags:
                    raise ValueError(f"Breath in final AAC English at {begin / 24000:.2f}s: {flags} {tr['text']}")
                if m.get('asr_verified') != ASR_TAG_EN:
                    raise ValueError(f"Clip missing English Aiden ASR verification: {tr['text']}")
                # End-to-end MP4 Whisper re-check on EVERY final filled-sentence & answer Aiden reading!
                if c['kind'] in ('q_answer', 'fullread'):
                    ok, detail = asr_verify_en(seg, 24000, tr['text'])
                    print(f'[MP4 EN RE-ASR {c["id"]}] ok={ok} {tr["text"][:42]} -> {detail}', flush=True)
                    if not ok:
                        raise ValueError(f"Post-AAC MP4 English ASR failed ({c['id']}): {tr['text']} -> {detail}")
                    mp4_asr_rechecks += 1
                en_checks += 1

    docx_path = work / '02-2026-nmt1-grammar-daji-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    report = dict(
        id='2026-nmt1-grammar-01',
        title='2026 全国新课标Ⅰ卷 · 高考英语语法填空（第56—65题 · 大集）',
        paper='2026年 全国新课标Ⅰ卷',
        answers=ANSWERS,
        full_bytes=mp4.stat().st_size,
        full_sha256=sha(mp4),
        word_sha256=sha(docx_path),
        frames=frames,
        duration_seconds=round(frames / 24.0, 2),
        lead_silence_seconds=1.5,
        held_frames=48,
        hold_seconds=2,
        silent_tail_peak=0,
        full_lufs=lufs,
        full_peak_dbtp=peak,
        zh_turns_checked=zh_checks,
        asr_verified_zh_turns=zh_checks,
        en_turns_checked=en_checks,
        asr_verified_en_turns=en_checks,
        mp4_post_aac_en_rechecks=mp4_asr_rechecks,
        zh_asr_tag=ASR_TAG_ZH,
        en_asr_tag=ASR_TAG_EN,
        resolution='3840x2160',
        fps=24,
        series_edition='gaokao-grammar-v2-mist-academy-4k',
    )
    save(work / 'video-checked.json', report)
    print('VIDEO_CHECKED_SUMMARY=' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'prepare', 'record', 'record-batch-zh', 'record-batch-en', 'audit-audio', 'verify'])
    parser.add_argument('files', type=Path, nargs='+')
    parser.add_argument('--allow-missing', action='store_true')
    parser.add_argument('--missing-en', type=Path, default=None)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.files[0], args.files[1], allow_missing=args.allow_missing)
    elif args.action == 'record':
        record(args.files[0], args.files[1], missing_en_file=args.missing_en)
    elif args.action == 'record-batch-zh':
        _record_zh_verified(read(args.files[0]), args.files[1])
    elif args.action == 'record-batch-en':
        _record_en_aiden(read(args.files[0]), args.files[1])
    else:
        {'download': download_archived, 'audit-audio': audit_audio, 'verify': verify}[args.action](*args.files)
