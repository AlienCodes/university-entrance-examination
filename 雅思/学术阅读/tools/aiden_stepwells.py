"""Verify the continuous reading of Neemrana Ki Baori in Stepwells, sentence 33."""
from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode


VERSION = 'neemrana-ki-baori-in-context-v1'
INTRO = ('still', 'in', 'public', 'use', 'is')
SITE = ('neemrana', 'ki', 'baori')
ROAD = ('located', 'just', 'off', 'the', 'jaipur', 'delhi', 'highway')
PHRASE = INTRO + SITE + ROAD

# English readers may join printed words in this site name. Only its position
# between "is" and "located" uses these spellings, after the sound is checked.
NAME_SPELLINGS = {place + suffix for place in ('neemrana', 'nimrana', 'niemrana')
                  for suffix in ('kibaori', 'kibawari')}
# The interview host says /ni:m/ in both windows. The course's earlier
# "Raniji Ki Baori" supplies the connected reading of the next two words.
PLACE_PHONES = ({'n'}, {'iː'}, {'m'}, {'ɹ', 'r'}, {'a', 'ɑː', 'ʌ'}, {'n'}, {'ə', 'ɐ', 'ɑː'}, {'k'}, {'i', 'iː'})
BAORI_PHONES = ({'b'}, {'ɐ', 'ɑː', 'aʊ', 'a'}, {'oʊ', 'ɚ', 'ɔ'}, {'ɹ', 'r'}, {'i', 'iː'})


def matches_left(tokens):
    return tuple(tokens[:len(INTRO)]) == INTRO and ''.join(tokens[len(INTRO):]) in NAME_SPELLINGS


def matches_road(tokens):
    return tuple(tokens[:-2]) == ROAD[:-2] and tuple(tokens[-2:]) in {
        ('delhi', 'highway'), ('deli', 'highway'), ('delly', 'highway')}


def matches_phrase(tokens):
    return matches_left(tokens[:-len(ROAD)]) and matches_road(tokens[-len(ROAD):])


