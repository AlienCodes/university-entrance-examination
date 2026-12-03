"""Verify both readings of the French astronomer's name in the Venus transit passage."""
import re


INTRO = tuple('the person who deserves most sympathy is the french astronomer guillaume le gentil'.split())
SIGHTING = tuple('le gentil saw a wonderful transit but the ships pitching and rolling ruled out any attempt at making accurate observations'.split())
POSITIONS = {(25, 1): INTRO, (27, 2): SIGHTING}
VERSION = 'le-gentil-venus-v4'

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
NO_FIRST_VOWEL = re.compile(r'(?<!\S)ɡ (?:o|oʊ|ɔ|ɔ̃) m ' + SURNAME + r'$')
BEFORE_SAW = re.compile(r'^' + SURNAME + r'(?= s (?:a|ɑ|ɔ))')
SOURCE_TAKE = 'e7fe124e69f3f2ae1426b38ef9e0fe87708a7c13e9a9adbb327f7b3a9d03eafa'
SOURCE_MEMBER = 'aiden-takes/f4fe41af901082195cad96357974a6375cea857ed114304bd3036ed210d532fe.flac'
# In this authenticated take the complete given name occupies 4.24–4.73 s.
GIVEN_SPAN = (67840, 75680)


class UnresolvedFirstVowel(ValueError):
    """The surname is intact but this phone decoding merged the two vowels in Guillaume."""


def given_wave_matches(proof):
    return (proof.get('source_sha256') == SOURCE_TAKE and tuple(proof.get('samples', ())) == GIVEN_SPAN
            and abs(proof.get('lag_samples', 65)) <= 16
            and proof.get('worst_window_correlation', 0) >= .99
            and proof.get('average_correlation', 0) >= .995
            and proof.get('max_level_difference_db', 2) <= 1.6)


def compare_given_name(audio):
    import hashlib
    import io
    import zipfile
    import numpy as np
    import soundfile as sf
    import soxr
    from aiden_boundaries import RATE
    from aiden_encoded_audio import compare_waveforms
    from lesson import PROJECT

    with zipfile.ZipFile(PROJECT / '审校/Aiden/13-6/复验原声/C9T2P2.zip') as archive:
        original = archive.read(SOURCE_MEMBER)
    if hashlib.sha256(original).hexdigest() != SOURCE_TAKE:
        raise ValueError('The archived Guillaume reference has changed')
    wave, sr = sf.read(io.BytesIO(original), dtype='float32')
    reference = soxr.resample(wave, sr, RATE)
    if len(reference) != len(audio):
        raise ValueError('The disputed name does not align with the reviewed original')
    lo, hi = GIVEN_SPAN
    source, actual = reference[lo:hi], audio[lo:hi]
    # Mastering changes gain. Preserve the envelope and compare every voiced
    # 25 ms window with one fixed delay, including the onset of the first vowel.
    gain = float(np.linalg.norm(actual) / np.linalg.norm(source))
    proof = dict(source_sha256=SOURCE_TAKE, samples=list(GIVEN_SPAN), gain=gain,
                 **compare_waveforms(source * gain, actual))
    if not given_wave_matches(proof):
        raise ValueError('The given name differs from the verified Aiden waveform')
    return proof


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
        if phrase == INTRO and (merged := NO_FIRST_VOWEL.search(phonetic)):
            raise UnresolvedFirstVowel(merged.group())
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
        # Keep the full sentence and the contexts beginning at sympathy, is and the.
        bounds = [(0, len(audio)), *((timed[i][1], len(audio)) for i in range(anchor - 4, anchor - 1))]
        breaks = (6, 10)  # after sympathy or after astronomer
    else:
        anchor = labels.index('saw')
        bounds = [(0, timed[i][1]) for i in (anchor + 2, anchor + 3)]  # before wonderful, then transit
        breaks = (6,)  # the printed dash after transit
    if len(set(bounds)) != len(bounds) or any(not 0 <= lo < hi <= len(audio) for lo, hi in bounds):
        raise ValueError('Missing distinct speech windows around Le Gentil')
    windows, merged = [], []
    for lo, hi in bounds:
        try:
            windows.append(read_name(audio, lo, hi, phrase))
        except UnresolvedFirstVowel as error:
            merged.append(dict(start_sample=lo, stop_sample=hi, phones=str(error)))
    if phrase == INTRO and (len(windows) < 3 or not clear_given_name(windows)):
        raise ValueError('Three contexts must resolve the full name and two must identify the clear first vowel')
    proof = dict(windows=windows)
    if merged:
        proof.update(merged=merged, given_wave=compare_given_name(audio))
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
                le_gentil=proof)


def signed(clip, phrase):
    from aiden_boundaries import words

    check = clip.get('window_review', {})
    proof = check.get('pronunciation', {})
    windows = proof.get('windows', [])
    merged = proof.get('merged', [])
    pattern = FULL if phrase == INTRO else re.compile(SURNAME)
    expected_windows = 4 if phrase == INTRO else 2
    if (phrase not in POSITIONS.values() or tuple(words(clip.get('text', ''))) != phrase
            or clip.get('passed') is not True or check.get('version') != VERSION
            or len(windows) + len(merged) != expected_windows):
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
        if starts != sorted(starts):
            return False
        if merged:
            if (len(merged) != 1 or clip.get('source_take_sha256') != SOURCE_TAKE
                    or not given_wave_matches(proof.get('given_wave', {}))):
                return False
            extra = merged[0]
            if (not isinstance(extra, dict) or not NO_FIRST_VOWEL.fullmatch(extra.get('phones', ''))
                    or type(extra.get('start_sample')) is not int or extra.get('stop_sample') != stops[0]
                    or not 0 <= extra['start_sample'] < stops[0]):
                return False
            starts.append(extra['start_sample'])
        return min(starts) == 0 and len(set(starts)) == 4 and len(set(stops)) == 1 and clear_given_name(windows)
    return not merged and starts == [0, 0] and stops[0] < stops[1]
