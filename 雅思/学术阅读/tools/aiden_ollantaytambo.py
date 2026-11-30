"""Measure Ollantaytambo between its printed neighbours in The Lost City."""
from functools import lru_cache
from itertools import product

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound


NAME = 'ollantaytambo'
PHRASE = tuple(('almost all previous travelers had left the river at ollantaytambo and taken a high pass '
                'across the mountains to rejoin the river lower down thereby cutting a substantial corner '
                'but also therefore never passing through the area around machu picchu').split())
VERSION = 'ollantaytambo-palatal-and-tambo-v1'
# These independent English transcriptions belong only to the measured name.
SPELLINGS = {NAME, 'oyantaitambo', 'oyantaitombo', 'ojantaitombow', 'ojeanthaythambau'}
BREAKS = [PHRASE.index(word) for word in ('and', 'thereby', 'but')]


def complete(expected, observed):
    if NAME not in expected:
        return tuple(observed) == expected
    index = expected.index(NAME)
    stop = len(observed) - (len(expected) - index - 1)
    # Whisper also joins "Ojon Tai" in the left half of the mastered phrase.
    name = ''.join(observed[index:stop])
    recognized = name in SPELLINGS or any(name == a+b+c for a, b, c in product(
        ('ojon', 'ojean', 'ojand'), ('tai', 'thai', 'thay'), ('tombow', 'thambo')))
    return (tuple(observed[:index]) == expected[:index] and tuple(observed[stop:]) == expected[index+1:]
            and recognized)


@lru_cache(maxsize=1)
def name_decoder():
    variants = {f'p{i}': f'OW {onset} {vowel} N T {tay} {stop} {tam} M B OW'
                for i, (onset, vowel, tay, stop, tam) in enumerate(product(
                    ('Y', 'L', 'L Y', 'ZH'), ('AA', 'AE', 'AO'), ('AY', 'EY'), ('T', 'D'), ('AA', 'AE', 'AH')))}
    variants.update(no_first='AA N T AY T AA M B OW', no_middle='OW Y AA N T AA M B OW',
                    no_final='OW Y AA N T AY T AA M', no_tam='OW Y AA N T AY B OW', short='OW Y AA N T AY')
    anchors = {'at': 'AE T', 'atweak': 'AH T', 'and': 'AE N D', 'andweak': 'AH N'}
    return grammar_decoder(variants, anchors, '[at | atweak] {term} [and | andweak]'), variants


def measure(audio, timed):
    # The two independent crops start at river and at, and end at different
    # words after the name. Require all five syllables on the actual samples.
    last = len(timed) - len(PHRASE[PHRASE.index(NAME)+1:])
    windows = [(timed[7][1] - RATE//4, timed[last+2][1] + RATE//4, timed[8][1] - RATE//30),
               (timed[8][1] - RATE//50, timed[last+1][1], timed[9][1] + RATE//50)]
    decoder, variants = name_decoder()
    target = [{'o', 'oʊ'}, {'j', 'ʎ', 'ʝ'}, {'a', 'ɑ', 'ɔ', 'æ'}, {'n'}, {'t'}, {'aɪ'},
              {'t'}, {'a', 'ɑ', 'æ'}, {'m'}, {'b'}, {'o', 'oʊ'}]
    results = []
    for start, stop, name_start in windows:
        start, stop = max(0, start), min(len(audio), stop)
        phones = [(s.rstrip('ː'), start + round(t * RATE)) for s, t in decode(audio[start:stop])]
        candidates = [phones[i:i+len(target)] for i in range(len(phones)-len(target)+1)
                      if all(p in allowed for (p, _), allowed in zip(phones[i:], target))]
        name_start, name_stop = max(0, name_start), min(stop, timed[last][1] + RATE//24)
        label, _, begin, end = locate_sound(audio[name_start:name_stop], decoder, variants)
        reading = variants[label]
        if len(candidates) != 1 or reading not in {'OW Y AA N T AY T AA M B OW', 'OW Y AE N T AY T AA M B OW',
                                                   'OW Y AO N T AY T AA M B OW', 'OW L Y AA N T AY T AA M B OW'}:
            heard = ' '.join(p for p, _ in phones)
            raise ValueError(f'Ollantaytambo needs a palatal onset and distinct tay-tam-bo: {reading}; {heard}')
        first, final = candidates[0][0][1], candidates[0][-1][1]
        if not name_start+begin-RATE//8 <= first < final <= name_start+end+RATE//8:
            raise ValueError('The open and competing readings located different occurrences of Ollantaytambo')
        results.append(dict(window=[start, stop], samples=[name_start+begin, name_start+end], phones=reading,
                            open_phones=candidates[0]))
    return results


def verify(audio, text, first):
    timed = timed_words(audio)
    observed = [word for word, _ in timed]
    # Anchor the actual name before reading its spelling: a voiced d in the
    # fourth syllable must still be detected if both English readers agree.
    index = PHRASE.index(NAME)
    following = len(observed) - len(PHRASE[index+1:])
    if (not 1 <= following-index <= 4 or tuple(observed[:index]) != PHRASE[:index]
            or tuple(observed[following:]) != PHRASE[index+1:]):
        raise ValueError(f'The words surrounding Ollantaytambo differ: {observed}')
    measurements = measure(audio, timed)
    second = independent(audio)
    if not all(complete(PHRASE, reading) for reading in (words(first), words(second), observed)):
        raise ValueError(f'Incomplete sentence or unconfirmed name transcription: {first!r} / {second!r}')
    sides = []
    for start, end in interior_gaps(audio):
        if any(a < (start+end)//2 < b for a, b in (m['samples'] for m in measurements)):
            raise ValueError('A pause splits the place name Ollantaytambo')
        pad = min(round(.08*RATE), (end-start)//2)
        pairs = [(read(audio[:start+pad]), read(audio[end-pad:])) for read in (isolated, independent)]
        cuts = [i for i in BREAKS if all(complete(PHRASE[:i], words(left)) and
                                         complete(PHRASE[i:], words(right)) for left, right in pairs)]
        if len(cuts) != 1:
            raise ValueError(f'Unconfirmed words at the pause in sentence 6: {pairs}')
        sides.append(dict(seconds=[round(start/RATE, 3), round(end/RATE, 3)],
                          word_index=cuts[0], readings=pairs))
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[g['seconds'] for g in sides],
                ollantaytambo_reading=dict(name=NAME, measurements=measurements, pause_sides=sides))
