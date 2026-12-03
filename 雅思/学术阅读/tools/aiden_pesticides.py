"""Recheck the two disputed terms in the CIBC sentence against the recorded speech."""
from aiden_boundaries import words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode

PHRASE = tuple(
    'cibc is also perfecting the technique for breeding parasites that prey on disapene scale insects '
    'notorious defoliants of fruit trees in the us and india'.split()
)
DASH = PHRASE.index('notorious')


def same_clause(reading, expected):
    if len(reading) != len(expected):
        return False
    return all(heard == printed
               or (printed == 'disapene' and heard in ('dissipine', 'disopene', 'disappear'))
               or (printed == 'defoliants' and heard == 'defoliance')
               for heard, printed in zip(reading, expected))


def verify(audio, first, second):
    readings = [words(first), words(second)]
    if (not all(same_clause(row, PHRASE) for row in readings)
            or not any('defoliants' in row for row in readings)
            or not any(set(row) & {'disapene', 'dissipine', 'disopene'} for row in readings)):
        raise ValueError(f'Unconfirmed CIBC sentence or scientific terms: {first!r} / {second!r}')
    timed = timed_words(audio)
    if not same_clause([word for word, _ in timed], PHRASE):
        raise ValueError('The timed reading differs outside the two disputed CIBC terms')
    anchors = dict(timed)
    proof = {}
    for label, left, right, target in (
            ('disapene scale', 'prey', 'insects', ('d', 'ɪ', 's', 'ɪ', 'p', 'iː', 'n', 's', 'k', 'eɪ', 'l')),
            ('defoliants of', 'notorious', 'fruit', ('d', 'ɪ', 'f', 'oʊ', 'l', 'ɪ', 'ə', 'n', 't', 's', 'ʌ', 'v'))):
        start, end = anchors[left], anchors[right]
        phones = tuple(phone for phone, _ in decode(audio[start:end]))
        if not any(phones[i:i + len(target)] == target for i in range(len(phones) - len(target) + 1)):
            raise ValueError(f'The recording does not confirm {label!r}: {phones}')
        proof[label] = dict(start_sample=start, end_sample=end, phones=phones)
    return proof
