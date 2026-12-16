"""Synthesize, ASR-verify (anti-drop/anti-tail-clip/zero-breath/anti-falsetto), mix, verify, and export Episode 13 (2021 New Gaokao I/II - 母亲节的惊喜早餐)."""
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
RERECORD_REV = 1

STEADY_OPENING_REF = HERE.parent / '逐篇详讲' / '开篇稳重参考_take1.wav'
STEADY_OPENING_TEXT = '今天我们来看二零二六年新课标二卷的读后续写，我们先来回顾一下原题的剧情。'

# Steady baritone anchor ONLY for opening title line (per user anti-polarization rule: NEVER flatten expressive quotes into robotic tone!)
STEADY_BARITONE_CLIPS = {
    '今天我们来看二零二一年新高考一卷二卷的读后续写，我们先来回顾一下原题的剧情。',
}

# Golden-middle natural expressive clips (use real warm teacher voice + balanced ceiling & vitality floor: NO squeak AND NO robot!)
NATURAL_EXPRESSIVE_CLIPS = {
    '就在这时，珍娜突然闻到一股刺鼻的焦糊味。糟糕！平底锅里那片原本煎得好好的面包，竟然也彻底烧黑了。原题的剧情就停在这里。',
    '我们先来看题目第一段给我们的开头：当这对双胞胎失望地环顾四周时，他们的爸爸出现了。',
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：这对双胞胎把早餐端上楼，叫醒了他们的妈妈。',
    '再听后半句，看另一个灶头上的鸡肉粥如何同样化险为夷。',
    '“母亲节快乐！”双胞胎姐弟轻柔地欢呼道。在这里，我们用简短鲜活的直接引语率先破题，然后用副词轻柔来修饰欢呼，恰如其分地贴合清晨卧室的静谧氛围。',
    '然后我们再看我们写的这句话：“母亲节快乐！”姐弟俩轻快而温柔地欢呼道，妈妈惊喜万分地眨着惺忪的双眼醒了过来。',
}

