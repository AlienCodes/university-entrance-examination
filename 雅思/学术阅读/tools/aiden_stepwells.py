"""Check the named monuments and patron in the Stepwells recording."""
from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode


RANI = ('the', 'stepwell', 'of', 'rani', 'ki', 'vav')
QUEEN = ('queens', 'stepwell')
RANI_VERSION = 'rani-ki-vav-and-queens-stepwell-v1'
RANI_PHONES = ({'ɹ', 'r'}, {'a', 'ɑː'}, {'n'}, {'i', 'iː'}, {'k'}, {'i', 'iː'},
               {'v', 'ʋ'}, {'a', 'ɑː'}, {'v', 'ʋ'})
POSSESSIVE = ({'k'}, {'w'}, {'i', 'iː'}, {'n'}, {'z'})
STEPWELL = ({'t'}, {'ɛ'}, {'p'}, {'w'}, {'ɛ'}, {'l'})


def rani_words(expected, tokens):
    tokens = list(tokens)
    for i in range(len(tokens) - 1):
        if tokens[i:i+2] == ['step', 'well']:
            tokens[i:i+2] = ['stepwell']
            break
    if expected == QUEEN:
        return tuple(tokens) == QUEEN
    return (expected == RANI and tuple(tokens[:4]) == RANI[:4] and
            ''.join(tokens[4:]) in ('kivav', 'kivov'))


