"""Verify the Scottish surname Pullar in the Perkin passage."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PHRASE = tuple(words('He asked advice of Scottish dye works owner Robert Pullar,'))
VERSION = 'robert-pullar-dyeworks-v1'
SOURCE = '20a171835ab61e580bbc768aa9a77149a73a57767778de1f729163509cb14ce5'
FULL_NAME = ['ɹ', 'ɑː', 'b', 'ɚ', 't', 'p', 'ʊ', 'l', 'ɚ']
VARIANTS = forms(('P', 'B', 'F', ''), ('UH', 'AH', 'OW', 'UW', 'AO', 'AA', 'AE', 'IH'),
                 ('L ER', 'L AH', 'L', 'ER', 'R', 'L AA R'), ('', 'Z', 'D', 'T'))


@lru_cache(maxsize=2)
def decoder(keep_final_t):
    return grammar_decoder(VARIANTS, {'t': 'T'}, '[t] {term}' if keep_final_t else '{term}')


def printed_words(tokens):
    spelling = list(tokens)
    if spelling[5:7] == ['die', 'works']:
        spelling[5] = 'dye'
    elif spelling[5:6] == ['dyeworks']:
        spelling[5:6] = ['dye', 'works']
    if spelling[-1:] == ['puller']:
        spelling[-1] = 'pullar'
    return spelling


def verify(audio, first, second):
    from aiden_indus_names import decode

    stamps = timed_words(audio)
    if any(tuple(printed_words(reading)) != PHRASE
           for reading in (words(first), words(second), [word for word, _ in stamps])):
        raise ValueError('Robert Pullar or the full clause describing his dye works differs')

    # Scottish and dye begin the two nested modifiers identifying the dyeworks.
    # Each window keeps the entire name and avoids cutting into Robert.
    windows = [('clause', 0)]
    windows.extend((stamps[index][0], max(0, stamps[index][1]-round(.06*RATE))) for index in (4, 5))
    observations = []
    for word, start in windows:
        phones = [(p, t+start/RATE) for p, t in decode(audio[start:])]
        name = [p for p, _ in phones[-len(FULL_NAME):]]
        if name != FULL_NAME:
            raise ValueError('Open phonemes do not establish Robert Pullar with the vowel of pull: ' + ''.join(name))
        observations.append(dict(context=word, window_samples=[start, len(audio)], phones=name,
                                 first_name=phones[-9][1], initial_p=phones[-4][1],
                                 vowel=phones[-3][1], final_syllable=phones[-1][1]))
    anchor = observations[0]['initial_p']
    if any(abs(item['initial_p']-anchor) > .05 for item in observations[1:]):
        raise ValueError('The full clause and the two modifiers locate different surname onsets')

    # Compare the surname itself and the transition from the final t of Robert.
    results = []
    for lead, keep_t in ((.06, True), (.035, False)):
        lo = max(0, round((anchor-lead)*RATE))
        label, score, start, end = locate_sound(audio[lo:], decoder(keep_t), VARIANTS)
        start, end = (lo+start)/RATE, (lo+end)/RATE
        if (VARIANTS[label] != 'P UH L ER' or score < .16 or not .24 <= end-start <= .75
                or abs(start-anchor) > .085 or len(audio)/RATE-end > .16
                or any(start < (a+b)/(2*RATE) < end for a, b in interior_gaps(audio))):
            raise ValueError('The competing surname readings do not establish Pullar: ' + VARIANTS[label])
        results.append(dict(window_start_sample=lo, phones=VARIANTS[label], confidence=round(score,3),
                            start=start, end=end))
    return dict(unprompted=observations, acoustic_competitions=results)


def confirmed_ending(item):
    if tuple(words(item.get('text',''))) != PHRASE:
        return False
    evidence = item.get('robert_pullar', {})
    names = evidence.get('unprompted', [])
    checked = evidence.get('acoustic_competitions', [])
    return (len(names) == 3 and len(checked) == 2
            and all(observation.get('phones') == FULL_NAME for observation in names)
            and all(row.get('phones') == 'P UH L ER' and row.get('confidence',0) >= .16 for row in checked)
            and all(tuple(printed_words(words(item.get(k,'')))) == PHRASE for k in ('heard','second_heard')))


def rechecked_master(digest, text, issue):
    return (digest == SOURCE and tuple(words(text)) == PHRASE
            and issue == 'The final-film recording could not be confirmed by two blind readers in context. '
                         'Try one clearer whole take.')