FORCE_RERECORD_SEEDS = {
    # Re-record 3 clips from shards 3/4 with natural expressive golden-middle voice (replacing flat take1-steady-a)
    '就在这时，珍娜突然闻到一股刺鼻的焦糊味。糟糕！平底锅里那片原本煎得好好的面包，竟然也彻底烧黑了。原题的剧情就停在这里。': (630201, 2),
    '好，写完第一段之后，我们来看一下题目第二段给我们的开头：这对双胞胎把早餐端上楼，叫醒了他们的妈妈。': (630202, 2),
    '然后我们再看我们写的这句话：“母亲节快乐！”姐弟俩轻快而温柔地欢呼道，妈妈惊喜万分地眨着惺忪的双眼醒了过来。': (630203, 2),
    # Re-record chk11[1] from shard 7 to eliminate audible 00:00 leading intake before 全篇压轴
    '全篇压轴借经典部分倒装结构点明成长领悟，用真挚的爱与完美无缺形成鲜明对照，既稳稳回扣开篇母亲节惊喜主线，又立意真挚温暖、余韵悠长。': (630204, 2),
    # v2 user-feedback surgical re-records (zero regression on all other clips!)
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：爸爸突然走进烟雾弥漫、一片狼藉的厨房，他第一时间最该做什么，才最符合慈父的反应呢？千万别写成劈头盖脸的责骂，也绝不能遗漏最揪心的一处伏笔！我们回看原文第三段第七句，刚才清理灶台的时候，杰夫的手碰到了滚烫的炉头，疼得叫出了声。当爸爸看见烤焦发黑的面包时，最牵挂的当然是孩子有没有受伤！这里刚好按时间发生的先后顺序来选时态：姐弟俩几分钟前把面包烤焦发黑，发生在更早之前，要用过去完成时；此刻爸爸一眼看到焦黑面包，立刻快步走上前查看杰夫烫痛的手，发生在后面，就用一般过去时。这样落笔，既第一时间接住了杰夫烫伤的关键伏笔，又把父亲的关爱写得真挚自然。那第一句我们可以这样写：': (630301, 3),
    '再听后半句，看另一个灶头上的鸡肉粥如何同样化险为夷。': (630302, 3),
    '到了全篇压轴的最后一句，我们要顺着姐弟俩的成长视角，给这份历经波折的母亲节惊喜画上一个最亮眼的句号。我们回看原文第一段第一句，整篇故事的起点，正是他们为母亲节筹备的惊喜。这顿早餐虽然经历过烤焦面包、粥锅溢出和手部烫伤，并不完美，却因为装满了真心与爱意而格外珍贵！所以压轴用一组经典的部分倒装结构最出彩：直到那一刻，姐弟俩才真正明白，让这份惊喜熠熠生辉的，是真挚的爱，而不是毫无瑕疵的完美。这样收尾，既用亮眼的部分倒装句式稳稳压阵，又自然回扣了开篇筹备惊喜的初心，真诚温暖且余韵悠长。那最后一句我们可以这样写：': (630303, 3),
}
PER_CLIP_VOICE_INPUT = {
    '那接下来，我们先来构思一下第一段第一句话该怎么写。在写这句话之前，我们先来思考一个问题：爸爸突然走进烟雾弥漫、一片狼藉的厨房，他第一时间最该做什么，才最符合慈父的反应呢？千万别写成劈头盖脸的责骂，也绝不能遗漏最揪心的一处伏笔！我们回看原文第三段第七句，刚才清理灶台的时候，杰夫的手碰到了滚烫的炉头，疼得叫出了声。当爸爸看见烤焦发黑的面包时，最牵挂的当然是孩子有没有受伤！这里刚好按时间发生的先后顺序来选时态：姐弟俩几分钟前把面包烤焦发黑，发生在更早之前，要用过去完成时；此刻爸爸一眼看到焦黑面包，立刻快步走上前查看杰夫烫痛的手，发生在后面，就用一般过去时。这样落笔，既第一时间接住了杰夫烫伤的关键伏笔，又把父亲的关爱写得真挚自然。那第一句我们可以这样写：': (
        ('一般过去时。这样落笔，', '一般过去时。…… 这样落笔，'),
    ),
    '查看完杰夫烫痛的手之后，爸爸该怎么处理伤口，又该怎样化解姐弟俩满心的沮丧呢？我们回看原文第三段第八句，刚才珍娜已经机灵地让杰夫把他的手放进冷水里降温了。现在，爸爸接过照顾的接力棒，先用绷带细心地包扎好自己孩子的轻微烫伤，然后再悄无声息地加入到他们的秘密行动中，画面立刻温暖起来！我们可以写：用绷带细心包扎好轻微烫伤后，爸爸温和地微笑着轻声说：“我们悄悄把这份惊喜救回来吧。”这一句，既顺势把冷水冲洗后的伤手照料写得严丝合缝，又用一句轻声鼓励重新点亮了厨房的气氛。那第二句我们可以这样写：': (
        ('悄无声息地', '悄无声息的'),
    ),
    '句首的介词短语很干脆地交代了如何包扎好烫伤的手，既呼应了前文冷水降温，又顺势引出爸爸温和的直接引语，一句悄悄挽救惊喜，瞬间化解了厨房里的挫败感。': (
        ('很干脆地', '很干脆的'),
    ),
    '再听后半句，看另一个灶头上的鸡肉粥如何同样化险为夷。': (
        ('灶头上的鸡肉粥如何', '灶头上的鸡肉粥，如何'),
    ),
    '两道菜都已经大功告成，接下来我们要考虑，第一段到底该怎么收尾，才能最自然顺畅地承接第二段。我们先来看一眼题目已经给出的第二段开头：这对双胞胎把早餐端上楼，叫醒了他们的妈妈。既然下段开头就已经把早餐端上楼了，那么第一段结尾，就必须把摆盘、上托前的准备动作交代得稳妥清楚！我们回看原文第一段第三句，姐弟俩最初的计划就是做法式吐司和鸡肉粥。此刻心愿终于成真！我们可以简洁利落地收尾：很快，他们把热气腾腾的早餐整整齐齐地摆上托盘，满怀期待地准备去叫醒妈妈。停在这里，既圆满兑现了最初做法式吐司和鸡肉粥的计划，又丝滑托起了第二段端上楼的动作。那第五句我们可以这样写：': (
        ('交代得稳妥清楚', '交代的稳妥清楚'),
    ),
}
_ASR_CACHE = {}


def _expected_voice_input(text):
    spoken = teaching_tones(text)
    for old, new in PER_CLIP_VOICE_INPUT.get(text, ()):
        spoken = spoken.replace(old, new)
    return spoken


CHAPTER_TITLES = {
    '原题剧情回顾': '原题剧情回顾（12 幕）',
    '第一段': '第一段 · 父亲相助，重做早餐',
    '第二段': '第二段 · 床边惊喜，爱意满屋',
    '收笔自查': '回到全篇核对',
}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    def _conv(o):
        return o.item() if hasattr(o, 'item') else str(o)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=_conv) + '\n', encoding='utf-8')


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
    return False


