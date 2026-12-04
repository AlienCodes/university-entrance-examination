"""The Aiden phrases for which the course owner approved English readings."""
from functools import lru_cache
import hashlib
import io
from pathlib import Path
import re
import zipfile

import numpy as np
import soundfile as sf
import soxr

from aiden_boundaries import RATE, independent, interior_gaps, reference, verify_reference, words


TURKISH = 'The Turkish word shehirlilishtiremediklerimizdensiniz,'
DUTCH = 'Others, like Marcel Vernooij and Marcel Beukeboom,'
INHERE = 'INHERE, India,'
TAKES = {
    'For marketing executive Kenneth Pedeleose,': (
        'C10T4P2', '42a8bb9f85237232144bd5ed1aa50a17308eafeed1ddec42b72594ab874f91e4',
        'a701635b2e68bdc2a1c41f10d3ba39ba8d222201ecefeaa3d570386f90152684'),
    'The new manager was intimidating staff so Pedeleose carefully recorded each instance of bullying and eventually took the evidence to a senior director,': (
        'C10T4P2', 'a3ff4447ed274c951cd1a88db1003c4b98404cf09b330fcf5700d86bc1ec0b12',
        '7aeb3f903f449b954fbc99d84d8cbd68aebc0050e723f7725ddaf18e495d90c5'),
    "Pedeleose's story proves the point that courage is not motivated by fearlessness,": (
        'C10T4P2', 'cf72995932bf40dc65ed2db732267377dce4125285dc4d041246aa4b1da7cd06',
        '2e5e0c6c20ba2f5959fd96f29f0c7687194e828fd3025ba9cea3be245f424794'),
    'just as Pedeleose did by documenting his allegations.': (
        'C10T4P2', '56819d4a1ec038dff3cca2cad6cb7a3943881d524401f36302cb6b6391e0b200',
        'cb7e8b270d2560c4f3334ced83cdbd951e4f16d4d8a18cd4ea8d125a0f8c4396'),
    'There are two key fossils called Proganochelys quenstedti and Palaeochersis talampayensis dating from early dinosaur times,': (
        'C9T1P3', 'be5a969cdde7ea3615850eccb12126564ba11df464c604186cdcd47b8621cc73',
        '32726559515bac2f2d19da7fbba488d43b6a20de07c0b6e825b52e8a51981608'),
    'The bones of P. quenstedti and P. talampayensis leave us in no doubt.': (
        'C9T1P3', '7d7336e5cf5e52032f10bb6d78e4790c6e85b760acad2088a62370b0d428fbae',
        '056b3e390022678cc5d00eecfed9d052ffd84b997af7d88ad5b8bbd74bbf75ac'),
    'This suggests that modern land tortoises have not stayed on land continuously since the time of P. quenstedti and P. talampayensis.': (
        'C9T1P3', '53e6768b6b415ad85b9d82679927d446ea32fd7a15386ab2c91257aec306252e',
        '7456fb689f4d69ce706717a02ab61943600123f62e7b4c020db3f36d485e2ebb'),
    INHERE: ('C12T2P1', 'ce7ff06910181f0e051ce65099bd67eb51bebc0a8441a47e49e66c5381b4ea3c',
             '74b2f1a2187967e6f914f25ad4f5a1110185bd987c55a5818d6c912467768273'),
    TURKISH: ('C11T4P3', '792bdaeb051c144f3af101b2f8986d50f9b8b442797a323d799921819848f07f',
              'a511ec29a5b616c5e24faf7cb8a8ba22731b0e05cdf5856a56afc15c9ab78cd6'),
    DUTCH: ('C12T2P1', '8c6d338b48e1081edbb50438d2304e2ccdfb328bf9a9b1c65a4b18fda3aac505',
            'fc4872d711094a51e9191b3c9b9921e6359d736b44118776527831fd068ff2c8'),
}


