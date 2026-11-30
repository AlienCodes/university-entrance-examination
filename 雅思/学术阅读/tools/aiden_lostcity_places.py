"""Check the two place names against the recorded Peruvian pronunciations in C12T2P2."""
from functools import lru_cache
from itertools import product

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound


VITCOS = tuple(words('His goal was to locate the remains of a city called Vitcos,'))
URUBAMBA = tuple(words("and Bingham's plan was to descend from this plateau along the valley of the Urubamba river,"))
PHRASES = (VITCOS, URUBAMBA)
VERSION = 'lost-city-vitcos-urubamba-2'
SPELLINGS = {
    'vitcos': {'vitcos', 'vitkos', 'vitkoz', 'vit kos', 'vittkos', 'vitt coase', 'vit coase'},
    'urubamba': {'urubamba', 'uru bamba', 'u rubamba', 'orubamba', 'ooh roo bamba', 'ooh ru bamba'},
}


def complete(expected, actual, name):
    """Only spelling or segmentation of the measured name can differ."""
    if name not in expected:
        return tuple(actual) == expected
    index = expected.index(name)
    stop = len(actual) - len(expected[index+1:])
    return (tuple(actual[:index]) == expected[:index] and tuple(actual[stop:]) == expected[index+1:]
            and ' '.join(actual[index:stop]) in SPELLINGS[name])


@lru_cache(maxsize=2)
def vitcos_decoder(anchored):
    forms = {}
    for stem, vowel, tail in product(('V IH T', 'V IH', 'B IY T', 'W IH T'),
                                     ('OW', 'UW', 'AA'), ('S', 'Z', 'S T', 'SH', '')):
        forms[f'form{len(forms)}'] = (f'{stem} K {vowel} {tail}').strip()
    context = {'called': 'K AO L D', 'culled': 'K AH L D'} if anchored else {}
    rule = '[called | culled] {term}' if anchored else '{term}'
    return grammar_decoder(forms, context, rule), forms


