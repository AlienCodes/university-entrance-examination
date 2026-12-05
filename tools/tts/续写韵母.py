"""Resolve ambiguous Mandarin pinyin recognitions with an independent phone model.

WenetSpeech's lexicon can map even two dictionary recordings of děi to dé.
Run this second acoustic check only on the relevant teacher turns.
"""
from functools import lru_cache
from hashlib import sha256
import json
from math import gcd
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.signal import resample_poly

REVISION = '73370fc1a1a47d64886f83e949f96c9ef1619bd4'
BASE = 'https://huggingface.co/allan-valin/wav2vec2phoneme-onnx/resolve/' + REVISION
CHECKSUMS = {'model.int8.onnx': '91503f9430e1a1123e7cb98bbe665ef2ae741143986083937545e7c0f9132cf5',
             'vocab.json': 'bd312de06296e7e3fae4aa2f473b76a14def34d955f419ea4a2441b7bfebc117'}
TEACHER = 'd1f1cda5c259facfefde1f6a80d1970459e3d146f19136705144ee9adae25fb3'
DONOR_SHA = '4c179296d302070e6a6b599b813b9b2ff58912b6b08c5b6671606634a6d4b9ba'
# The original male teacher recording 65caa099… (snow-modal-recording-5) produced
# a complete unaspirated d + eɪ, 1.091–1.252 s. The vowel falls from 111 to 85 Hz.
CORONAL = {'d', 'd̪', 't', 't̪', 'ð', 'd̥', 't.'}
FRONT_GLIDE = {'eɪ', 'ei', 'ei5', 'aɪ', 'ai5', 'ɛi', 'ɛɪ'}
CENTRAL = {'ə', 'əɜ', 'ə5', 'ɜ', 'ɐ', 'ɤ', 'ɤ5', 'ɔ'}
HIGH_FRONT = {'i', 'i5', 'iː', 'i.', 'i.5', 'ɪ'}


def digest(path):
    with path.open('rb') as handle:
        sha = sha256()
        while block := handle.read(1024 * 1024):
            sha.update(block)
        return sha.hexdigest()


@lru_cache(maxsize=1)
def _ipa_model():
    import onnxruntime as ort
    configured = os.environ.get('GAOKAO_IPA_MODEL_DIR')
    cache = Path(configured) if configured else Path.home() / '.cache/gaokao-pronunciation' / REVISION
    cache.mkdir(parents=True, exist_ok=True)
    for name, expected in CHECKSUMS.items():
        dest = cache / name
        if dest.is_file() and digest(dest) == expected:
            continue
        if configured:
            raise ValueError('Invalid IPA model in ' + str(cache))
        with tempfile.TemporaryDirectory(dir=cache) as td:
            temp = Path(td) / name
            subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--retry', '3',
                            '--max-time', '300', '-o', str(temp), BASE + '/' + name], check=True)
            if digest(temp) != expected:
                raise ValueError('IPA model SHA256 mismatch: ' + name)
            os.replace(temp, dest)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(cache / 'model.int8.onnx'), opts, providers=['CPUExecutionProvider'])
    ids = {n: p for p, n in json.loads((cache / 'vocab.json').read_text())['vocab'].items()}
    return session, ids


def _float_pcm(x):
    x = np.asarray(x)
    if np.issubdtype(x.dtype, np.signedinteger):
        return x.astype(np.float32) / float(-np.iinfo(x.dtype).min)
    return np.array(x, dtype=np.float32, copy=True)


