"""Decode actual Mandarin speech into initials, finals and tones, then locate lesson targets.

Install sherpa-onnx==2.0.3, pypinyin==0.55.0, scipy, numpy. For disputed 得/地,
install onnxruntime and praat-parselmouth==0.4.7.
GAOKAO_PRON_MODEL_DIR may point to an extracted KWS model. With no override the
release archive is downloaded once and verified by SHA256. No transcript or
candidate pinyin is provided to the acoustic recognizer.
"""
from functools import lru_cache
from hashlib import sha256
from math import gcd
import os
from pathlib import Path
import re
from shutil import copyfileobj
import subprocess
import sys
import tarfile
import tempfile
import unicodedata

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '高考续写/动画微课/雪夜被困/自然配音'))
from 讲课变调 import pronunciation_targets
from 续写韵母 import fix_teacher_readings
from 续写得字语流 import prosody_context

MODEL = 'sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01'
URL = f'https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/{MODEL}.tar.bz2'
ARCHIVE_SHA = 'b2f7c89690dc8ce4c6ed6afeab7cd800c36ad1421fb6b6302b4a4b194cf7f35f'
SUFFIX = '-epoch-99-avg-1-chunk-16-left-64.onnx'
CHECKSUMS = {'tokens.txt': '72316508d9119696145abc6f1f8cdc46287535c34e5ce7e595f845cb1499cf2e',
             'encoder' + SUFFIX: '859cd6decc23f35e6ddb3a6ddb7172a57f6de7b54288728c2433ab94b7635c59',
             'decoder' + SUFFIX: 'fb581d6734511676e246e0dff2fea01b31b0913176cb3ca64576dbab0a177774',
             'joiner' + SUFFIX: 'fcf43a2edf687e2e1bc8a2b2cf53129d3b0d693d90dcc4202e2d53b43db6c43c'}
INITIALS = set('b p m f d t n l g k h j q x zh ch sh r z c s y w'.split())


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def model_files():
    override = os.getenv('GAOKAO_PRON_MODEL_DIR')
    directory = Path(override) if override else Path.home() / '.cache' / 'gaokao-pronunciation' / MODEL
    if all((directory / name).is_file() and checksum(directory / name) == digest
           for name, digest in CHECKSUMS.items()):
        return directory
    if override:
        raise ValueError(f'Incomplete or unverified pronunciation model in {directory}')
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory) as td:
        work = Path(td)
        archive = work / 'model.tar.bz2'
        subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--retry', '3',
                        '--max-time', '180', '--output', str(archive), URL], check=True)
        if checksum(archive) != ARCHIVE_SHA:
            raise ValueError('Pronunciation model archive SHA256 mismatch')
        with tarfile.open(archive, 'r:bz2') as bundle:
            for name, digest in CHECKSUMS.items():
                staged = work / name
                with bundle.extractfile(f'{MODEL}/{name}') as src, staged.open('wb') as out:
                    copyfileobj(src, out)
                if checksum(staged) != digest:
                    raise ValueError('Pronunciation model checksum mismatch: ' + name)
                os.replace(staged, directory / name)
    return directory


@lru_cache(maxsize=1)
def recognizer():
    import sherpa_onnx
    directory = model_files()
    models = {role: str(directory / (role + SUFFIX)) for role in ('encoder', 'decoder', 'joiner')}
    return sherpa_onnx.OnlineRecognizer.from_transducer(
        tokens=str(directory / 'tokens.txt'), **models, num_threads=2, sample_rate=16000,
        feature_dim=80, enable_endpoint_detection=False, decoding_method='modified_beam_search',
        max_active_paths=8)


