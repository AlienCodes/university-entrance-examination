"""Bind every recap scene, caption, and teaching cue to ASR-verified recordings."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import wave

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / '雪夜被困/自然配音'))
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
sys.path.insert(0, str(HERE))
import 讲课变调 as _tone_mod
assert Path(_tone_mod.__file__).resolve().parent == HERE, _tone_mod.__file__
from 字幕切分 import subtitles
from 讲课变调 import take_text
from aiden_profile import IDENTITY
from 编排 import edition

REFERENCE = ROOT / '高考语法填空/tts/音色/用户本人_2.json'
VERSION = 'teacher-m-aiden-1'
HZ = 48000
FPS = 24
VOICE_LEAD = 3


def language(text):
    if re.search('[A-Za-z]', text):
        if re.search('[\u3400-\u9fff]', text):
            raise ValueError('Separate the two speakers: ' + text)
        return 'en'
    return 'zh'


def clip_id(text):
    return hashlib.sha256((VERSION + '\n' + take_text(text)).encode()).hexdigest()[:20]


def sentences():
    cues, scripts = edition()
    unique = {}
    for cue, script in zip(cues, scripts, strict=True):
        values = [cue['en']] if script == '整句' else script
        for text in values:
            if isinstance(text, str):
                unique[text] = language(text)
    assert list(unique.values()).count('en') == 30, list(unique.values()).count('en')
    return unique


def recording_path(directory, text):
    return directory / (clip_id(text) + '.wav')


def load_clips(directory):
    speakers = {'en': ('Aiden', IDENTITY), 'zh': ('原讲解男声', hashlib.sha256(REFERENCE.read_bytes()).hexdigest())}
    clips = {}
    for text, lang in sentences().items():
        path = recording_path(directory, text)
        meta = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
        assert (meta['speaker'], meta['profile']) == speakers[lang] and meta['text'] == text and meta['lang'] == lang
        assert meta['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
        samples, rate = sf.read(path, dtype='float32')
        assert rate == 24000 and samples.ndim == 1
        active = np.flatnonzero(abs(samples) > .0025)
        samples = samples[max(0, active[0] - 1100):min(len(samples), active[-1] + 5800)].copy()
        n = len(samples) // 480
        levels = np.sqrt(np.mean(samples[:n * 480].reshape(n, 480) ** 2, axis=1))
        levels = levels[levels > max(.006, levels.max() * .10)]
        samples *= min(.95 / max(abs(samples)), .12 / np.sqrt(np.mean(levels ** 2)))
        ramp = min(200, len(samples) // 2)
        samples[:ramp] *= np.linspace(0, 1, ramp)
        samples[-ramp:] *= np.linspace(1, 0, ramp)
        clips[text] = np.clip(np.rint(resample_poly(samples, 2, 1) * 32767), -32768, 32767).astype('<i2')
    return clips


def mix(directory, out):
    out.mkdir(parents=True, exist_ok=True)
    clips = load_clips(directory)
    cues, scripts = edition()
    first = 0
    with wave.open(str(out / 'voice.wav'), 'wb') as wav:
        wav.setparams((1, 2, HZ, 0, 'NONE', 'not compressed'))
        for idx, (cue, script) in enumerate(zip(cues, scripts, strict=True)):
            elapsed = 0
            caps = []
            turns = []
            parts = [cue['en']] if script == '整句' else script

            def silence(seconds):
                nonlocal elapsed
                length = round(seconds * HZ)
                wav.writeframesraw(bytes(length * 2))
                elapsed += length

            if cue['kind'] == 'recap':
                if cue['row'] == 0:
                    silence(VOICE_LEAD / FPS)
            elif idx == 0:
                silence(.52)

            for i, text in enumerate(parts):
                if isinstance(text, (int, float)):
                    silence(text)
                    continue
                y = clips[text]
                en = language(text) == 'en'
                turns.append(dict(lang=language(text), text=text, at=elapsed / HZ, end=(elapsed + len(y)) / HZ))
                if en:
                    meaning = cue['zh'] if script == '整句' else cue['phraseZh'][text]
                    cap = {'at': round(elapsed / HZ, 4), 'text': meaning if script == '整句' else text}
                    if script != '整句':
                        cap['meaning'] = meaning
                    caps.append(cap)
                else:
                    for offset, line in subtitles(text, y.astype(np.float32) / 32768, HZ):
                        caps.append({'at': round(elapsed / HZ + offset, 4), 'text': line})
                wav.writeframesraw(y.tobytes())
                elapsed += len(y)
                if i + 1 < len(parts) and isinstance(parts[i + 1], str):
                    gap = .22 if cue['kind'] == 'recap' else (.25 if en or language(parts[i + 1]) == 'en' else .38)
                    silence(gap)

            if cue['kind'] == 'recap':
                silence(.28)
            else:
                silence(.33 if script == '整句' else .32)

            frames = (elapsed + 1999) // 2000
            if cue['kind'] == 'recap' and frames < int(4.2 * FPS):
                frames = int(4.2 * FPS)
            wav.writeframesraw(bytes(2 * (frames * 2000 - elapsed)))
            if idx == len(cues) - 1:
                cue['silentHoldFrames'] = FPS * 2
                wav.writeframesraw(bytes(2 * HZ * 2))
                frames += cue['silentHoldFrames']
            cue.update(first=first, frames=frames, captions=caps, turns=turns)
            first += frames

    (out / 'timeline.json').write_text(json.dumps(cues, ensure_ascii=False, indent=1), encoding='utf-8')
    print(len(cues), first, round(first / FPS, 2), 'seconds')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('clips', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    mix(args.clips, args.out)