def verify_rani(audio, text, first):
    import numpy as np
    expected = tuple(words(text))
    timed = timed_words(audio)
    second = independent(audio)
    if not all(rani_words(expected, t) for t in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError(f'Incomplete Rani Ki Vav or possessive Stepwell reading: {first!r}, {second!r}')
    if interior_gaps(audio):
        raise ValueError(f'Unexpected internal pause in {text}')
    marks = dict(timed)
    if expected == RANI:
        # Keep "of" in the second reading so both windows establish the same three words.
        start = max(0, marks['of'] - round(.12 * RATE))
        end = len(audio)
        whole_patterns = (RANI_PHONES,)
        # Removing the preceding word can move the last vowel of Rani towards
        # [ɨ] in the phone transcription. Require [i] in the full utterance.
        local_patterns = (RANI_PHONES[:3] + ({'i', 'iː', 'ɨ'},) + RANI_PHONES[4:],)
    else:
        # Include the following stop to distinguish Queen's from Queen before "Stepwell".
        # The two adjacent sibilants can also be heard separately.
        start = 0
        end = min(len(audio), marks.get('stepwell', marks.get('step')) + round(.40 * RATE))
        whole_patterns = tuple(POSSESSIVE + s + STEPWELL for s in ((), ({'s'},)))
        local_patterns = tuple(POSSESSIVE + s + STEPWELL[:2] for s in ((), ({'s'},)))
    views = []
    # Silence outside the excerpt gives the decoder context for the final v.
    whole_pad = round(.12 * RATE) if expected == RANI else 0
    for left, right, pad, patterns in ((0, len(audio), whole_pad, whole_patterns),
                                       (start, end, round(.15 * RATE), local_patterns)):
        signal = np.pad(audio[left:right], (pad, round(.20 * RATE))) if pad else audio
        phones = [(ph, left - pad + round(sec * RATE)) for ph, sec in decode(signal)]
        hits = [phones[i:i+len(pattern)] for pattern in patterns for i in range(len(phones)-len(pattern)+1)
                if all(ph in allowed for (ph, _), allowed in zip(phones[i:], pattern))]
        if len(hits) != 1 or (expected == RANI and hits[0][0][1] < marks['of']):
            raise ValueError(f'Missing or different sounds in {text}: {[ph for ph, _ in phones]}')
        views.append(dict(window=[left, right], phones=hits[0]))
    # Either window can resolve an extra s between the possessive z and t.
    anchors = [[(ph, position) for ph, position in view['phones'] if ph != 's'] for view in views]
    if any(abs(a[1] - b[1]) > RATE // 12 for a, b in zip(*anchors)):
        raise ValueError(f'The two readings locate different sounds in {text}')
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[],
                rani_reading=dict(version=RANI_VERSION, views=views))


def confirmed_rani(evidence, tokens):
    finding = evidence.get('rani_reading', {})
    expected = tuple(words(evidence.get('text', '')))
    return (finding.get('version') == RANI_VERSION and len(finding.get('views', [])) == 2
            and rani_words(expected, tokens))


VERSION = 'neemrana-ki-baori-in-context-v3'
INTRO = ('still', 'in', 'public', 'use', 'is')
SITE = ('neemrana', 'ki', 'baori')
ROAD = ('located', 'just', 'off', 'the', 'jaipur', 'delhi', 'highway')
PHRASE = INTRO + SITE + ROAD

# English readers may join printed words in this site name. Only its position
# between "is" and "located" uses these spellings, after the sound is checked.
NAME_SPELLINGS = {place + suffix for place in ('neemrana', 'nimrana', 'niemrana')
                  for suffix in ('kibaori', 'kibawari')}
# The whole-passage MP3 gives this spelling at 333.170 seconds. The two
# acoustic windows below independently locate the name in the printed phrase.
NAME_SPELLINGS.add('nimranakibaouri')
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
    import numpy as np
    anchors = dict(timed)
    left = max(0, anchors['is'] - RATE // 10)
    right = min(len(audio), anchors['located'] + RATE // 5)
    views = []
    # The whole phrase also establishes the final vowel of Baori. The local
    # window independently checks Neemrana and Ki against the neighbouring words.
    for start, stop, pattern in ((0, len(audio), PLACE_PHONES + BAORI_PHONES), (left, right, PLACE_PHONES)):
        # Moving earlier speech by 365 ms changed MP3 frame alignment. When
        # the whole-window decoder loses the unstressed vowel, shift its input
        # by half a phone frame. Both readings must still find every phone.
        for pad in ((0, RATE//100) if stop == len(audio) and start == 0 else (0,)):
            window = audio[start:stop]
            if pad:
                window = np.pad(window, (pad, round(.15 * RATE)))
            phones = [(phone, start - pad + round(t * RATE)) for phone, t in decode(window)]
            matches = [phones[i:i+len(pattern)] for i in range(len(phones)-len(pattern)+1)
                       if anchors['is'] <= phones[i][1] < phones[i+len(pattern)-1][1] < anchors['located'] + RATE//20
                       and all(phone in allowed for (phone, _), allowed in zip(phones[i:], pattern))]
            if matches:
                break
        if len(matches) != 1:
            raise ValueError(f'Incomplete Neemrana Ki Baori or wrong vowel: {[ph for ph, _ in phones]}')
        views.append(dict(window=[start, stop], leading_pad_samples=pad, phones=matches[0]))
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
PATRON_VERSION = 'bundi-and-nathavatji-with-article-v3'
PLURAL = ({'b'}, {'aʊ', 'ɑː', 'ɐ'}, {'ɚ', 'oʊ', 'ɔ'}, {'ɹ', 'r'}, {'i', 'iː'}, {'z'})
PAST = ({'k'}, {'ə', 'ɐ'}, {'m'}, {'ɪ'}, {'ʃ'}, {'ə', 'ɐ'}, {'n'}, {'d'})
BUNDI = ({'b'}, {'ʊ', 'uː', 'u'}, {'n'}, {'d'}, {'i', 'iː'})
NATHAVATJI = ({'n'}, {'a', 'ɑ', 'ɑː'}, {'t'}, {'h'}, {'aʊ', 'a', 'ɑː', 'ɑ', 'ɐ'},
              {'v'}, {'a', 'ɑ', 'ɑː', 'ə', 'ɐ'}, {'dʒ'}, {'i', 'iː'})
PATRON_SPELLINGS = {
    'intricately': {'intricately', 'intrically'},
    'baoris': {'baoris', 'boweries', 'bowerys', "bowery's", 'bawris', 'bhowries'},
    'commissioned': {'commissioned', 'commission'},
    'bundi': {'bundi', 'bundy'},
    'nathavatji': {'nathavatji', 'nathavatjee', 'nathavatgi', 'nathavatg', 'nathaviji', 'nethavagie',
                   'natavachi', 'nathavachi', 'nathavati', 'natavatji', 'nathavaji'},
}
BREAKS = [PATRON.index(w) for w in ('is', 'commissioned', 'in', 'by')]


def patron_words(expected, tokens):
    if expected and expected[-1] == 'nathavatji' and len(tokens) >= len(expected):
        # The two English transcripts can put word spaces inside the surname.
        index = len(expected)-1
        ending = tuple(tokens[index:])
        # Two spellings of the same continuous four-syllable name in take
        # 836976. Its opening, aspiration and final affricate are checked below.
        name = 'nathavatji' if ending in {('not', 'havaji'), ('nhat', 'havaji')} else ''.join(ending)
        tokens = [*tokens[:index], name]
    return len(expected) == len(tokens) and all(
        t in PATRON_SPELLINGS.get(e, (e,)) for e, t in zip(expected, tokens))


def locate(phones, pattern, lower, upper):
    spans = [phones[i:i+len(pattern)] for i in range(len(phones)-len(pattern)+1)
             if lower <= phones[i][1] < phones[i+len(pattern)-1][1] <= upper
             and all(p in allowed for (p, _), allowed in zip(phones[i:], pattern))]
    if len(spans) != 1:
        raise ValueError('The recorded pronunciation differs: ' + ' '.join(p for p,t in phones if lower <= t <= upper))
    return spans[0]


def locate_patron_word(phones, pattern, begin, end):
    try:
        return locate(phones, pattern, begin, end)
    except ValueError:
        if pattern != PLURAL:
            raise
        # In some readings the complete /aʊ/ has a single label before /r/.
        # Require both the final vowel and the following voiced plural.
        return locate(phones, (PLURAL[0], {'aʊ'}, *PLURAL[3:]), begin, end)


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
        if word == 'Nathavatji':
            # Keep "in the Bundi area by" as context. The shorter crop at
            # "by" relabels the unstressed vowel in the name on take 836976.
            # Still require the entire name to occur after "by" in both views.
            start = max(0, marks['in']-RATE//4)
        first = locate_patron_word(full, pattern, begin, end)
        localized = [(s, start+round(t*RATE)) for s,t in decode(audio[start:stop])]
        try:
            second = locate_patron_word(localized, pattern, begin, end)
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


# Sentence 29 continues after the printed words "forty metres long,". Aiden
# pronounced both names in take 818033, but started at "intricately".
PRECEDING_WORDS = 'forty metres long'
GUIDE_WORDS = 'commissioned in the Bundi area by Nathavatji'
OPENING = ({'ð'}, {'ɪ', 'i', 'iː', 'ə'}, {'ɪ', 'i', 'ᵻ'}, {'n'}, {'t'}, {'ɹ', 'r'},
           {'ɪ', 'ᵻ', 'ə'}, {'k'}, {'ə', 'ɐ', 'ᵻ'}, {'t'}, {'l'}, {'i', 'iː'})


def article_and_adverb(phones, *, after=0):
    # The article ends in a vowel and intricately starts with one. In fluent
    # speech the two vowels can be given one label. Keep the initial dental
    # fricative and all four syllables of the following word in either case.
    before = [event for event in phones if event[1] >= after]
    for pattern in (OPENING, OPENING[:2] + OPENING[3:]):
        seq = before[:len(pattern)]
        if len(seq) == len(pattern) and all(p in allowed for (p, _), allowed in zip(seq, pattern)):
            return seq
    raise ValueError(f'The article or part of intricately is missing: {[s for s,_ in before[:14]]}')


def patron_reading(target, attempt):
    # Both phonetic inputs produced the intended sounds in actual Aiden takes:
    # Boondi in 824015, and Naat-hah-vat-jee in 818033.
    town, name = (('Boondi', 'Naat-hah-vat-jee'), ('Bundi', 'Naat-hah-vat-jee'),
                  ('Boondi', 'Naath-avat-jee'))[attempt % 3]
    return target[:1].upper() + target[1:].replace('Bundi', town).replace('Nathavatji', name)


def patron_in_context(example, target):
    lead = example['printed_lead']
    if (example.get('mode') != 'recorded-words-v1' or example.get('key') != 'C10T1P1:29'
            or example.get('phrase') != 2 or example.get('source_text') != GUIDE_WORDS
            or example.get('term') != 'Nathavatji' or tuple(words(target)) != PATRON
            or lead not in (PRECEDING_WORDS + '.', PRECEDING_WORDS + ',')):
        raise ValueError('The spoken lead must come from the preceding group of the Stepwells sentence')
    rendered = target[:1].upper() + target[1:] if lead.endswith('.') else target
    return lead[:1].upper() + lead[1:] + ' ' + rendered.replace(example['term'], example['spoken_form'], 1)


def after_long(wave):
    """Keep the whole target in one performance, starting in quiet before the article."""
    import numpy as np
    import soxr

    rate = 24000
    audio = soxr.resample(wave, rate, RATE)
    # Only the opening is needed to find and cross-check the cue boundary.
    timed = timed_words(audio)
    carved = next((t for w,t in timed if w == 'carved'), None)
    if carved is None:
        raise ValueError('Missing carved after the opening of the stepwell description')
    initial = [(s, round(t*rate)) for s,t in decode(audio[:carved+RATE//3])]
    options = [i for i,(s,t) in enumerate(initial) if s == 'ð' and i and initial[i-1][0] == 'ŋ']
    if len(options) != 1:
        raise ValueError('A separate final ng in long and initial th in the were not located')
    index, = options
    opening = article_and_adverb(initial[index:])
    nasal, dental = initial[index-1][1], opening[0][1]
    hop = rate//200
    start = nasal + 2*hop
    blocks = (dental-hop-start)//hop
    if blocks < 5:
        raise ValueError('The cue runs into the article without a quiet boundary')
    frames = wave[start:start+blocks*hop].reshape(blocks, hop)
    quiet = (np.max(np.abs(frames),axis=1)<.006) & (np.mean(frames**2,axis=1)<.002**2)
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    runs = [(int(start+a*hop),int(start+b*hop)) for a,b in edges.reshape(-1,2) if b-a>=5]
    if not runs:
        raise ValueError('There is no clean sample boundary after long')
    left,right = runs[-1]
    cut = max(left+hop,right-8*hop)
    cue = soxr.resample(wave[:cut],rate,RATE)
    heard = [words(reader(cue)) for reader in (isolated, independent)]
    for reading in heard:
        if reading not in (['forty','meters','long'], ['forty','metres','long']):
            raise ValueError(f'The preceding words are not fully separated: {heard}')
    target = wave[cut:]
    length = min(len(target), round((carved / RATE + .30)*rate)-cut)
    saved = article_and_adverb([(s,cut+round(t*rate)) for s,t in decode(soxr.resample(target[:length],rate,RATE))])
    if abs(saved[0][1] - dental)>rate//16 or abs(saved[-1][1]-opening[-1][1])>rate//12:
        raise ValueError('The opening moved when isolating the stepwell description')
    return target, dict(first_sample=cut,end_sample=len(wave),quiet_samples=[left,right],
                        preceding_words=heard,article=[dental,saved[0][1]])


def verify_opening(audio, timed):
    until = dict(timed)['carved'] + RATE//3
    return [article_and_adverb([(s,round(t*RATE)) for s,t in decode(window)])
            for window in (audio[:until],audio[:dict(timed)['monument']+RATE//4])]


def verify_patron(audio, text, first):
    timed = timed_words(audio)
    second = independent(audio)
    if not all(patron_words(PATRON, t) for t in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError(f'The words around Bundi and Nathavatji differ: {first!r}, {second!r}')
    opening = verify_opening(audio, timed)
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
                stepwell_patron=dict(version=PATRON_VERSION, opening=opening, measurements=measurements, boundaries=sides))


def confirmed_patron(evidence, tokens):
    data = evidence.get('stepwell_patron', {})
    return (data.get('version') == PATRON_VERSION and len(data.get('opening', [])) == 2
            and set(data.get('measurements', {})) == {'baoris', 'commissioned', 'Bundi', 'Nathavatji'}
            and tuple(words(evidence.get('text', ''))) == PATRON and patron_words(PATRON, tokens))
