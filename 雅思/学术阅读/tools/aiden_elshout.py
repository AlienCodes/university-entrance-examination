"""Verify the separated s and h in the printed Dutch surname and the cited year."""
from functools import lru_cache
import hashlib
from pathlib import Path

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PHRASE = ('elshout', 'nineteen', 'ninety', 'five')
VERSION = 'elshout-citation-v1'
SPELLINGS = {'elshout', 'else hout', 'ells hout', 'els hout', 'else howt', 'els howt', 'elsehout'}
CONTRASTS = forms(('EH L', 'AE L', 'AH L', 'AA L', 'L', 'EH', 'AH TH AH L'),
                  ('S HH', 'S Y', 'S', 'SH', 'S SH', 'SH Y', 'HH'), ('AW', 'AA', 'OW'), ('T', 'D', ''))
FULL = {'EH L S HH AW T', 'AE L S HH AW T'}
SOURCE_SHA = '7f89b7f9f122279a6dac0eb45ca5c2f52b322dbcf0253a85f58436882c9286d8'
MASTER_PCM_SHA = '889179a3fcea6c0fedaed8ef8bb35469e5771b03cce1c4e26628dba0adb7166c'


@lru_cache(maxsize=1)
def original_name():
    import soundfile as sf
    import soxr

    path = Path(__file__).parent / '读音对照/Elshout.flac'
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError('The checked Elshout recording has changed')
    audio, rate = sf.read(path, dtype='float32')
    return soxr.resample(audio, rate, RATE)[:round(.69 * RATE)]


@lru_cache(maxsize=1)
def mastered_name():
    import numpy as np

    path = Path(__file__).parent / '读音对照/Elshout-master.npy'
    pcm = np.load(path, allow_pickle=False)
    if (pcm.dtype != '<f4' or pcm.shape != (round(.69 * RATE),)
            or hashlib.sha256(pcm.tobytes()).hexdigest() != MASTER_PCM_SHA):
        raise ValueError('The reviewed mastered Elshout excerpt has changed')
    return pcm


def compare_release(audio):
    import numpy as np
    from aiden_encoded_audio import compare_waveforms

    original = original_name()
    window = audio[:len(original)]
    level = np.linalg.norm(window)
    if not level or len(window) != len(original):
        raise ValueError('The name is too short to compare with the reviewed stop release')
    try:
        proof = compare_waveforms(original, window * (np.linalg.norm(original) / level))
        return dict(proof, reference_stage='raw-flac', reference_sha256=SOURCE_SHA)
    except ValueError:
        # The full lesson limiter changes the gain within this name. Compare
        # the same reviewed take after running it through the production master.
        mastered = mastered_name()
        proof = compare_waveforms(mastered, window * (np.linalg.norm(mastered) / level))
        return dict(proof, reference_stage='lesson-mp3', reference_sha256=MASTER_PCM_SHA)


def matches(tokens):
    return tuple(tokens[-3:]) == PHRASE[1:] and ' '.join(tokens[:-3]) in SPELLINGS


@lru_cache(maxsize=1)
def decoder():
    return grammar_decoder(CONTRASTS, {}, '{term}')


def verify(audio, first, second):
    if not all(matches(words(text)) for text in (first, second)):
        raise ValueError(f'The surname or 1995 differs in the two readings: {first!r} / {second!r}')
    sequence = decode(audio)
    sounds = [sound for sound, _ in sequence]
    if (sounds[:7] != ['ɛ', 'l', 's', 'h', 'aʊ', 't', 'n'] or sounds[-3:] != ['f', 'aɪ', 'v']
            or any(end / RATE < sequence[5][1] or start / RATE > sequence[6][1]
                   for start, end in interior_gaps(audio))):
        raise ValueError(f'The surname or ending of the spoken year is incomplete: {sounds}')
    release = sequence[5][1]
    year = sequence[6][1]
    readings = []
    source_match = {}
    # Include the dental stop release, ending both windows before the year.
    for tail in (.04, .06):
        stop = round(min(release + tail, year) * RATE)
        chosen, probability, start, end = locate_sound(audio[:stop], decoder(), CONTRASTS)
        phones = CONTRASTS[chosen]
        if phones == 'EH L S HH AW D' and not source_match:
            # The compressed clip can move the stop label to D even when all
            # active 25 ms windows still match the reviewed original T.
            source_match = compare_release(audio)
        if (phones not in FULL and not (phones == 'EH L S HH AW D' and source_match)
                or probability < .12 or end - start < .25 * RATE):
            raise ValueError(f'The competing surname reading was {phones} at {probability:.3f}')
        readings.append(dict(phones=phones,confidence=round(float(probability),3),
                             start=start/RATE,end=end/RATE))
    return dict(heard=[first,second],surname=sounds[:6],year_end=sounds[-3:],
                stop=release,year_start=year,readings=readings,
                source_sha256=SOURCE_SHA if source_match else None, source_waveform=source_match)


def confirmed(item, tokens=None):
    if tuple(words(item.get('text',''))) != PHRASE:
        return False
    proof = item.get('elshout_reading', {})
    heard = [words(text) for text in proof.get('heard', [])]
    measured = proof.get('readings', [])
    allowed = FULL
    wave = proof.get('source_waveform', {})
    reference = (wave.get('reference_stage'), wave.get('reference_sha256'))
    if (proof.get('source_sha256') == SOURCE_SHA
            and reference in {(None, None), ('raw-flac', SOURCE_SHA), ('lesson-mp3', MASTER_PCM_SHA)}
            and wave.get('worst_window_correlation', 0) >= .93
            and wave.get('average_correlation', 0) >= .985 and wave.get('max_level_difference_db', 100) <= 1.6):
        allowed = FULL | {'EH L S HH AW D'}
    return (len(heard) == 2 and all(matches(read) for read in heard)
            and (tokens is None or list(tokens) in heard)
            and proof.get('surname') == ['ɛ','l','s','h','aʊ','t'] and proof.get('year_end') == ['f','aɪ','v']
            and len(measured) == 2 and all(r.get('phones') in allowed and r.get('confidence',0) >= .12
                                          for r in measured))
