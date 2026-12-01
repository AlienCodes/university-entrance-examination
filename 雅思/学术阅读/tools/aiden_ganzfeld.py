"""Verify the disputed ganzfeld terms and author attribution in the telepathy passage."""
from functools import lru_cache
from itertools import product

from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound


# The two English recordings by Vealhurl give G AA N Z and G AE N Z.
# Competing long vowels and abbreviated endings come from the rejected takes.
FIRST = ('G AE N T S','G AA N T S','G AE N S','G AA N S','G AE N Z','G AA N Z',
         'G AH N Z','G EH N Z','G IH N Z','JH EH N Z','JH AE N Z','K AE N S',
         'G OW N S','G AY N S','G AO N S','G AE N','G AA N','')
LAST = ('F EH L D','F EH L T','F IY L D','F EH L','F EH D','F AH L','')
FORMS = {f'form-{i}': (a+' '+b).strip() for i,(a,b) in enumerate(product(FIRST,LAST)) if a or b}
SPELLINGS = {'ganzfeld','gansfeld','gensfeld'}
HINT = ('Read ganzfeld in two joined syllables. Begin with a hard g as in garden. '
        'Keep the l and final stop in feld, rhyming with held.')

RESULTS = tuple('results from hundreds of autoganzfeld tests were studied by honorton in a meta analysis'.split())
CREDIT = ('the', 'american', 'parapsychologist', 'charles', 'honorton')
TYPICAL_STUDY = tuple('its unlikely to be detected by a typical ganzfeld study involving around forty people'.split())
HONORTON_SPELLINGS = {'honorton', 'honerton', 'onorton', 'onerton'}
CREDIT_SPELLINGS = HONORTON_SPELLINGS | {'onurton'}


@lru_cache(maxsize=2)
def honorton_decoders(credit):
    # Ray Hyman names his colleague in episode 43 of The Skeptics' Guide to the Universe.
    # Contrast the vowel onset, the unstressed middle syllable, and the full final syllable.
    alternatives = set()
    for onset, ending in product(('AA', 'AO'), ('T AH N', 'T IH N', 'T N')):
        for start in (onset, 'HH '+onset, 'EH', 'AH', 'OW', 'IH', 'HH', ''):
            alternatives.add(' '.join(filter(None, (start, 'N ER', ending))))
        for middle in ('N', 'ER', 'N AH', 'N AH R', 'N AO R', 'M ER', ''):
            alternatives.add(' '.join(filter(None, (onset, middle, ending))))
        for tail in ('D AH N', 'D IH N', 'S AH N', 'AH N', 'T AA N', 'T AH', 'T', ''):
            alternatives.add(' '.join(filter(None, (onset, 'N ER', tail))))
    sounds = {f'name{i}': phones for i, phones in enumerate(sorted(alternatives))}
    neighbours = {'by': 'B AY', 'in': 'IH N', 'a': 'AH', 'charles': 'CH AA R L Z'}
    rule = 'charles {term}' if credit else 'by {term} in a'
    return sounds, grammar_decoder(sounds, neighbours, rule), grammar_decoder(sounds, {}, '{term}')