def _phones(x, sr):
    session, vocab = _ipa_model()
    factor = gcd(sr, 16000)
    wave = resample_poly(x, 16000 // factor, sr // factor) if sr != 16000 else x
    logits = session.run(None, {'wav': wave[None]})[0][0]
    ids = logits.argmax(axis=1)
    changes = np.flatnonzero((ids != np.r_[-1, ids[:-1]]) & (ids != 0))
    return [(int(k) * .02, vocab[ids[k]]) for k in changes]


def refine_teacher_readings(x, sr, checks):
    import parselmouth
    disputed = [c for c in checks if c['expected'] == 'děi' or
                (c['expected'] in ('de', 'dì') and not c['matched'])]
    if not disputed:
        return
    pcm = _float_pcm(x)
    if len(pcm) < sr * .08 or not np.any(pcm):
        return
    phones = _phones(pcm, sr)
    sound = parselmouth.Sound(pcm, sr)
    pitch = sound.to_pitch_ac(.005, 63, 375)
    formants = sound.to_formant_burg(maximum_formant=5000)
    hz = pitch.selected_array['frequency']
    voiced = hz[hz > 0]
    if not voiced.size:
        return
    reference = np.median(voiced)
    for c in disputed:
        c['pinyin_decoder'] = c['observed']
        c['matched'] = False
        if not c.get('context_aligned') or c['start'] is None:
            continue
        estimated = c['start'] - .02
        # Slow dictionary citations can have a wider timestamp offset. For
        # these short, single-syllable controls the pinyin pass supplies the
        # initial d when the multilingual phone decoder confuses stop places.
        citation = len(phones) <= 3 and c['pinyin_decoder'] and c['pinyin_decoder'].startswith('d')
        onsets = CORONAL | ({'p', 'b'} if citation else set())
        tolerance = .18 if citation else .095
        possible = [i for i, (t, p) in enumerate(phones[:-1])
                    if p in onsets and abs(t-estimated) <= tolerance]
        if not possible and c['expected'] == 'de' and c['pinyin_decoder'] in {'de','dé','dì'}:
            # 看得出 can lenite the stop after n. Accept this alignment only
            # if the unconstrained IPA model independently heard schwa there.
            possible = [i for i, (t,p) in enumerate(phones[:-1])
                        if p == 'n' and phones[i+1][1] in CENTRAL
                        and abs(phones[i+1][0]-estimated) <= .045]
        if not possible:
            continue
        i = min(possible, key=lambda i: abs(phones[i][0] - estimated))
        onset, consonant = phones[i]
        nucleus, vowel = phones[i+1]
        end = phones[i+2][0] if i+2 < len(phones) else len(pcm) / sr
        if nucleus-onset > .145 or end <= nucleus:
            continue
        # The phone timestamps are centers of CTC emissions. Include a small
        # lead-in when inspecting the actually voiced part of the rime.
        times = pitch.xs()
        voiced_mask = (times >= nucleus-.015) & (times < end-.008) & (hz > 0)
        local = hz[voiced_mask]
        if len(local) < 3:
            continue
        low = np.percentile(local, 18)
        early = np.median(local[:max(1, len(local)//4)])
        late = np.median(local[-max(1, len(local)//4):])
        # Running Mandarin frequently has a low half-third tone before another
        # syllable. Citation forms can dip and then rise.
        low_third = (low <= reference*.94 and (late <= early*1.05 or early >= low*1.13)
                     or early >= low*1.13 and late >= low*1.08
                     or citation and late > low*1.1 and low <= reference*.98)
        expected = c['expected']
        trajectory = None
        weak = None
        if expected == 'děi':
            # Connected, short diphthongs can be labeled differently after minor
            # changes in resampling/AAC. The independent physical cue for ei is
            # a lower F1 and higher F2 as the tongue moves toward front, close i.
            voiced_times = times[voiced_mask]
            n = max(2, len(voiced_times)//4)
            bands = []
            for points in (voiced_times[:n], voiced_times[-n:]):
                bands.append([np.nanmedian([formants.get_value_at_time(k,t) for t in points])
                              for k in (1,2)])
            (a1, a2), (b1, b2) = bands
            front_closure = (b1 < a1*.9 and b2 >= max(1870, a2+80) and b2/b1 > 5.5)
            if np.isfinite(bands).all():
                trajectory = [[round(float(f)) for f in pair] for pair in bands]
            glide = vowel in FRONT_GLIDE or front_closure
            relation = c.get('prosody')
            if relation in ('third_tone_pair', 'third_tone_chain'):
                # Lexical děi can surface with a rise before a third tone. The
                # speaker can also group a longer run into several prosodic feet.
                # Never accept an isolated low contour as proof of natural phrasing.
                first_half = local[:max(1, len(local)//2)]
                rising = (late >= np.percentile(first_half, 25)*1.09 and late >= early*.98)
                good = glide and (low_third or rising)
                c['phrase_listen'] = ('多个三声，按整组词义核对停连' if relation == 'third_tone_chain'
                                      else '实听两个三声间的变调、轻重与停顿')
                c['measured_contour'] = ('rising' if rising else 'low' if low_third else 'uncertain')
                c['phrase_review_priority'] = 'normal' if relation == 'third_tone_pair' and rising else 'high'
            else:
                good = glide and low_third
        elif expected == 'de':
            good = vowel in CENTRAL and end-onset <= .27
            if vowel in {'tɕ','tʃ','ts','s','ɕ','ʂ','n','l','m','p','k','t'}:
                # A very short unstressed vowel can be skipped in greedy IPA:
                # e.g. 看得见 emits d, then the initial of 见. Inspect the actual
                # voiced space between those two consonants, not the following vowel.
                gap = (times > onset+.014) & (times < nucleus-.008) & (hz > 0)
                if .042 <= nucleus-onset <= .155 and gap.sum() >= 5:
                    points = times[gap]
                    # The loudest part contains the vowel, away from the release.
                    energy = np.array([sound.get_rms(t-.004,t+.004) for t in points])
                    points = points[energy >= np.quantile(energy, .5)]
                    f1,f2 = [np.nanmedian([formants.get_value_at_time(k,t) for t in points])
                             for k in (1,2)]
                    region = hz[gap]
                    p10,p90 = np.percentile(region, [10,90])
                    if np.isfinite([f1,f2]).all():
                        weak = dict(start=round(onset+.014,3), stop=round(nucleus-.008,3),
                                    f1_hz=round(float(f1)), f2_hz=round(float(f2)),
                                    hz=[round(float(p10),1), round(float(p90),1)])
                        good = bool(245 < f1 < 690 and 1120 < f2 < 1840 and p90/p10 < 1.12)
        else:
            good = vowel in HIGH_FRONT and early > late*1.15
        c['ipa'] = {'onset': consonant, 'vowel': vowel, 'start': round(onset, 3),
                    'nucleus': round(nucleus, 3), 'next_phone': round(end, 3),
                    'hz': [round(float(early),1), round(float(low),1), round(float(late),1)],
                    'utterance_median_hz': round(float(reference),1)}
        if trajectory is not None:
            c['ipa']['formants_start_end_hz'] = trajectory
        if weak is not None:
            c['ipa']['reduced_vowel'] = weak
        if good:
            c['observed'] = expected
            c['matched'] = True


def _quiet_point(x, sr, a, b):
    i, j = max(0, round(a*sr)), min(len(x), round(b*sr))
    window = round(.003*sr)
    if j - i < window:
        return None
    power = np.convolve(x[i:j].astype(np.float64)**2, np.ones(window), mode='valid')
    return i + int(np.argmin(power)) + window//2


def fix_teacher_readings(x, sr, text, checks, *, speaker_profile):
    """Return an equal-length corrected float32 turn or None if a safe edit cannot be placed.

    Use only after whole-sentence alternatives. Every corrected syllable must pass
    both the independent vowel/contour check and the full-sentence target audit.
    """
    import parselmouth
    from scipy.io import wavfile
    from 续写读音 import check_teacher_readings
    from 续写得字语流 import prosody_context
    from 去呼吸 import audit_teacher_audio
    required = {c['index'] for c in checks if c.get('required', True)}
    issues = [c for c in checks if c['index'] in required and not c['matched']]
    if speaker_profile != TEACHER or not issues or any(
            c['expected'] != 'děi' or not c.get('ipa') or
            prosody_context(text, c['index']) in ('third_tone_pair', 'third_tone_chain') for c in issues):
        return None
    donor_file = Path(__file__).with_name('续写男声_义务得.wav')
    if digest(donor_file) != DONOR_SHA:
        raise ValueError('Teacher pronunciation source checksum mismatch')
    dsr, raw = wavfile.read(donor_file)
    donor = parselmouth.Sound(_float_pcm(raw), dsr)
    if sr != dsr:
        donor = donor.resample(sr)
    for full_phone in (False, True):
        y = _edit_modal_regions(x, sr, donor, issues, full_phone)
        if y is None or np.max(np.abs(y)) > 1 or audit_teacher_audio(y, sr):
            continue
        result = check_teacher_readings(y, sr, text)
        passed = {r['index'] for r in result if r['matched']}
        if required <= passed:
            return y
    return None


def _edit_modal_regions(x, sr, donor, issues, full_phone):
    from parselmouth.praat import call
    y = _float_pcm(x)
    for c in issues:
        phone = c['ipa']
        start, nucleus, end = (phone[k] for k in ('start', 'nucleus', 'next_phone'))
        lo = _quiet_point(y, sr, start-.014, min(start+.026, nucleus-.008))
        if lo is None:
            return None
        hi = _quiet_point(y, sr, max(nucleus+.048, lo/sr+.084, end-.025), end+.002)
        if full_phone:
            # A following voiced nasal may have no separate valley. Keep the
            # entire interval between consecutive acoustic phone boundaries.
            lo, hi = round((start-.005)*sr), round(end*sr)
        if hi is None or lo < 0 or hi > len(y) or not .075*sr <= hi-lo <= .23*sr:
            return None
        n = hi-lo
        piece = call(donor, 'Lengthen (overlap-add)', 65, 300,
                     n / (donor.duration*sr)).values[0]
        piece = np.pad(piece, (0, max(0, n-len(piece))))[:n]
        gain = np.sqrt(np.mean(y[lo:hi]**2) / max(1e-12,np.mean(piece**2)))
        if not .25 <= gain <= 3:
            return None
        ramp = round(.004*sr)
        mix = np.ones(n)
        mix[:ramp] = np.sin(np.linspace(0, np.pi/2, ramp))**2
        mix[-ramp:] = mix[:ramp][::-1]
        y[lo:hi] = y[lo:hi]*(1-mix) + gain*piece*mix
    return y
