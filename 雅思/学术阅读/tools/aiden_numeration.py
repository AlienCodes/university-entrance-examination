"""Compare the three quoted numerals in sentence 19 with Aiden's adjacent readings."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, isolated, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PHRASE = tuple('the word teon had become interchangeable with the tachund or hund of the anglo saxon language'.split())
VERSION = 'numeration-three-cited-forms-v2'
SPELLINGS = {
    'teon': {'teon', 'tion', 'tian', 'tyon', 'tyan'},
    'tachund': {'tachund', 'tachuned', 'techund', 'tichund', 'tachoond', 'tachooned', 'tachond'},
    'hund': {'hund', 'hand', 'hond'},
}
# The two recognizers substitute familiar words for different numerals on the
# same clean take. A second reading at a different offset and the actual phones
# must support each disputed numeral, including CH, N D and the single-syllable hund.
CONFUSIONS = {'tachund': {'tattooed', 'tattuned'}, 'hund': {'hundred'}}
# The neighboring sentences supply three readings of tachund, and hund immediately
# before teontig. Short windows can transcribe the first vowel of tachund as EH.
EXPECTED = {
    'teon': {'T IY AA N', 'T IY AO N'},
    'tachund': {'T AE CH UW N D', 'T EH CH UW N D'},
    'hund': {'HH AH N D', 'HH AA N D'},
}
CONTRASTS = {
    'teon': forms(('T', 'D', ''), ('IY AA', 'IY AO', 'EH AO', 'EH OW', 'IY OW', 'IY AH',
                                    'EH', 'IY', 'AY', 'IY AE'), ('N', '', 'NG')),
    'tachund': forms(('T', 'D', ''), ('AE', 'AA', 'AH', 'EH', 'IH'), ('CH', 'K', 'T', 'HH', 'SH', ''),
                     ('UW', 'UH', 'AH', ''), ('N D', 'N', 'D', 'N D R AH D')),
    'hund': forms(('HH', ''), ('AH', 'UH', 'AE', 'AO', 'UW', 'AA'),
                  ('N D', 'N', 'N D R AH D', 'M', 'N T', 'D')),
}


def matches(tokens, *, allow_confusions=False):
    return len(tokens) == len(PHRASE) and all(
        observed == term or observed in SPELLINGS.get(term, ())
        or (allow_confusions and observed in CONFUSIONS.get(term, ()))
        for term, observed in zip(PHRASE, tokens))


def supported_readings(texts, readbacks):
    if len(texts) != 2:
        return False
    if all(matches(line) for line in texts):
        return True
    if not readbacks or not all(matches(line, allow_confusions=True) for line in [*texts, *readbacks]):
        return False
    for term in CONFUSIONS:
        pos = PHRASE.index(term)
        # A diagnostic transcript cannot supply a common-word substitution
        # which the first recognizer never heard on this recording.
        if texts[0][pos] in CONFUSIONS[term] and not any(r[pos] == texts[0][pos] for r in readbacks):
            return False
        if not any(r[pos] in SPELLINGS[term] for r in [*texts, *readbacks]):
            return False
    return True


def word_ranges(timed):
    phones = [phone for phone, _ in timed]
    teon = [i for i in range(1, min(15, len(phones) - 4))
            if phones[i-1:i+2] == ['d', 't', 'iː'] and phones[i+2] in {'ɑː', 'ɔ', 'oː'}
            and phones[i+3:i+5] == ['n', 'h']]
    numerals = [i for i in range(2, len(phones) - 11)
                if phones[i] == 't' and phones[i+1] in {'æ', 'a', 'ɑː', 'ɛ', 'ə'}
                and phones[i+2:i+6] == ['tʃ', 'uː', 'n', 'd'] and phones[i+6] in {'ɔːɹ', 'ɔɹ'}
                and phones[i+7] == 'h' and phones[i+8] in {'ʌ', 'ɑː', 'a'}
                and phones[i+9:i+11] == ['n', 'd'] and phones[i+11] in {'ʌ', 'ə', 'ɐ'}]
    if len(teon) != 1 or len(numerals) != 1 or teon[0] + 4 >= numerals[0]:
        raise ValueError(f'Unclear numeral, conjunction or final consonant in sentence 19: {phones}')
    t, n = teon[0], numerals[0]
    return {name: (timed[start][1], timed[stop][1]) for name, start, stop in
            [('teon', t, t+4), ('tachund', n, n+6), ('hund', n+7, n+11)]}


@lru_cache(maxsize=3)
def decoder(term):
    return grammar_decoder(CONTRASTS[term], {}, '{term}')


def confirmed_windows(term, readings):
    return len(readings) == 2 and all(
        r.get('phones') in EXPECTED[term] and r.get('confidence', 0) >= .10
        and r.get('end', 0) - r.get('start', 0) >= (.30 if term == 'tachund' else .18)
        for r in readings)


def pause_before_hund(before, after, start, end, proof):
    # In the intact phrase the vowel of "or" precedes the gap. Both the h
    # and the following vowel of "hund" are on the right.
    if len(before) != PHRASE.index('hund') or tuple(after) != PHRASE[len(before):]:
        return False
    left = list(before)
    pos = PHRASE.index('tachund')
    if left[pos] in {'tatooned', 'tatoooned'}:
        left[pos] = 'tachund'
    spans = proof['open_spans']
    return (matches(left + after, allow_confusions=True)
            and spans['tachund'][1] <= start / RATE < spans['hund'][0]
            and end / RATE <= spans['hund'][0] + .02)


def measure(audio, term, begin, end):
    readings = []
    for lead, tail in ((.055, .035), (.025, .050)):
        offset = max(0, round((begin - lead) * RATE))
        sample = audio[offset:round((end + tail) * RATE)]
        label, probability, start, stop = locate_sound(sample, decoder(term), CONTRASTS[term])
        readings.append(dict(phones=CONTRASTS[term][label], confidence=round(float(probability), 4),
                             start=(start + offset) / RATE, end=(stop + offset) / RATE))
    if not confirmed_windows(term, readings):
        raise ValueError(f'The two readings of {term} differ from the adjacent examples: {readings}')
    return readings


def verify(audio, first, second):
    texts = [words(line) for line in (first, second)]
    readbacks = []
    if all(matches(line, allow_confusions=True) for line in texts) and not all(matches(line) for line in texts):
        for padding in (0, 2400):
            reading = isolated(audio, padding=padding)
            if matches(words(reading), allow_confusions=True):
                readbacks.append(reading)
    if not supported_readings(texts, [words(line) for line in readbacks]):
        raise ValueError(f'The numeral citation or its surrounding text differs: {first!r} / {second!r}')
    spans = word_ranges(decode(audio))
    if any(begin * RATE < (a + b) / 2 < end * RATE for begin, end in spans.values()
           for a, b in interior_gaps(audio)):
        raise ValueError('Interrupted word in the numeral citation')
    return dict(heard=[first, second], readbacks=readbacks, open_spans=spans,
                windows={term: measure(audio, term, *span) for term, span in spans.items()})


def confirmed(evidence, tokens):
    proof = evidence.get('numeration_reading', {})
    texts = [words(line) for line in proof.get('heard', [])]
    return (tuple(words(evidence.get('text', ''))) == PHRASE and list(tokens) in texts
            and supported_readings(texts, [words(line) for line in proof.get('readbacks', [])])
            and all(confirmed_windows(term, proof.get('windows', {}).get(term, [])) for term in EXPECTED))