def _clip_ref_rms(samples, sr):
    hop = max(1, int(0.010 * sr))
    win = max(1, int(0.020 * sr))
    n = max(0, (len(samples) - win) // hop + 1)
    if n <= 0:
        return 0.05, -26.0
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    rms = np.sqrt(np.mean(samples[idx].astype(np.float64) ** 2, axis=1) + 1e-18)
    db = 20.0 * np.log10(rms + 1e-12)
    active = db[db > -55.0]
    ref_db = float(np.percentile(active, 90)) if len(active) else -26.0
    ref_rms = float(10.0 ** (ref_db / 20.0))
    return ref_rms, ref_db


def _max_valley_ms(samples, sr, t0, t1, ref_db, rel_db=-32.0):
    i0 = max(0, int(round(t0 * sr)))
    i1 = min(len(samples), int(round(t1 * sr)))
    if i1 - i0 < int(0.020 * sr):
        return 0
    seg = samples[i0:i1].astype(np.float64)
    hop = max(1, int(0.005 * sr))
    win = max(1, int(0.015 * sr))
    n = max(0, (len(seg) - win) // hop + 1)
    if n <= 0:
        return 0
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    db = 10.0 * np.log10(np.mean(seg[idx] ** 2, axis=1) + 1e-18)
    quiet = db < (ref_db + rel_db)
    best = cur = 0
    for q in quiet:
        if q:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 0
    return int(best * 5)


def _voiced_f0s(samples, sr, t0, t1):
    i0 = max(0, int(round(max(0.0, t0) * sr)))
    i1 = min(len(samples), int(round(t1 * sr)))
    win = int(0.030 * sr)
    hop = int(0.010 * sr)
    if i1 - i0 < win:
        return np.zeros(0, dtype=np.float64)
    seg = samples[i0:i1].astype(np.float64)
    lag_min = max(1, int(sr / 320))
    lag_max = min(win - 1, int(sr / 70))
    if lag_max <= lag_min:
        return np.zeros(0, dtype=np.float64)
    f0s = []
    for pos in range(0, len(seg) - win + 1, hop):
        fr = seg[pos:pos + win]
        if np.sqrt(np.mean(fr ** 2)) < 0.015:
            continue
        fr = fr - fr.mean()
        energy = float(np.dot(fr, fr))
        if energy <= 1e-12:
            continue
        ac = np.correlate(fr, fr, mode='full')[win - 1:] / energy
        sub = ac[lag_min:lag_max]
        pk_idx = int(np.argmax(sub))
        if sub[pk_idx] > 0.55:
            f0s.append(sr / float(lag_min + pk_idx))
    return np.asarray(f0s, dtype=np.float64)


def asr_verify_zh(samples, sr, expected_text):
    """Strictly verify via Whisper + acoustic metrics: zero dropped/clipped tails, zero split words, steady opening."""
    from pypinyin import lazy_pinyin, Style

    model, cc = _get_asr()
    audio_16k = resample_poly(samples.astype(np.float32), 2, 3) if sr == 24000 else samples.astype(np.float32)
    segs_iter, _ = model.transcribe(
        audio_16k, language='zh', beam_size=3, condition_on_previous_text=False, word_timestamps=True,
        initial_prompt='二零二一年新高考一卷二卷、读后续写、母亲节的惊喜早餐、珍娜、杰夫、双胞胎姐弟、法式吐司、鸡肉粥、平底锅、灶台一片狼藉、滚烫的炉头、冷水降温、绷带、蛋奶液、小火慢煎、酥脆金黄、托盘、惺忪的双眼、母亲节快乐、熠熠生辉、压轴、在此之前、第二段题目已经给出的开头、过去完成时、一般过去时、现在分词短语、过去分词短语、形容词短语、伴随状语、宾语从句、时间状语从句、无灵主语、部分倒装结构。',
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

    char_spans = []
    for seg in segs:
        for w in (seg.words or []):
            w_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(w.word))))
            if not w_zh:
                continue
            dur_c = max(0.01, (w.end - w.start) / len(w_zh))
            for idx_c, ch in enumerate(w_zh):
                char_spans.append((ch, w.start + idx_c * dur_c, w.start + (idx_c + 1) * dur_c))
    heard_str = ''.join(c for c, _, _ in char_spans)

    ref_rms, ref_db = _clip_ref_rms(samples, sr)

    ratio = SequenceMatcher(None, exp_py, heard_py, autojunk=False).ratio()
    min_ratio = 0.72 if len(exp_py) <= 7 else 0.78
    head_ok = any(_syllable_close(exp_py[0], hp) for hp in heard_py[:3])

    tail_last_ok = _syllable_close(exp_py[-1], heard_py[-1])
    if len(exp_py) >= 4 and len(heard_py) >= 2:
        tail_penult_ok = _syllable_close(exp_py[-2], heard_py[-2])
        tail_ok = tail_last_ok and tail_penult_ok
    else:
        tail_ok = tail_last_ok

    tail_info = {}
    tail_acoustic_ok = True
    if char_spans:
        lc_start, lc_end = float(char_spans[-1][1]), float(char_spans[-1][2])
        last_char_dur = round(lc_end - lc_start, 3)
        active_idx = np.flatnonzero(np.abs(samples) > 0.012)
        tail_active_span = round(float(active_idx[-1]) / sr - lc_start, 3) if len(active_idx) else 0.0
        i0 = max(0, int(lc_start * sr))
        i1 = min(len(samples), int((lc_start + 0.16) * sr))
        tail_slice = samples[i0:i1] if i1 > i0 else samples[-1:]
        tail_rms = float(np.sqrt(np.mean(tail_slice.astype(np.float64) ** 2) + 1e-18))
        tail_rel_db = round(float(20.0 * np.log10((tail_rms + 1e-12) / (ref_rms + 1e-12))), 1)
        stripped_exp = expected_text.rstrip('。！？。”’')
        ultra_chu = stripped_exp.endswith('清清楚楚')
        strict_tail = any(stripped_exp.endswith(suf) for suf in ('试一试', '拼完整', '过去完成时', '一般过去时', '伴随状语', '部分倒装', '余韵悠长'))
        neutral_tail = bool(stripped_exp) and (stripped_exp[-1] in '么吧了的呢啊着')
        if ultra_chu:
            min_lcd, min_span, min_db = 0.17, 0.22, -14.5
        elif strict_tail:
            min_lcd, min_span, min_db = 0.13, 0.16, -20.5
        elif neutral_tail:
            min_lcd, min_span, min_db = 0.055, 0.11, -23.0
        else:
            min_lcd, min_span, min_db = 0.10, 0.12, -23.0
        tail_acoustic_ok = bool((last_char_dur >= min_lcd) and (tail_active_span >= min_span) and (tail_rel_db >= min_db))
        tail_info = {
            'last_char_dur': last_char_dur,
            'tail_active_span': tail_active_span,
            'tail_rel_db': tail_rel_db,
            'strict': strict_tail or ultra_chu,
        }
        if tail_acoustic_ok and ultra_chu:
            t0_tail = max(0.0, len(samples) / sr - 1.35)
            sl_tail = samples[int(t0_tail * sr):].astype(np.float32)
            sl_16k = resample_poly(sl_tail, 2, 3) if sr == 24000 else sl_tail
            t_segs, _ = model.transcribe(sl_16k, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
            t_zh = ''.join(re.findall(r'[\u3400-\u9fff]', cc.convert(''.join(sg.text for sg in t_segs))))
            t_py = [p.lower() for p in lazy_pinyin(t_zh, style=Style.NORMAL)]
            tail_info['unbiased_tail_zh'] = t_zh
            tail_info['unbiased_tail_py'] = t_py
            if not (len(t_py) >= 2 and t_py[-1] == 'chu' and t_py[-2] == 'chu'):
                tail_acoustic_ok = False

    cadence_ok = True
    cadence_info = {}

    def check_span(label, pattern, max_gap_lim, max_val_lim, dur_bounds=None):
        nonlocal cadence_ok
        m = re.search(pattern, heard_str)
        if not m:
            cadence_ok = False
            cadence_info[label] = 'NOT_MATCHED'
            return None
        s_i, e_i = m.start(), m.end()
        gaps = [round(char_spans[k + 1][1] - char_spans[k][2], 3) for k in range(s_i, e_i - 1)]
        mg = max(gaps) if gaps else 0.0
        dur = round(char_spans[e_i - 1][2] - char_spans[s_i][1], 3)
        val_ms = _max_valley_ms(samples, sr, char_spans[s_i][1] + 0.03, char_spans[e_i - 1][2] - 0.03, ref_db, -32.0)
        cadence_info[label] = {'max_gap': mg, 'valley_ms': val_ms, 'dur': dur}
        if mg > max_gap_lim or val_ms > max_val_lim:
            cadence_ok = False
        if dur_bounds and not (dur_bounds[0] <= dur <= dur_bounds[1]):
            cadence_ok = False
        return s_i, e_i

    if '读后续写' in expected_text:
        res = check_span('读后续写', r'读后续写', 0.04, 55, (0.48, 1.15))
        if res is not None:
            s_i, e_i = res
            t_start, t_end = char_spans[s_i][1], char_spans[e_i - 1][2]
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.2, t_start))
            dh_f0 = _voiced_f0s(samples, sr, t_start, t_end)
            if len(base_f0) >= 5 and len(dh_f0) >= 5:
                med_r = round(float(np.median(dh_f0) / np.median(base_f0)), 3)
                p90_r = round(float(np.percentile(dh_f0, 90) / np.median(base_f0)), 3)
                cadence_info['读后续写']['f0_med_ratio'] = med_r
                cadence_info['读后续写']['f0_p90_ratio'] = p90_r
                if med_r > 1.12 or p90_r > 1.24:
                    cadence_ok = False
        if '我们来看' in expected_text:
            res_k = check_span('我们来看', r'我们来看', 0.04, 65, (0.42, 1.25))
            if res_k is not None:
                _, ke_i = res_k
                kan_dur = round(char_spans[ke_i - 1][2] - char_spans[ke_i - 1][1], 3)
                cadence_info['我们来看']['kan_dur'] = kan_dur
                if not (0.10 <= kan_dur <= 0.38):
                    cadence_ok = False
                sl_k = audio_16k[:min(len(audio_16k), int((char_spans[ke_i - 1][2] + 0.35) * 16000))]
                k_segs, _ = model.transcribe(sl_k, language='zh', beam_size=3, condition_on_previous_text=False, initial_prompt='')
                k_zh = ''.join(re.findall(r'[\u3400-\u9fff]', _digits_to_zh(cc.convert(''.join(s.text for s in k_segs)))))
                k_py = [_norm_py(p) for p in lazy_pinyin(k_zh, style=Style.NORMAL)]
                cadence_info['我们来看']['unbiased_zh'] = k_zh
                cadence_info['我们来看']['unbiased_py'] = k_py
                if not any(k_py[i] == 'lai' and k_py[i + 1] == 'kan' for i in range(len(k_py) - 1)):
                    cadence_ok = False

    if '在此之前' in expected_text:
        res = check_span('在此之前', r'在此之前', 0.04, 60, (0.42, 1.25))
        if res is not None:
            _, e_i = res
            q_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['在此之前']['qian_dur'] = q_dur
            if q_dur > 0.36:
                cadence_ok = False

    if '现在分词短语' in expected_text:
        res = check_span('现在分词短语', r'现在分[词次此]短[语与雨]', 0.05, 85, (0.70, 1.90))
        if res is not None:
            _, e_i = res
            y_dur = round(char_spans[e_i - 1][2] - char_spans[e_i - 1][1], 3)
            cadence_info['现在分词短语']['yu_dur'] = y_dur
            if y_dur > 0.36:
                cadence_ok = False

    if '才能最自然顺畅地承接第二段' in expected_text:
        res_cj = check_span('承接第二段', r'承接第二段', 0.04, 75, (0.55, 1.45))
        check_span('顺畅地承接第二段', r'顺畅[地的]承接第二段', 0.05, 80, (0.90, 2.30))
        if res_cj is not None and res_cj[1] < len(char_spans):
            after_gap = round(char_spans[res_cj[1]][1] - char_spans[res_cj[1] - 1][2], 3)
            cadence_info['承接第二段']['after_gap'] = after_gap
            if after_gap < 0.12:
                cadence_ok = False

    if '部分倒装结构' in expected_text:
        check_span('部分倒装结构', r'部分[倒道到导盗岛][装庄状撞]结构', 0.04, 65, (0.68, 1.70))

    if '一般过去时。这样落笔' in expected_text:
        res_g = check_span('一般过去时', r'一般过去[时是十]', 0.05, 75, (0.55, 1.60))
        res_z = check_span('这样落笔', r'这样[落洛乐][笔比必]', 0.04, 55, (0.58, 1.30))
        if res_g is not None and res_z is not None:
            pause_gap = round(char_spans[res_z[0]][1] - char_spans[res_g[1] - 1][2], 3)
            pause_val = _max_valley_ms(samples, sr, char_spans[res_g[1] - 1][2], char_spans[res_z[0]][1], ref_db, -30.0)
            cadence_info['这样落笔']['pause_before_gap'] = pause_gap
            cadence_info['这样落笔']['pause_before_valley_ms'] = pause_val
            if pause_gap < 0.34 or pause_val < 200:
                cadence_ok = False
            base_z = _voiced_f0s(samples, sr, max(0.0, char_spans[res_z[0]][1] - 6.0), char_spans[res_z[0]][1])
            z_f0 = _voiced_f0s(samples, sr, char_spans[res_z[0]][1], char_spans[res_z[1] - 1][2])
            if len(base_z) >= 6 and len(z_f0) >= 5:
                z_med_r = round(float(np.median(z_f0) / np.median(base_z)), 3)
                cadence_info['这样落笔']['f0_med_ratio'] = z_med_r
                if z_med_r > 1.15:
                    cadence_ok = False

    if '烫伤小手' in expected_text:
        res_xs = check_span('烫伤小手', r'[烫汤糖][伤商上]小手', 0.05, 70, (0.48, 1.35))
        if res_xs is not None:
            s_i, e_i = res_xs
            base_xs = _voiced_f0s(samples, sr, max(0.0, char_spans[s_i][1] - 6.0), char_spans[s_i][1])
            xs_f0 = _voiced_f0s(samples, sr, char_spans[s_i][1], char_spans[e_i - 1][2])
            if len(base_xs) >= 6 and len(xs_f0) >= 5:
                xs_med_r = round(float(np.median(xs_f0) / np.median(base_xs)), 3)
                xs_p90_r = round(float(np.percentile(xs_f0, 90) / np.median(base_xs)), 3)
                cadence_info['烫伤小手']['f0_med_ratio'] = xs_med_r
                cadence_info['烫伤小手']['f0_p90_ratio'] = xs_p90_r
                if xs_med_r > 1.13 or xs_p90_r > 1.24:
                    cadence_ok = False

    if '粥锅溢出' in expected_text:
        check_span('粥锅溢出', r'[粥周舟][锅过国][溢义意议艺][出初处]', 0.04, 55, (0.48, 1.25))

    if '熠熠生辉' in expected_text:
        check_span('熠熠生辉', r'[熠翼意义艺抑亿一易异][熠翼意义艺抑亿一易异][生深升声][辉灰回汇晦挥]', 0.05, 80, (0.45, 1.40))

    if '余韵悠长' in expected_text:
        res = check_span('余韵悠长', r'[余于予鱼愚][韵运晕映][悠优幽忧][长常]', 0.04, 70, (0.55, 1.55))
        if res is not None:
            s_i, e_i = res
            base_f0 = _voiced_f0s(samples, sr, 0.0, max(0.3, char_spans[s_i][1]))
            end_f0 = _voiced_f0s(samples, sr, char_spans[s_i][1], char_spans[e_i - 1][2])
            if len(base_f0) >= 6 and len(end_f0) >= 5:
                er = round(float(np.median(end_f0) / np.median(base_f0)), 3)
                cadence_info['余韵悠长']['end_f0_ratio'] = er
                if er > 1.10:
                    cadence_ok = False

    len_ok = len(heard_py) >= max(1, int(len(exp_py) * 0.80))
    ok = (ratio >= min_ratio) and head_ok and tail_ok and tail_acoustic_ok and len_ok and cadence_ok
    return ok, {
        'heard': heard_zh,
        'ratio': round(ratio, 3),
        'head_ok': head_ok,
        'tail_ok': tail_ok,
        'tail_acoustic_ok': tail_acoustic_ok,
        'tail': tail_info,
        'len_ok': len_ok,
        'cadence_ok': cadence_ok,
        'cadence': cadence_info,
        'exp_tail': exp_zh[-2:],
        'heard_tail': heard_zh[-3:],
    }


