"""Verify both readings of the French astronomer's name in the Venus transit passage."""
import re


INTRO = tuple('the person who deserves most sympathy is the french astronomer guillaume le gentil'.split())
SIGHTING = tuple('le gentil saw a wonderful transit but the ships pitching and rolling ruled out any attempt at making accurate observations'.split())
POSITIONS = {(25, 1): INTRO, (27, 2): SIGHTING}
VERSION = 'le-gentil-venus-v3'

# Radio Classique and McDonald Observatory both end Gentil on a vowel.
# English readers also write that sound as "Gentile" or "Jean-Tille". These
# spellings locate the name; each listening window must resolve the surname.
LABELS = {'legentil', 'legentile', 'legentille', 'legantile', 'legantille',
          'legenteil', 'legenteel', 'lejeantille', 'lejantile', 'lezhanti'}
GIVEN_CONTEXT_LABELS = LABELS | {'leganty', 'lejantie', 'legante', 'lejantt'}
# The two English recognizers spell the same final /ti/ as "tee", "tie",
# "téal" or "tille" on opposite sides of a pause in the complete MP3.
JEAN_LABEL = re.compile(r'le(?:jan|jean)t(?:ee|ie|eal|ille)')
SURNAME = r'l (?:ə|ɐ|e) ʒ (?:ɑ̃(?: n)?|ɑː? n) t (?:iː|i)'
FULL = re.compile(r'(?<!\S)ɡ (?:iː|i|ɪ) (?:j )?(?:o|oʊ|ɔ|ɔ̃) m ' + SURNAME + r'$')
BEFORE_SAW = re.compile(r'^' + SURNAME + r'(?= s (?:a|ɑ|ɔ))')


def agrees(observed, printed):
    if 'gentil' not in printed:
        return tuple(observed) == printed
    pos = printed.index('gentil') - 1
    tail = printed[pos + 2:]
    last = len(observed) - len(tail)
    labels = GIVEN_CONTEXT_LABELS if 'guillaume' in printed else LABELS
    spelling = ''.join(observed[pos:last])
    return (tuple(observed[:pos]) == printed[:pos] and tuple(observed[last:]) == tail
            and 0 < last - pos <= 3 and (spelling in labels or JEAN_LABEL.fullmatch(spelling) is not None))


def clear_given_name(windows):
    # The position of the left boundary can change a single i/ɪ label in Guillaume.
    # Two readings must resolve the clear i. Every window must resolve the full surname.
    return sum(w['phones'].startswith(('ɡ i ', 'ɡ iː ')) for w in windows) >= 2


def read_name(audio, start, stop, phrase):
    from aiden_boundaries import RATE
    from aiden_indus_names import decode

    phones = decode(audio[start:stop])
    pattern = FULL if phrase == INTRO else BEFORE_SAW
    phonetic = ' '.join(phone for phone, _ in phones)
    match = pattern.search(phonetic)
    if match is None:
        raise ValueError(f'The Le Gentil name or its ending differs: {phonetic}')
    first = len(phonetic[:match.start()].split())
    following = first + len(match.group().split())
    begin = start / RATE + phones[first][1]
    vowel = start / RATE + phones[following - 1][1]
    if phrase == INTRO:
        import numpy as np

        onset = round(vowel * RATE)
        active = np.flatnonzero(np.abs(audio[onset:]) > max(.002, .04 * float(np.max(np.abs(audio)))))
        if not active.size or active[-1] < round(.08 * RATE):
            raise ValueError('The last vowel in Guillaume Le Gentil is cut short')
        end = (onset + int(active[-1]) + 1) / RATE
    else:
        end = start / RATE + phones[following][1]
        if end - vowel < .06:
            raise ValueError('The last vowel of Le Gentil is too short before saw')
    return dict(start_sample=start, stop_sample=stop, phones=match.group(), start=begin,
                final_vowel=vowel, end=end, following='saw' if phrase == SIGHTING else '')


def verify(audio, text, first):
    from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
    from aiden_ceylonese import timed_words

    phrase = tuple(words(text))
    if phrase not in POSITIONS.values():
        raise ValueError('Unexpected passage for the Le Gentil pronunciation check')
    second = independent(audio)
    timed = timed_words(audio)
    labels = [w for w, _ in timed]
    if not all(agrees(reading, phrase) for reading in (words(first), words(second), labels)):
        raise ValueError(f'The surrounding Venus transit passage or name differs: {first!r} / {second!r}')
    if phrase == INTRO:
        anchor = labels.index('astronomer')
        # Complete sentence, then the predicate "is the French astronomer ...",
        # then the noun phrase "the French astronomer ...". All end at the actual tail.
        bounds = [(0, len(audio)), (timed[anchor - 3][1], len(audio)), (timed[anchor - 2][1], len(audio))]
        breaks = (6, 10)  # after sympathy or after astronomer
    else:
        anchor = labels.index('saw')
        bounds = [(0, timed[i][1]) for i in (anchor + 2, anchor + 3)]  # before wonderful, then transit
        breaks = (6,)  # the printed dash after transit
    if len(set(bounds)) != len(bounds) or any(not 0 <= lo < hi <= len(audio) for lo, hi in bounds):
        raise ValueError('Missing distinct speech windows around Le Gentil')
    windows = [read_name(audio, lo, hi, phrase) for lo, hi in bounds]
    if phrase == INTRO and not clear_given_name(windows):
        raise ValueError('Two independent window positions must confirm the first vowel in Guillaume')
    pauses = []
    for lo, hi in interior_gaps(audio):
        if lo / RATE < max(w['end'] for w in windows) and hi / RATE > min(w['start'] for w in windows):
            raise ValueError('A pause interrupts the astronomer’s name')
        pad = min(round(.08 * RATE), (hi - lo) // 2)
        for reader in (isolated, independent):
            left, right = words(reader(audio[:lo + pad])), words(reader(audio[hi - pad:]))
            if not any(agrees(left, phrase[:cut]) and agrees(right, phrase[cut:]) for cut in breaks):
                raise ValueError(f'Unconfirmed speech beside a pause in the Venus passage: {left} / {right}')
        pauses.append([lo / RATE, hi / RATE])
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=pauses,
                le_gentil=dict(windows=windows))


def signed(clip, phrase):
    from aiden_boundaries import words

    check = clip.get('window_review', {})
    windows = check.get('pronunciation', {}).get('windows', [])
    pattern = FULL if phrase == INTRO else re.compile(SURNAME)
    expected_windows = 3 if phrase == INTRO else 2
    if (phrase not in POSITIONS.values() or tuple(words(clip.get('text', ''))) != phrase
            or clip.get('passed') is not True or check.get('version') != VERSION or len(windows) != expected_windows):
        return False
    for window in windows:
        if (not isinstance(window, dict) or not pattern.fullmatch(window.get('phones', ''))
                or window.get('following') != ('saw' if phrase == SIGHTING else '')
                or not all(isinstance(window.get(k), (int, float)) for k in
                           ('start_sample', 'stop_sample', 'start', 'final_vowel', 'end'))
                or not 0 <= window['start_sample'] < window['stop_sample']
                or not 0 <= window['start'] < window['final_vowel'] < window['end']
                or window['end'] - window['final_vowel'] < (.08 if phrase == INTRO else .06)):
            return False
    starts = [w['start_sample'] for w in windows]
    stops = [w['stop_sample'] for w in windows]
    if phrase == INTRO:
        return starts[0] == 0 < starts[1] < starts[2] and len(set(stops)) == 1 and clear_given_name(windows)
    return starts == [0, 0] and stops[0] < stops[1]
