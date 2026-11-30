"""Check Thomas Goetz's spoken possessive before the printed word group."""
from functools import lru_cache
from itertools import product

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound


PHRASE = ('goetzs', 'group', 'has', 'one', 'suggestion')
VERSION = 'goetz-phonemes-v1'


def stem(events):
    # The same speaker reads the bare name in sentence 8 as /ɡʊts/.
    # German short ö is /œ/. CTC can label the affricate as one or two phones.
    phones = [p for p, _ in events]
    if phones[:1] != ['ɡ'] or phones[1:2] not in (['ʊ'], ['œ']):
        raise ValueError(f'Goetz needs the short rounded vowel after the initial g: {phones[:6]}')
    if phones[2:4] == ['t', 's']:
        return 4
    if phones[2:3] == ['ts']:
        return 3
    raise ValueError(f'The surname lost its final ts: {phones[:7]}')


def ending(events, index):
    phones = [p for p, _ in events[index:index+6]]
    if (phones[:1] not in (['ɪ'], ['ᵻ']) or phones[1:] != ['z', 'ɡ', 'ɹ', 'uː', 'p']):
        raise ValueError(f'The unstressed possessive must link to the separate word group: {phones}')
    return dict(suffix=events[index][1], suffix_z=events[index+1][1], group=events[index+2][1],
                group_release=events[index+5][1])


@lru_cache(maxsize=1)
def suffix_decoder():
    forms = {f's{i}': f'{base} {suffix}' for i, (base, suffix) in enumerate(product(
        ('T S', 'S', 'D', 'T'), ('IH Z', 'AH Z', 'IY Z', 'IH IY Z', 'IY IH Z', 'HH IH Z')))}
    return grammar_decoder(forms, {'group': 'G R UW P'}, '{term} [group]'), forms


def measure_ending(audio, reading):
    decoder, forms = suffix_decoder()
    trials = []
    for lead in (.11, .15, .19):
        start = max(0, round((reading['suffix'] - lead)*RATE))
        end = min(len(audio), round((reading['group'] + .20)*RATE))
        try:
            name, score, _, _ = locate_sound(audio[start:end], decoder, forms)
            trials.append(dict(window=[start, end], phones=forms[name], score=round(score, 3)))
        except ValueError as error:
            trials.append(dict(window=[start, end], error=str(error)))
    if sum(row.get('phones') == 'T S IH Z' for row in trials) < 2:
        raise ValueError(f'The recording does not confirm the complete ts and short possessive: {trials}')
    return trials


def context(tokens):
    # The readers may spell the same spoken possessive as one or two words.
    # Its exact sound, including the extra syllable, is checked from the wave.
    return 5 <= len(tokens) <= 6 and tuple(tokens[-4:]) == PHRASE[1:]


def verify(audio, first, second, timed):
    if not all(context(tokens) for tokens in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError(f'The words following the possessive differ: {first!r} / {second!r}')
    # Retain the whole phrase and two different cuts after group. A short crop
    # alone changed the vowel on the authenticated MP3 and AAC of sentence 8.
    cuts = [len(audio), *(onset for word, onset in timed if word in ('suggestion', 'one'))]
    readings, issues = [], []
    for end in dict.fromkeys(cuts):
        if not 0 < end <= len(audio):
            continue
        events = decode(audio[:end])
        try:
            index = stem(events)
            reading = ending(events, index)
        except ValueError as error:
            issues.append(str(error))
            continue
        readings.append(dict(window=[0, end], start=events[0][1], vowel=events[1][1],
                             phones=[p for p, _ in events[:index+6]], **reading))
    if len(readings) < 2:
        raise ValueError(f'Two waveform windows must confirm the possessive and group: {issues}')
    anchor = readings[0]
    if any(abs(anchor[key]-row[key]) > .10 for row in readings[1:]
           for key in ('start', 'vowel', 'suffix', 'group')):
        raise ValueError('The measured windows disagree on the surname and its link to group')
    if any(anchor['start'] < (a+b)/(2*RATE) < anchor['group_release'] for a, b in interior_gaps(audio)):
        raise ValueError('A pause interrupts the possessive and its link to group')
    return 'goetz_reading', dict(readings=readings, competing_endings=measure_ending(audio, anchor),
                                 heard=[first, second])


def after_group(before, after, start, proof):
    return (0 < len(after) < 4 and tuple(after) == PHRASE[-len(after):]
            and context(before+after) and start >= max(r['group_release']*RATE for r in proof['readings']))