def download_archived(target):
    """Download any reusable recordings from previous runs (including shared closing lines from Ep 1 & Ep 7)."""
    target.mkdir(parents=True, exist_ok=True)
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        return

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))

    pinned = {}
    pinned[48239070460] = 'snow-final-'
    pinned[48858107644] = 'small-steps-'
    try:
        runs = api('workflows/gaokao-mothers-day-breakfast-final.yml/runs?per_page=20')
        for item in sorted(runs.get('workflow_runs', []), key=lambda r: r['id']):
            if item.get('conclusion') in ('success', 'failure', 'cancelled'):
                pinned[item['id']] = 'mothers-day-breakfast-'
    except Exception as exc:
        print('No prior mothers-day-breakfast runs yet:', exc, flush=True)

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
            if text in STEADY_BARITONE_CLIPS and metadata.get('opening_ref') != 'take1-steady-a':
                continue
            if text in FORCE_RERECORD_SEEDS and metadata.get('rerecord_rev') != FORCE_RERECORD_SEEDS[text][1]:
                continue
            expected_spoken = _expected_voice_input(text)
            recorded_spoken = metadata.get('synthesis_input') or metadata.get('spoken') or text
            if recorded_spoken != expected_spoken:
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
            opening_ref=metadata.get('opening_ref'),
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
    import time

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    settings = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    cfg = read(TEACHER)
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / Path(cfg['source']).name
        subprocess.run(['curl', '-fsSL', '--retry', '5', '-o', str(file), cfg['source_url']], check=True)
        ref_audio = ref.build_ref(ref.decode(file), cfg['spans'])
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
    ref_f0_vals = _voiced_f0s(ref_audio, ref.SR, 0.0, len(ref_audio) / ref.SR)
    ref_f0_med = float(np.median(ref_f0_vals)) if len(ref_f0_vals) >= 8 else 135.0
    print(f'Reference male teacher F0 median: {ref_f0_med:.1f} Hz', flush=True)

    opening_prompt = None
    if STEADY_OPENING_REF.is_file():
        op_audio, op_sr = sf.read(STEADY_OPENING_REF, dtype='float32')
        assert op_sr == RATE and op_audio.ndim == 1, (op_sr, op_audio.shape)
        opening_prompt = model.create_voice_clone_prompt(ref_audio=(op_audio, RATE), ref_text=STEADY_OPENING_TEXT)
        print(f'Loaded steady baritone anchor: {STEADY_OPENING_REF.name} ({len(op_audio)/RATE:.2f}s)', flush=True)

    prof = profile('zh')

    for t in texts:
        k = clipkey('zh', t)
        wav = output / (k + '.wav')
        meta = wav.with_suffix('.json')
        units = len(re.findall(r'[\u3400-\u9fff]', t))
        voice_input = _expected_voice_input(t)
        is_steady = t in STEADY_BARITONE_CLIPS
        is_natural_expr = t in NATURAL_EXPRESSIVE_CLIPS
        use_prompt = opening_prompt if (is_steady and opening_prompt is not None) else prompt
        max_attempts = 16 if is_natural_expr else 12
        expr_candidates = []
        last_reason = ''
        for attempt in range(max_attempts):
            base_seed = FORCE_RERECORD_SEEDS[t][0] if t in FORCE_RERECORD_SEEDS else (10101 if t.startswith('今天我们来看') else (int(k[:6], 16) + 63631))
            torch.manual_seed(base_seed + attempt * 997)
            with torch.inference_mode():
                audio, sr = model.generate_voice_clone(
                    text=voice_input, language='Chinese', voice_clone_prompt=use_prompt,
                    max_new_tokens=min(2400, 200 + 8 * len(t)),
                )
            raw_x = np.asarray(audio[0], dtype=np.float32)
            if sr != RATE or not np.isfinite(raw_x).all() or not raw_x.size or abs(raw_x).max() < .012:
                last_reason = 'invalid_pcm'
                continue
            raw_active = np.flatnonzero(abs(raw_x) > .015)
            x, removed = clean_teacher_audio(raw_x, sr)
            clean_active = np.flatnonzero(abs(x) > .015)
            if len(raw_active) and len(clean_active) and (raw_active[-1] - clean_active[-1]) / sr > 0.055:
                last_reason = f'tail_clipped_by_debreath={(raw_active[-1] - clean_active[-1]) / sr:.3f}s'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            active = np.flatnonzero(abs(x) > .0025)
            if len(active) == 0:
                last_reason = 'silent'
                continue
            x = x[max(0, active[0] - int(.045 * sr)):min(len(x), active[-1] + int(.240 * sr))].copy()
            dur_s = len(x) / sr
            if not max(.15, units * .09) < dur_s < 3.4 + units * .85:
                last_reason = f'duration={dur_s:.2f}'
                continue
            min_expr_dur = max(3.60, units * 0.145)
            if is_natural_expr and dur_s < min_expr_dur:
                last_reason = f'too_rushed_unemotional(dur={dur_s:.2f}s<{min_expr_dur:.2f}s)'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                continue
            ramp = min(200, len(x) // 2)
            x[:ramp] *= np.linspace(0, 1, ramp)
            x[-ramp:] *= np.linspace(1, 0, ramp)
            x *= min(.87 / max(abs(x)), .098 / max(.002, np.sqrt(np.mean(x ** 2))))
            if audit_teacher_audio(x, sr) or audit_teacher_audio(np.clip(x * 1.6, -1.0, 1.0), sr):
                last_reason = 'breath'
                continue
            # EP 11 v5 HEARTFELT GOLDEN-MIDDLE ANTI-FALSETTO + ANTI-ROBOTIC WINDOW
            h_med = 0.0
            half_f0 = []
            clip_f0 = _voiced_f0s(x, sr, 0.0, dur_s)
            if len(clip_f0) >= 8:
                f0_med = float(np.median(clip_f0))
                f0_p10 = float(np.percentile(clip_f0, 10))
                f0_p25 = float(np.percentile(clip_f0, 25))
                f0_p75 = float(np.percentile(clip_f0, 75))
                f0_p90 = float(np.percentile(clip_f0, 90))
                if is_natural_expr:
                    f0_span = f0_p90 - f0_p10
                    f0_iqr = f0_p75 - f0_p25
                    if f0_med > 164.0 or f0_p90 > 212.0:
                        last_reason = f'high_pitch_falsetto(med={f0_med:.1f}Hz,p90={f0_p90:.1f}Hz,ref={ref_f0_med:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if f0_med < 112.0 or f0_span < 45.0 or f0_iqr < 20.0:
                        last_reason = f'flat_robotic_monotone(med={f0_med:.1f}Hz,span={f0_span:.1f}Hz,iqr={f0_iqr:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    half_f0 = _voiced_f0s(x, sr, dur_s * 0.42, dur_s)
                    if len(half_f0) >= 6:
                        h_med = float(np.median(half_f0))
                        h_p90 = float(np.percentile(half_f0, 90))
                        if h_med > 168.0 or h_p90 > 216.0:
                            last_reason = f'second_half_falsetto(med={h_med:.1f}Hz,p90={h_p90:.1f}Hz)'
                            print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                            continue
                else:
                    max_med = 152.0 if is_steady else 162.0
                    max_p90 = 192.0 if is_steady else 208.0
                    if f0_med > max_med or f0_p90 > max_p90:
                        last_reason = f'high_pitch_falsetto(med={f0_med:.1f}Hz>{max_med:.1f},p90={f0_p90:.1f}Hz>{max_p90:.1f},ref={ref_f0_med:.1f}Hz)'
                        print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                        continue
                    if is_steady:
                        half_f0 = _voiced_f0s(x, sr, dur_s * 0.42, dur_s)
                        if len(half_f0) >= 6:
                            h_med = float(np.median(half_f0))
                            h_p90 = float(np.percentile(half_f0, 90))
                            if h_med > 155.0 or h_p90 > 196.0:
                                last_reason = f'second_half_falsetto(med={h_med:.1f}Hz,p90={h_p90:.1f}Hz,ref={ref_f0_med:.1f}Hz)'
                                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {last_reason}', flush=True)
                                continue
            ok, detail = asr_verify_zh(x, sr, t)
            if not ok:
                last_reason = f'asr_fail={detail}'
                print(f'  [RETRY {attempt+1}/{max_attempts}] {t[:28]} -> {detail}', flush=True)
                continue
            if is_natural_expr:
                target_dur = max(4.1, units * 0.172)
                cand_seed = base_seed + attempt * 997
                h_score = abs(dur_s - target_dur) * 6.0 + (abs(h_med - 140.0) * 0.25 if len(half_f0) >= 6 else 0.0)
                expr_candidates.append((h_score, cand_seed, x.copy(), len(removed), detail, dur_s))
                print(f'  [EXPR CAND {len(expr_candidates)}/3 seed={cand_seed} dur={dur_s:.2f}s h2={h_med:.1f}Hz score={h_score:.2f}]', flush=True)
                if len(expr_candidates) < 3 and attempt < max_attempts - 1:
                    continue
                expr_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = expr_candidates[0]
                removed = [None] * best_removed
                print(f'  [PICKED BEST EXPR CAND seed={best_seed} dur={dur_s:.2f}s out of {len(expr_candidates)}]', flush=True)
            sf.write(wav, x, sr, subtype='PCM_16')
            save(meta, dict(
                text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                seconds=len(x) / sr, removed_breaths=len(removed),
                cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                synthesis_input=voice_input,
                rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                opening_ref='take1-steady-a' if (is_steady and opening_prompt is not None) else None,
            ))
            print(f'[ZH OK attempt={attempt+1} breaths={len(removed)}] {k} {t} | spoken={voice_input} -> {detail}', flush=True)
            gc.collect()
            break
        else:
            if is_natural_expr and expr_candidates:
                expr_candidates.sort(key=lambda item: item[0])
                _, best_seed, x, best_removed, detail, dur_s = expr_candidates[0]
                sf.write(wav, x, sr, subtype='PCM_16')
                save(meta, dict(
                    text=t, spoken=voice_input, pronunciation_targets=pronunciation_targets(t),
                    lang='zh', speaker='原讲解男声', profile=prof, sha256=sha(wav),
                    seconds=len(x) / sr, removed_breaths=best_removed,
                    cleaning='locked-mandarin-1', asr_verified=ASR_TAG, asr_detail=detail,
                    synthesis_input=voice_input,
                    rerecord_rev=FORCE_RERECORD_SEEDS[t][1] if t in FORCE_RERECORD_SEEDS else None,
                    opening_ref=None,
                ))
                print(f'[ZH OK fallback best expr cand seed={best_seed} dur={dur_s:.2f}s] {k} {t}', flush=True)
                gc.collect()
            else:
                raise ValueError(f'zh recording failed after {max_attempts} ASR-checked attempts ({last_reason}): {t}')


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
    doc.add_heading('母亲节的惊喜早餐 · 同步逐字稿（2021 新高考Ⅰ/Ⅱ卷）', level=0)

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


def audit_audio(work):
    """Fail-fast check on master.m4a BEFORE 4K encoding to catch any post-AAC breath."""
    cues = read(work / 'timeline.json')
    m4a = work / 'master.m4a'
    decoded = subprocess.check_output(
        ['ffmpeg', '-v', 'error', '-xerror', '-i', str(m4a), '-vn', '-ar', '24000', '-ac', '1', '-f', 's16le', '-']
    )
    y = np.frombuffer(decoded, dtype='<i2').astype(np.float32) / 32768
    bad = []
    for c in cues:
        for tr in c['turns']:
            if tr['lang'] != 'zh':
                continue
            begin, end = [round((c['first'] / 24 + tr[key]) * 24000) for key in ('at', 'end')]
            flags = audit_teacher_audio(y[begin:end], 24000)
            if flags:
                bad.append(f"at {begin / 24000:.2f}s: {flags} | {tr['text']}")
    if bad:
        raise ValueError('Pre-render master.m4a breath(s) detected:\n' + '\n'.join(bad))
    print('PRE_RENDER_AUDIO_AUDIT_OK (0 breaths across master.m4a)', flush=True)


def verify(work, clips=None):
    clips = clips or work.parent / 'clips'
    edition()
    mp4 = work / '01-mothers-day-breakfast-full.mp4'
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
            expected_spoken = _expected_voice_input(tr['text'])
            actual_spoken = m.get('synthesis_input') or m.get('spoken') or tr['text']
            if expected_spoken != tr['text'] and actual_spoken != expected_spoken:
                raise ValueError(f"Clip missing tone correction: {tr['text']} | got={actual_spoken} want={expected_spoken}")
            checks += 1

    assert checks and [c['num'] for c in cues if c['kind'] == 'example'] == list(range(1, 12))
    docx_path = work / '03-mothers-day-breakfast-transcript.docx'
    export_docx(work / 'timeline.json', docx_path)

    recap_frames = sum(c['frames'] for c in cues if c['kind'] == 'recap')
    report = dict(
        id='x22',
        title='母亲节的惊喜早餐',
        paper='2021年 新高考Ⅰ/Ⅱ卷',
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
        series_edition='mothers-day-breakfast-v2-4k-gold',
    )
    save(work / 'video-checked.json', report)
    print('VIDEO_CHECKED_SUMMARY=' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'prepare', 'record', 'audit-audio', 'verify'])
    parser.add_argument('files', type=Path, nargs='+')
    parser.add_argument('--allow-missing', action='store_true')
    parser.add_argument('--missing-en', type=Path, default=None)
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare(args.files[0], args.files[1], allow_missing=args.allow_missing)
    elif args.action == 'record':
        record(args.files[0], args.files[1], missing_en_file=args.missing_en)
    else:
        {'download': download_archived, 'audit-audio': audit_audio, 'verify': verify}[args.action](*args.files)