def decoded_syllables(x, sr):
    from scipy.signal import resample_poly
    x = np.asarray(x)
    if np.issubdtype(x.dtype, np.signedinteger):
        x = x.astype(np.float32) / float(-np.iinfo(x.dtype).min)
    x = np.asarray(x, dtype=np.float32)
    if sr < 8000 or x.ndim != 1 or not np.isfinite(x).all():
        raise ValueError('Invalid mono voice recording')
    if sr != 16000:
        factor = gcd(sr, 16000)
        x = resample_poly(x, 16000 // factor, sr // factor)
    model = recognizer()
    stream = model.create_stream()
    stream.accept_waveform(16000, np.r_[x, np.zeros(16000, dtype=np.float32)])
    stream.input_finished()
    while model.is_ready(stream):
        model.decode_stream(stream)
    syllables = []
    onset = ''
    for token, when in zip(model.tokens(stream), model.timestamps(stream), strict=True):
        if token in INITIALS:
            onset, start = token, when
        else:
            syllables.append((onset + token, start if onset else when))
            onset = ''
    return syllables


def _base(pinyin):
    # Retain ü, which is a vowel rather than a tone mark.
    return ''.join(c for c in unicodedata.normalize('NFD', pinyin)
                   if c not in '\u0304\u0301\u030c\u0300')


def _align(written, heard):
    """Align forward in time; tones play no role in choosing the position to grade."""
    a, b = [_base(x) for x in written], [_base(x) for x in heard]
    n, m = len(a), len(b)
    costs = np.zeros((n+1, m+1), dtype=int)
    steps = np.zeros_like(costs)
    costs[:, 0] = np.arange(n+1)*3
    costs[0, :] = np.arange(m+1)*3
    for i, left in enumerate(a, 1):
        for j, right in enumerate(b, 1):
            difference = 0 if left == right else 2 if left[:1] == right[:1] else 4
            choices = (costs[i-1, j-1] + difference, costs[i-1, j] + 3, costs[i, j-1] + 3)
            steps[i, j] = min(range(3), key=choices.__getitem__)
            costs[i, j] = choices[steps[i, j]]
    pairs = {}
    i, j = n, m
    while i and j:
        move = steps[i, j]
        if move == 0:
            pairs[i-1] = j-1
            i, j = i-1, j-1
        elif move == 1:
            i -= 1
        else:
            j -= 1
    return pairs


def check_teacher_readings(x, sr, text):
    """Return target/observed pinyin and approximate times from real mono PCM.

    A disagreement or poor local alignment is a retake/listening candidate. Pure
    silence can't pass. A transcript with no configured target does not load the model.
    """
    targets = pronunciation_targets(text)
    if not targets:
        return []
    from pypinyin import lazy_pinyin, Style
    indices = [m.start() for m in re.finditer(r'[\u3400-\u9fff]', text)]
    han = ''.join(text[i] for i in indices)
    written = lazy_pinyin(han, style=Style.TONE)
    checks = {}
    for target in targets:
        word, character = target['text'], target['character']
        for match in re.finditer(re.escape(word), text):
            index = match.start() + word.index(character)
            checks[index] = target['pinyin']
            if character == '一' and text[index+1:index+2] == '加':
                checks[index+1] = 'jiā'
    for idx, value in checks.items():
        written[indices.index(idx)] = value
    words = decoded_syllables(x, sr)
    mapping = _align(written, [w for w, t in words])
    out = []
    for idx, expected in sorted(checks.items()):
        i = indices.index(idx)
        j = mapping.get(i)
        observed, start, stop = None, None, None
        if j is not None:
            observed, start = words[j]
            stop = words[j+1][1] if j+1 < len(words) else len(x) / sr
        # At least one neighboring syllable should agree; prevents random hits
        # elsewhere from passing a target in a skipped or mistranscribed phrase.
        neighbors = [k for k in (i-2, i-1, i+1, i+2) if 0 <= k < len(written)]
        anchored = any(k in mapping and _base(written[k]) == _base(words[mapping[k]][0])
                       for k in neighbors) if neighbors else (len(words) == 1)
        prosody = prosody_context(text, idx) if text[idx] == '得' and expected == 'děi' else None
        out.append(dict(prosody=prosody, index=idx, text=text[idx], expected=expected, observed=observed,
                        start=None if start is None else round(start, 3),
                        stop=None if stop is None else round(stop, 3),
                        context_aligned=bool(anchored),
                        matched=bool(anchored and observed == expected)))
    if any(c['expected'] == 'děi' or (c['expected'] in ('de', 'dì') and not c['matched']) for c in out):
        from 续写韵母 import refine_teacher_readings
        refine_teacher_readings(x, sr, out)
    return out
