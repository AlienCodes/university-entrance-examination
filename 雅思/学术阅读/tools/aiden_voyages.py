"""Check disputed words and the island name in Beyond the blue horizon."""
from itertools import product

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_word_review import same_words


TARO = 'their livestock taro seedlings and stone tools'.split()
VOYAGES = 'and people have built canoes to re create those early voyages based on that assumption'.split()


def island_syllables(labels, final_vowels=('eɪ', 'e')):
    return (len(labels) == 5 and labels[0] in ('eɪ', 'e') and labels[1] == 'f'
            and labels[2] in ('ɑː', 'ɑ', 'a', 'aː') and labels[3] == 't' and labels[4] in final_vowels)


def aligned_island_reading(phones, left, measured, final_vowels=('eɪ', 'e')):
    for i in range(len(phones)-4):
        span = phones[i:i+5]
        if island_syllables([label for label, _ in span], final_vowels):
            start = left/RATE + span[0][1]
            end_vowel = left/RATE + span[-1][1]
            if measured['start'] - .10 <= start <= measured['start'] + .20 and end_vowel <= measured['end'] + .10:
                return [[label, round(left/RATE + onset, 3)] for label, onset in span]


def island_phones(audio, left, right, measured, *, intro=False):
    from aiden_indus_names import decode
    phones = decode(audio[left:right])
    matched = aligned_island_reading(phones, left, measured)
    if matched:
        return matched
    # In the opening sentence a pause follows the name. Including either the
    # next word or too much silence can turn its last vowel into /ɛ/. Check the
    # isolated word and a second window with its printed preposition or neighbours.
    if intro and aligned_island_reading(phones, left, measured, ('ɛ',)):
        start, end = (round(measured[edge]*RATE) for edge in ('start', 'end'))
        gap = next((a for a, _ in interior_gaps(audio) if abs(a-end) <= round(.05*RATE)), None)
        if gap is not None:
            def reading(begin, stop):
                begin = max(0, begin)
                return aligned_island_reading(decode(audio[begin:stop]), begin, measured)
            isolated_word = reading(start-640, end+640)
            if isolated_word:
                for begin, stop in ((left, gap+320), (start-2400, end+2400)):
                    context = reading(begin, stop)
                    if context and all(abs(a[1]-b[1]) <= .06 for a,b in zip(isolated_word, context)):
                        return isolated_word
    raise ValueError(f'The three connected syllables of Efate differ in the open phoneme reading: {phones}')


def decoder(term, context):
    # PocketSphinx adapts its cepstral mean across utterances. Each word window
    # must give the same result regardless of which recording was checked first.
    if term == 'taro':
        choices = product(('T', 'D', ''), ('EH', 'AE', 'AA', 'IH', 'ER'), ('R', 'L', ''), ('OW', 'AH', 'AW', ''))
        surrounding = {'seed': 'S IY D L IH NG Z', 'live': 'L AY V S T AA K'}
        rule = '[live] {term} [seed]'
    else:
        choices = product(('R IY', 'R IH', 'R EH', 'R AH', ''), ('K R IY','K R IH','K R','K',''),
                          ('EY T','EY','EH T','EY T IH D',''))
        surrounding = {'to':'T UW', 'ta':'T AH', 'those':'DH OW Z'}
        rule = '[to | ta] {term} [those]'
    forms = {f'p{i}': ' '.join(part for part in sound if part) for i, sound in enumerate(choices) if any(sound)}
    return grammar_decoder(forms, surrounding if context else {}, rule if context else '{term}'), forms


def spelling(tokens, term):
    # The two free readers also alternate between their and they're before livestock.
    if (term == 'taro' and len(tokens) == len(TARO) and tokens[0] in ('their','theyre')
            and tokens[1] == 'livestock' and tokens[2] in ('taro','tarot') and tokens[3:] == TARO[3:]):
        return TARO
    if term == 're-create' and tokens == VOYAGES[:6] + ['recreate'] + VOYAGES[8:]:
        return VOYAGES
    return tokens


def verify(audio, expected, first=None, second=None):
    if expected not in (TARO, VOYAGES):
        raise ValueError('Different printed passage')
    term = 'taro' if expected == TARO else 're-create'
    readings = [first or isolated(audio), second or independent(audio)]
    if not all(same_words(expected, spelling(words(s), term)) for s in readings):
        raise ValueError(f'The surrounding words of {term} differ: {readings}')
    timed = timed_words(audio)
    tokens = [w for w,_ in timed]
    if not same_words(expected, spelling(tokens, term)):
        raise ValueError(f'Could not locate {term} in its printed context')
    if term == 'taro':
        index, following = 2, 3
        # Cambridge gives taro and tarot the same US pronunciation. The two
        # entries in the US acoustic dictionary use EH and AE before this R.
        accepted = {'T EH R OW', 'T AE R OW'}
    else:
        index, following = 6, tokens.index('those')
        accepted = {'R IY K R IY EY T'}
    windows = ((timed[index-1][1]-200, timed[following+1][1]+200, True),
               (timed[index][1]-400, timed[following][1]+160, False))
    checks = []
    for start, end, context in windows:
        start, end = max(0, start), min(len(audio), end)
        recognizer, forms = decoder(term, context)
        word, confidence, begin, finish = locate_sound(audio[start:end], recognizer, forms)
        begin += start
        finish += start
        if (forms[word] not in accepted or confidence < .12 or finish-begin < .18*RATE
                or any(begin < (a+b)/2 < finish for a,b in interior_gaps(audio))):
            raise ValueError(f'Incomplete {term} in its spoken context: {forms[word]}')
        checks.append(dict(phones=forms[word], confidence=round(confidence, 3), samples=[begin,finish]))
    return dict(term=term, readings=readings, measurements=checks)
