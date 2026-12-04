"""The Aiden phrases for which the course owner approved English readings."""
from functools import lru_cache
import hashlib
import io
from pathlib import Path
import zipfile

import numpy as np
import soundfile as sf
import soxr

from aiden_boundaries import RATE, independent, interior_gaps, reference, verify_reference, words


TURKISH = 'The Turkish word shehirlilishtiremediklerimizdensiniz,'
DUTCH = 'Others, like Marcel Vernooij and Marcel Beukeboom,'
INHERE = 'INHERE, India,'
TAKES = {
    INHERE: ('C12T2P1', 'ce7ff06910181f0e051ce65099bd67eb51bebc0a8441a47e49e66c5381b4ea3c',
             '74b2f1a2187967e6f914f25ad4f5a1110185bd987c55a5818d6c912467768273'),
    TURKISH: ('C11T4P3', '792bdaeb051c144f3af101b2f8986d50f9b8b442797a323d799921819848f07f',
              'a511ec29a5b616c5e24faf7cb8a8ba22731b0e05cdf5856a56afc15c9ab78cd6'),
    DUTCH: ('C12T2P1', '8c6d338b48e1081edbb50438d2304e2ccdfb328bf9a9b1c65a4b18fda3aac505',
            'fc4872d711094a51e9191b3c9b9921e6359d736b44118776527831fd068ff2c8'),
}


@lru_cache(maxsize=len(TAKES))
def original(text):
    lesson, member, digest = TAKES[text]
    path = Path(__file__).resolve().parents[1] / '审校/Aiden/13-6/复验原声' / (lesson + '.zip')
    with zipfile.ZipFile(path) as archive:
        raw = archive.read('aiden-takes/' + member + '.flac')
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('The approved English reading differs from its archived Aiden source')
    wave, rate = sf.read(io.BytesIO(raw), dtype='float32')
    if rate != 24000 or wave.ndim != 1:
        raise ValueError('Invalid source format for the approved Aiden reading')
    audio = soxr.resample(wave, rate, RATE)
    return audio, reference(audio), interior_gaps(audio)


def context_matches(text, tokens):
    if text == INHERE:
        return tokens in (['in', 'here', 'india'], ['inhere', 'india'])
    if text == TURKISH:
        return tokens[:3] == ['the', 'turkish', 'word'] and len(tokens) > 3
    if text == DUTCH and tokens[:3] == ['others', 'like', 'marcel'] and tokens.count('and') == 1:
        split = tokens.index('and')
        return split > 3 and tokens[split + 1:split + 2] == ['marcel'] and len(tokens) > split + 2
    return False


def verify(audio, text, first):
    from scipy.signal import correlate

    source, energy, pauses = original(text)
    verify_reference(audio, energy)
    second = independent(audio)
    if not any(context_matches(text, words(read)) for read in (first, second)):
        raise ValueError('The surrounding English words or a named example are missing')

    # A single codec delay applies to the whole take. Local gain compensation
    # allows passage mastering while matching both names and the complete word.
    size = min(len(audio), len(source))
    margin = RATE // 25
    middle = source[margin:size - margin]
    shift = int(np.argmax(correlate(audio[:size], middle, mode='valid', method='fft')))
    width = RATE // 10
    count = len(middle) // width * width
    a = middle[:count].reshape(-1, width).astype('float64')
    b = audio[shift:shift + count].reshape(-1, width).astype('float64')
    pa, pb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
    voiced = pa > pa.max() * .025
    similarity = (np.sum(a * b, axis=1) / np.maximum(pa * pb, 1.e-12))[voiced]
    if similarity.min() < .80 or similarity.mean() < .93:
        raise ValueError('Speech differs from the approved English reading')
    gaps = interior_gaps(audio)
    for start, end in gaps:
        if not any(abs(start - a) <= RATE * .05 and abs(end - b) <= RATE * .05 for a, b in pauses):
            raise ValueError('A new interruption occurs inside the approved reading')
    return dict(text=text, heard=first, second_heard=second,
                checked_internal_gaps=[[a / RATE, b / RATE] for a, b in gaps],
                approved_english_reading=dict(source_sha256=TAKES[text][2],
                    min_correlation=round(float(similarity.min()), 6),
                    mean_correlation=round(float(similarity.mean()), 6)))


def checked_words(tokens, item):
    text = item.get('text')
    proof = item.get('approved_english_reading', {})
    if (text in TAKES and proof.get('source_sha256') == TAKES[text][2]
            and proof.get('min_correlation', 0) >= .80 and proof.get('mean_correlation', 0) >= .93
            and context_matches(text, tokens)
            and tokens in [words(item.get(key, '')) for key in ('heard', 'second_heard')]):
        return words(text)
    return tokens
