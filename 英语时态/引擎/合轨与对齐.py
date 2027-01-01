"""Audio track mixer, Whisper-small animation timestamp aligner, and 3-pass caption sanity checker
for the English 16-Tenses 4K Animated Timeline Series."""
import argparse
from difflib import SequenceMatcher
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import wave

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

ENGINE_DIR = Path(__file__).resolve().parent
ROOT = ENGINE_DIR.parents[1]
sys.path.insert(0, str(ROOT / '高考续写/动画微课/雪夜被困/自然配音'))
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
sys.path.insert(0, str(ENGINE_DIR))

from 字幕切分 import subtitles
from aiden_profile import IDENTITY
from 讲课变调 import take_text

REFERENCE = ROOT / '高考语法填空/tts/音色/用户本人_2.json'
VERSION = 'teacher-m-aiden-1'
HZ = 48000
FPS = 24


def language(text):
    if re.search(r'[A-Za-z]', text):
        if re.search(r'[\u3400-\u9fff]', text):
            raise ValueError('Separate the two speakers (do not mix EN & ZH in one turn): ' + text)
        return 'en'
    return 'zh'


def clip_id(text):
    return hashlib.sha256((VERSION + '\n' + take_text(text)).encode()).hexdigest()[:20]


def load_course(course_json: Path):
    data = json.loads(course_json.read_text(encoding='utf-8'))
    return data


def collect_sentences(course_json: Path):
    data = load_course(course_json)
    unique = {}
    for scene in data['scenes']:
        for turn in scene['script']:
            if isinstance(turn, str):
                unique[turn] = language(turn)
    return unique


def recording_path(directory: Path, text: str) -> Path:
    return directory / (clip_id(text) + '.wav')


