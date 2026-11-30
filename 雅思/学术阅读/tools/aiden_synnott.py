"""Replay the archived pronunciation review for the original C8T2P3 sentence."""
import hashlib
import json
from pathlib import Path

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words


VERSION = 'synnott-connected-speech-v1'
RAW = 'be70b333bf870113dced9558f96e740888dd790d1b6484ddcc1e14d775c3ef06'
DECODED = 'b206e4c09c386b8164868b013d213a414e79c30ac21edfb19329913fefb4bc2c'
EVIDENCE = Path('审校/Aiden/13-6/阶段存档/11月30日气味篇Synnott原音与成片独立复核.json')
PHONES = ['s', 'ɪ', 'n', 'ɪ', 't']
SURVEY_WORDS = words("A survey conducted by Anthony Synott at Montreal's Concordia University "
                     "asked participants to comment on how important smell was to them in their lives.")


def applies(clip):
    return (clip['source_take_sha256'] == RAW and clip['decoded_sha256'] == DECODED
            and words(clip['text']) == SURVEY_WORDS)


def surname_index(phones):
    return next((i for i in range(len(phones) - 4) if phones[i:i+5] == PHONES), None)


def reading_matches(transcript):
    heard = words(transcript)
    if len(heard) != len(SURVEY_WORDS) or heard[5] not in {'sinnott', 'sinnet', 'synott'}:
        return False
    heard[5] = 'synott'
    return heard == SURVEY_WORDS


def verify(audio):
    actual = hashlib.sha256(audio.astype('<f4').tobytes()).hexdigest()
    if actual != DECODED:
        raise ValueError('Different decoded samples require their own pronunciation review')
    data = (Path(__file__).resolve().parents[1] / EVIDENCE).read_bytes()
    proof = json.loads(data)
    if proof['sources']['FLAC']['file_sha256'] != RAW or proof['sources']['AAC']['clip_sha256'] != actual:
        raise ValueError('Source and final audio differ from the archived measurements')
    measurements = proof['measurements']
    for reference in ('radio_2019', 'radio_2021'):
        for window in ('context', 'isolated'):
            if surname_index([p for p, t in measurements[reference][window]['phones']]) is None:
                raise ValueError('Unprompted reference does not support the surname')
    for control in proof['negative_controls'].values():
        if surname_index(control['phones']) is not None:
            raise ValueError('A pronunciation control gave a false positive')
    for layer in ('FLAC', 'MP3', 'AAC'):
        for window in ('context', 'name_and_preposition'):
            timing = measurements[layer]['windows'][window]
            phones = [phone for phone, time in timing['phones']]
            i = surname_index(phones)
            if (i is None or len(phones) < i+7 or phones[i+5] not in {'æ', 'ə', 'a', 'ɐ'}
                    or phones[i+6] != 't'):
                raise ValueError(f'{layer} lacks the surname ending followed by a separate “at”')
            if layer == 'AAC':
                start, stop = timing['word_start'], timing['word_end']
                if any(start < (a+b)/(2*RATE) < stop for a, b in interior_gaps(audio)):
                    raise ValueError('Silence inside the spoken surname')
    readings = [isolated(audio), independent(audio)]
    if not all(reading_matches(text) for text in readings):
        raise ValueError('The independent full-sentence readings differ outside the measured surname')
    return dict(phones=PHONES, heard=readings, evidence=str(EVIDENCE),
                evidence_sha256=hashlib.sha256(data).hexdigest())
