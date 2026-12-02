"""Check the two printed counting examples and their intact Aiden recordings."""
from functools import lru_cache

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PHRASE = tuple('the word teon had become interchangeable with the tachund or hund of the anglo saxon language'.split())
COUNTING = tuple('those of south africa counted one two two and one two twos two twos and one'.split())
CITATION = tuple('and so one hundred was denoted as hund teontig'.split())
CITATION_END = 'h ʌ n d t iː ɔ n t ɪ ɡ'.split()
CITATION_END_OPEN = 'h ʌ n d t iː ɑː n t ɪ ɡ'.split()
VERSION = 'numeration-three-cited-forms-v3'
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


def join_teon(tokens):
    # The independent reader splits the single T IY AA N in the mastered
    # quotation into "T on". Verification still measures the entire word.
    if tokens[:5] == ['the', 'word', 't', 'on', 'had']:
        return ['the', 'word', 'teon', *tokens[4:]]
    return tokens


def matches(tokens, *, allow_confusions=False):
    tokens = join_teon(tokens)
    return len(tokens) == len(PHRASE) and all(
        observed == term or observed in SPELLINGS.get(term, ())
        or (allow_confusions and observed in CONFUSIONS.get(term, ()))
        for term, observed in zip(PHRASE, tokens))


def supported_readings(texts, readbacks):
    texts = [join_teon(line) for line in texts]
    readbacks = [join_teon(line) for line in readbacks]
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
    before = join_teon(before)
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
    # The second hund window ends at the onset of "of". Its vowel can mask
    # the preceding D when the long sentence is gain-adjusted and encoded.
    inner = (.010, 0) if term == 'hund' else (.025, .050)
    for lead, tail in ((.055, .035), inner):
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


def counting_pause(audio, start, end, first, second):
    if not all(tuple(words(line)) == COUNTING for line in (first, second)):
        return False
    gaps = interior_gaps(audio)
    if len(gaps) < 2 or gaps[1] != (start, end):
        return False
    left_cut = sum(gaps[0]) // 2
    right_cut = (start + end) // 2
    # Listen to all of the phrase, keeping the middle item between its
    # original silences. Long left-only readings can predict "three" after
    # "one, two" during that silence.
    for listen in (isolated, independent):
        if (tuple(words(listen(audio[:left_cut]))) != COUNTING[:6]
                or tuple(words(listen(audio[right_cut:]))) != COUNTING[7:]):
            return False
    middle = audio[left_cut:right_cut]
    if words(independent(middle)) != ['two'] or words(isolated(middle)) not in (['two'], ['to']):
        return False
    phones = [phone for phone, t in decode(audio) if left_cut <= t * RATE < right_cut]
    return phones == ['t', 'uː']


def citation_words(tokens):
    return (tuple(tokens[:-2]) == CITATION[:-2] and tokens[-2] in {'hund', 'hand', 'haunt'}
            and tokens[-1] in {'teontig', 'tiantig'})


def verify_citation(audio, first, second):
    if not all(citation_words(words(line)) for line in (first, second)):
        raise ValueError(f'The quoted hundred or its context differs: {first!r} / {second!r}')
    timed = decode(audio)
    labels = [phone for phone, _ in timed]
    # Begin the shorter window at "one hundred". The independent model hears
    # the open second vowel of teontig as ɑː on this American reading.
    # Both decodes must hear the final D of hund and the G of teontig.
    if labels[:6] != ['æ', 'n', 'd', 's', 'oʊ', 'w'] or labels[-13:] != ['æ', 'z', *CITATION_END]:
        raise ValueError(f'Incomplete hundred quotation: {labels[-13:]}')
    offset = max(0, round((timed[5][1] - .06) * RATE))
    shorter = [phone for phone, _ in decode(audio[offset:])]
    if shorter[-len(CITATION_END):] not in (CITATION_END, CITATION_END_OPEN) or any(
            timed[-11][1] < (a+b)/(2*RATE) < timed[-1][1] for a,b in interior_gaps(audio)):
        raise ValueError(f'The second window does not confirm two complete numerals: {shorter}')
    return dict(heard=[first, second], endings=[labels[-11:], shorter[-11:]])


def confirmed_citation(result, tokens):
    proof = result.get('hund_teontig', {})
    readings = [words(line) for line in proof.get('heard', [])]
    return (tuple(words(result.get('text', ''))) == CITATION and len(readings) == 2
            and list(tokens) in readings and all(citation_words(row) for row in readings)
            and proof.get('endings') in ([CITATION_END, CITATION_END], [CITATION_END, CITATION_END_OPEN]))


def while_different(audio):
    """Verify the concessive while and the final T of different in sentence 33."""
    import numpy as np

    padded = np.pad(audio, RATE // 10)
    reading = isolated(padded)
    if words(reading) != ['while', 'different'] or interior_gaps(audio):
        raise ValueError(f'Unclear or interrupted counting clause: {reading!r}')
    windows = [[phone for phone, _ in decode(samples)] for samples in
               (padded, np.pad(audio, (0, round(.08 * RATE))))]
    if any(phones != 'w aɪ l d ɪ f ɹ ə n t'.split() for phones in windows):
        raise ValueError(f'The opening diphthong or final consonant differs: {windows}')
    return dict(heard=reading, windows=windows)
