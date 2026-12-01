"""Listen for the geographical names and the EU initialism in the tidal-power passage."""
from itertools import product

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound


LYNMOUTH = ('on', 'the', 'lynmouth', 'project')
LYNMOUTH_PHONES = ('l', 'ɪ', 'n', 'm', 'ə', 'θ')
LYNMOUTH_SPELLINGS = ('lynmouth', 'linmouth', 'lynnmouth')
SIZEWELL = ('sizewell', 'b')
SIZEWELL_VERSION = 'sizewell-phonemes-v2'
CAMPBELTOWN = tuple('particularly the channel between campbeltown and northern ireland'.split())
BAHAJ = ('abubakr', 'bahaj')
BAHAJ_VERSION = 'bahaj-phonemes-v1'
GIVEN_SPELLINGS = {('abubakr',), ('abu', 'bakr'), ('abubakar',)}
CAMP_SPELLINGS = {'campbeltown', 'campbelltown', 'cambeltown', 'cambelltown', 'cambletown', 'cambbeltown'}
# Use the new spoken input even on the first restored take. The printed text
# and the acoustic checks are the same for every attempt.
TIDAL_READINGS = {
    BAHAJ: ('AbuBakr Bahaj', ('Abu Bakr Bahaj', 'Ah-boo Bak-er Bahaj'),
            'Say the two names in one smooth phrase: ah-boo BAK-er, bah-HAJ. '
            'Keep the h audible and end with the j sound in judge.'),
    SIZEWELL: ('Sizewell B', ('Size well B', 'Sizewell Bee', 'Size-wəl Bee', 'sighs well bee', 'Size well Bee'),
               'Say the Suffolk place name in one word: stressed SIZE followed by a short well, '
               'ending in l. Then sound the separate letter B, /biː/.'),
    CAMPBELTOWN: ('Campbeltown', ('Cambletown', 'Cambeltown', 'Kambletown', 'Camble-town', 'Cam-buhl-town'),
                  'Camble rhymes with gamble. Keep voicing through the m and b and join '
                  'the weak syllable directly to town. Read the full line through Northern Ireland.'),
}
SIZEWELL_SPELLINGS = (('sizewell',), ('size', 'well'), ('size', 'will'))
B_SPELLINGS = {'b', 'be', 'bee'}
SIZEWELL_PREFIX = ('s', 'aɪ', 'z', 'w')
# The US Cambridge speaker's syllabic ending is transcribed as əl, l. The
# same open model hears the UK speaker's short, rounded weak vowel as ʊ.
REDUCED_ENDINGS = {('ə', 'l'), ('əl',), ('əl', 'l'), ('ʊ', 'l')}
WELL_ENDING = ('ɛ', 'l')
LETTER_B = {('b', 'i'), ('b', 'iː')}
EU_RESEARCH = tuple('eu research has now identified one hundred six potential sites for tidal power'.split())
EU_RENDERINGS = ('E U', 'ee you', 'E you')
EU_CUE = ('Say the two English letter names E and U in two clear beats, /iː juː/. '
          'Give U the same opening consonant and full rounded vowel as the word “you”, '
          'then link it smoothly to research. Say the number as one hundred and six.')
EU_VERSION = 'tidal-eu-two-letters-v1'


def research_onset(data, *, allow_merged_glide=False):
    # Cambridge's two speakers give [i j ʉ] or [i j y], including at higher
    # playback rates. The rejected master has [iː (l) ɹ] before "research".
    for index, (phone, onset) in enumerate(data):
        if phone in ('ɹ', 'r'):
            letters = [p for p, _ in data[:index] if p != 'ʔ']
            if (letters and letters[0] in ('iː', 'i', 'ɪ')
                    and letters[-1] in ('uː', 'u', 'ʊ', 'ʉ', 'ʉː', 'y', 'yː')
                    and (letters[1:-1] == ['j'] or (allow_merged_glide and len(letters) == 2))):
                return dict(phones=letters, research_onset_s=onset)
            break
    raise ValueError(f'EU needs two audible letter names /iː juː/ before research: {data[:8]}')