def measure_site(audio, timed):
    anchors = dict(timed)
    left = max(0, anchors['is'] - RATE // 10)
    right = min(len(audio), anchors['located'] + RATE // 5)
    views = []
    # The whole phrase also establishes the final vowel of Baori. The local
    # window independently checks Neemrana and Ki against the neighbouring words.
    for start, stop, pattern in ((0, len(audio), PLACE_PHONES + BAORI_PHONES), (left, right, PLACE_PHONES)):
        phones = [(phone, start + round(t * RATE)) for phone, t in decode(audio[start:stop])]
        matches = [phones[i:i+len(pattern)] for i in range(len(phones)-len(pattern)+1)
                   if anchors['is'] <= phones[i][1] < phones[i+len(pattern)-1][1] < anchors['located'] + RATE//20
                   and all(phone in allowed for (phone, _), allowed in zip(phones[i:], pattern))]
        if len(matches) != 1:
            raise ValueError(f'Incomplete Neemrana Ki Baori or wrong vowel: {[ph for ph, _ in phones]}')
        views.append(dict(window=[start, stop], phones=matches[0]))
    if any(abs(a[1]-b[1]) > RATE//12 for a, b in zip(views[0]['phones'], views[1]['phones'])):
        raise ValueError('The readings of Neemrana and Ki disagree on their position')
    return views


def verify(audio, text, heard):
    timed = timed_words(audio)
    second = independent(audio)
    if not all(matches_phrase(tokens) for tokens in (words(heard), words(second), [w for w, _ in timed])):
        raise ValueError(f'The words around Neemrana Ki Baori or the highway differ: {heard!r}, {second!r}')
    views = measure_site(audio, timed)
    boundaries = []
    for start, end in interior_gaps(audio):
        if views[0]['phones'][0][1] <= (start+end)//2 <= views[0]['phones'][-1][1]:
            raise ValueError('A pause interrupts Neemrana Ki Baori')
        pad = min(round(.08*RATE), (end-start)//2)
        readings = [(read(audio[:start+pad]), read(audio[end-pad:])) for read in (isolated, independent)]
        if not all(matches_left(words(l)) and matches_road(words(r)) for l, r in readings):
            raise ValueError(f'The pause must follow the complete place name: {readings}')
        boundaries.append(dict(seconds=[start/RATE, end/RATE], readings=readings))
    return dict(text=text, heard=heard, second_heard=second, checked_internal_gaps=[b['seconds'] for b in boundaries],
                neemrana_reading=dict(version=VERSION, views=views, boundaries=boundaries))


def confirmed(evidence, tokens):
    measurement = evidence.get('neemrana_reading', {})
    return (measurement.get('version') == VERSION and len(measurement.get('views', [])) == 2
            and tuple(words(evidence.get('text', ''))) == PHRASE and matches_phrase(tokens))


# Two earlier accepted original phrases contain Bundi and Nathavatji separately.
# Check the plural and past endings as well when the names recur in sentence 29.
PATRON = tuple('the intricately carved monument is one of twenty one baoris commissioned in the bundi area by nathavatji'.split())
PATRON_VERSION = 'bundi-and-nathavatji-in-context-v1'
PLURAL = ({'b'}, {'aʊ', 'ɑː', 'ɐ'}, {'ɚ', 'oʊ', 'ɔ'}, {'ɹ', 'r'}, {'i', 'iː'}, {'z'})
PAST = ({'k'}, {'ə', 'ɐ'}, {'m'}, {'ɪ'}, {'ʃ'}, {'ə', 'ɐ'}, {'n'}, {'d'})
BUNDI = ({'b'}, {'ʊ', 'uː', 'u'}, {'n'}, {'d'}, {'i', 'iː'})
NATHAVATJI = ({'n'}, {'a', 'ɑ', 'ɑː'}, {'t'}, {'h'}, {'aʊ', 'a', 'ɑː', 'ɑ', 'ɐ'},
              {'v'}, {'a', 'ɑ', 'ɑː', 'ə', 'ɐ'}, {'dʒ'}, {'i', 'iː'})
PATRON_SPELLINGS = {
    'baoris': {'baoris', 'boweries', 'bowerys', "bowery's", 'bawris', 'bhowries'},
    'commissioned': {'commissioned', 'commission'},
    'bundi': {'bundi', 'bundy'},
    'nathavatji': {'nathavatji', 'nathavatjee', 'nathavatgi', 'nathaviji', 'nethavagie',
                   'natavachi', 'nathavachi', 'nathavati'},
}
BREAKS = [PATRON.index(w) for w in ('is', 'commissioned', 'in', 'by')]


def patron_words(expected, tokens):
    if expected and expected[-1] == 'nathavatji' and len(tokens) >= len(expected):
        # The two English transcripts can put word spaces inside the surname.
        index = len(expected)-1
        tokens = [*tokens[:index], ''.join(tokens[index:])]
    return len(expected) == len(tokens) and all(
        t in PATRON_SPELLINGS.get(e, (e,)) for e, t in zip(expected, tokens))


def locate(phones, pattern, lower, upper):
    spans = [phones[i:i+len(pattern)] for i in range(len(phones)-len(pattern)+1)
             if lower <= phones[i][1] < phones[i+len(pattern)-1][1] <= upper
             and all(p in allowed for (p, _), allowed in zip(phones[i:], pattern))]
    if len(spans) != 1:
        raise ValueError('The recorded pronunciation differs: ' + ' '.join(p for p,t in phones if lower <= t <= upper))
    return spans[0]


def patron_measurements(audio, timed):
    # Bound the measurements by ordinary ASR anchor words, independently of how
    # either reader spelled the plural, the town, or the name of the patron.
    marks = dict(timed)
    units = [('baoris', PLURAL, marks['twenty'], marks['in']),
             ('commissioned', PAST, marks['twenty'], marks['in']+RATE//5),
             ('Bundi', BUNDI, marks['in'], marks['area']+RATE//8),
             ('Nathavatji', NATHAVATJI, marks['by'], len(audio))]
    result = {}
    full = [(s, round(t*RATE)) for s,t in decode(audio)]
    for word, pattern, begin, end in units:
        start, stop = max(0, begin-RATE//4), min(len(audio), end+RATE//3)
        first = locate(full, pattern, begin, end)
        localized = [(s, start+round(t*RATE)) for s,t in decode(audio[start:stop])]
        try:
            second = locate(localized, pattern, begin, end)
        except ValueError:
            # In the accepted s28 AAC, the local crop merges the aspiration into
            # the stop. The whole utterance must still contain its audible release.
            if word == 'Nathavatji':
                secondary_pattern = pattern[:3] + pattern[4:]
            elif word == 'Bundi':
                # The earlier course recording has /ʊ/ in the whole phrase and
                # a close rounded central vowel in the isolated town name.
                secondary_pattern = (BUNDI[0], BUNDI[1] | {'ʉ'}, *BUNDI[2:])
            else:
                raise
            second = locate(localized, secondary_pattern, begin, end)
        if any(abs(first[i][1]-second[i][1]) > RATE//10 for i in (0, -1)):
            raise ValueError(f'The two acoustic windows disagree on {word}')
        result[word] = dict(whole=first, local=second, window=[start, stop])
    return result


def verify_patron(audio, text, first):
    timed = timed_words(audio)
    second = independent(audio)
    if not all(patron_words(PATRON, t) for t in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError(f'The words around Bundi and Nathavatji differ: {first!r}, {second!r}')
    measurements = patron_measurements(audio, timed)
    sides = []
    for start, end in interior_gaps(audio):
        if any(r['whole'][0][1] <= (start+end)//2 <= r['whole'][-1][1] for r in measurements.values()):
            raise ValueError('A pause interrupts a printed word in the Bundi passage')
        pad = min(round(.08*RATE), (end-start)//2)
        pairs = [(read(audio[:start+pad]), read(audio[end-pad:])) for read in (isolated, independent)]
        cuts = [i for i in BREAKS if all(patron_words(PATRON[:i], words(l)) and
                                         patron_words(PATRON[i:], words(r)) for l,r in pairs)]
        if len(cuts) != 1:
            raise ValueError(f'Unconfirmed words around the pause before Nathavatji: {pairs}')
        sides.append(dict(seconds=[start/RATE, end/RATE], word_index=cuts[0], readings=pairs))
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[s['seconds'] for s in sides],
                stepwell_patron=dict(version=PATRON_VERSION, measurements=measurements, boundaries=sides))


def confirmed_patron(evidence, tokens):
    data = evidence.get('stepwell_patron', {})
    return (data.get('version') == PATRON_VERSION and set(data.get('measurements', {})) == {'baoris', 'commissioned', 'Bundi', 'Nathavatji'}
            and tuple(words(evidence.get('text', ''))) == PATRON and patron_words(PATRON, tokens))
