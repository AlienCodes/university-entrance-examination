"""Synthesize, ASR-verify (anti-drop/anti-tail-clip/zero-breath), mix, verify, and export Episode 5 (2025 New Curriculum II)."""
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

from 合轨 import HERE, ROOT, clip_id, sentences
from 编排 import edition

sys.path.insert(0, str(HERE.parent / '逐篇详讲'))
sys.path.insert(0, str(HERE.parent / '雪夜被困/自然配音'))
sys.path.insert(0, str(ROOT / 'tools/tts'))
sys.path.insert(0, str(ROOT / '高考语法填空/tools'))
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
sys.path.insert(0, str(HERE))
from audio import clipkey, profile, TEACHER, RATE
from 去呼吸 import clean_teacher_audio, audit_teacher_audio
import 讲课变调 as _tone_mod
assert Path(_tone_mod.__file__).resolve().parent == HERE, _tone_mod.__file__
from 讲课变调 import teaching_tones, pronunciation_targets

ASR_TAG = 'zh-small-v3'

FORCE_RERECORD_SEEDS = {
    '不管别人念得有多走样，我都只是微笑着、赞许地点点头，顺水推舟带过去。': 551001,
    '写完，我们回头看一眼整篇文章。第一段想起险些错失的机会带着自豪起身、走上黑板写汉字并清晰读出“秋雨”、讲透秋与雨的诗意及父母期许、反转担忧赢得三十位同学的掌声；第二段课后同学围桌认真练声调、欣然重当“中文老师”、替同学写中文名、听见清晰一声“秋雨”暖流涌上心头，最后走出教室点明名字不是障碍而是分享文化身份的温暖桥梁，每一处伏笔都环环相扣。': 551002,
}

# v3 surgical 3-clip fix (S07_ev / S07_p1 / S07_chk): remove fake '虫新' hack -> natural unbroken '重新',
# verify 3rd-tone 高分彩蛋 (cǎi dàn) & unbroken whole-phrase 前后一弃一拾之间; 129/132 untouched clips reused!
FORCE_RERECORD_V5 = {
    '同学们如此真诚地想把我的名字念准，我此刻会怎样回应？这地方有一处绝佳的原文呼应千万别放过！我们回看原文第三段第一句，那次插曲之后，我不再充当“中文老师”。这处伏笔简直就是命题人专门留给我们的高分彩蛋！既然大家真心想学，这一次，我发自内心地、满心欢喜地重新当起了“中文老师”，面带微笑、耐心地帮他们纠正发音。前后一弃一拾之间，成长的弧光瞬间拉满。那这一句我们可以这样写：': 555101,
    '这一次，我满心欢喜地重新当起了“中文老师”，和前文大课后灰心放弃形成绝妙呼应。': 555201,
    '然后我们再看我们写的这句话：这一次，我满心欢喜地重新当起了“中文老师”，面带微笑，耐心地指导他们发音。': 555301,
}


def _ep05_voice_input(text):
    sp = teaching_tones(text)
    if text in FORCE_RERECORD_V5:
        sp = sp.replace('虫新', '重新').replace('高分彩蛋', '高分采蛋')
    return sp
_ASR_CACHE = {}

CHAPTER_TITLES = {
    '原题剧情回顾': '原题剧情回顾（12 幕）',
    '第一段': '第一段 · 自豪起身，讲述“秋雨”',
    '第二段': '第二段 · 重当老师，文化共鸣',
    '收笔自查': '回到全篇核对',
}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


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
        raw = m.group()
        if raw in ('2025', '2026'):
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
    return False


