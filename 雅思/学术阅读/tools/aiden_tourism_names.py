"""Check Scott Meis's surname against Ottawa and Toronto recordings of his family's name."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


MEIS = ('meis', 'nineteen', 'ninety', 'two')
VERSION = 'meis-family-phonemes-v2'
RENDERINGS = ('Meese', 'Meece')
HINT = ('Say Meis in one syllable, /miːs/, rhyming with geese. '
        'Start with m, hold the ee vowel, and release an unvoiced s before nineteen ninety-two.')
SPELLINGS = {'meis', 'meese', 'meece', 'mies', 'mees', 'mease'}
_CONTRASTS = {name: phones for name, phones in forms(
    ('M', 'N', ''), ('IY', 'AY', 'EY', 'EH', 'IH', 'AE', 'OW'), ('Z', 'S', '', 'T S', 'F')
).items() if phones}
_YEAR = {'nineteen': 'N AY N T IY N', 'ninety': 'N AY N T IY', 'two': 'T UW'}


@lru_cache(maxsize=2)
def _reader(in_context):
    return grammar_decoder(_CONTRASTS, _YEAR if in_context else {},
                           '{term} nineteen ninety two' if in_context else '{term}')


def _surname(sample, *, in_context=False):
    labels = decode(sample)
    phones = [p for p, _ in labels]
    # The Ottawa announcer's second sibilant is transcribed as z when the
    # following word is included. Locate the fricative in context and require
    # its identity independently on the isolated surname below.
    if in_context:
        aligned = (len(phones) >= 4 and phones[0] == 'm' and phones[1] in {'i', 'iː', 'ɪ'}
                   and phones[2] in {'s', 'z'} and phones[3] == 'n')
    else:
        aligned = len(phones) == 3 and phones[0] == 'm' and phones[1] in {'i', 'iː'} and phones[2] == 's'
    if not aligned:
        raise ValueError(f'The opening, vowel or final fricative of Meis is unclear: {phones}')
    label, probability, start, end = locate_sound(sample, _reader(in_context), _CONTRASTS)
    if (_CONTRASTS[label] != 'M IY S' or probability < .12 or end - start < .17 * RATE
            or any(start < (a + b) / 2 < end for a, b in interior_gaps(sample))):
        raise ValueError(f'The measured surname differs from the recorded family pronunciation: {_CONTRASTS[label]}')
    return dict(phones=_CONTRASTS[label], probability=round(probability, 3),
                start_sample=start, end_sample=end, open_phones=labels)


def matches_citation(tokens):
    return bool(tokens and tokens[0] in SPELLINGS and tuple(tokens[1:]) == MEIS[1:])


def confirmed_opening(item):
    proof = item.get('meis_reading', {})
    return (proof.get('term') == 'meis'
            and all(proof.get(key, {}).get('phones') == 'M IY S' for key in ('context', 'isolated'))
            and all(matches_citation(words(item.get(key, ''))) for key in ('heard', 'second_heard')))


def verify(audio, first, second):
    readings = [words(first), words(second)]
    if any(len(tokens) != len(MEIS) or tuple(tokens[1:]) != MEIS[1:] for tokens in readings):
        raise ValueError(f'The surname or the year in the tourism citation is incomplete: {first!r} / {second!r}')
    whole = _surname(audio, in_context=True)
    # Preserve the sibilant up to its acoustic boundary. The year may be
    # transcribed as one number, so its text timestamp need not mark this edge.
    boundary = round(whole['open_phones'][3][1] * RATE)
    if boundary <= whole['start_sample'] or boundary < whole['end_sample'] - .06 * RATE:
        raise ValueError('The surname and the following year cannot be separated for review')
    pauses = {}
    try:
        isolated = _surname(audio[:boundary])
    except ValueError as error:
        # A long comma pause changed m to n in one isolated decoding. Keep the
        # complete fricative and three amounts of recorded quiet, well before the next n.
        gap = next(((a, b) for a, b in interior_gaps(audio)
                    if abs(a - whole['end_sample']) <= .04 * RATE and b - a >= .30 * RATE
                    and abs(b - boundary) <= .06 * RATE), None)
        if not gap or whole['open_phones'][1][0] not in {'i', 'iː'} or whole['open_phones'][2][0] != 's':
            raise
        cuts = [gap[0] + round(pad * RATE) for pad in (.12, .16, .20)]
        windows = [dict(end_of_window=cut, **_surname(audio[:cut])) for cut in cuts]
        isolated = windows[1]
        pauses = dict(comma_gap=list(gap), quiet_windows=windows, next_onset_window_issue=str(error))
    if not all(matches_citation(tokens) for tokens in readings):
        raise ValueError(f'The two independent readings do not identify Meis: {first!r} / {second!r}')
    return dict(term='meis', context=whole, isolated=isolated, readings=[first, second], **pauses)
