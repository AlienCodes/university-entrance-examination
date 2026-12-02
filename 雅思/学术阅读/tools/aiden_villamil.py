"""Recheck the recorded town name and the connected words “on Isabela”."""
from functools import lru_cache
import hashlib
import io
from pathlib import Path
import re
import zipfile

import numpy as np
import soundfile as sf
import soxr

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound


PRINTED = 'work began on a tortoise-breeding centre just outside the town of Puerto Villamil on Isabela,'
PHRASE = tuple(words(PRINTED))
SHA256 = '97856315a455a1af63eca71cfedb03a5dbafdd9f522639379c9f8574e5b82572'
MASTER_PCM = 'a8939097cc1a6ca6b503d888ce61502a026b48d82be36d7ff6ebbe49fb06b73e'
MEMBER = 'aiden-takes/e163b5f006d395d462be157dc0866dd58cdb273f2c84cfd4b4009389395b9ee1.flac'
PUERTO = dict(clean='P W EH R T OW', fast='P W EH R D OW', no_r='P W EH T OW',
              porto='P AO R T OW', preto='P R EH T OW', burr='P W ER T OW',
              pwut='P W AH D OW', central='P W AH T OW', other_vowel='P W EY R T OW')
VILLAMIL = dict(full='B IY Y AE M IY L', open_a='B IY Y AA M IY L', soft='V IY Y AH M IY L',
                villa='V IH L AH M IH L', no_glide='B IY AH M IY L', no_l='B IY Y AA M IY',
                mail='B IY Y AA M EY L', mule='B IY Y AA M UW L', extra='B IY Y AA M IY L AH')
CONNECTED = re.compile(
    r'\bp w ɛ (?:ɹ |r )?t (?:oʊ|o) '                       # Puerto
    r'(?:b|v) i(?:ː)? j (?:aː|ɑː|æ|a|ɐ|ə) m i(?:ː)? l '  # Villamil
    r'(?:a|ɑː|ɐ|ɔ|ʌ) n [ɪi] z\b'                          # on Isabela
)


@lru_cache(maxsize=1)
def reviewed_audio():
    archive = Path(__file__).resolve().parents[1] / '审校/Aiden/13-6/复验原声/C12T3P1.zip'
    with zipfile.ZipFile(archive) as z:
        raw = z.read(MEMBER)
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError('The reviewed tortoise-breeding recording has changed')
    wave, rate = sf.read(io.BytesIO(raw), dtype='float32')
    return soxr.resample(wave, rate, RATE)


@lru_cache(maxsize=1)
def reviewed_master():
    folder = Path(__file__).resolve().parents[1] / '审校/Aiden/13-6/阶段存档/发音参照'
    with zipfile.ZipFile(folder / '12月2日飞行的象龟第19句整篇MP3实段.zip') as archive:
        wave = np.load(io.BytesIO(archive.read('master.npy')), allow_pickle=False)
    if (wave.dtype != np.dtype('<f4') or wave.shape != (101504,)
            or hashlib.sha256(wave.tobytes()).hexdigest() != MASTER_PCM):
        raise ValueError('The reviewed excerpt from the complete tortoise MP3 has changed')
    return wave


@lru_cache(maxsize=1)
def town_decoders():
    return [grammar_decoder(forms, {}, '{term}') for forms in (PUERTO, VILLAMIL)]


def verify_recording(audio, first, second):
    from aiden_encoded_audio import compare_waveforms
    from aiden_printed_names import CONTEXT, decoder

    # These windows belong to this take. Other performances keep the ordinary
    # printed-name check. Compare every voiced 25 ms window at a common gain.
    # The complete MP3 has encoder delay and passage-level mastering. Match its
    # reviewed samples (and the video's AAC) at that stage, without shifting words.
    for stage, reference in (('source-flac', reviewed_audio), ('whole-passage-mp3', reviewed_master)):
        original = reference()
        if abs(len(audio) - len(original)) > round(.004 * RATE):
            continue
        size = min(len(audio), len(original))
        level = np.linalg.norm(audio[:size])
        if not level:
            return None
        try:
            scaled = audio[:size] * (np.linalg.norm(original[:size]) / level)
            wave_check = compare_waveforms(original[:size], scaled)
        except ValueError:
            continue
        break
    else:
        return None
    for reading in (first, second):
        tokens = words(reading)
        if tuple(tokens[:12]) != PHRASE[:12] or tokens[-1:] not in (['isabela'], ['isabella']):
            raise ValueError(f'The surrounding words in the tortoise passage differ: {reading!r}')
    if interior_gaps(audio):
        raise ValueError('An unexpected pause interrupts the reviewed island passage')

    # Include the final l, the vowel and n of “on”, and the onset of “Isabela”
    # in one free decode. A recognizer can spell this connected audio “Milan”.
    transitions = []
    for start in (3.38, 3.48, 3.515):
        phones = [sound for sound, _ in decode(audio[round(start * RATE):])]
        town = CONNECTED.search(' '.join(phones))
        if town:
            transitions.append(town[0])
    if len(transitions) < 2 or not any('ɹ' in row or ' r ' in row for row in transitions):
        raise ValueError(f'The connected town, its ending, or “on Isabela” is unclear: {transitions}')

    island_forms, _, _, island_readings, island_duration = CONTEXT['isabela']
    puerto_decoder, villamil_decoder = town_decoders()
    targets = [
        ('puerto', PUERTO, puerto_decoder, {'clean', 'fast'}, .35, ((3.984, 4.614), (3.934, 4.634))),
        ('villamil', VILLAMIL, villamil_decoder, {'full', 'open_a', 'soft'}, .65, ((4.584, 5.634), (4.534, 5.654))),
        ('isabela', island_forms, decoder('isabela', False, False), island_readings, island_duration,
         ((5.69, len(audio) / RATE), (5.73, len(audio) / RATE))),
    ]
    measured = {}
    for name, forms, model, allowed, duration, windows in targets:
        measured[name] = []
        for low, high in windows:
            section = audio[round(low * RATE):round(high * RATE)]
            label, score, left, right = locate_sound(section, model, forms)
            if label not in allowed or score < .25 or right - left < duration * RATE:
                raise ValueError(f'The recorded {name} differs: {forms[label]} ({score:.3f})')
            measured[name].append(dict(phones=forms[label], confidence=round(score, 3),
                                       start=round(low + left/RATE, 3), end=round(low + right/RATE, 3)))
    return 'isabela_reading', dict(name='isabela', readings=measured['isabela'], town=measured,
                                  connections=transitions, heard=[first, second],
                                  source_sha256=SHA256, compared_to=stage, waveform=wave_check)
