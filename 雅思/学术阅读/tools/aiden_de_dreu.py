"""Check the psychologist's surname against the English interview and the two real Aiden takes."""
from functools import lru_cache
from itertools import product

from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound


RENDERINGS = ('De Dreu', 'de Drew', 'duh DROO', 'de Droo', 'duh Drew')
HINT = 'Read the psychologist’s surname as two connected syllables, with a weak first syllable and Drew rhyming with true.'
AMSTERDAM = tuple(('meanwhile carsten de dreu at the university of amsterdam in the netherlands '
                   'discovered that volunteers given oxytocin showed favoritism').split())
ACCORDING = ('according', 'to', 'de', 'dreu')
VERSION = 'de-dreu-amsterdam-v2'

# Include the dropped particle, missing stop or r, and the final vowel of the
# rejected recording in the competition. Unvoiced stops occur in the interview.
PHONES = {
    f'variant-{i}': ' '.join(part for part in (particle, onset, vowel) if part)
    for i, (particle, onset, vowel) in enumerate(product(
        ('D AH', 'D ER', 'T AH', 'D IH', 'D IY', ''),
        ('D R', 'T R', 'R', 'D'), ('UW', 'OW', 'AW', 'AH', 'EY')))
}


@lru_cache(maxsize=1)
def recognizer():
    context = {'carsten': 'K AA R S T AH N', 'to': 'T UW', 'ta': 'T AH',
               'is': 'IH Z', 'at': 'AE T', 'welcome': 'W EH L K AH M'}
    return grammar_decoder(PHONES, context, '[(carsten | to | ta)] {term} [(is | at | welcome)]')


def check_word(sample):
    key, score, start, end = locate_sound(sample, recognizer(), PHONES)
    phones = PHONES[key].split()
    if (len(phones) != 5 or phones[1] not in {'AH','IH'} or phones[-2:] != ['R', 'UW']
            or not .27 * RATE <= end - start <= 1.2 * RATE or score < .09):
        raise ValueError(f'Unclear particle or final vowel in De Dreu: {PHONES[key]}')
    if any(start < (a + b) / 2 < end for a, b in interior_gaps(sample)):
        raise ValueError('A pause interrupts the surname De Dreu')
    return {'phones': PHONES[key], 'score': round(score, 3), 'start': start / RATE, 'end': end / RATE}


def name_span(tokens):
    for i, word in enumerate(tokens):
        if word in {'dedrew', 'dedreu', 'deidreux'}:
            return i, i + 1
        if word in {'de', 'der', 'duh', 'du', 'da'} and tokens[i + 1:i + 2] in (['drew'], ['dreu'], ['dreux'], ['dru'], ['droo']):
            return i, i + 2
    raise ValueError('The speech recognizer could not locate De Dreu')


def amsterdam_pause(expected, left, right, start, end, name):
    """Require the complete, acoustically verified surname on one side of the gap."""
    if tuple(expected) != AMSTERDAM or not left or not right:
        return False
    before_name = end <= round(name['start'] * RATE)
    if not before_name and start < round(name['end'] * RATE):
        return False
    side = right if before_name else left
    try:
        first, last = name_span(side)
    except ValueError:
        return False
    corrected = side[:first] + ['de', 'dreu'] + side[last:]
    whole = left + corrected if before_name else corrected + right
    if whole[:4] == ['meanwhile', 'karsten', 'de', 'dreu']:
        whole[1] = 'carsten'
    return tuple(whole) == AMSTERDAM


def confirmed_final_vowel(proof):
    vowel = proof.get('final_vowel', {})
    return (vowel.get('phones') in (['d', 'ɹ', 'uː'], ['d', 'r', 'uː'])
            and vowel.get('end', 0) - vowel.get('start', 0) >= .09)


def verify(audio, text, first, second):
    expected = words(text)
    start, end = name_span(expected)
    def check_context(tokens):
        left, right = name_span(tokens)
        before, after = tokens[:left], tokens[right:]
        if expected[:start] == ['meanwhile', 'carsten'] and before == ['meanwhile', 'karsten']:
            before = expected[:start]
        if before != expected[:start] or after != expected[end:]:
            raise ValueError('The words surrounding De Dreu differ from the printed phrase')
        return left, right

    check_context(words(first))
    check_context(words(second))
    timed = timed_words(audio)
    left, right = check_context([w for w, _ in timed])
    lo = max(0, timed[left][1] - round(.1 * RATE))
    hi = min(len(audio), timed[right][1] + round(.07 * RATE)) if right < len(timed) else len(audio)
    result = check_word(audio[lo:hi])
    for edge in ('start', 'end'):
        result[edge] = round(lo / RATE + result[edge], 3)
    if tuple(expected) == ACCORDING:
        import numpy as np
        from aiden_indus_names import decode
        phones = decode(audio)
        if [p for p, _ in phones[-3:]] not in (['d', 'ɹ', 'uː'], ['d', 'r', 'uː']):
            raise ValueError('The final consonants or vowel of De Dreu are incomplete')
        onset = round(phones[-1][1] * RATE)
        voiced = np.flatnonzero(np.abs(audio[onset:]) > max(.002, .04 * float(np.max(np.abs(audio)))))
        if not len(voiced) or voiced[-1] < round(.09 * RATE):
            raise ValueError('The final vowel of De Dreu ends early')
        result['final_vowel'] = dict(phones=[p for p, _ in phones[-3:]], start=phones[-1][1],
                                     end=(onset + int(voiced[-1])) / RATE)
    return result