# These intact originals have independent, exact-text listening evidence from the master.
RECHECKED = {
    "A Sumerian word like munintuma'a,": (
        'C11T4P3', '4095965bdc37c878faf335d5bf38d554aa3a8e06e5365dd1ffe854d886653f58',
        '8b8dd54b93beea54219006bd0e764102acbc0bdc7474cd7f9357d6663efb7154'),
    'sh, a,': (
        'C11T4P3', '8be811ba7a680a0b57f71a6205c101b0d816ead774ef2a08934441052df88019',
        '8f42321bc9133a7b807c73f93c5d05c3f7225cfee86783aa22a620172e491361'),
    'Regarding state subsidies for agriculture, Rokeya Kabir,': (
        'C12T2P1', '8387d5a95cc2d54ec433802a601f234d55d95230084f93b294f7ddcf210a038d',
        'b2f60cd08b3502e2737e82306f55d2cf8355b60bc9545dc69549631cd164b20e'),
    'Executive Director of Bangladesh Nari Progati Sangha,': (
        'C12T2P1', '8e412a5414ea6ece8147e8a240ed193542e495567b87da3c1ab246a07780f12f',
        '25a45ff6e2ec578e77c839a142c18a237469c48a1471fd0d56b1065c9a13de73'),
}
SOURCES = {**TAKES, **RECHECKED}


@lru_cache(maxsize=len(SOURCES))
def original(text):
    lesson, member, digest = SOURCES[text]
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
    if text in RECHECKED:
        if tokens == words(text):
            return True
        if text == 'sh, a,':
            return tokens == ['shh', 'a']
        if text.startswith('Executive Director of Bangladesh '):
            return (tokens[:4] == ['executive','director','of','bangladesh'] and
                    ''.join(tokens[4:]) in ('nariprogatisangha', 'nariprogatisanga'))
        return False
    if text in TAKES and TAKES[text][0] in ('C9T1P3', 'C10T4P2'):
        # Only the names in these seven archived takes may vary in transcription.
        # Keep both abbreviations, the conjunction, and every surrounding word.
        pattern = ' '.join(words(text))
        for name in ('proganochelys quenstedti', 'palaeochersis talampayensis',
                     'quenstedti', 'talampayensis', 'pedeleoses', 'pedeleose'):
            pattern = pattern.replace(name, r'[a-z]+(?: [a-z]+){0,5}')
        return re.fullmatch(pattern, ' '.join(tokens)) is not None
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
        if text not in RECHECKED:
            raise ValueError('The surrounding English words or a named example are missing')
        from aiden_boundaries import isolated
        for padding in (3200, 6400):
            padded = isolated(audio, padding=padding)
            if context_matches(text, words(padded)):
                first = padded
                break
        else:
            raise ValueError('The complete printed words were not recovered from this recording')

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
        # Mastering can raise the quieter edges of a source pause above the silence threshold.
        # A shorter quiet interval inside the same pause removes no speech.
        if not any(a - RATE * .05 <= start and end <= b + RATE * .05 for a, b in pauses):
            raise ValueError('A new interruption occurs inside the approved reading')
    field = 'rechecked_master_source' if text in RECHECKED else 'approved_english_reading'
    return {'text': text, 'heard': first, 'second_heard': second,
            'checked_internal_gaps': [[a / RATE, b / RATE] for a, b in gaps],
            field: {'source_sha256': SOURCES[text][2],
                    'min_correlation': round(float(similarity.min()), 6),
                    'mean_correlation': round(float(similarity.mean()), 6)}}


def checked_words(tokens, item):
    text = item.get('text')
    proof = item.get('rechecked_master_source' if text in RECHECKED else 'approved_english_reading', {})
    if (text in SOURCES and proof.get('source_sha256') == SOURCES[text][2]
            and proof.get('min_correlation', 0) >= .80 and proof.get('mean_correlation', 0) >= .93
            and context_matches(text, tokens)
            and tokens in [words(item.get(key, '')) for key in ('heard', 'second_heard')]):
        return words(text)
    return tokens