def honorton_readings(audio, timed, expected):
    if expected not in (CREDIT, RESULTS):
        raise ValueError('Unrecognized printed context for Honorton')
    credit = expected == CREDIT
    index = expected.index('honorton')
    if (len(timed) != len(expected)
            or timed[index][0] not in (CREDIT_SPELLINGS if credit else HONORTON_SPELLINGS)
            or timed[index-1][0] != expected[index-1]
            or tuple(word for word, _ in timed[index+1:index+4]) != expected[index+1:index+4]):
        raise ValueError('Missing printed neighbours around Honorton')
    sounds, context, isolated_name = honorton_decoders(credit)
    low = max(0, timed[index-1][1] - 480)
    high = len(audio) if credit else min(len(audio), timed[index+3][1] + 160)
    proof = []
    for model in (context, isolated_name):
        label, score, left, right = locate_sound(audio[low:high], model, sounds)
        start, end = low + left, low + right
        if (sounds[label] not in ('AA N ER T IH N', 'AA N ER T AH N', 'AA N AH T IH N', 'AA N AH T AH N')
                or score < .16 or end-start < .34*RATE
                or any(start < (a+b)//2 < end for a,b in interior_gaps(audio))):
            raise ValueError('Incomplete or different pronunciation of Honorton: '+sounds[label])
        proof.append(dict(phones=sounds[label], confidence=round(score,3), start=start/RATE, end=end/RATE))
        low, high = max(0,start-400), min(len(audio),end+400)
    if any(abs(proof[0][edge] - proof[1][edge]) > .10 for edge in ('start','end')):
        raise ValueError('Disagreement over the audible boundaries of Honorton')
    return proof


def verify_credit(audio, first, second):
    timed = timed_words(audio)
    readings = [words(first), words(second)]
    if not any(tuple(reading) == CREDIT for reading in readings):
        raise ValueError('Neither reader identified Charles Honorton in the full attribution')
    for tokens in [*readings, [word for word, _ in timed]]:
        if tuple(tokens[:-1]) != CREDIT[:-1] or tokens[-1] not in CREDIT_SPELLINGS:
            raise ValueError('The parapsychologist attribution differs from the printed phrase')
    return 'honorton_reading', dict(name='honorton', readings=honorton_readings(audio, timed, CREDIT))


@lru_cache(maxsize=1)
def recognizer():
    return grammar_decoder(FORMS, {}, '{term}')


def check_sound(sample, model=None):
    label, confidence, start, end = locate_sound(sample, recognizer() if model is None else model, FORMS)
    phones = FORMS[label].split()
    if (phones[:3] not in (['G','AE','N'], ['G','AA','N'])
            or phones[3:-4] not in (['Z'], ['S'], ['T','S'])
            or phones[-4:] not in (['F','EH','L','D'], ['F','EH','L','T'])
            or confidence < .13 or not .35*RATE <= end-start <= 1.3*RATE
            or any(start < (a+b)/2 < end for a,b in interior_gaps(sample))):
        raise ValueError('Incomplete or different pronunciation of ganzfeld: '+FORMS[label])
    return dict(phones=FORMS[label], confidence=round(confidence,3), start=start/RATE, end=end/RATE)


@lru_cache(maxsize=1)
def study_decoder():
    return grammar_decoder(FORMS, {'typical': 'T IH P AH K AH L', 'study': 'S T AH D IY'}, 'typical {term} study')


def study_reading(audio, timed, index):
    # The time stamp for study can include its onset in an isolated word cut.
    # Locate ganzfeld between both printed neighbours before isolating its syllables.
    begin = max(0, timed[index-1][1] - round(.06*RATE))
    end = min(len(audio), timed[index+2][1] + round(.02*RATE))
    context = check_sound(audio[begin:end], study_decoder())
    left = begin + round(context['start']*RATE)
    right = begin + round(context['end']*RATE)
    low = max(0, left-round(.025*RATE))
    isolated = check_sound(audio[low:min(len(audio), right+round(.025*RATE))])
    for edge in ('start', 'end'):
        context[edge] = round(context[edge]+begin/RATE, 3)
        isolated[edge] = round(isolated[edge]+low/RATE, 3)
    if (min(context['confidence'], isolated['confidence']) < .16
            or any(abs(context[e]-isolated[e]) > .10 for e in ('start','end'))):
        raise ValueError('The two acoustic windows disagree on the word boundaries or confidence for ganzfeld study')
    return dict(**context, isolated=isolated)


def complete_context(expected, tokens, index):
    return (len(tokens) == len(expected) and tokens[index] in SPELLINGS
            and tokens[:index] == expected[:index] and tokens[index+1:] == expected[index+1:])


def pause_outside_name(expected, before, after, start, end, proof):
    index = expected.index('ganzfeld')
    if not before or not after or not complete_context(expected, before + after, index):
        return False
    windows = (proof, proof.get('isolated', proof))
    if len(before) <= index:
        return end <= round(min(w['start'] for w in windows) * RATE)
    return start >= round(max(w['end'] for w in windows) * RATE)


def verify(audio, expected, first, second):
    index = expected.index('ganzfeld')
    timed = timed_words(audio)
    for tokens in (words(first), words(second), [word for word, _ in timed]):
        if not complete_context(expected, tokens, index):
            raise ValueError('The context or the position of ganzfeld differs from the paper')
    if tuple(expected) == TYPICAL_STUDY:
        return study_reading(audio, timed, index)
    lo = max(0,timed[index][1] - round(.08*RATE))
    hi = timed[index+1][1] if index+1 < len(timed) else len(audio)
    proof = check_sound(audio[lo:hi])
    for edge in ('start','end'):
        proof[edge] = round(proof[edge]+lo/RATE,3)
    return proof