def verify_eu_research(audio, text, first, second):
    phones = decode(audio)
    full = research_onset(phones, allow_merged_glide=True)
    # Preserve the whole following word. A cut halfway through "research"
    # loses the U even in the recording with two clearly separate vowels.
    # The next n starts "now" and leaves the contextual reading independent.
    now = next((t for phone, t in phones if phone == 'n' and t > full['research_onset_s']), None)
    if now is None:
        raise ValueError('The spoken context after EU research has no identifiable “now”')
    boundary = round(now * RATE)
    opening = research_onset(decode(audio[:boundary]))
    # The measured transition is /sɪks p/ in "six potential".
    # In "sixty potential" another /ti/ would intervene.
    sounds = [phone for phone, _ in phones]
    joined = [i for i in range(len(sounds) - 4) if sounds[i:i+5] == ['s', 'ɪ', 'k', 's', 'p']]
    if len(joined) != 1:
        raise ValueError('The digit six does not lead directly into potential')
    number = phones[joined[0]:joined[0]+5]
    if interior_gaps(audio):
        raise ValueError('The EU research group has an internal pause')
    for heard in (first, second):
        tokens = words(heard)
        # "and" belongs only inside the printed quantity 106. Keep the
        # rest of the phrase, including "six potential sites", exact.
        if tokens[0:2] in (['e', 'u'], ['e', 'you'], ['ee', 'you']):
            tokens = ['eu', *tokens[2:]]
        if tokens[5:9] == ['one', 'hundred', 'and', 'six']:
            tokens = tokens[:7] + tokens[8:]
        if tuple(tokens) != EU_RESEARCH:
            raise ValueError(f'The EU research wording or the 106 sites differs: {heard!r}')
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[],
                eu_research_reading=dict(full=full, opening=opening, quantity=106,
                                         six_to_potential=number))


def sizewell_decoder():
    # Contrast the observed size/seize and well/will errors, lost consonants,
    # an extra initial voicing and a missing second syllable. Start with a
    # fresh decoder so a previous speaker's cepstral mean cannot affect this take.
    first = ('S AY Z', 'S IY Z', 'S IH Z', 'S EY Z', 'S EH Z', 'S AE Z',
             'S AY S', 'Z AY Z', 'AY Z', 'S AY', 'S IY', 'S Z')
    second = ('W EH L', 'W AH L', 'W IH L', 'W EY L', 'W IY L',
              'W EH', 'EH L', 'L', '')
    forms = {f'n{i}': ' '.join(group for group in pair if group)
             for i, pair in enumerate(product(first, second))}
    return grammar_decoder(forms, {}, '{term}'), forms


def check_name_phones(timed):
    phones = tuple(p for p, _ in timed)
    if phones[:4] != SIZEWELL_PREFIX or (phones[4:] not in REDUCED_ENDINGS and phones[4:] != WELL_ENDING):
        raise ValueError(f'Unclear onset or ending of Sizewell: {" ".join(phones)}')
    if phones[4:] == WELL_ENDING:
        # Longman also lists -wel. In the two UK recordings of the station's
        # full name the second vowel is shorter than the stressed diphthong.
        first_ms, second_ms = sizewell_vowel_lengths(timed)
        if not 0 < second_ms < first_ms:
            raise ValueError('The well ending of Sizewell lacks the measured first-syllable stress')
    if phones[4:] == ('ʊ', 'l'):
        # A full rounded vowel on the second syllable has no independent
        # evidence here. The UK reference has a shorter weak vowel.
        if timed[5][1] - timed[4][1] > timed[2][1] - timed[1][1]:
            raise ValueError('The rounded second vowel of Sizewell is not reduced')
    return phones


def sizewell_vowel_lengths(timed):
    return [round(1000 * (timed[end][1] - timed[start][1])) for start, end in ((1, 2), (4, 5))]