def load_clips(course_json: Path, directory: Path):
    speakers = {
        'en': ('Aiden', IDENTITY),
        'zh': ('原讲解男声', hashlib.sha256(REFERENCE.read_bytes()).hexdigest()),
    }
    clips = {}
    for text, lang in collect_sentences(course_json).items():
        path = recording_path(directory, text)
        meta = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
        assert (meta['speaker'], meta['profile']) == speakers[lang] and meta['text'] == text and meta['lang'] == lang
        assert meta['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
        samples, rate = sf.read(path, dtype='float32')
        assert rate == 24000 and samples.ndim == 1
        active = np.flatnonzero(abs(samples) > 0.0025)
        samples = samples[max(0, active[0] - 1100):min(len(samples), active[-1] + 5800)].copy()
        n = len(samples) // 480
        levels = np.sqrt(np.mean(samples[:n * 480].reshape(n, 480) ** 2, axis=1))
        levels = levels[levels > max(0.006, levels.max() * 0.10)]
        samples *= min(0.95 / max(abs(samples)), 0.12 / np.sqrt(np.mean(levels ** 2)))
        ramp = min(200, len(samples) // 2)
        samples[:ramp] *= np.linspace(0, 1, ramp)
        samples[-ramp:] *= np.linspace(1, 0, ramp)
        clips[text] = np.clip(np.rint(resample_poly(samples, 2, 1) * 32767), -32768, 32767).astype('<i2')
    return clips


def mix(course_json: Path, clips_dir: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    data = load_course(course_json)
    clips = load_clips(course_json, clips_dir)
    scenes = data['scenes']
    cues = []
    first = 0

    with wave.open(str(out / 'voice.wav'), 'wb') as wav:
        wav.setparams((1, 2, HZ, 0, 'NONE', 'not compressed'))
        for idx, sc in enumerate(scenes):
            cue = {k: v for k, v in sc.items() if k != 'script'}
            elapsed = 0
            caps = []
            turns = []
            parts = sc['script']
            en_meanings = sc.get('enMeanings', {})

            def silence(seconds):
                nonlocal elapsed
                length = round(seconds * HZ)
                wav.writeframesraw(bytes(length * 2))
                elapsed += length

            if idx == 0:
                silence(0.45)

            for i, text in enumerate(parts):
                if isinstance(text, (int, float)):
                    silence(text)
                    continue
                y = clips[text]
                en = language(text) == 'en'
                turns.append(dict(lang=language(text), text=text, at=elapsed / HZ, end=(elapsed + len(y)) / HZ))
                if en:
                    cap = {'at': round(elapsed / HZ, 4), 'text': text}
                    if text in en_meanings:
                        cap['meaning'] = en_meanings[text]
                    caps.append(cap)
                else:
                    for offset, line in subtitles(text, y.astype(np.float32) / 32768, HZ):
                        caps.append({'at': round(elapsed / HZ + offset, 4), 'text': line})
                wav.writeframesraw(y.tobytes())
                elapsed += len(y)
                if i + 1 < len(parts) and isinstance(parts[i + 1], str):
                    gap = 0.28 if (en or language(parts[i + 1]) == 'en') else 0.36
                    silence(gap)

            silence(0.38)
            frames = (elapsed + 1999) // 2000
            wav.writeframesraw(bytes(2 * (frames * 2000 - elapsed)))
            if idx == len(scenes) - 1:
                cue['silentHoldFrames'] = FPS * 2
                wav.writeframesraw(bytes(2 * HZ * 2))
                frames += cue['silentHoldFrames']
            cue.update(first=first, frames=frames, captions=caps, turns=turns)
            cues.append(cue)
            first += frames

    out_bundle = {'meta': data['meta'], 'cues': cues}
    (out / 'timeline.json').write_text(json.dumps(out_bundle, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Mixed {len(cues)} scenes, {first} frames ({round(first / FPS, 2)}s)', flush=True)


def align(course_json: Path, clips_dir: Path, timeline_path: Path):
    """Align every subtitle boundary + every scene anchor (cardAnchors, trackAnchors, cellAnchors,
    drillAnchors, timelineItem anchors) via faster-whisper small + 3-pass speech-rate sanity repair."""
    from faster_whisper import WhisperModel
    from opencc import OpenCC

    bundle = json.loads(timeline_path.read_text(encoding='utf-8'))
    cues = bundle['cues']
    prompt_hint = bundle['meta'].get(
        'whisperPrompt',
        '英语语法、十六大时态、动态时间轴、一般现在时、现在进行时、现在完成时、现在完成进行时、'
        '一般过去时、过去进行时、过去完成时、过去完成进行时、一般将来时、将来进行时、将来完成时、将来完成进行时、'
        '一般过去将来时、过去将来进行时、过去将来完成时、过去将来完成进行时、过去的过去、立足点、时间坐标、动作状态、助动词、动词原形、现在分词、过去分词。'
    )
    model = WhisperModel(os.getenv('TENSE_ZH_RECOGNIZER', 'small'), device='cpu', compute_type='int8', cpu_threads=3)
    cc = OpenCC('t2s')

    def strip(s):
        return ''.join(re.findall(r'[\u3400-\u9fff0-9]', cc.convert(s)))

    align_cache = {}

    def align_turn(text, wav_path):
        if text in align_cache:
            return align_cache[text]
        target = strip(text)
        wav, sr = sf.read(wav_path, dtype='float32')
        active = np.flatnonzero(abs(wav) > 0.0025)
        wav = wav[max(0, active[0] - 1100):min(len(wav), active[-1] + 5800)]
        results, _ = model.transcribe(
            resample_poly(wav, 2, 3), language='zh',
            condition_on_previous_text=False, beam_size=3, word_timestamps=True,
            initial_prompt=prompt_hint,
        )
        heard, times, end_times = [], [], []
        for seg in results:
            for w in seg.words:
                chars = strip(w.word)
                for k, ch in enumerate(chars):
                    heard.append(ch)
                    times.append(w.start + (w.end - w.start) * k / max(len(chars), 1))
                    end_times.append(w.start + (w.end - w.start) * (k + 1) / max(len(chars), 1))
        assert times, f'No timestamps from Whisper for {text[:30]}'
        lookup, end_lookup = {}, {}
        for i, j, n in SequenceMatcher(None, target, ''.join(heard), autojunk=False).get_matching_blocks():
            for k in range(n):
                lookup[i + k] = times[j + k]
                end_lookup[i + k] = end_times[j + k]
        res = (target, lookup, len(wav) / sr, end_lookup)
        align_cache[text] = res
        return res

    def interp_map(mp, pos, dur, total_len):
        if not mp:
            return dur * pos / max(total_len, 1)
        keys = sorted(mp)
        return float(np.interp(pos, keys, [mp[k] for k in keys]))

    def locate_anchor_in_scene(cue, anchor_str):
        """Find the exact scene-local timestamp (seconds) where anchor_str is spoken across all ZH/EN turns."""
        if not anchor_str:
            return None
        # Check exact English turn match first!
        for tr in cue['turns']:
            if tr['lang'] == 'en' and (anchor_str.lower() in tr['text'].lower()):
                return round(max(0.05, float(tr['at']) - 0.12), 3)
        needle = strip(anchor_str)
        if not needle:
            return None
        for tr in cue['turns']:
            if tr['lang'] != 'zh':
                continue
            target, lookup, dur, _ = align_turn(tr['text'], recording_path(clips_dir, tr['text']))
            pos = target.find(needle)
            if pos >= 0:
                local_t = interp_map(lookup, pos, dur, len(target))
                return round(float(tr['at']) + max(0.05, local_t - 0.12), 3)
        return None

    # 1. Resolve all animation anchors cleanly
    for c in cues:
        dur_tot = c['frames'] / FPS
        if c.get('cardAnchors'):
            c['cardTimes'] = [
                locate_anchor_in_scene(c, a) if a else 0.5
                for a in c['cardAnchors']
            ]
        if c.get('trackAnchors'):
            c['trackTimes'] = [
                locate_anchor_in_scene(c, a) if a else 0.3
                for a in c['trackAnchors']
            ]
        if c.get('colAnchors'):
            c['colTimes'] = [
                locate_anchor_in_scene(c, a) if a else 0.5
                for a in c['colAnchors']
            ]
        if c.get('cellAnchors'):
            c['cellTimes'] = [
                locate_anchor_in_scene(c, a) if a else 0.2
                for a in c['cellAnchors']
            ]
        if c.get('exampleAnchors'):
            c['exampleTimes'] = [
                locate_anchor_in_scene(c, a) if a else 0.8
                for a in c['exampleAnchors']
            ]
        if c.get('drillAnchors'):
            dts = []
            for da in c['drillAnchors']:
                qt = locate_anchor_in_scene(c, da.get('q')) or 0.4
                at = locate_anchor_in_scene(c, da.get('a')) or min(dur_tot - 1.0, qt + 3.0)
                dts.append({'qAt': qt, 'aAt': max(qt + 0.5, at)})
            c['drillTimes'] = dts
        # Resolve per-item anchors inside top-level and nested timelines (tracks/cells/drills)!
        tl_objs = [c['timeline']] if c.get('timeline') else []
        for subkey in ('tracks', 'cells', 'drills'):
            for sub in c.get(subkey) or []:
                if sub.get('timeline'):
                    tl_objs.append(sub['timeline'])
        for tl_obj in tl_objs:
            for it in tl_obj.get('items', []):
                if it.get('anchor'):
                    tv = locate_anchor_in_scene(c, it['anchor'])
                    if tv is not None:
                        it['at'] = tv
                if it.get('hitAnchor'):
                    tv = locate_anchor_in_scene(c, it['hitAnchor'])
                    if tv is not None:
                        it['hitAt'] = tv

    # 2. Whisper-sync all Chinese subtitle boundaries + 3-pass speech-rate sanity repair
    synced_turns, synced_bounds = 0, 0
    for c in cues:
        caps = c.get('captions') or []
        for turn in c.get('turns') or []:
            if turn.get('lang') != 'zh':
                continue
            t_at, t_end = float(turn['at']), float(turn['end'])
            idxs = [i for i, cp in enumerate(caps)
                    if not cp.get('meaning') and (t_at - 0.06) <= float(cp['at']) < (t_end - 0.05)]
            if len(idxs) < 2:
                continue
            target, lookup, dur, end_lookup = align_turn(turn['text'], recording_path(clips_dir, turn['text']))
            if not target or not lookup:
                continue
            cursor, starts = 0, []
            for ix in idxs:
                clean = strip(caps[ix]['text'])
                if not clean:
                    starts.append(cursor)
                    continue
                pos = target.find(clean, cursor)
                if pos < 0:
                    pos = target.find(clean[:min(6, len(clean))], cursor)
                if pos < 0:
                    pos = cursor
                starts.append(pos)
                cursor = min(len(target), pos + len(clean))
            synced_turns += 1
            for k in range(1, len(idxs)):
                ix, prev_ix, begin = idxs[k], idxs[k - 1], starts[k]
                t_cur = interp_map(lookup, begin, dur, len(target))
                t_prev_end = interp_map(end_lookup, max(0, begin - 1), dur, len(target))
                new_at = t_at + max(t_prev_end + 0.05, t_cur - 0.02)
                new_at = max(float(caps[prev_ix]['at']) + 0.30, min(t_end - 0.18 * (len(idxs) - k), new_at))
                caps[ix]['at'] = round(new_at, 4)
                synced_bounds += 1
            zh_lens = [max(1, len(re.findall(r'[\u3400-\u9fff0-9]', caps[ix]['text']))) for ix in idxs]
            for _ in range(3):
                repaired = False
                for k in range(len(idxs)):
                    ix = idxs[k]
                    cs = float(caps[ix]['at'])
                    ce = float(caps[idxs[k + 1]]['at']) if k + 1 < len(idxs) else t_end
                    min_dur = max(0.75, zh_lens[k] * 0.115) if zh_lens[k] >= 6 else 0.35
                    if (ce - cs) < min_dur:
                        lo, hi = max(0, k - 1), min(len(idxs) - 1, k + 1)
                        ss = float(caps[idxs[lo]]['at'])
                        se = float(caps[idxs[hi + 1]]['at']) if hi + 1 < len(idxs) else t_end
                        tot_z = sum(zh_lens[m] for m in range(lo, hi + 1))
                        acc = 0
                        for m in range(lo + 1, hi + 1):
                            acc += zh_lens[m - 1]
                            caps[idxs[m]]['at'] = round(ss + (se - ss) * acc / max(1, tot_z), 4)
                        repaired = True
                if not repaired:
                    break
    print(f'Whisper-synced {synced_bounds} subtitle boundaries across {synced_turns} turns', flush=True)
    timeline_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['mix', 'align'])
    ap.add_argument('course', type=Path)
    ap.add_argument('clips', type=Path)
    ap.add_argument('target', type=Path)
    args = ap.parse_args()
    if args.cmd == 'mix':
        mix(args.course, args.clips, args.target)
    else:
        align(args.course, args.clips, args.target)
