"""Recheck the two disputed terms in the CIBC sentence against the recorded speech."""
from aiden_boundaries import words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode

PHRASE = tuple(
    'cibc is also perfecting the technique for breeding parasites that prey on disapene scale insects '
    'notorious defoliants of fruit trees in the us and india'.split()
)
DASH = PHRASE.index('notorious')
FINAL_VERSION = 'pest-control-mastered-terms-v1'


def same_clause(reading, expected):
    if len(reading) != len(expected):
        return False
    return all(heard == printed
               or (printed == 'disapene' and heard in ('dissipine', 'disopene', 'disappear'))
               or (printed == 'defoliants' and heard == 'defoliance')
               for heard, printed in zip(reading, expected))


def verify(audio, first, second):
    import numpy as np
    from aiden_boundaries import RATE
    readings = [words(first), words(second)]
    if (not all(same_clause(row, PHRASE) for row in readings)
            or not any('defoliants' in row for row in readings)
            or not any(set(row) & {'disapene', 'dissipine', 'disopene'} for row in readings)):
        raise ValueError(f'Unconfirmed CIBC sentence or scientific terms: {first!r} / {second!r}')
    timed = timed_words(audio)
    if not same_clause([word for word, _ in timed], PHRASE):
        raise ValueError('The timed reading differs outside the two disputed CIBC terms')
    anchors = dict(timed)
    proof = {}
    for label, left, right, target in (
            ('disapene scale', 'prey', 'insects', ('d', 'ɪ', 's', 'ɪ', 'p', 'iː', 'n', 's', 'k', 'eɪ', 'l')),
            ('defoliants of', 'notorious', 'fruit', ('d', 'ɪ', 'f', 'oʊ', 'l', 'ɪ', 'ə', 'n', 't', 's', 'ʌ', 'v'))):
        start, end = anchors[left], anchors[right]
        phones = tuple(phone for phone, _ in decode(audio[start:end]))
        # The long MP3's gain changes the scale vowel in a tight ASR window.
        # Listen again with 100 ms of the actual adjoining words on each side.
        if label == 'disapene scale' and not contains_phones(phones, target):
            start, end = max(0, start - RATE // 10), min(len(audio), end + RATE // 10)
            phones = tuple(phone for phone, _ in decode(np.pad(audio[start:end], RATE // 10)))
        if not contains_phones(phones, target):
            raise ValueError(f'The recording does not confirm {label!r}: {phones}')
        proof[label] = dict(start_sample=start, end_sample=end, phones=phones)
    return proof


def contains_phones(heard, target):
    return any(heard[i:i + len(target)] == target for i in range(len(heard) - len(target) + 1))


WEEVIL = ('by', 'using', 'neochetina', 'bruci')


def genus_prefix(phones):
    # Include the introduction and all five genus syllables in their original order.
    return (len(phones) == 16
            and phones[:11] == ['b', 'aɪ', 'j', 'uː', 'z', 'ɪ', 'ŋ', 'n', 'iː', 'oʊ', 'k']
            and phones[11] in {'ɛ', 'æ'} and phones[12] == 't' and phones[13] in {'i', 'iː'}
            and phones[14] == 'n' and phones[15] in {'ə', 'ɐ', 'ɑː', 'a'})


def sustained_s(fractions):
    return any(min(fractions[i:i + 4]) >= .65 for i in range(len(fractions) - 3))


def confirmed_weevil_ending(item):
    proof = item.get('weevil_pronunciation', {})
    ending = [ph for ph, _ in proof.get('epithet', [])[-5:]]
    return (ending == ['b', 'ɹ', 'uː', 's', 'i'] and sustained_s(proof.get('sibilant_high_band', []))
            and not item.get('checked_internal_gaps', []))


def verify_weevil(audio, text, first, second):
    import numpy as np
    from aiden_boundaries import RATE, independent, interior_gaps, isolated

    # The book prints bruci. Compare that spelling independently from the
    # taxonomic bruchi, whose ch would correspond to a different consonant.
    for reading in (first, second):
        heard = words(reading)
        if (heard[:2] != ['by', 'using'] or heard[-1:] not in (
                ['bruci'], ['brucci'], ['brucey'], ['brucie'], ['brucy'], ['bruce'])
                or ''.join(heard[2:-1]) not in {
                    'neochetina', 'neocatina', 'neoketina', 'neokatina', 'neilkatina', 'neilcatina'}):
            raise ValueError(f'Unclear introduction or weevil name: {reading!r}')
    whole = decode(audio)
    phones = [ph for ph, _ in whole]
    if (len(phones) != 21 or not genus_prefix(phones[:16]) or phones[16:19] != ['b', 'ɹ', 'uː']
            or phones[19] not in {'s', 'ɾ', 't'} or phones[20] != 'i' or interior_gaps(audio)):
        raise ValueError(f'Incomplete or interrupted weevil name: {phones}')
    boundary = round(whole[16][1] * RATE)
    padding = RATE // 10
    prefix = np.pad(audio[:boundary - round(.085 * RATE)], padding)
    prefix_phones = [ph for ph, _ in decode(prefix)]
    if not genus_prefix(prefix_phones):
        raise ValueError(f'The genus is unclear before the epithet: {prefix_phones}')
    short = audio[boundary - round(.06 * RATE):]
    isolated_readings = [isolated(short), independent(short)]
    if not all(words(r) in (['bruci'], ['brucey'], ['brucie'], ['brucy']) for r in isolated_readings):
        raise ValueError(f'The last syllable of bruci is unclear: {isolated_readings}')
    origin = boundary - round(.18 * RATE)
    tail = decode(np.pad(audio[origin:], padding))
    if [ph for ph, _ in tail[-5:]] != ['b', 'ɹ', 'uː', 's', 'i']:
        raise ValueError(f'The epithet does not contain the complete BROO-see sequence: {tail}')
    # The whole-phrase phone recognizer can confuse s with a tap. Require a
    # sustained high-frequency hiss in the original samples between oo and ee.
    s_start, ee_start = [origin + round(t * RATE) - padding for _, t in tail[-2:]]
    win = RATE // 50
    hann = np.hanning(win)
    high = np.fft.rfftfreq(win, 1 / RATE) >= 4000
    fractions = []
    for i in range(max(0, s_start - win), min(ee_start, len(audio)) - win + 1, win // 2):
        power = abs(np.fft.rfft(audio[i:i + win] * hann)) ** 2
        fractions.append(float(power[high].sum() / (power.sum() + 1e-14)))
    if not sustained_s(fractions):
        raise ValueError('No sustained sibilant between the two vowels of the printed bruci')
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[],
                weevil_pronunciation=dict(whole=phones, genus=prefix_phones, epithet=tail,
                                          isolated_readings=isolated_readings, sibilant_high_band=fractions))