def _clip_ref_db(samples, sr):
    hop, win = max(1, int(0.010 * sr)), max(1, int(0.020 * sr))
    n = max(0, (len(samples) - win) // hop + 1)
    if n <= 0:
        return -26.0
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    db = 20.0 * np.log10(np.sqrt(np.mean(samples[idx].astype(np.float64) ** 2, axis=1) + 1e-18) + 1e-12)
    active = db[db > -55.0]
    return float(np.percentile(active, 90)) if len(active) else -26.0


def _max_valley_ms(samples, sr, t0, t1, ref_db, rel_db=-32.0):
    i0, i1 = max(0, int(round(t0 * sr))), min(len(samples), int(round(t1 * sr)))
    if i1 - i0 < int(0.020 * sr):
        return 0
    seg = samples[i0:i1].astype(np.float64)
    hop, win = max(1, int(0.005 * sr)), max(1, int(0.015 * sr))
    n = max(0, (len(seg) - win) // hop + 1)
    if n <= 0:
        return 0
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    db = 10.0 * np.log10(np.mean(seg[idx] ** 2, axis=1) + 1e-18)
    best = cur = 0
    for q in (db < (ref_db + rel_db)):
        cur = cur + 1 if q else 0
        if cur > best:
            best = cur
    return int(best * 5)


def asr_verify_zh(samples, sr, expected_text):
    """Strictly verify via Whisper that NO Chinese characters—especially ending syllables—were dropped."""
    from pypinyin import lazy_pinyin, Style

    model, cc = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    need_cad = expected_text in FORCE_RERECORD_V5
    segs_iter, _ = model.transcribe(
        audio_16k, language='zh', beam_size=3, condition_on_previous_text=False, word_timestamps=need_cad,
        initial_prompt='二零二五年新课标二卷、我的名字叫秋雨、爱尔兰、留学生、中文老师、高分彩蛋、重新当起了、前后一弃一拾之间、文化身份、过去完成时、一般过去时、现在分词短语、同位语、定语从句、无灵主语句、非限制性定语从句。',
    )
    segs = list(segs_iter)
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
    head_ok = any(_syllable_close(exp_py[0], hp) for hp in heard_py[:3])

    last_py = exp_py[-1]
    tail_last_ok = any(_syllable_close(last_py, hp) for hp in heard_py[-3:])
    if len(exp_py) >= 4:
        penult_py = exp_py[-2]
        tail_penult_ok = any(_syllable_close(penult_py, hp) for hp in heard_py[-5:])
        tail_ok = tail_last_ok and tail_penult_ok
    else:
        tail_ok = tail_last_ok

    cadence_ok = True
    cadence_info = {}
    if need_cad:
        char_spans = []
        for seg in segs:
            for w in (seg.words or []):
                w_zh = ''.join(re.findall(r'[㐀-鿿]', _digits_to_zh(cc.convert(w.word))))
                if not w_zh:
                    continue
                ws, we = float(w.start), float(w.end)
                step = (we - ws) / len(w_zh)
                for idx_c, ch in enumerate(w_zh):
                    char_spans.append((ch, ws + idx_c * step, ws + (idx_c + 1) * step))
        heard_str = ''.join(c[0] for c in char_spans)
        ref_db = _clip_ref_db(samples, sr)

        def chk(label, pat, max_val, dur_rng):
            nonlocal cadence_ok
            m = re.search(pat, heard_str)
            if not m:
                cadence_ok = False
                cadence_info[label] = 'NOT_MATCHED'
                return None
            s_i, e_i = m.start(), m.end()
            t0, t1 = char_spans[s_i][1], char_spans[e_i - 1][2]
            dur = round(t1 - t0, 3)
            val = _max_valley_ms(samples, sr, t0 + 0.02, t1 - 0.02, ref_db, -32.0)
            cadence_info[label] = {'valley_ms': val, 'dur': dur}
            if val > max_val or not (dur_rng[0] <= dur <= dur_rng[1]):
                cadence_ok = False
            return (s_i, e_i, t0, t1)

        if '重新当起了' in expected_text:
            chk('重新', r'[重虫从充][新心欣辛薪]', 38, (0.24, 0.65))
            chk('重新当起了', r'[重虫从充][新心欣辛薪]当[起企期][了乐]', 55, (0.65, 1.55))
        if '高分彩蛋' in expected_text:
            res_cd = chk('高分彩蛋', r'高分[彩采踩菜猜才财材][蛋但淡弹]', 45, (0.55, 1.45))
            if res_cd is not None:
                _, _, t0, t1 = res_cd
                sl = audio_16k[int(max(0.0, t0 - 0.25) * 16000):int(min(len(samples) / sr, t1 + 0.25) * 16000)]
                cd_segs, _ = model.transcribe(sl, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
                cd_zh = ''.join(re.findall(r'[㐀-鿿]', _digits_to_zh(cc.convert(''.join(s.text for s in cd_segs)))))
                cd_py = [p.lower() for p in lazy_pinyin(cd_zh, style=Style.NORMAL)]
                cadence_info['高分彩蛋']['unbiased_zh'] = cd_zh
                cadence_info['高分彩蛋']['unbiased_py'] = cd_py
                if not any(cd_py[i] == 'cai' and cd_py[i + 1] == 'dan' for i in range(max(0, len(cd_py) - 1))):
                    cadence_ok = False
        if '前后一弃一拾之间' in expected_text:
            chk('前后一弃一拾之间', r'前后[一以意亿][弃气起器泣汽][一以意亿][拾十实石时食识]之间', 55, (0.95, 2.25))

    len_ok = len(heard_py) >= max(1, int(len(exp_py) * 0.80))
    ok = (ratio >= min_ratio) and head_ok and tail_ok and len_ok and cadence_ok
    return ok, {
        'heard': heard_zh,
        'ratio': round(ratio, 3),
        'head_ok': head_ok,
        'tail_ok': tail_ok,
        'len_ok': len_ok,
        'cadence_ok': cadence_ok,
        'cadence': cadence_info,
        'exp_tail': exp_zh[-2:],
        'heard_tail': heard_zh[-3:],
    }


def download_archived(target):
    """Download any reusable recordings from previous runs (including shared closing lines from Ep 1)."""
    target.mkdir(parents=True, exist_ok=True)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {}
    pinned[48239070460] = 'snow-final-'
    pinned[50562423800] = 'qiuyu-name-'
    pinned[50571614648] = 'qiuyu-name-'
    try:
        runs = api('workflows/gaokao-qiuyu-name-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('conclusion') in ('success', 'failure'):
                pinned[item['id']] = 'qiuyu-name-'
    except Exception as exc:
        print('No prior qiuyu-name runs yet:', exc, flush=True)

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
                        if re.fullmatch('[a-f0-9]{20,24}\\.(wav|json)', Path(name).name):
                            (folder / Path(name).name).write_bytes(z.read(name))
            count += 1
        return run, count

    with ThreadPoolExecutor(4) as pool:
        for run, count in pool.map(get_run, pinned.items()):
            print('recording archive', run, count, flush=True)


def prepare(archive, clips, allow_missing=False):
    edition()
    clips.mkdir(parents=True, exist_ok=True)
    desired = sentences()
    identities = {lang: profile(lang) for lang in ['zh', 'en']}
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
                print(f'[BREATH REJECT] {text[:24]}', flush=True)
                continue
            if text in FORCE_RERECORD_V5:
                if metadata.get('rerecord_rev') != 5:
                    continue
                expected_spoken = _ep05_voice_input(text)
                recorded_spoken = metadata.get('synthesis_input') or metadata.get('spoken') or text
                if recorded_spoken != expected_spoken:
                    continue
            else:
                if text in FORCE_RERECORD_SEEDS and metadata.get('rerecord_rev') != 4:
                    continue
                expected_spoken = teaching_tones(text)
                recorded_spoken = metadata.get('synthesis_input') or metadata.get('spoken') or text
                if expected_spoken != text and recorded_spoken != expected_spoken:
                    print(f'[TONE STALE] {text[:28]} | got={recorded_spoken[:28]} want={expected_spoken[:28]}', flush=True)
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
                if not allow_missing:
                    raise ValueError('Missing Aiden recording: ' + text)
                absent_en.append(text)
            else:
                if not allow_missing:
                    raise ValueError('Missing ASR-verified Chinese recording: ' + text)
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
            spoken=metadata.get('spoken') if lang == 'zh' else None,
            synthesis_input=metadata.get('synthesis_input') if lang == 'zh' else None,
            pronunciation_targets=pronunciation_targets(text) if lang == 'zh' else [],
            rerecord_rev=metadata.get('rerecord_rev'),
        ))
        matched += 1

    save(clips / '待补录.json', absent_zh)
    save(clips / '待补录英文.json', absent_en)
    if not absent_zh and not absent_en:
        save(clips / '定稿复用.json', {'utterances': len(desired), 'asr_tag': ASR_TAG})
    print(f'Matched {matched} | Remaining zh={len(absent_zh)} en={len(absent_en)}', flush=True)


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
    import time
    for _dl_try in range(5):
        try:
            model = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', **settings)
            break
        except Exception as _exc:
            if _dl_try == 4:
                raise
            wait_s = 12 * (_dl_try + 1)
            print(f'[HF RETRY {_dl_try+1}/5] {_exc}; sleeping {wait_s}s', flush=True)
            time.sleep(wait_s)
    prompt = model.create_voice_clone_prompt(ref_audio=(ref_audio, ref.SR), ref_text=cfg['ref_text'])
    prof = profile('zh')

    for t in texts:
        k = clipkey('zh', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(re.findall(r'[\u3400-\u9fff]', t))
        voice_input = _ep05_voice_input(t)
        last_reason = ''
        for attempt in range(12):
            base_seed = FORCE_RERECORD_V5.get(t, FORCE_RERECORD_SEEDS.get(t, 10101 if t.startswith('今天我们来看二零二五年') else (int(k[:6], 16) + 42421)))
            torch.manual_seed(base_seed + attempt * 997)
            with torch.inference_mode():
                audio, sr = model.generate_voice_clone(
                    text=voice_input, language='Chinese', voice_clone_prompt=prompt,
                    max_new_tokens=min(2200, 150 + 14 * len(t)),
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
            if not max(.15, units * .09) < len(x) / sr < 3.4 + units * .85:
                last_reason = f'duration={len(x)/sr:.2f}'
                continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * 2.5, -1.0, 1.0), sr):
                last_reason = 'breath'
                print(f'  [RETRY {attempt+1}/12] {t[:28]} -> breath', flush=True)
                continue
            open_seg = x[:min(len(x), int(0.65 * sr))]
            if len(open_seg) > 4 and (float(np.max(np.abs(np.diff(open_seg)))) > 0.78 or float(np.max(np.abs(np.diff(open_seg, n=2)))) > 0.98):
                last_reason = 'opening_crackle'
                print(f'  [RETRY {attempt+1}/12] {t[:28]} -> opening_crackle', flush=True)
                continue
            ok, detail = asr_verify_zh(x, sr, t)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [RETRY {attempt+1}/12] {t[:28]} -> {detail}', flush=True)
                continue
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                seconds=len(x) / sr, removed_breaths=len(removed),
                cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                synthesis_input=voice_input,
                rerecord_rev=5 if t in FORCE_RERECORD_V5 else (4 if t in FORCE_RERECORD_SEEDS else None),
            ))
            print(f'[ZH OK attempt={attempt+1} breaths={len(removed)}] {k} {t} | spoken={voice_input} -> {detail}', flush=True)
            break
        else:
            raise ValueError(f'zh recording failed after 12 ASR-checked attempts ({last_reason}): {t}')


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
        for attempt in range(4):
            torch.manual_seed(int(k[:6], 16) + attempt * 41)
            with torch.inference_mode():
                audio, sr = model.generate_custom_voice(
                    text=t, language='English', speaker=SPEAKER, instruct=DIRECTION,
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
            ramp = min(200, len(x) // 2)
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
    missing_zh = read(missing_file)
    missing_en = read(missing_en_file) if (missing_en_file and missing_en_file.is_file()) else []
    count = int(os.environ.get('CLIP_SHARDS', '1'))
    part = int(os.environ.get('CLIP_SHARD', '0'))
    output.mkdir(parents=True, exist_ok=True)
    shard_zh = missing_zh[part::count]
    shard_en = missing_en[part::count]
    if shard_zh:
        _record_zh_verified(shard_zh, output)
    if shard_en:
        _record_en_aiden(shard_en, output)
    save(output / 'recording-shard.json', {'part': part, 'zh_count': len(shard_zh), 'en_count': len(shard_en)})


def export_docx(timeline_path, docx_path):
    from docx import Document

    cues = read(timeline_path)
    doc = Document()
    doc.add_heading('我的名字叫“秋雨” · 同步逐字稿（2025 新课标Ⅱ卷）', level=0)

    def fmt_ts(frame):
        sec = int(frame // 24)
        return f'{sec // 60:02d}:{sec % 60:02d}'

    last_chapter = None
    last_num = None
    for c in cues:
        ch = c['chapter']
        n = c['num']
        if ch != last_chapter:
            doc.add_heading(f"{fmt_ts(c['first'])}　{CHAPTER_TITLES.get(ch, ch)}", level=1)
            last_chapter = ch
            last_num = None
        if c['kind'] == 'recap':
            doc.add_heading(f"{fmt_ts(c['first'])}　第 {c['recapId']} 幕：{c['heading']}", level=2)
        elif n and n != last_num:
            label = f'第{n if n <= 5 else n - 5}句　{c["heading"]}'
            doc.add_heading(f"{fmt_ts(c['first'])}　{label}", level=2)
            last_num = n
        for tr in c.get('turns', []):
            text = tr['text']
            if tr['lang'] == 'en':
                doc.add_paragraph(f'Aiden：{text}')
            else:
                doc.add_paragraph(text)
    doc.save(str(docx_path))


def verify(work, clips=None):
    clips = clips or work.parent / 'clips'
    edition()
    mp4 = work / '01-qiuyu-name-full.mp4'
    recap_mp4 = work / '02-original-story-recap.mp4'
    cues = read(work / 'timeline.json')
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-of', 'json', str(mp4)]))
    video = next(x for x in info['streams'] if x['codec_type'] == 'video')
    audio = next(x for x in info['streams'] if x['codec_type'] == 'audio')
    frames = int(video['nb_frames'])
    assert frames == sum(c['frames'] for c in cues) and cues[-1]['silentHoldFrames'] == 48
    assert (video['width'], video['height'], video['avg_frame_rate']) == (3840, 2160, '24/1')
    assert int(audio['sample_rate']) == 48000 and abs(float(audio['duration']) - frames / 24) < .045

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

    hashes = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-ss', str((frames - 60) / 24), '-i', str(mp4), '-an', '-f', 'framemd5', '-'],
        text=True,
    )
    tail = [v.rsplit(',', 1)[-1].strip() for v in hashes.splitlines() if not v.startswith('#')]
    if len(tail) < 49 or len(set(tail[-49:])) != 1:
        raise ValueError(f'Last 48 frames differ from last content frame: {len(set(tail[-49:]))}')

    decoded = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', str(mp4), '-vn', '-ar', '24000', '-ac', '1', '-f', 's16le', '-']
    )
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
            m = read(clips / (clip_id(tr['text']) + '.json'))
            if m.get('asr_verified') != ASR_TAG:
                raise ValueError(f"Clip missing ASR completeness verification: {tr['text']}")
            expected_spoken = _ep05_voice_input(tr['text'])
            actual_spoken = m.get('synthesis_input') or m.get('spoken') or tr['text']
            if expected_spoken != tr['text'] and actual_spoken != expected_spoken:
                raise ValueError(f"Clip missing tone correction: {tr['text']} | got={actual_spoken} want={expected_spoken}")
            checks += 1

    assert checks and [c['num'] for c in cues if c['kind'] == 'example'] == list(range(1, 12))
    docx_path = work / '03-qiuyu-name-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x06',
        title='我的名字叫“秋雨”',
        paper='2025年 新课标Ⅱ卷',
        full_bytes=mp4.stat().st_size,
        full_sha256=sha(mp4),
        recap_bytes=recap_mp4.stat().st_size,
        recap_sha256=sha(recap_mp4),
        word_sha256=sha(docx_path),
        frames=frames,
        recap_frames=recap_frames,
        held_frames=48,
        hold_seconds=2,
        silent_tail_peak=0,
        full_lufs=lufs,
        full_peak_dbtp=peak,
        zh_turns_checked=checks,
        asr_verified_zh_turns=checks,
        asr_tag=ASR_TAG,
        word_counts=cues[-1].get('wordCounts'),
        resolution='3840x2160',
        series_edition='qiuyu-name-v3b-s07-4k-gold',
    )
    save(work / 'video-checked.json', report)
    print('VIDEO_CHECKED_SUMMARY=' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'prepare', 'record', 'verify'])
    parser.add_argument('files', type=Path, nargs='+')
    parser.add_argument('--allow-missing', action='store_true')
    parser.add_argument('--missing-en', type=Path, default=None)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.files[0], args.files[1], allow_missing=args.allow_missing)
    elif args.action == 'record':
        record(args.files[0], args.files[1], missing_en_file=args.missing_en)
    else:
        {'download': download_archived, 'verify': verify}[args.action](*args.files)
