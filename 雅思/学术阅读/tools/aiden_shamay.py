"""Check the name in the Haifa attribution against the university's spoken introduction."""
from functools import lru_cache
import re

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


AFFILIATION = ('at', 'the', 'university', 'of', 'haifa')
PHRASE = ('simone', 'shamay', 'tsoory', *AFFILIATION)
VERSION = 'shamay-tsoory-haifa-v2'

# In INTERBRAIN episode 2 the host says [s i m o n ʃ e m a i ts uː r i].
# Allow the corresponding American vowels and r. Keep MY distinct from MAY,
# and both the stop and the sibilant before the rounded vowel of Tsoory.
NAME = re.compile(
    r'^s (?:iː?|ɪ|ə) m (?:oː?|oʊ) n ʃ (?:ə|e|ɛ|ɑː?|a|ʌ) m '
    r'(?:aɪ(?: i)?|(?:ɑː?|a) (?:j )?(?:i|ɪ)) (?:ts|t s) (?:uː?|ʊ) (?:ɹ|r|ɾ) iː?(?= |$)'
)
AT_VOWELS = {'æ', 'a', 'ə', 'ɛ', 'ɐ', 'ɪ'}
GIVEN_FORMS = forms(('S', 'Z', 'SH', ''), ('IH', 'IY', 'AH', 'AY', 'EH', 'AE'), ('M',),
                    ('OW', 'UW', 'UH', 'AH', 'AE', 'IH', 'AY', 'AO'), ('N', 'M', ''))
GIVEN_READINGS = {f'S {first} M {second} N' for first in ('IY', 'IH', 'AH') for second in ('OW', 'AO')}


@lru_cache(maxsize=1)
def given_decoder():
    context = {'sh': 'SH', 'sha': 'SH AH', 'she': 'SH IY', 'sho': 'SH UH'}
    return grammar_decoder(GIVEN_FORMS, context, '{term} [(sh|sha|she|sho)]')


def measured_name(phones):
    match = NAME.match(' '.join(phone for phone, _ in phones))
    if match is None:
        raise ValueError(f'Incomplete or different Simone Shamay-Tsoory: {phones[:19]}')
    return phones[:len(match.group().split())]


def has_name(tokens):
    return 2 <= len(tokens) <= 5 and tokens[0] in {'simone', 'simon'}


def complete_sides(left, right):
    if not right or len(right) > len(AFFILIATION) or tuple(right) != AFFILIATION[-len(right):]:
        return False
    before = AFFILIATION[:-len(right)]
    name = left[:-len(before)] if before else left
    return has_name(name) and (not before or tuple(left[-len(before):]) == before)


def whole_windows(audio, university_onset):
    windows = []
    for stop in (len(audio), university_onset):
        phones = decode(audio[:stop])
        name = measured_name(phones)
        next_phones = phones[len(name):]
        if not next_phones or next_phones[0][0] not in AT_VOWELS:
            raise ValueError('A sound is missing or inserted between the full name and “at”')
        windows.append(dict(stop_sample=stop, phones=name, at_onset=next_phones[0][1]))
    return windows


def overlapping_windows(audio, timed):
    """Read Simone and the double surname where they overlap on the original waveform."""
    surname = timed[1][1]
    at = timed[-5][1]
    given = decode(audio[:timed[-3][1]])
    if len(given) < 6 or given[5][0] != 'ʃ':
        raise ValueError('The end of Simone cannot be aligned with the start of Shamay')
    windows = []
    for lead, tail in ((.05, 0), (.10, .06)):
        # The University of Haifa host uses a monophthong in Simone. Also
        # compete with Simon, a missing nasal and the genuinely different oo vowel.
        key, probability, onset, end = locate_sound(audio[:surname + round(lead * RATE)],
                                                    given_decoder(), GIVEN_FORMS)
        if (GIVEN_FORMS[key] not in GIVEN_READINGS
                or probability < .15 or not given[4][1] - .08 < end / RATE < given[5][1] + .08):
            raise ValueError(f'Unconfirmed vowels or final nasal in Simone: {GIVEN_FORMS[key]}')
        begin, stop = max(0, surname - round(lead * RATE)), at + round(tail * RATE)
        local = [(phone, t + begin / RATE) for phone, t in decode(audio[begin:stop])]
        if local and local[0][0] == 'n':
            local = local[1:]
        if not local or abs(local[0][1] - given[5][1]) > .08:
            raise ValueError('The two name readings do not share the same Shamay onset')
        phones = given[:5] + local
        name = measured_name(phones)
        next_phones = phones[len(name):]
        if not next_phones or next_phones[0][0] not in AT_VOWELS:
            raise ValueError('The end of Tsoory does not meet “at” in the overlapping reading')
        windows.append(dict(start_sample=begin, stop_sample=stop, phones=name, at_onset=next_phones[0][1],
                            given_name=dict(phones=GIVEN_FORMS[key], probability=round(probability, 3),
                                            samples=[onset, end])))
    return windows


def verify(audio, text, first):
    second = independent(audio)
    timed = timed_words(audio)
    for tokens in (words(first), words(second), [word for word, _ in timed]):
        if tuple(tokens[-5:]) != AFFILIATION or not has_name(tokens[:-5]):
            raise ValueError(f'The name or the University of Haifa attribution differs: {tokens}')

    # Stop the second window inside the affiliation, after "at". The real
    # transition into that word is retained in both independent phone decodes.
    university_onset = timed[-3][1]
    if not 0 < university_onset < len(audio):
        raise ValueError('Cannot locate “University” after the name in the Haifa recording')
    try:
        windows = whole_windows(audio, university_onset)
    except ValueError:
        windows = overlapping_windows(audio, timed)

    pauses = []
    for start, end in interior_gaps(audio):
        if start / RATE < max(window['phones'][-1][1] for window in windows):
            raise ValueError('A pause interrupts the name Simone Shamay-Tsoory')
        pad = min(round(.08 * RATE), (end - start) // 2)
        sides = [(words(read(audio[:start + pad])), words(read(audio[end - pad:])))
                 for read in (isolated, independent)]
        if not all(complete_sides(left, right) for left, right in sides):
            raise ValueError(f'Unconfirmed words around the pause after the name: {sides}')
        pauses.append([start / RATE, end / RATE])
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=pauses,
                haifa_name=dict(windows=windows))
