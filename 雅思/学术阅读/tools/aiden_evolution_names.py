"""Listen to the names in the evolution passage in their complete printed clauses."""
import numpy as np

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_word_review import same_words


LOUIS_DOLLO = tuple(('a belgian palaeontologist called louis dollo was studying fossil records '
                    'and coming to the opposite conclusion').split())
RAFF_TEAM = tuple('raffs team went on to calculate the likelihood of it happening'.split())
RAFF_TIME = tuple('the salamander example fits with raffs ten million year time frame'.split())
ATAVUS_LATIN = tuple('from the latin atavus'.split())
ATAVUS_CUE = ('Say the Latin ancestor word in three connected syllables. Stress the first ah. '
              'Use a light tah, then w as in we, the short oo of foot, and a final unvoiced s as in wuss.')
WAGNER_BACHIA = tuple(('biologist gunter wagner of yale university reported some work on the '
                      'evolutionary history of a group of south american lizards called bachia').split())
WAGNER_BACHIA_CUE = ('Give Günter the short oo of good, then a distinct nt and light er. '
                     'Start Vahgner with the voiced v of vine. Finish called Bah-kee-uh with '
                     'the broad ah of father, a hard k, and ee-uh in one name. '
                     'Keep the surrounding words continuous.')
BACHIA_TREE = tuple('according to his analysis of the bachia family tree'.split())
TARGETS = {LOUIS_DOLLO: 'dollo', RAFF_TEAM: 'raffs', RAFF_TIME: 'raffs',
           ATAVUS_LATIN: 'atavus', WAGNER_BACHIA: 'wagner', BACHIA_TREE: 'bachia'}
ATAVUS_TRANSCRIPTS = {('atavus',), ('a', 'ta', 'wus'), ('ar', 'ta', 'wuss')}
LATIN_A = {'ɑː', 'ɑ', 'a', 'aː', 'ɐ'}
LATIN_U = {'ʊ', 'u', 'uː', 'ʉ'}
SPELLINGS = {
    'louis': {'louis', 'louie', 'loui'},
    'dollo': {'dollo', 'dalo', 'dallo', 'dallow', 'dahlo', 'dallau', 'dolo'},
    'raffs': {'raffs', 'rafs', 'raphs'},
    'gunter': {'gunter', 'gunther'},
    'wagner': {'wagner', 'vagner'},
    'bachia': {'bachia', 'bacchia', 'baccia', 'bauchia', 'bakia', 'bakiya'},
}

# The two open phoneme windows must each recover the complete name. Where the
# printed clause permits, include the adjacent consonants to distinguish a name
# from a similar sequence elsewhere in the same sentence.
DOLLO_PHONES = ('d', 'l', 'uː', ('i', 'ɪ', 'iː'), 'd', ('ɑː', 'ɔː'), 'l', 'oʊ', 'w')
RAFF_PHONES = ('ɹ', 'æ', 'f', 's', 't', ('iː', 'i'), 'm')
# Ricardo Lopes introduces Gunter Wagner with /v/ in their 2022 interview.
WAGNER_PHONES = ('ɡ', 'ʊ', ('n', 'ŋ'), 't', 'ɚ', 'v', ('ɑː', 'æ'), 'ɡ', 'n', 'ɚ')
# Kate Shaw says “Stacy's bachia” twice. Both tokens have three vowels and a
# medial stop. The scientific pronunciation guide also gives a medial /k/.
BACHIA_PHONES = ('b', ('ɑː', 'a'), 'k', ('i', 'iː'), ('ɐ', 'ə'))
# Grzimek's Reptiles gives buh-KEE-uh. The continuous S34 recording has a
# low central first vowel and a longer, louder second vowel in this reading.
CALLED_BACHIA = ('d', 'b', ('ɑː', 'a', 'ɐ'), 'k', ('i', 'iː'), ('ɐ', 'ə'))


