"""Check the surname in the printed Boekaerts citation against the Dutch spoken reference."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PHRASE = ('in', 'boekaerts')
VERSION = 'boekaerts-citation-v1'
WRITTEN = {'boekaerts', 'boekarts', 'bookarts', 'bucharts', 'book arts'}
CONTRASTS = forms(('B', ''), ('UW', 'UH', 'OY', 'OW', 'IY'), ('K', 'G', 'L K', ''),
                  ('AA R', 'AA', 'ER', 'AE', 'EH'), ('T S', 'D Z', 'T', 'S', ''))
FULL = {'B UW K AA R T S', 'B UH K AA R T S'}


def matches_pair(heard):
    if len(heard) != 2 or any(not tokens or tokens[0] != 'in' for tokens in heard):
        return False
    spellings = {' '.join(tokens[1:]) for tokens in heard}
    # The isolated MP3 reader writes Buchts. The second reader retains both
    # syllables and both acoustic windows must independently identify the name.
    return (spellings == {'bucharts', 'bouquarts'}
            or bool(spellings & WRITTEN) and spellings <= WRITTEN | {'buchts'})


@lru_cache(maxsize=1)
def decoder():
    return grammar_decoder(CONTRASTS, {'in': 'IH N', 'and': 'AE N D'}, '[in | and] {term}')


def full_sequence(symbols):
    return (symbols[:3] == ['ɪ', 'n', 'b'] and len(symbols) >= 8 and symbols[3] in {'uː', 'u', 'ʊ'}
            and symbols[4] == 'k' and symbols[5:-2] in (['ɑːɹ'], ['ɑː', 'ɹ'], ['ɑ', 'ɹ'])
            and symbols[-2:] == ['t', 's'])


def verify(audio, first, second):
    if not matches_pair([words(first), words(second)]):
        raise ValueError(f'The preposition or the cited name differs: {first!r} / {second!r}')
    sequence = decode(audio)
    symbols = [symbol for symbol, _ in sequence]
    if not full_sequence(symbols) or interior_gaps(audio):
        raise ValueError(f'Incomplete or different In Boekaerts: {symbols}')
    onset = sequence[2][1]
    readings = []
    for lead in (.055, .025):
        offset = max(0, round((onset - lead) * RATE))
        label, probability, start, end = locate_sound(audio[offset:], decoder(), CONTRASTS)
        phones = CONTRASTS[label]
        if phones not in FULL or probability < .12 or end - start < .27 * RATE:
            raise ValueError(f'The surname sounds like {phones} in the competing-word test')
        readings.append(dict(phones=phones, confidence=round(float(probability), 3),
                             start=(start + offset) / RATE, end=(end + offset) / RATE))
    return dict(heard=[first, second], free=symbols, readings=readings)


def confirmed(item, tokens=None):
    if tuple(words(item.get('text', ''))) != PHRASE:
        return False
    proof = item.get('boekaerts_reading', {})
    heard = [words(read) for read in proof.get('heard', [])]
    readings = proof.get('readings', [])
    return (matches_pair(heard)
            and (tokens is None or list(tokens) in heard) and full_sequence(proof.get('free', []))
            and len(readings) == 2 and all(row.get('phones') in FULL and row.get('confidence', 0) >= .12
                                         and row.get('end', 0) - row.get('start', 0) >= .27 for row in readings))
