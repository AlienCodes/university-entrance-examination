"""Bind every teaching cue, bilingual subtitle, and Aiden English reading to verified recordings."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import wave

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / '高考续写/动画微课/雪夜被困/自然配音'))
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
sys.path.insert(0, str(HERE))

import 讲课变调 as _tone_mod
assert Path(_tone_mod.__file__).resolve().parent == HERE, _tone_mod.__file__
from 字幕切分 import subtitles
from 讲课变调 import take_text
from aiden_profile import IDENTITY
from 原文与脚本 import build_cues, turn_lang, validate_lesson

REFERENCE = ROOT / '高考语法填空/tts/音色/用户本人_2.json'
VERSION = 'grammar-teacher-m-aiden-1'
HZ = 48000
FPS = 24
COVER_LEAD_SEC = 1.50


def clip_id(text):
    lang = turn_lang(text)
    payload = take_text(text) if lang == 'zh' else text
    return hashlib.sha256((VERSION + '\n' + lang + '\n' + payload).encode('utf-8')).hexdigest()[:20]


def sentences():
    validate_lesson()
    unique = {}
    for cue in build_cues():
        for text in cue['turns']:
            if isinstance(text, str):
                unique[text] = turn_lang(text)
    return unique


def recording_path(directory, text):
    return directory / (clip_id(text) + '.wav')


def load_clips(directory):
    speakers = {
        'en': ('Aiden', IDENTITY),
        'zh': ('原讲解男声', hashlib.sha256(REFERENCE.read_bytes()).hexdigest()),
    }
    clips = {}
    for text, lang in sentences().items():
        path = recording_path(directory, text)
        meta = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
        assert (meta['speaker'], meta['profile']) == speakers[lang], (text, meta['speaker'])
        assert meta['text'] == text and meta['lang'] == lang
        assert meta['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
        samples, rate = sf.read(path, dtype='float32')
        assert rate == 24000 and samples.ndim == 1
        active = np.flatnonzero(abs(samples) > .0025)
        assert len(active) > 0, f'Silent clip: {text}'
        pad_pre = 1100 if lang == 'zh' else 960
        pad_post = 4200 if lang == 'zh' else 3200
        samples = samples[max(0, active[0] - pad_pre):min(len(samples), active[-1] + pad_post)].copy()
        n = len(samples) // 480
        if n > 0:
            levels = np.sqrt(np.mean(samples[:n * 480].reshape(n, 480) ** 2, axis=1))
            levels = levels[levels > max(.006, levels.max() * .10)]
            if len(levels):
                target_rms = .120 if lang == 'zh' else .118
                samples *= min(.94 / max(abs(samples)), target_rms / np.sqrt(np.mean(levels ** 2)))
        ramp = min(200, len(samples) // 2)
        if ramp > 0:
            samples[:ramp] *= np.linspace(0, 1, ramp)
            samples[-ramp:] *= np.linspace(1, 0, ramp)
        clips[text] = np.clip(np.rint(resample_poly(samples, 2, 1) * 32767), -32768, 32767).astype('<i2')
    return clips


def mix(directory, out):
    out.mkdir(parents=True, exist_ok=True)
    clips = load_clips(directory)
    cues = build_cues()
    first = 0
    with wave.open(str(out / 'voice.wav'), 'wb') as wav:
        wav.setparams((1, 2, HZ, 0, 'NONE', 'not compressed'))
        for idx, cue in enumerate(cues):
            elapsed = 0
            caps = []
            turns = []
            parts = cue['turns']

            def silence(seconds):
                nonlocal elapsed
                length = round(seconds * HZ)
                wav.writeframesraw(bytes(length * 2))
                elapsed += length

            if idx == 0:
                # 1.5s clean silent cover lead-in (iron rule 3)
                silence(COVER_LEAD_SEC)
            else:
                silence(0.24)

            for i, text in enumerate(parts):
                if isinstance(text, (int, float)):
                    silence(text)
                    continue
                y = clips[text]
                lang = turn_lang(text)
                en = (lang == 'en')
                start_sec = elapsed / HZ
                end_sec = (elapsed + len(y)) / HZ
                turns.append(dict(lang=lang, text=text, at=round(start_sec, 4), end=round(end_sec, 4)))
                if en:
                    meaning = cue['phraseZh'][text]
                    if cue['kind'] == 'fullread':
                        caps.append({'at': round(start_sec, 4), 'text': meaning, 'en': text, 'fullread': True})
                    else:
                        caps.append({'at': round(start_sec, 4), 'text': text, 'meaning': meaning})
                else:
                    for offset, line in subtitles(text, y.astype(np.float32) / 32768, HZ):
                        caps.append({'at': round(start_sec + offset, 4), 'text': line})
                wav.writeframesraw(y.tobytes())
                elapsed += len(y)
                if i + 1 < len(parts) and isinstance(parts[i + 1], str):
                    next_en = (turn_lang(parts[i + 1]) == 'en')
                    if cue['kind'] == 'fullread' and en and next_en:
                        gap = 0.42
                    elif en or next_en:
                        gap = 0.24
                    elif text.endswith(('？', '！')):
                        gap = 0.34
                    else:
                        gap = 0.30
                    silence(gap)

            # End-of-cue breathing room
            if cue['kind'] == 'q_answer':
                silence(0.45)
            elif cue['kind'] == 'cover':
                silence(0.38)
            elif idx == len(cues) - 1:
                silence(0.32)
            else:
                silence(0.32)

            frames = (elapsed + 1999) // 2000
            wav.writeframesraw(bytes(2 * (frames * 2000 - elapsed)))
            if idx == len(cues) - 1:
                cue['silentHoldFrames'] = FPS * 2
                wav.writeframesraw(bytes(2 * HZ * 2))
                frames += cue['silentHoldFrames']

            cue.update(first=first, frames=frames, captions=caps, turns=turns)
            first += frames

    (out / 'timeline.json').write_text(json.dumps(cues, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'MIX_OK cues={len(cues)} frames={first} duration={first / FPS:.2f}s', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('clips', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    mix(args.clips, args.out)