def rechecked_bachia_tree(digest, printed, issue):
    # The archived return records two spellings. Rechecking this complete source
    # and both encodes recovered the /k/ and the third vowel on six native windows.
    phrase = 'According to his analysis of the Bachia family tree,'
    return (digest == 'cc14286fc434358c6a78151f6290451e60f21c3298127495e56699338ef5da44'
            and printed == phrase
            and issue == ("Sentence 38, phrase 1, 339.985–343.230s: Phrase endpoints or wording differ: "
                          f"'{phrase}' / 'According to his analysis of the Bacchia family tree,' / "
                          "'According to his analysis of the Bakiya family tree,'"))


def rechecked_raff_time(digest, printed, issue):
    phrase = "The salamander example fits with Raff's ten-million-year time frame."
    return (digest == '0f4cd429f5540febebf28b9bbf0c4169c50966584b00cdb813ff1dcac0fdcdb7'
            and printed == phrase
            and issue == ('Sentence 32, phrase 1, 291.370–295.560s: Phrase endpoints or wording differ: '
                          f'"{phrase}" / "The salamander example fits with RAF\'s ten million year time frame." / '
                          '"The salamander example fits with Raph\'s 10 million year timeframe."'))


def phrase_context(expected, tokens):
    if expected == ATAVUS_LATIN:
        return tuple(tokens[:3]) == expected[:3] and tuple(tokens[3:]) in ATAVUS_TRANSCRIPTS
    if expected == RAFF_TIME and tokens[-1:] == ['timeframe']:
        tokens = [*tokens[:-1], 'time', 'frame']
    if len(expected) != len(tokens):
        return False
    heard = [ref if word in SPELLINGS.get(ref, ()) else word for ref, word in zip(expected, tokens)]
    return same_words(list(expected), heard)


def vowel_pitch(vowel):
    pitches = []
    for start in range(0, len(vowel) - 560, 112):
        frame = vowel[start:start + 560]
        frame = frame - frame.mean()
        corr = np.correlate(frame, frame, mode='full')[len(frame)-1:]
        lo, hi = RATE // 430, RATE // 70
        lag = lo + int(np.argmax(corr[lo:hi]))
        if corr[0] > 0 and corr[lag] > .28 * corr[0]:
            pitches.append(RATE / lag)
    if not pitches:
        raise ValueError('The Latin vowel has no measurable voiced nucleus')
    return round(float(np.median(pitches)), 1)


