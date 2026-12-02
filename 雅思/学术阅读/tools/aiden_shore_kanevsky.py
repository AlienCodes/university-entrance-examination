"""Check both authors and the conjunction in the gifted-learning citation."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PHRASE = ('shore', 'and', 'kanevsky')
VERSION = 'shore-kanevsky-citation-v1'
SHORE = {key: value for key, value in forms(
    ('SH', 'JH', 'CH', 'S', ''), ('AO R', 'UH R', 'UW R', 'ER', 'AO', 'OW', ''), ('', 'N', 'NG')
).items() if value}
KANEVSKY = forms(('K AH N', 'K EH N', 'K IH N', 'K N', 'K OW N', 'K AH', 'G AH N'),
                 ('EH V', 'AA V', 'IY V', 'AE V', 'EH F', 'EH', ''),
                 ('S K IY', 'Z G IY', 'S T IY', 'S IY', 'S K', ''))
SHORE_PHONES = {'SH AO R'}
KANEVSKY_PHONES = {'K AH N EH V S K IY', 'K EH N EH V S K IY'}


def full_text(tokens):
    return len(tokens) == 3 and tokens[:2] == ['shore', 'and'] and tokens[2] in {
        'kanevsky', 'kenevsky', 'konevsky'}


def complete_phones(symbols):
    # The free decoder can merge the r into the vowel in the film encode.
    # Both competing Shore windows must still distinguish it from a missing r.
    return (symbols[:2] == ['ʃ', 'oː'] and symbols[2:-8] in (['ɹ', 'æ', 'n'], ['æ', 'n'])
            and symbols[-8:] in (['k', 'ə', 'n', 'ɛ', 'v', 's', 'k', 'i'],
                                 ['k', 'e', 'n', 'ɛ', 'v', 's', 'k', 'i']))


@lru_cache(maxsize=1)
def decoders():
    return (grammar_decoder(SHORE, {}, '{term}'), grammar_decoder(KANEVSKY, {}, '{term}'))


def qualified(readings, allowed, confidence, seconds):
    return (len(readings) == 2 and all(row.get('phones') in allowed
            and row.get('confidence', 0) >= confidence
            and row.get('end', 0) - row.get('start', 0) >= seconds for row in readings))


def verify(audio, first, second):
    if not all(full_text(words(reading)) for reading in (first, second)):
        raise ValueError(f'The two surnames or their conjunction differ: {first!r} / {second!r}')
    seq = decode(audio)
    symbols = [phone for phone, _ in seq]
    if not complete_phones(symbols) or interior_gaps(audio):
        raise ValueError(f'Incomplete Shore and Kanevsky: {symbols}')
    conjunction = seq[symbols.index('æ')][1]
    surname = seq[-8][1]
    end = len(audio) / RATE
    shore, kanevsky = decoders()
    checks = (
        (SHORE, shore, [(0, conjunction - .01), (0, conjunction + .01)], SHORE_PHONES, .40, .27),
        (KANEVSKY, kanevsky, [(surname - .055, end), (surname - .025, end)], KANEVSKY_PHONES, .12, .50),
    )
    results = []
    for variants, decoder, spans, allowed, confidence, seconds in checks:
        readings = []
        for start, stop in spans:
            offset = max(0, round(start * RATE))
            label, probability, begin, finish = locate_sound(audio[offset:round(stop * RATE)], decoder, variants)
            readings.append(dict(phones=variants[label], confidence=round(float(probability), 4),
                                 start=(offset + begin) / RATE, end=(offset + finish) / RATE))
        if not qualified(readings, allowed, confidence, seconds):
            raise ValueError(f'The competing surname readings differ: {readings}')
        results.append(readings)
    return dict(heard=[first, second], free=symbols, shore=results[0], kanevsky=results[1])


def confirmed(item, tokens=None):
    proof = item.get('shore_kanevsky_reading', {})
    heard = [words(t) for t in proof.get('heard', [])]
    return (tuple(words(item.get('text', ''))) == PHRASE and len(heard) == 2 and all(map(full_text, heard))
            and (tokens is None or list(tokens) in heard) and complete_phones(proof.get('free', []))
            and qualified(proof.get('shore', []), SHORE_PHONES, .40, .27)
            and qualified(proof.get('kanevsky', []), KANEVSKY_PHONES, .12, .50))