def vitcos(audio, called):
    # Keeping 'called' in the open decode preserves the word-internal t before k.
    # The same two competing windows separate the /s/, /z/ and /st/ recordings.
    start = max(0, called - round(.03*RATE))
    speech = [(p, start + round(t*RATE)) for p, t in decode(audio[start:])]
    if [p for p, t in speech[-6:]] != ['v', 'ɪ', 't', 'k', 'oʊ', 's']:
        raise ValueError(f'Unclear consonant cluster or ending in Vitcos: {speech[-8:]}')
    onset = speech[-6][1]
    found = []
    for left, anchored in ((max(0, onset-round(.04*RATE)), False), (start, True)):
        dec, forms = vitcos_decoder(anchored)
        label, score, a, b = locate_sound(audio[left:], dec, forms)
        # In the anchored crop the HMM can include the release of 'called'.
        # Its interval must cover both the independently located name onset
        # and the final fricative, without starting before the anchor.
        if (forms[label] != 'V IH T K OW S' or a+left < start or a+left > onset+RATE//12
                or b+left < speech[-1][1]-RATE//40):
            raise ValueError(f'Competing reading of Vitcos: {forms[label]} at {a+left}')
        found.append({'samples':[a+left, b+left], 'phones':forms[label], 'score':score})
    return dict(open_context=speech[-9:], competing=found, samples=[onset, len(audio)])


def confirmed_vitcos_ending(item):
    proof = item.get('lost_city_place', {})
    if (tuple(words(item['text'])) != VITCOS or proof.get('name') != 'vitcos'
            or not all(complete(VITCOS, words(item.get(key, '')), 'vitcos') for key in ('heard', 'second_heard'))):
        return False
    ending = proof.get('open_context', [])[-6:]
    measurements = proof.get('competing', [])
    return ([p for p, _ in ending] == ['v', 'ɪ', 't', 'k', 'oʊ', 's']
            and len(measurements) == 2 and all(row.get('phones') == 'V IH T K OW S'
                and row['samples'][0] <= ending[0][1]+RATE//12
                and row['samples'][1] >= ending[-1][1]-RATE//40 for row in measurements))


@lru_cache(maxsize=1)
def final_vowel_decoder():
    forms = {'broad':'B AA', 'front':'B AE', 'mid':'B EH', 'raised':'B AH',
             'rhotic':'B ER', 'rounded':'B AO', 'missing':'AA'}
    return grammar_decoder(forms, {'river':'R IH V ER'}, '{term} river'), forms


def urubamba(audio, article):
    # The speaker from Peru and the US geographical dictionary both have two
    # rounded u vowels followed by an open vowel, m and a second b. Keep river
    # inside both windows so that its onset cannot stand in for the final syllable.
    target = ({'u', 'uː'}, {'ɹ', 'r'}, {'u', 'uː'}, {'b'}, {'a', 'ɑ', 'ɑː'}, {'m'},
              {'b'}, {'a', 'aː', 'ɑ', 'ɑː', 'ɑːɹ'}, {'ɹ', 'r'}, {'ɪ'}, {'v'}, {'ɚ', 'ə', 'ɹ'})
    found = []
    disputed = []
    for left in (0, max(0, article-round(.03*RATE))):
        speech = [(p, left+round(t*RATE)) for p, t in decode(audio[left:])]
        ending = speech[-len(target):]
        different = [i for i, ((p, t), group) in enumerate(zip(ending, target)) if p not in group]
        if len(ending) != len(target) or (different and (different != [7] or ending[7][0] != 'æ')):
            raise ValueError(f'Unclear vowels, medial consonants or following river: {ending}')
        if different:
            disputed.append(left)
        found.append(ending)
    result = dict(whole_and_article_windows=found, samples=[found[0][0][1], found[0][8][1]])
    if disputed:
        if len(disputed) != 1:
            raise ValueError('Neither main window confirms the final open vowel of Urubamba')
        # The native and dictionary recordings separate final ba from the stressed
        # bam. When one window hears /æ/, require two complete name-plus-river
        # readings and an independent broad-versus-front test at the last b.
        additional = []
        for lead in (.05, .02):
            low = max(0, found[0][0][1]-round(lead*RATE))
            observed = [(p, low+round(t*RATE)) for p, t in decode(audio[low:])][-len(target):]
            if len(observed) != len(target) or not all(p in group for (p, t), group in zip(observed, target)):
                raise ValueError(f'Unconfirmed final syllable before river: {observed}')
            additional.append(observed)
        low = max(0, found[0][6][1]-round(.04*RATE))
        dec, forms = final_vowel_decoder()
        label, score, a, b = locate_sound(audio[low:], dec, forms)
        if (label != 'broad' or low+a > found[0][7][1]
                or low+b < found[0][8][1]-round(.09*RATE)):
            raise ValueError(f'Competing final syllable before river: {forms[label]}')
        result['final_vowel'] = dict(open_windows=additional, phones=forms[label],
                                     samples=[low+a, low+b], score=score)
    return result


def verify(audio, text, first):
    expected = tuple(words(text))
    name = 'vitcos' if expected == VITCOS else 'urubamba'
    timed = timed_words(audio)
    second = independent(audio)
    if (expected not in PHRASES or not all(complete(expected, actual, name)
            for actual in (words(first), words(second), [w for w,t in timed]))):
        raise ValueError(f'Words surrounding {name} differ: {first!r} / {second!r} / {[w for w,t in timed]}')
    before = expected.index(name)-1
    witness = (vitcos if name == 'vitcos' else urubamba)(audio, timed[before][1])
    sides = []
    for start, end in interior_gaps(audio):
        if witness['samples'][0] < (start+end)//2 < witness['samples'][1]:
            raise ValueError(f'A pause splits {name}')
        padding = min(round(.08*RATE), (end-start)//2)
        pairs = [(reader(audio[:start+padding]), reader(audio[end-padding:]))
                 for reader in (isolated, independent)]
        cuts = [i for i in range(1, len(expected)) if all(
            complete(expected[:i], words(left), name) and complete(expected[i:], words(right), name)
            for left, right in pairs)]
        if len(cuts) != 1:
            raise ValueError(f'Uncertain words on either side of a pause near {name}: {pairs}')
        if name == 'urubamba' and cuts[0] != expected.index('along'):
            raise ValueError(f'The pause splits a grammatical group in the Urubamba phrase: {pairs}')
        sides.append({'seconds':[round(start/RATE,3), round(end/RATE,3)], 'word_index':cuts[0], 'readings':pairs})
    witness.update(name=name, pause_sides=sides)
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[p['seconds'] for p in sides],
                lost_city_place=witness)
