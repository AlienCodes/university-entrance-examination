"""Verify the fourteen Turkish syllables in the language passage with a Turkish character recognizer."""
from functools import lru_cache
from itertools import groupby
import json
from pathlib import Path

PRINTED = 'şehirliliştiremediklerimizdensiniz'
ORAL = 'shehirlilishtiremediklerimizdensiniz'
SYLLABLES = ('şe', 'hir', 'li', 'liş', 'ti', 're', 'me', 'dik', 'le', 'ri', 'miz', 'den', 'si', 'niz')
IPA = 'ʃe.hiɾ.li.liʃ.ti.ɾe.me.dik.le.ɾi.miz.den.si.niz'
# The native decoder recovered the opening through şehirliliştir in take
# 826006 and the ending emediklerimizdensiniz in take 827003. Use both
# spellings in the input to a single new take of the complete English phrase.
RENDERINGS = (PRINTED, 'шехирлилиштирemedikleri-miz-den-siniz', 'шехирли лиштирemedikleri-miz-den-siniz',
              'шехирлилиштирэмэдиклеримиздэнсиниз', 'шехирли лиштире медиклеримизден синиз',
              'şehirli-liştiremediklerimizden-siniz', 'шехирли лиштирэ мэдиклеримизден синиз',
              'şehirli-liştiremedikleri-miz-den-siniz')
PREVIOUS_RENDERINGS = ('шехирли лиштирэ мэдиклеримизден see-neez', 'шехирли лиштирэ мэдиклеримизден siniz')
HINT = ('Read the introductory English words in the same voice. The Turkish example that follows is '
        'one continuous word with fourteen evenly linked syllables: '
        f'{"-".join(SYLLABLES)}. Say /{IPA}/. '
        'Use short, clear Turkish vowels throughout. In hir use h as in here, then li, then liş with sh, '
        'linked straight into ti. Give re and me the short e of met. Close dik before le. Carry the voiced z '
        'of miz directly into the d of den. Finish with si-niz and keep the final z voiced as in knees. '
        'Keep the whole word on one breath without pausing.')
MODEL = Path(__file__).resolve().parents[3] / 'tools/tts/models/ielts-turkish-ctc'


def example_spelling(text):
    prefix = 'the turkish word '
    line = text.strip().rstrip('.,;:!?').strip().casefold()
    if line.startswith(prefix):
        spelling = line[len(prefix):]
        if spelling == ORAL or spelling in RENDERINGS or spelling in PREVIOUS_RENDERINGS:
            return spelling
    return None


@lru_cache(maxsize=1)
def recognizer(model_dir=MODEL):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(model_dir / 'model_int8.onnx'), opts, providers=['CPUExecutionProvider'])
    vocab = json.loads((model_dir / 'vocab.json').read_text())
    return session, {int(index): char for char, index in vocab.items()}


def check_word(sample):
    import numpy as np
    from aiden_boundaries import RATE, interior_gaps

    session, characters = recognizer()
    if len(sample) < RATE // 2:
        raise ValueError('Incomplete Turkish recording')
    data = ((sample - sample.mean()) / np.sqrt(sample.var() + 1e-7))[None].astype('float32')
    inputs = {key.name: data if key.type == 'tensor(float)' else np.ones(data.shape, dtype='int64')
              for key in session.get_inputs()}
    logits = session.run(None, inputs)[0][0]
    spans = []
    for symbol, frames in groupby(enumerate(np.argmax(logits, axis=1)), key=lambda row: int(row[1])):
        positions = [i for i, _ in frames]
        char = characters[symbol]
        if char not in {'<s>', '</s>', '<pad>', '|'}:
            # The convolution covers 400 samples; successive logits are 320 samples apart.
            spans.append((char, positions[0] * 320, min(len(sample), positions[-1] * 320 + 400)))
    heard = ''.join(char for char, _, _ in spans)
    if heard != PRINTED:
        raise ValueError(f'Turkish recognizer did not hear the entire printed word: {heard!r}')
    start, end = spans[0][1], spans[-1][2]
    if any(start < (a + b) / 2 < end for a, b in interior_gaps(sample)):
        raise ValueError('A pause interrupts the Turkish word')
    return {'heard': heard, 'syllables': list(SYLLABLES), 'start': start / RATE, 'end': end / RATE}


def verify(audio, text, first, second):
    from aiden_boundaries import RATE, words
    from aiden_ceylonese import timed_words

    expected = words(text)
    if expected != ['the', 'turkish', 'word', ORAL]:
        raise ValueError('Unexpected English context for the Turkish word')
    for hypothesis in (first, second):
        if words(hypothesis)[:3] != expected[:3]:
            raise ValueError('The spoken introduction to the Turkish example is incomplete')
    timed = timed_words(audio)
    if len(timed) <= 3 or [w for w, _ in timed[:3]] != expected[:3]:
        raise ValueError('Cannot locate the start of the Turkish word after its English introduction')
    # English timestamps sometimes include the d from "word". Each small crop
    # must still contain all 34 letters in ordinary, unconstrained Turkish recognition.
    errors = []
    for padding in (.08, .0, .14):
        lo = max(0, timed[3][1] - round(padding * RATE))
        try:
            result = check_word(audio[lo:])
        except ValueError as error:
            errors.append(str(error))
            continue
        for edge in ('start', 'end'):
            result[edge] = round(result[edge] + lo / RATE, 3)
        return result
    raise ValueError(' / '.join(dict.fromkeys(errors)))