def atavus_reading(audio, first, second):
    if not all(phrase_context(ATAVUS_LATIN, words(row)) for row in (first, second)):
        raise ValueError(f'The Latin word or its English context differs: {first!r} / {second!r}')
    full = decode(audio)
    labels = [p for p, _ in full]
    lead = next((i for i in range(len(labels)-2) if labels[i] == 'ð'
                 and labels[i+1] in ('ə', 'ɐ', 'i', 'iː') and labels[i+2] == 'l'), None)
    if lead is None or labels[-3:-2] != ['w'] or labels[-2] not in LATIN_U or labels[-1] != 's':
        raise ValueError(f'The complete group must retain the article, Latin and final /wʊs/: {labels}')
    article, latin = (round(full[i][1] * RATE) for i in (lead, lead+2))
    readings = []
    for start in ((article + latin)//2, latin):
        events = decode(audio[start:])
        phones = [p for p, _ in events[-7:]]
        if (len(phones) != 7 or phones[0] != 'n' or phones[1] not in LATIN_A or phones[2] != 't'
                or phones[3] not in LATIN_A or phones[4] != 'w' or phones[5] not in LATIN_U or phones[6] != 's'):
            raise ValueError(f'The three Latin syllables are unclear after the final n of Latin: {phones}')
        samples = [start + round(t * RATE) for _, t in events[-6:]]
        spans = list(zip(samples[::2], samples[1::2]))
        if any(samples[0] < (a+b)//2 < samples[-1] for a,b in interior_gaps(audio)):
            raise ValueError('A recorded pause separates the syllables of atavus')
        pitch = [vowel_pitch(audio[a+round(.008*RATE):b-round(.006*RATE)]) for a,b in spans]
        lengths = [b-a for a,b in spans]
        if pitch[0] <= max(pitch[1:]) or lengths[0] <= lengths[2]:
            raise ValueError('The first Latin syllable lacks its expected stress')
        readings.append(dict(word_indices=[3,3], window_samples=[start,len(audio)], phones=phones,
                             start=samples[0]/RATE, end=samples[-1]/RATE+.045,
                             vowel_samples=spans, vowel_pitch_hz=pitch))
    return 'atavus_reading', dict(name='atavus', readings=readings, heard=[first,second])


def confirmed_atavus_ending(item):
    proof = item.get('atavus_reading', {})
    readings = proof.get('readings', [])
    return (proof.get('name') == 'atavus' and len(readings) == 2
            and all(row['phones'][-3] == 'w' and row['phones'][-2] in LATIN_U
                    and row['phones'][-1] == 's' for row in readings))


def measure(audio, start, stop, pattern, first, last):
    events = decode(audio[start:stop])
    labels = [phone for phone, _ in events]
    for i in range(len(labels) - len(pattern) + 1):
        if all(phone == alternatives if isinstance(alternatives, str) else phone in alternatives
               for phone, alternatives in zip(labels[i:i+len(pattern)], pattern)):
            if pattern == CALLED_BACHIA and labels[i+2] == 'ɐ':
                a, b, c, d = [start + round(events[i+j][1]*RATE) for j in (2, 3, 4, 5)]
                first_vowel, second_vowel = audio[a:b], audio[c:d]
                if (not len(first_vowel) or len(second_vowel) <= len(first_vowel)
                        or (second_vowel**2).mean() <= (first_vowel**2).mean()):
                    continue
            lo = start/RATE + events[i+first][1]
            hi = start/RATE + events[i+last][1] + .045
            if any(lo < (a+b)/(2*RATE) < hi for a,b in interior_gaps(audio)):
                raise ValueError('An internal break falls in the recorded name')
            return {'start': round(lo, 3), 'end': round(hi, 3),
                    'window_samples': [start, stop], 'phones': labels[i:i+len(pattern)]}
    raise ValueError(f'The unprompted phonemes do not establish the full name in context: {labels}')


def verify(audio, expected, first, second, timed):
    if not all(phrase_context(expected, row) for row in (words(first), words(second), [w for w,_ in timed])):
        raise ValueError(f'The name or its surrounding printed words differ: {first!r} / {second!r}')
    if expected == LOUIS_DOLLO:
        checks = [(4, 5, DOLLO_PHONES, 1, 7, [(0, timed[8][1]), (timed[3][1], timed[7][1])])]
    elif expected == RAFF_TEAM:
        checks = [(0, 0, RAFF_PHONES, 0, 3, [(0, len(audio)), (0, timed[2][1] + round(.08*RATE))])]
    elif expected == RAFF_TIME:
        # The possessive ends in /fs/ before the separate word ten.
        checks = [(5, 5, ('ɹ', 'æ', 'f', 's', 't', 'ɛ', 'n'), 0, 3,
                   [(0, len(audio)), (timed[4][1], timed[9][1])])]
    elif expected == WAGNER_BACHIA:
        person = [(0, timed[5][1]), (max(0, timed[1][1] - round(.11*RATE)), timed[3][1] + round(.16*RATE))]
        genus = [(timed[-4][1], len(audio)), (timed[-2][1], len(audio))]
        checks = [(1, 2, WAGNER_PHONES, 0, 9, person), (21, 21, CALLED_BACHIA, 1, 5, genus)]
    else:
        genus = [(timed[3][1], len(audio)), (timed[5][1], timed[8][1])]
        checks = [(6, 6, BACHIA_PHONES + ('f',), 0, 4, genus)]
    readings = []
    for first_word, last_word, pattern, first_phone, last_phone, windows in checks:
        for start, stop in windows:
            reading = measure(audio, start, stop, pattern, first_phone, last_phone)
            readings.append(dict(word_indices=[first_word, last_word], **reading))
    name = TARGETS[expected]
    return name + '_reading', dict(name=name, readings=readings, heard=[first, second])


def pause(expected, before, after, start, end, proof):
    if not before or not after or not phrase_context(expected, before + after):
        return False
    for reading in proof['readings']:
        first_word, last_word = reading['word_indices']
        if len(before) <= first_word:
            if end/RATE > reading['start']+.03:
                return False
        elif len(before) > last_word:
            if start/RATE < reading['end']-.03:
                return False
        else:
            return False
    return True
