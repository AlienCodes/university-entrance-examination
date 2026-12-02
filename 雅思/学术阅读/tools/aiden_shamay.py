"""Check the name in the Haifa attribution against the university's spoken introduction."""
import re

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode


AFFILIATION = ('at', 'the', 'university', 'of', 'haifa')
PHRASE = ('simone', 'shamay', 'tsoory', *AFFILIATION)
VERSION = 'shamay-tsoory-haifa-v1'

# In INTERBRAIN episode 2 the host says [s i m o n ʃ e m a i ts uː r i].
# Allow the corresponding American vowels and r. Keep MY distinct from MAY,
# and both the stop and the sibilant before the rounded vowel of Tsoory.
NAME = re.compile(
    r'^s (?:iː?|ɪ|ə) m (?:oː?|oʊ) n ʃ (?:ə|e|ɛ|ɑː?|a|ʌ) m '
    r'(?:aɪ(?: i)?|(?:ɑː?|a) (?:j )?(?:i|ɪ)) (?:ts|t s) (?:uː?|ʊ) (?:ɹ|r|ɾ) iː?(?= |$)'
)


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
    windows = []
    for stop in (len(audio), university_onset):
        phones = decode(audio[:stop])
        name = measured_name(phones)
        next_phones = phones[len(name):]
        if not next_phones or next_phones[0][0] not in {'æ', 'a', 'ə', 'ɛ', 'ɐ', 'ɪ'}:
            raise ValueError('A sound is missing or inserted between the full name and “at”')
        windows.append(dict(stop_sample=stop, phones=name, at_onset=next_phones[0][1]))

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