def sizewell_name(audio):
    timed = decode(audio)
    phones = check_name_phones(timed)
    decoder, forms = sizewell_decoder()
    key, score, begin, end = locate_sound(audio, decoder, forms)
    expected = 'S AY Z W EH L' if phones[4:] == WELL_ENDING else 'S AY Z W AH L'
    if (forms[key] != expected or score < .25 or
            not .32 * RATE <= end-begin <= 1.35 * RATE or
            any(begin < (a+b)/2 < end for a, b in interior_gaps(audio))):
        raise ValueError(f'Sizewell is interrupted or the competing reading differs: {forms[key]}')
    evidence = dict(open_phones=list(phones), competing_phones=forms[key],
                    confidence=round(score, 4), samples=[begin, end])
    if phones[4:] == WELL_ENDING:
        evidence['vowel_lengths_ms'] = sizewell_vowel_lengths(timed)
    return evidence


def final_b(audio, timed):
    # Isolating a letter at its release can lose the consonant. Retain 300 ms
    # before it so the stop can be measured independently in connected speech.
    import numpy as np
    if tuple(p for p, _ in timed[-2:]) not in LETTER_B:
        raise ValueError('The phrase does not end in a separate /biː/')
    onset = round(timed[-2][1] * RATE)
    vowel = round(timed[-1][1] * RATE)
    left = max(0, onset-round(.30*RATE))
    local = decode(audio[left:])
    if (tuple(p for p, _ in local[-2:]) not in LETTER_B or
            abs(left/RATE + local[-2][1] - timed[-2][1]) > .08 or
            not .020*RATE <= vowel-onset <= .20*RATE or
            any(onset < (a+b)/2 < vowel for a, b in interior_gaps(audio))):
        raise ValueError('The local reading does not confirm the final letter B')
    # The two genuine phrase-final B controls retain 230–270 ms of vowel
    # with a decaying envelope. A cut through its onset can still decode as i.
    hop = RATE // 100
    tail = audio[vowel:vowel + (len(audio)-vowel)//hop*hop]
    if len(tail) < 9*hop:
        raise ValueError('The vowel of the final B is cut short')
    power = np.mean(tail.astype('float64').reshape(-1,hop)**2, axis=1)
    active = np.flatnonzero(power > max(1e-10, power.max()*.00063))
    if (len(active) < 9 or active[0] > 3 or np.any(np.diff(active) > 5) or
            power[active[-2:]].mean() > power.max()*.13):
        raise ValueError('The final B lacks a sustained, completed vowel')
    return dict(open_phones=[p for p, _ in local], samples=[left, len(audio)], onset=onset,
                vowel_samples=[vowel, vowel+(int(active[-1])+1)*hop])


def sizewell_spelling(tokens):
    return bool(tokens and tokens[-1] in B_SPELLINGS and tuple(tokens[:-1]) in SIZEWELL_SPELLINGS)


def verify_sizewell(audio, first, second, timed_words):
    for stream in (words(first), words(second), [word for word, _ in timed_words]):
        if not sizewell_spelling(stream):
            raise ValueError(f'The complete Sizewell B phrase differs: {first!r} / {second!r}')
    complete = decode(audio)
    name = check_name_phones(complete[:-2])
    letter = final_b(audio, complete)
    independent_onset = timed_words[-1][1]
    if abs(letter['onset']-independent_onset) > .18*RATE:
        raise ValueError('The phonetic and word readings disagree on the final B boundary')
    standalone = sizewell_name(audio[:letter['onset']])
    local_ending = tuple(standalone['open_phones'][4:])
    if WELL_ENDING in (name[4:], local_ending) and name[4:] != local_ending:
        raise ValueError('The full phrase and isolated Sizewell disagree on the well ending')
    name_start, name_end = standalone['samples']
    if any(name_start < (a+b)/2 < name_end for a, b in interior_gaps(audio)):
        raise ValueError('A pause falls inside Sizewell')
    proof = dict(name='sizewell', full_name=list(name), isolated_name=standalone, letter_b=letter)
    if name[4:] == WELL_ENDING:
        proof['vowel_lengths_ms'] = sizewell_vowel_lengths(complete)
    return 'sizewell_reading', proof


def confirmed_sizewell(proof):
    name = proof.get('isolated_name', {})
    full = tuple(proof.get('full_name', ()))
    isolated = tuple(name.get('open_phones', ()))
    letter = proof.get('letter_b', {})
    ending = tuple(letter.get('open_phones', ())[-2:])
    duration = letter.get('vowel_samples', ())
    if WELL_ENDING in (full[4:], isolated[4:]):
        lengths = (proof.get('vowel_lengths_ms', ()), name.get('vowel_lengths_ms', ()))
        matching_endings = (full[4:] == isolated[4:] == WELL_ENDING
                            and name.get('competing_phones') == 'S AY Z W EH L'
                            and all(len(ms) == 2 and 0 < ms[1] < ms[0] for ms in lengths))
    else:
        matching_endings = (full[4:] in REDUCED_ENDINGS and isolated[4:] in REDUCED_ENDINGS
                            and name.get('competing_phones') == 'S AY Z W AH L')
    return (proof.get('name') == 'sizewell' and ending in LETTER_B and
            full[:4] == isolated[:4] == SIZEWELL_PREFIX and
            matching_endings and
            len(duration) == 2 and duration[1] - duration[0] >= .09*RATE and
            name.get('confidence', 0) >= .25)


def given_name_phones(phones):
    return (len(phones) >= 7 and phones[0] in ('a', 'ɑ', 'ɐ', 'ə')
            and phones[1] == 'b' and phones[2] in ('u', 'uː', 'ʊ', 'ʉ')
            and phones[3] == 'b' and phones[4] in ('a', 'ɑ', 'ɑː', 'æ')
            and phones[5] == 'k'
            and phones[6:] in (('a',), ('ɐ',), ('ə',), ('ɚ',), ('ɚ', 'ɹ'), ('ə', 'ɹ')))


def bahaj_surname(phones):
    return (len(phones) >= 5 and phones[0] == 'b' and phones[1] in ('a', 'ɐ', 'ə')
            and phones[2] == 'h' and phones[3] in ('a', 'aː', 'ɑ', 'ɑː')
            and phones[4:] in (('dʒ',), ('d', 'dʒ'), ('d', 'ʒ')))


def spells_bahaj(stream):
    return bool(stream and stream[-1] in ('bahaj', 'bahaaj') and tuple(stream[:-1]) in GIVEN_SPELLINGS)


def bahaj_context(audio):
    import hashlib
    import io
    from pathlib import Path
    import zipfile
    import numpy as np
    import soundfile as sf
    import soxr
    from aiden_boundaries import independent

    # The next printed clause supplies context without repeating the name.
    # Only the independent reader uses this bounded excerpt.
    archive = Path(__file__).resolve().parents[1] / '审校/Aiden/13-6/复验原声/C9T3P2.zip'
    with zipfile.ZipFile(archive) as saved:
        recording = saved.read('aiden-takes/383238faaeab2defa634ad0b7ff060f551b5bbecc4162f7119b5cd5b847ad098.flac')
    if hashlib.sha256(recording).hexdigest() != '86f40f182a03ea57fadc96f12cecc60b134f0c0b9be16182a518f0a1c8b37ec7':
        raise ValueError('The neighboring Southampton clause differs from the checked source')
    following, rate = sf.read(io.BytesIO(recording), dtype='float32')
    excerpt = np.concatenate((np.zeros(round(.3 * RATE), dtype='float32'), audio,
                              np.zeros(round(.15 * RATE), dtype='float32'), soxr.resample(following, rate, RATE)))
    heard = independent(excerpt)
    tokens = words(heard)
    clause = ['in', 'charge', 'of', 'the', 'southampton', 'research']
    if tokens[-len(clause):] != clause or not spells_bahaj(tokens[:-len(clause)]):
        raise ValueError(f'The independent reading of the full name and following clause differs: {heard!r}')
    return heard


def verify_bahaj(audio, first, second, timed):
    if not spells_bahaj(words(first)) or not spells_bahaj([w for w, _ in timed]):
        raise ValueError(f'The complete name AbuBakr Bahaj is unclear: {first!r}')
    # Two UK interviews introduce the researcher by name. Both retain the
    # medial h and end with an affricate. An open recognizer can write the
    # given name as two words even when all of its sounds are continuous.
    sequence = decode(audio)
    phones = tuple(p for p, _ in sequence)
    split = next((i for i, phone in enumerate(phones) if i >= 7 and phone == 'b'), None)
    if split is None or not given_name_phones(phones[:split]) or not bahaj_surname(phones[split:]):
        raise ValueError(f'Incomplete sounds in AbuBakr Bahaj: {" ".join(phones)}')
    boundary = round(sequence[split][1] * RATE)
    if abs(boundary - timed[-1][1]) > .14 * RATE:
        raise ValueError('The word and sound boundaries disagree on Bahaj')
    # Cutting exactly at the b turns the preceding schwa into [ɯ] on an
    # intact raw take. Keep the onset and part of the following vowel.
    vowel, aspirate = sequence[split + 1][1], sequence[split + 2][1]
    given_end = round((vowel + min(.04, (aspirate - vowel) / 2)) * RATE)
    left = tuple(p for p, _ in decode(audio[:given_end]))
    if len(left) < 2 or left[-2] != 'b' or left[-1] not in ('a', 'ɐ', 'ə'):
        raise ValueError('The given-name window did not reach the onset of Bahaj')
    given = left[:-2]
    suffix = audio[max(0, boundary - round(.02 * RATE)):]
    local = decode(suffix)
    surname = tuple(p for p, _ in local)
    if not given_name_phones(given) or not bahaj_surname(surname):
        raise ValueError(f'The separate name windows differ: {" ".join(given)} / {" ".join(surname)}')
    # The blind readers have also written Bahaj for a real take ending in
    # frication alone. Contrast the full surname against that and lost sounds.
    alternatives = product(('AH', 'AA'), ('AA', 'AH'), ('JH', 'ZH', 'D', 'T', 'CH', 'Z', 'N', 'SH', 'K'))
    forms = {f'n{i}': f'B {first_vowel} HH {last_vowel} {end}'
             for i, (first_vowel, last_vowel, end) in enumerate(alternatives)}
    forms.update(no_h='B AH AA JH', behind='B IH HH AY N D', short='B AA',
                 no_ending='B AH HH AA', bajaj='B AH JH AA JH')
    label, score, begin, end = locate_sound(suffix, grammar_decoder(forms, {}, '{term}'), forms)
    if not forms[label].endswith(' JH') or ' HH ' not in forms[label] or score < .25:
        raise ValueError(f'The competing surname reading differs: {forms[label]}')
    between_names = []
    for start, stop in interior_gaps(audio):
        before = tuple(p for p, _ in decode(audio[:start]))
        after = tuple(p for p, _ in decode(audio[stop:]))
        if abs(stop - boundary) > .10 * RATE or not given_name_phones(before) or not bahaj_surname(after):
            raise ValueError('A pause cuts through AbuBakr or Bahaj')
        between_names.append((start, stop))
    independent_reading = second if spells_bahaj(words(second)) else bahaj_context(audio)
    return 'bahaj_reading', dict(name='bahaj', whole=phones, given=given, surname=surname,
                                 surname_onset=boundary, timed_surname_onset=timed[-1][1],
                                 independent_reading=independent_reading, between_names=between_names,
                                 competing=dict(phones=forms[label], confidence=round(score, 4),
                                                samples=[begin, end]))


def campbeltown_span(phones, duration):
    # The dictionary speakers use /æ/ or /a/, and syllabic l or schwa + l.
    # Both have /b/ after /m/ and end in /taʊn/.
    sounds = tuple(phone for phone, _ in phones)
    matches = []
    for vowel, weak in product(('æ', 'a'), (('əl',), ('ə', 'l'))):
        name = ('k', vowel, 'm', 'b', *weak, 't', 'aʊ', 'n')
        for i in range(len(sounds) - len(name) + 1):
            if sounds[i:i + len(name)] == name:
                after = i + len(name)
                end = phones[after][1] if after < len(phones) else duration
                matches.append((phones[i][1], end, name))
    if len(matches) != 1:
        raise ValueError(f'Cannot hear the complete Campbeltown with a voiced b: {" ".join(sounds)}')
    return matches[0]


def campbeltown_words(tokens, *, allow_tone=False):
    normalized = []
    for word in tokens:
        if (word == 'town' or (allow_tone and word == 'tone')) and normalized[-1:] == ['campbell']:
            normalized[-1] = 'campbeltown'
        else:
            normalized.append('campbeltown' if word in CAMP_SPELLINGS else word)
    return normalized


def verify_campbeltown(audio, first, second, timed):
    blind = (words(first), words(second))
    # On the UK dictionary control in MP3 one reader writes “Campbell tone”.
    # Require the other to recover town, and measure /aʊ/ in both windows.
    if not any(tuple(campbeltown_words(tokens)) == CAMPBELTOWN for tokens in blind):
        raise ValueError(f'Neither full reading identified Campbeltown: {first!r} / {second!r}')
    for tokens in (*blind, [word for word, _ in timed]):
        if tuple(campbeltown_words(tokens, allow_tone=True)) != CAMPBELTOWN:
            raise ValueError(f'The words around Campbeltown differ: {first!r} / {second!r}')
    name, following = timed[4][1], timed[-3][1]
    if not 0 <= name < following < len(audio):
        raise ValueError('Cannot locate Campbeltown between the printed words')
    readings = []
    gaps = interior_gaps(audio)
    for lo, hi in ((0, len(audio)), (max(0, name - round(.16 * RATE)),
                                     min(len(audio), following + round(.12 * RATE)))):
        start, end, phones = campbeltown_span(decode(audio[lo:hi]), (hi - lo) / RATE)
        start, end = lo / RATE + start, lo / RATE + end
        if (abs(start - name / RATE) > .24 or abs(end - following / RATE) > .24
                or any(start < (a+b)/(2*RATE) < end for a, b in gaps)):
            raise ValueError('The complete name and its independently timed boundaries disagree')
        readings.append(dict(window=[lo, hi], phones=' '.join(phones), start=start, end=end))
    return 'campbeltown_reading', dict(name='campbeltown', readings=readings)


def verify_lynmouth(audio, first, second, timed):
    # Cambridge's UK and US recordings have the same /ˈlɪn.məθ/. The
    # original film and a replacement take were both transcribed as Linmouth.
    for transcript in (words(first), words(second), [word for word, _ in timed]):
        if (len(transcript) != 4 or transcript[:2] != ['on', 'the']
                or transcript[2] not in LYNMOUTH_SPELLINGS or transcript[3] != 'project'):
            raise ValueError(f'The words around Lynmouth differ: {first!r} / {second!r}')
    article, name, project = [onset for _, onset in timed[1:]]
    if not 0 <= article < name < project < len(audio):
        raise ValueError('Cannot locate the article, Lynmouth and project in order')
    # Keep a little of the neighbouring speech. Cutting at an ASR timestamp
    # can remove the first consonant or include the first sound of project.
    windows = ((0, len(audio)), (max(0, name - 960), min(len(audio), project + 320)),
               (max(0, article - 320), len(audio)))
    gaps = interior_gaps(audio)
    readings = []
    for left, right in windows:
        timed_phones = decode(audio[left:right])
        phones = tuple(phone for phone, _ in timed_phones)
        matches = [i for i in range(len(phones) - len(LYNMOUTH_PHONES) + 1)
                   if phones[i:i+len(LYNMOUTH_PHONES)] == LYNMOUTH_PHONES]
        if len(matches) != 1:
            raise ValueError(f'Unclear vowels or consonants in Lynmouth: {" ".join(phones)}')
        onset = matches[0]
        after = onset + len(LYNMOUTH_PHONES)
        if ((onset and phones[onset-1] not in {'ə', 'ɪ', 'i'}) or
                (after < len(phones) and phones[after] != 'p') or
                (right == len(audio) and (not onset or after == len(phones)))):
            raise ValueError('Extra or missing speech between the, Lynmouth and project')
        begin = left / RATE + timed_phones[onset][1]
        end = left / RATE + timed_phones[after][1] if after < len(phones) else right / RATE
        if (not .20 <= end-begin <= 1.1 or
                any(begin < (a+b)/(2*RATE) < end for a, b in gaps)):
            raise ValueError('Lynmouth is interrupted or has an unclear duration')
        readings.append(dict(window=[left, right], phones=' '.join(LYNMOUTH_PHONES),
                             start=round(begin, 4), end=round(end, 4)))
    return 'lynmouth_reading', dict(name='lynmouth', readings=readings)
