"""Listen to each side of every planned pause, on the isolated take and the distributed audio."""
import base64
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'tools/tts'))
from textnorm import decade, normalize

from aiden_profile import PAUSE_POLICY as POLICY
from aiden_word_review import check_known_span, hear_differences, known_span, measured_words, same_words as matches
RATE = 16000
CHECKED_INFLECTIONS = ('the existent organisms', 'who was more than anyone else responsible',
                       'the material of which the organism is formed')
RECHECKED_SPANS = ('the expense of energy', 'the two thousand eight crash', 'chair of the remuneration committee')
# The institute spells its initialism I-INCE. Require both I's in the spoken expansion.
NOISE_INITIALS = re.compile(r'\b(?:I|eye)[\s.,-]+(?:I|eye)[\s.,-]+(?:N|en)[\s.,-]+'
                            r'(?:C|see|sea)[\s.,-]+(?:E|ee)\b', re.I)


class JoinError(ValueError):
    pass


class MasteredPhraseError(ValueError):
    def __init__(self, sentence, phrase, start, end, reason):
        self.sentence = sentence
        self.phrase = phrase
        self.includes_previous = isinstance(reason, JoinError)
        self.reason = str(reason)
        super().__init__(f'Sentence {sentence}, phrase {phrase}, {start:.3f}–{end:.3f}s: {reason}')


class MasteredAudioErrors(ValueError):
    def __init__(self, failures):
        self.failures = tuple(failures)
        super().__init__('\n'.join(str(failure) for failure in failures))


def spoken_centuries(text):
    # Whisper can print the same century as 1400s or 1,400s.
    return re.sub(r'\b1,?([1-9])00s\b', lambda m: decade(int('1' + m[1] + '00')), text, flags=re.I)


def spoken_spelling(text):
    # These British and American forms have the same spoken word. Preserve
    # grammatical endings, including plural -s, and keep all printed text intact.
    text = spoken_centuries(text)
    # An uppercase country abbreviation has two spoken letters. Preserve the pronoun "us".
    text = re.sub(r'\bU\.?\s*S\b\.?', 'U S', text)
    text = re.sub(r'\bjewellery\b', 'jewelry', text, flags=re.I)
    text = re.sub(r'\bcentred\b', 'centered', text, flags=re.I)
    # The radio-astronomy passage prints MHz. Capital M and lower-case m
    # specify different units, even when the two transcriptions use words.
    text = re.sub(r'\bMHz\b', 'megahertz', text)
    text = re.sub(r'\bmHz\b', 'millihertz', text)
    text = re.sub(r'\bkHz\b', 'kilohertz', text)
    text = re.sub(r'\bmillion km\b', 'million kilometers', text, flags=re.I)
    # An ASR may attach a currency symbol as well as writing "US dollars".
    # Preserve the actual number, currency and every spoken occurrence of "dollars".
    text = re.sub(r'\$(?=\d[\d,]*(?:\.\d+)?\s+(?:(?:thousand|million|billion)\s+)?U\.?\s*S\.?\s+dollars?\b)',
                  '', text, flags=re.I)
    text = re.sub(r'\bU\.?\s*S\.?\s+(?=dollars?\b)', 'U S ', text, flags=re.I)
    # The two geographical references in the Dutch town passage use the older spelling.
    text = re.sub(r'\bmodern Leiden\b', 'modern Leyden', text, flags=re.I)
    text = re.sub(r'\bLeiden(?= in Holland\b)', 'Leyden', text, flags=re.I)
    # Title before a named person in these lessons. "Dr" in a street address has a different reading.
    text = re.sub(r'\bDr\.?\s+(?=(?:Bahaj\b|Cameron Petrie\b|Dan Lunt\b|Margaret Rule\b|'
                  r'Martin Sommerkorn\b|Ravindanath Singh\b|Samuel Johnson\b|Yama Dixit\b))',
                  'Doctor ', text, flags=re.I)
    # The printed Japanese building name and the experiment's compound are
    # sometimes hyphenated by the recognizer. Keep every syllable and word ending.
    text = re.sub(r'\bkasumi[ -]?ga[ -]?seki\b', 'Kasumigaseki', text, flags=re.I)
    text = re.sub(r'\bauto[ -]ganzfeld\b', 'autoganzfeld', text, flags=re.I)
    # Productive -ize stems actually printed in these papers. Exclude exercise,
    # advise, promise and the other verbs for which this spelling change is invalid.
    spelling = (r'\b(categor|central|character|civil|colon|computer|container|critic|custom|dramat|emphas|'
                r'fertil|financial|general|global|harmon|homogen|incentiv|industrial|institutional|'
                r'interior|ion|jeopard|local|marginal|maxim|mechan|memor|minim|mobil|modern|motor|neutral|'
                r'organ|penal|personal|priorit|public|real|recogn|revital|revolution|scrutin|special|standard|subsid|'
                r'summar|synchron|systemat|unrecogn|util|victim|visual|vulgar)'
                r'is(e|es|ed|ing|er|ers|ation|ations|ational)\b')
    text = re.sub(spelling, r'\1iz\2', text, flags=re.I)
    text = re.sub(r'\banalys(e|ed|ing)\b', r'analyz\1', text, flags=re.I)
    text = re.sub(r'\bageing\b', 'aging', text, flags=re.I)
    text = re.sub(r'\btravell(?=ed\b|ing\b|ers?\b)', 'travel', text, flags=re.I)
    return re.sub(r'\btonne(s?)\b', r'ton\1', text, flags=re.I)


def words(text):
    if os.environ.get('IELTS_LESSON') == 'W5T3A1':
        # The map labels S1 and S2 are read as the letter followed by its number.
        text = re.sub(r'\bS([12])\b', lambda m: 'S one' if m[1] == '1' else 'S two', text, flags=re.I)
    text = NOISE_INITIALS.sub('I I N C E', text)
    text = re.sub(r"(?<!\w)O\.?K\.?(?!\w)", "okay", text, flags=re.I)
    text = re.sub(r"\brock\s*['’]n['’]\s*roll\b", 'rock and roll', text, flags=re.I)
    text = re.sub(r'\bman[ -]?made\b', 'man made', text, flags=re.I)
    text = re.sub(r'\bfibre(s?)\b', r'fiber\1', text, flags=re.I)
    # Reuse textnorm's spoken unit and singular/plural rules for both “6.8mm”
    # and “6.8 mm”, the two forms emitted by the independent recognizers.
    text = re.sub(r'(?<=\d)\s+(?=mm\b)', '', text, flags=re.I)
    text = re.sub(r'\bsub[- ]?millimet(?:er|re)(s?)\b', r'submillimeter\1', text, flags=re.I)
    text = re.sub(r'\bper\s+cent\b', 'percent', text, flags=re.I)
    text = re.sub(r'\bpost[ -]+graduate(s?)\b', r'postgraduate\1', text, flags=re.I)
    # Both possessives are B EY B IY Z in CMUdict. Keep the paper’s written plural on screen.
    text = re.sub(r"\bheld baby['’]s attention\b", 'held babies attention', text, flags=re.I)
    text = spoken_spelling(text)
    text = re.sub(r'\brapa nui\b', 'rapanui', text, flags=re.I)
    text = re.sub(r'\bwindlashed\b', 'wind lashed', text, flags=re.I)
    text = re.sub(r'\bground[ -]fish\b', 'groundfish', text, flags=re.I)
    # C9T1P3: the paper and the two readers differ only on these compound hyphens.
    text = re.sub(r'\bco[ -]operatives\b', 'cooperatives', text, flags=re.I)
    text = re.sub(r'\bre[ -]emerged\b', 'reemerged', text, flags=re.I)
    text = re.sub(r'\bre[ -]tooling\b', 'retooling', text, flags=re.I)
    text = re.sub(r'\bthorough[ -]going\b', 'thoroughgoing', text, flags=re.I)
    # In an American reading the tap in Professor Pretty sounds like Priddy.
    text = re.sub(r'\b(professor(?: jules)?) (?:priddy|pritty)\b', r'\1 Pretty', text, flags=re.I)
    text = re.sub(r'\blife[ -]+span(s?)\b', r'lifespan\1', text, flags=re.I)
    text = re.sub(r'\bnorth[ -]+east\b', 'northeast', text, flags=re.I)
    text = re.sub(r'\binter[ -]+modal\b', 'intermodal', text, flags=re.I)
    text = re.sub(r'\bpaint[ -]+brush(es)?\b', r'paintbrush\1', text, flags=re.I)
    # P IH CH B L EH N D in CMUdict. Keep this one word when checking both sides of a pause.
    text = re.sub(r'\bpitch[ -]+blend\b', 'pitchblende', text, flags=re.I)
    text = re.sub(r'\bhally\b','halley',text,flags=re.I)
    text = re.sub(r'\bcounsell(?=ing\b|ed\b|ors?\b)', 'counsel', text, flags=re.I)
    text = re.sub(r'\bwww(?:\.[a-z0-9-]+)+', lambda m:m.group().replace('.', ' dot '), text, flags=re.I)
    # CMUdict gives both surnames M AH0 K F AA1 R L AH0 N. Keep the printed name on screen.
    text = re.sub(r'\bmcfarlane\b', 'macfarlane', text, flags=re.I)
    # The US dictionary transcribes both Dingle and Dingell as D IH NG G AH L.
    # A genuine Tingle has a different initial consonant.
    text = re.sub(r'\bdingell\b','dingle',text,flags=re.I)
    # CMUdict: Berger/Burger B ER G ER, Deane/Dean D IY N, Rasch/Rash R AE SH.
    # Preserve the possessive, the past tense and the speaker's actual title.
    text = re.sub(r"\bthan (?:berger|burger)['’]?s\b", "than Berger's", text, flags=re.I)
    text = re.sub(r'\bdeane?(?= dived? down\b)', 'Deane', text, flags=re.I)
    text = re.sub(r'\b(dr\.?|doctor) phil (?:rasch|rash)\b', 'Doctor Phil Rasch', text, flags=re.I)
    text = re.sub(r'\bu\.?\s*s\.?[ -]+based\b', 'U S based', text, flags=re.I)
    text = re.sub(r'\bgeo[ -]engineering\b', 'geoengineering', text, flags=re.I)
    # Lei Tzu (嫘祖, Léi Zǔ): recognizers also join the two syllables as Leitzu or Leitsu.
    text = re.sub(r'\bLei(?:tzu|tsu)\b', 'Lei Tzu', text, flags=re.I)
    for written, spoken in (('Henry VIII','Henry the eighth'),('Charles II','Charles the second'),
                            ('Amenhotep III','Amenhotep the third'),('Napoleon III','Napoleon the third')):
        text = re.sub(r'\b'+re.escape(written)+r'\b', spoken, text, flags=re.I)
    text = normalize(text.replace('’', "'"))
    # A printed dash separates clauses even when there are no spaces around it.
    text = text.replace('—', ' ').replace('–', ' ')
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    text = text.replace('colour', 'color').replace('centre', 'center').replace('metre', 'meter')
    text = text.replace('organis', 'organiz').replace('customis', 'customiz')
    text = text.replace('civilis', 'civiliz').replace('favour', 'favor').replace('behaviour', 'behavior')
    return re.findall('[a-z0-9]+', text.replace("'", ''))


def isolated(audio, *, padding=2400):
    import numpy as np
    from 听对 import recognizer
    rec = recognizer()
    stream = rec.create_stream()
    stream.accept_waveform(RATE, np.pad(audio,(padding,padding)).astype('float32'))
    rec.decode_stream(stream)
    return stream.result.text


def interior_gaps(audio):
    """Only sustained, near-silent internal regions; stop-consonant closures are usually much shorter."""
    import numpy as np
    hop = RATE // 100
    blocks = audio[:len(audio)//hop*hop].reshape(-1,hop)
    if len(blocks) < 30:
        return []
    db = 10*np.log10(np.mean(blocks.astype('float64')**2,axis=1) + 1e-14)
    quiet = db < min(-48.,float(np.percentile(db,90))-34.)
    edges = np.flatnonzero(np.diff(np.r_[False,quiet,False]))
    return [(int(a*hop),int(b*hop)) for a,b in zip(edges[::2],edges[1::2])
            if b-a >= 15 and a >= 10 and b <= len(db)-10]


def complete_words_at_gap(audio, start, end, expected, first, second):
    # The first low-energy bins can still contain an unvoiced onset. Keep up to
    # 80 ms of the measured quiet interval on each side, with no shared samples.
    # Both halves and a reading of the whole phrase must cover exactly the
    # printed words. The split has to be between two words.
    if not any(matches(expected, words(h)) for h in (first, second)):
        return False
    for millis in (80, 35):
        context = min(millis * RATE // 1000, (end - start) // 2)
        for listen in (isolated, independent):
            left = words(listen(audio[:start + context]))
            right = words(listen(audio[end - context:]))
            if any(matches(expected[:i], left) and matches(expected[i:], right)
                   for i in range(1, len(expected))):
                return True
    # A 0.2-second leading article can sound like “then” to an isolated-word
    # decoder after AAC encoding. Keep the actual pause untouched. Require
    # both whole readings, both readings of the following words, and the same
    # article at two different amounts of *external* decoder padding.
    if (len(expected) > 2 and expected[0] in {'a', 'an', 'the'} and start <= .45 * RATE
            and words(first) == expected and words(second) == expected):
        if all(words(listen(audio[end:])) == expected[1:] for listen in (isolated, independent)):
            return all(words(isolated(audio[:start], padding=padding)) == expected[:1]
                       for padding in (RATE // 5, 3 * RATE // 10))
    return False


def salmon_phrase(tokens):
    return tokens == ['sockeye','or','red'] or tokens == ['pump','through','alaska','like','blood','through','a','heart']


def assess(audio, text, transcript=None, *, recheck=False):
    import aiden_fining
    import aiden_aniline
    import aiden_cinchona
    import aiden_pullar
    import aiden_pesticides
    import aiden_ollantaytambo
    import aiden_lostcity_places
    import aiden_pachacuti
    import aiden_indus_names
    import aiden_tourism_names
    import aiden_english_spelling
    import aiden_pagoda
    import aiden_sms
    import aiden_printed_names
    import aiden_voyages
    import aiden_kandy_nannie
    from aiden_place_names import PURY_SENTENCE, verify_pury
    from aiden_macfarlane import cited_phrase, verify as verify_macfarlane
    from aiden_perkin import TYRIAN, cited as has_perkin, verify as verify_perkin, confirmed_chemist_gap, verify_tyrian
    from aiden_diels import cited as has_diels, verify as verify_diels, NAMES as diels_spellings
    from aiden_kite_names import INTRO, CONCLUSION, printed_words as kite_words, verify as verify_kite_names
    expected = words(text)
    acquisition_transcript = transcript
    transcript = isolated(audio) if transcript is None or salmon_phrase(expected) else transcript
    from aiden_approved_readings import SOURCES, verify as verify_approved
    if text in SOURCES:
        return verify_approved(audio, text, transcript)
    if expected == ['giel', 'ton']:
        from aiden_place_names import verify_giel_ton
        return verify_giel_ton(audio, text, transcript)
    if tuple(expected) == aiden_pesticides.WEEVIL:
        return aiden_pesticides.verify_weevil(audio, text, transcript, independent(audio))
    import aiden_le_gentil
    import aiden_encke
    if tuple(expected) in aiden_le_gentil.POSITIONS.values():
        return aiden_le_gentil.verify(audio, text, transcript)
    if tuple(expected) == aiden_encke.PHRASE:
        return aiden_encke.verify(audio, text, transcript)
    from aiden_shamay import PHRASE as HAIFA, verify as verify_haifa
    if tuple(expected) == HAIFA:
        return verify_haifa(audio, text, transcript)
    from aiden_declerck import PHRASE as ANTWERP, verify as verify_antwerp
    if tuple(expected) == ANTWERP:
        return verify_antwerp(audio, text, transcript)
    from aiden_tidal_names import EU_RESEARCH, verify_eu_research
    if tuple(expected) == EU_RESEARCH:
        return verify_eu_research(audio, text, transcript, independent(audio))
    if tuple(expected) in aiden_lostcity_places.PHRASES:
        return aiden_lostcity_places.verify(audio, text, transcript)
    import aiden_stepwells
    if tuple(expected) in (aiden_stepwells.RANI, aiden_stepwells.QUEEN):
        return aiden_stepwells.verify_rani(audio, text, transcript)
    if tuple(expected) == aiden_stepwells.PATRON:
        return aiden_stepwells.verify_patron(audio, text, transcript)
    if tuple(expected) == aiden_stepwells.PHRASE:
        return aiden_stepwells.verify(audio, text, transcript)
    if tuple(expected) == aiden_ollantaytambo.PHRASE:
        return aiden_ollantaytambo.verify(audio, text, transcript)
    alternate = None
    historian = None
    fining_reading = None
    if expected == ['quercus', 'suber']:
        from aiden_cork_oak import verify
        alternate = independent(audio)
        pauses = interior_gaps(audio)
        proof = verify(audio, transcript, alternate, pauses)
        return {'text':text, 'heard':transcript, 'second_heard':alternate,
                'botanical_pronunciation':proof,
                'checked_internal_gaps':[[round(a/RATE,3),round(b/RATE,3)] for a,b in pauses]}
    name_evidence = None
    india = None
    star_groups = None
    clock_evidence = None
    inuit_evidence = None
    film_names = None
    psychologist = None
    captain = None
    arctic_advisor = None
    soil_scientist = None
    physicist = None
    geographical = None
    mountains = None
    migration_names = None
    ant_tools = None
    falkirk = None
    explorer = None
    turkish_word = None
    chemists = None
    tyrian = None
    dye = None
    cinchona = None
    pullar = None
    surname = None
    craftsmen = None
    welsh = None
    zappaterra = None
    sevres = None
    fish = None
    sockeye = None
    sms = None
    opening = None
    ganzfeld = None
    stepwell_tiers = None
    measured_name = None
    printed_name = None
    affiliation = None
    meis_reading = None
    cork_taint = None
    kite_names = None
    word_windows = None
    spelling_checks = None
    compound_spelling = None
    voyage_term = None
    contextual_name = None
    reed_attribution = None
    pagoda_name = None
    royal_name = None
    pesticide_terms = None
    if tuple(expected) == aiden_pesticides.PHRASE:
        alternate = independent(audio)
        pesticide_terms = aiden_pesticides.verify(audio, transcript, alternate)
    elif tuple(expected) in aiden_pachacuti.PHRASES:
        alternate = independent(audio)
        royal_name = aiden_pachacuti.verify(audio, expected, transcript, alternate)
    elif expected == ['reed', 'adds']:
        from aiden_reed import verify
        alternate = independent(audio)
        reed_attribution = verify(audio, transcript, alternate)
    elif tuple(expected) in aiden_kandy_nannie.PHRASES:
        alternate = independent(audio)
        contextual_name = aiden_kandy_nannie.verify(audio, expected, transcript, alternate)
    elif expected in (aiden_voyages.TARO, aiden_voyages.VOYAGES):
        alternate = independent(audio)
        voyage_term = aiden_voyages.verify(audio, expected, transcript, alternate)
    elif expected in (INTRO, CONCLUSION):
        alternate = independent(audio)
        kite_names = verify_kite_names(audio, expected, transcript, alternate)
    elif tuple(expected) == aiden_indus_names.AFFILIATION:
        alternate = independent(audio)
        affiliation = aiden_indus_names.verify_affiliation(audio, transcript, alternate)
    elif tuple(expected) == aiden_tourism_names.MEIS:
        alternate = independent(audio)
        meis_reading = aiden_tourism_names.verify(audio, transcript, alternate)
    elif tuple(expected) == aiden_pagoda.PILLAR:
        alternate = independent(audio)
        pagoda_name = aiden_pagoda.verify_pillar(audio, transcript, alternate)
    elif tuple(expected) == aiden_pagoda.BUILDER:
        alternate = independent(audio)
        pagoda_name = aiden_pagoda.verify_builder(audio, transcript, alternate)
    elif name := aiden_printed_names.target(expected):
        if tuple(expected) == aiden_printed_names.CINEMA_PHRASE and acquisition_transcript is not None:
            # The unpadded reader transcribed a verified -graph ending as -graphy.
            # Measure the same original samples with the final AAC's listening window.
            transcript = isolated(audio)
        alternate = independent(audio)
        printed_name = aiden_printed_names.verify(audio,name,expected,transcript,alternate)
        if printed_name[0] == 'kite_researchers':
            kite_names = printed_name[1]
            printed_name = None
    elif expected[:3] == ['halley','was','aware'] or expected[-4:] == ['isle','of','eigg','shows']:
        from aiden_pronunciation import verify_name_in_phrase
        alternate = independent(audio)
        measured_name = verify_name_in_phrase(audio, expected, transcript, alternate)
    elif expected[-2:] == ['modern','leyden'] or 'ex-vessel value' in text.casefold():
        alternate = independent(audio)
        if not all(matches(expected, words(heard)) for heard in (transcript,alternate)):
            raise ValueError(f'Unclear Dutch town name or catch value: {transcript!r} / {alternate!r}')
    elif 'llewyn' in expected:
        from aiden_lynx import verify, pause_after_name, pause_before_evidence_clause
        alternate = independent(audio)
        welsh = verify(audio,expected,transcript,alternate)
    elif 'zappaterra' in expected:
        from aiden_surnames import verify_zappaterra, zappaterra_words
        alternate = independent(audio)
        zappaterra = verify_zappaterra(audio,expected,transcript,alternate)
    elif 'sevres' in expected:
        from aiden_sevres import verify
        alternate = independent(audio)
        sevres = verify(audio,expected,transcript,alternate)
    elif 'henri' in expected and any(w in {'becquerel','becquerels'} for w in expected):
        from aiden_surnames import verify_henri
        alternate = independent(audio)
        surname = verify_henri(audio, expected, transcript, alternate)
    elif expected == ['says','co','author','patricia','kuhl']:
        from aiden_surnames import verify_kuhl
        alternate = independent(audio)
        surname = verify_kuhl(audio, expected, transcript, alternate)
    elif expected[-2:] == ['says','vandam']:
        from aiden_surnames import verify_vandam
        alternate = independent(audio)
        surname = verify_vandam(audio, expected, transcript, alternate)
    elif expected[:5] == ['they','found','that','the','infant'] and expected[-2:] == ['percent','longer']:
        alternate = independent(audio)
        if any(words(heard) != expected for heard in (transcript, alternate)):
            raise ValueError(f'The reported comparison of infant attention differs: {transcript!r} / {alternate!r}')
    elif expected == ['cod','sole','perch','and','pollock']:
        from aiden_pronunciation import verify_groundfish_list
        alternate = independent(audio)
        fish = verify_groundfish_list(audio,transcript,alternate)
    elif expected == ['the','ancient','craftsmen']:
        from aiden_pronunciation import verify_ancient_craftsmen
        alternate = independent(audio)
        craftsmen = verify_ancient_craftsmen(audio,transcript,alternate)
    elif expected[:3] == ['the','team','theorizes'] or expected[-2:] == ['norm','referenced']:
        alternate = independent(audio)
        if expected[:3] == ['the','team','theorizes']:
            # The old take is sometimes transcribed correctly only when padded
            # or given the whole sentence. Check the audible opening on its own.
            opening = isolated(audio[:round(2.5*RATE)],padding=0)
            if words(opening)[:3] != expected[:3]:
                raise ValueError(f'The opening the team theorizes is unclear: {opening!r}')
        for text_heard in (transcript,alternate):
            heard = words(text_heard)
            # The baby-language recording lost its initial article and the m in team.
            # The giftedness recording lost the past-participle ending in referenced.
            same_edge = (heard[:3] == expected[:3] if expected[:3] == ['the','team','theorizes']
                         else heard[-2:] == expected[-2:])
            if not same_edge or not matches(expected,heard):
                raise ValueError(f'Unclear printed phrase: {text!r} / {transcript!r} / {alternate!r}')
    elif 'trichloroanisole' in expected:
        from aiden_cork_taint import verify, verify_pause_before_locants
        alternate = independent(audio)
        cork_taint = verify(audio,text,transcript,alternate)
    elif has_perkin(expected):
        alternate = independent(audio)
        chemists = verify_perkin(audio,expected,transcript,alternate)
    elif tuple(expected) == TYRIAN:
        alternate = independent(audio)
        tyrian = verify_tyrian(audio,transcript,alternate)
    elif tuple(expected) in aiden_aniline.PHRASES:
        alternate = independent(audio)
        dye = aiden_aniline.verify(audio,expected,transcript,alternate)
    elif tuple(expected) == aiden_cinchona.PHRASE:
        alternate = independent(audio)
        cinchona = aiden_cinchona.verify(audio,transcript,alternate)
    elif tuple(expected) == aiden_pullar.PHRASE:
        alternate = independent(audio)
        pullar = aiden_pullar.verify(audio, transcript, alternate)
    elif expected == ['says','john','amagoalik']:
        from aiden_surnames import verify_amagoalik
        alternate = independent(audio)
        surname = verify_amagoalik(audio,transcript,alternate)
    elif tuple(expected) == PURY_SENTENCE:
        alternate = independent(audio)
        surname = verify_pury(audio, transcript, alternate)
    elif expected == ['shenggen','fan']:
        from aiden_surnames import verify_shenggen
        alternate = independent(audio)
        surname = verify_shenggen(audio,transcript,alternate)
    elif expected in (['according','to','janzen'], ['angelina','hawley','dolan']):
        from aiden_surnames import verify
        alternate = independent(audio)
        surname = verify(audio,expected,transcript,alternate)
    elif 'ganzfeld' in expected:
        from aiden_ganzfeld import pause_outside_name, verify
        alternate = independent(audio)
        ganzfeld = verify(audio,expected,transcript,alternate)
    elif expected == ['often','in','tiers']:
        from aiden_pronunciation import verify_often_in_tiers
        alternate = independent(audio)
        stepwell_tiers = verify_often_in_tiers(audio,transcript,alternate)
    elif 'ceylonese' in expected:
        from aiden_ceylonese import verify
        alternate = independent(audio)
        name_evidence = verify(audio, text, transcript, alternate)
    elif 'decans' in expected:
        from aiden_decans import verify
        alternate = independent(audio)
        star_groups = verify(audio, expected, transcript, alternate)
    elif expected[-3:] == ['notes', 'of', 'ynde']:
        from aiden_india import verify
        alternate = independent(audio)
        india = verify(audio, text, transcript, alternate)
    elif 'fusee' in expected:
        from aiden_fusee import verify
        alternate = independent(audio)
        clock_evidence = verify(audio, text, transcript, alternate)
        alternate = clock_evidence['context_transcript']
    elif 'qaujimajatuqangit' in expected:
        from aiden_inuktitut import verify
        alternate = independent(audio)
        inuit_evidence = verify(audio,text,transcript,alternate)
    elif 'sobchack' in expected:
        from aiden_sobchack import verify
        alternate = independent(audio)
        film_names = verify(audio,text,transcript,alternate)
    elif 'vosges' in expected and 'harz' in expected:
        from aiden_place_names import MOUNTAINS, pause_after_france, verify_mountains
        if expected != MOUNTAINS:
            raise ValueError('The two mountain names do not match their printed phrase')
        alternate = independent(audio)
        mountains = verify_mountains(audio,transcript,alternate)
    elif expected[:1] == ['monbusho'] or expected[-3:] == ['land','mass','aleyska']:
        from aiden_place_names import verify
        alternate = independent(audio)
        geographical = verify(audio,expected,transcript,alternate)
    elif expected == ['brought','na','dene','hunters']:
        from aiden_place_names import verify_na_dene
        alternate = independent(audio)
        geographical = verify_na_dene(audio,transcript,alternate)
    elif 'aleut' in expected:
        from aiden_place_names import verify_migration_names, pause_after_migration_names, pause_before_ancestral_groups
        alternate = independent(audio)
        migration_names = verify_migration_names(audio,expected,transcript,alternate)
    elif has_diels(expected):
        alternate = independent(audio)
        physicist = verify_diels(audio,expected,transcript,alternate)
    elif 'floris' in expected or 'floriss' in expected:
        from aiden_floris import verify
        alternate = independent(audio)
        soil_scientist = verify(audio,expected,transcript,alternate)
    elif expected == ['or','fingers']:
        from aiden_pronunciation import verify_or_fingers
        alternate = independent(audio)
        ant_tools = verify_or_fingers(audio,(transcript,alternate))
    elif 'dreu' in expected:
        from aiden_de_dreu import amsterdam_pause, verify
        alternate = independent(audio)
        psychologist = verify(audio,text,transcript,alternate)
    elif expected == ['dowman','was','determined']:
        from aiden_dowman import verify
        alternate = independent(audio)
        captain = verify(audio,transcript,alternate)
    elif expected[-2:] == ['martin','sommerkorn']:
        from aiden_sommerkorn import verify
        alternate = independent(audio)
        arctic_advisor = verify(audio,transcript,alternate)
    elif expected == ['at','butterley','engineerings','steelworks','in','derbyshire']:
        from aiden_falkirk import verify
        alternate = independent(audio)
        falkirk = verify(audio,transcript,alternate)
    elif expected == ['a','hydraulic','clamp']:
        alternate = independent(audio)
        if any(words(heard) != expected for heard in (transcript, alternate)):
            raise ValueError(f'The final p in hydraulic clamp is unclear: {transcript!r} / {alternate!r}')
    elif expected == ['thor', 'heyerdahl']:
        from aiden_heyerdahl import verify
        alternate = independent(audio)
        explorer = verify(audio,transcript,alternate)
    elif 'shehirlilishtiremediklerimizdensiniz' in expected:
        from aiden_turkish import verify
        alternate = independent(audio)
        turkish_word = verify(audio,text,transcript,alternate)
    elif expected == ['sockeye','or','red']:
        from aiden_pronunciation import verify_sockeye
        alternate = independent(audio)
        sockeye = verify_sockeye(audio,transcript,alternate)
    elif salmon_phrase(expected):
        # Accepted cache records contain “pump” even where replay reports “pumped”.
        # Replay this take with both recognizers before reusing its original report.
        alternate = independent(audio)
        if any(words(read) != expected for read in (transcript, alternate)):
            raise ValueError(f'The fish name or tense differs in the Alaska passage: {transcript!r} / {alternate!r}')
    elif text.casefold().startswith(CHECKED_INFLECTIONS):
        alternate = independent(audio)
        if not all(matches(expected, words(heard)) for heard in (transcript, alternate)):
            raise ValueError(f'The printed inflection or its context differs: {transcript!r} / {alternate!r}')
    elif expected[:3] == ['deane', 'dived', 'down'] or expected[:4] == ['and', 'doctor', 'phil', 'rasch']:
        alternate = independent(audio)
        if any(words(heard) != expected for heard in (transcript, alternate)):
            raise ValueError(f'Unclear past-tense ending or spoken introduction: {transcript!r} / {alternate!r}')
    elif expected[-4:] == ['wind','lashed','infertile','fields'] or expected[-2:] == ['wind','lashed']:
        alternate = independent(audio)
        if any(words(heard) != expected for heard in (transcript, alternate)):
            raise ValueError(f'The Rapanui passage requires the complete adjective wind-lashed: {transcript!r} / {alternate!r}')
    elif expected[:4] == ['from', 'a', 'single', 'thickness']:
        alternate = independent(audio)
        if any(words(heard) != expected for heard in (transcript, alternate)):
            raise ValueError(f'Glass thickness or its units differ: {transcript!r} / {alternate!r}')
    elif cited_phrase(expected):
        alternate = independent(audio)
        historian = verify_macfarlane(audio,expected,transcript,alternate)
    elif NOISE_INITIALS.search(text):
        alternate = independent(audio)
        accepted = all if recheck else any
        if not accepted(NOISE_INITIALS.search(heard) and words(heard) == expected for heard in (transcript, alternate)):
            raise ValueError(f'The five spoken letters I I N C E or their context differ: {transcript!r} / {alternate!r}')
    elif expected[:5] == ['sugars','and','meats','or','oils']:
        # In the printed list of ant baits, one real recording was heard as "chuggers".
        alternate = independent(audio)
        if any(words(heard) != expected for heard in (transcript,alternate)):
            raise ValueError(f'Ant bait names or their context differ: {transcript!r} / {alternate!r}')
    elif tuple(expected) == aiden_sms.CLAUSE:
        alternate = independent(audio)
        sms = aiden_sms.verify(audio, transcript, alternate)
    elif tuple(expected) in aiden_english_spelling.COMPOUNDS:
        alternate = independent(audio)
        compound_spelling = aiden_english_spelling.verify_compound(audio, expected, transcript, alternate)
    elif any(word in aiden_english_spelling.SPELLINGS for word in expected):
        alternate = independent(audio)
        spelling_checks = aiden_english_spelling.verify(audio, expected, transcript, alternate)
    elif tuple(expected) == aiden_fining.PHRASE:
        alternate = independent(audio)
        fining_reading = aiden_fining.verify(audio, transcript, alternate)
    elif os.environ.get('IELTS_LESSON') == 'W1T4A1' and 'chorleywood' in expected:
        alternate = independent(audio)
        if not all(matches(expected, words(heard)) for heard in (transcript, alternate)):
            raise ValueError(f'Unclear Chorleywood pronunciation or context: {transcript!r} / {alternate!r}')
    elif os.environ.get('IELTS_LESSON') == 'W5T3A1' and expected[:2] == ['hindon', 'with']:
        # A first decoder also wrote Hinden on two rejected takes actually heard as Indian.
        alternate = independent(audio)
        if not all(matches(expected, words(heard)) for heard in (transcript, alternate)):
            raise ValueError(f'Unclear Hindon or population figure: {transcript!r} / {alternate!r}')
    elif recheck:
        alternate = independent(audio)
        if not all(matches(expected, words(heard)) for heard in (transcript, alternate)):
            raise ValueError(f'Restored recording differs from the printed phrase: {transcript!r} / {alternate!r}')
    elif not matches(expected, words(transcript)):
        alternate = independent(audio)
        if not matches(expected, words(alternate)):
            word_windows = hear_differences(audio, text, alternate)
            if not word_windows:
                raise ValueError(f'Phrase endpoints or wording differ: {text!r} / {transcript!r} / {alternate!r}')
    for span in RECHECKED_SPANS:
        if span not in ' '.join(expected):
            continue
        if alternate is None:
            alternate = independent(audio)
        for heard in (transcript,alternate):
            if (' '+span+' ') not in (' '+' '.join(words(heard))+' '):
                raise ValueError(f'The printed words {span!r} are unclear: {heard!r}')
    sectors = None
    if expected[:4] == ['unlike', 'other', 'export', 'sectors']:
        from aiden_sectors import verify
        sectors = verify(audio, expected)
    gaps = []
    gaps_with_quiet_context = []
    for start,end in interior_gaps(audio):
        left = isolated(audio[:start])
        right = isolated(audio[end:])
        def split_matches(before,after):
            left_words = words(before)
            right_words = words(after)
            if (fining_reading and start >= fining_reading['plural_sample']
                    and left_words[:2] == ['finding', 'residents']):
                left_words = ['fining', *left_words[1:]]
            if pesticide_terms and (aiden_pesticides.same_clause(left_words, expected[:aiden_pesticides.DASH])
                                    and aiden_pesticides.same_clause(right_words, expected[aiden_pesticides.DASH:])):
                return True
            if royal_name:
                left_words = aiden_pachacuti.spelling(left_words)
                right_words = aiden_pachacuti.spelling(right_words)
            if (meis_reading and start >= meis_reading['context']['end_sample'] and left_words and right_words
                    and aiden_tourism_names.matches_citation(left_words + right_words)):
                return True
            if pagoda_name and tuple(expected) == aiden_pagoda.BUILDER:
                return aiden_pagoda.builder_gap(left_words,right_words,start,end,pagoda_name)
            if mountains and pause_after_france(audio, start, end, left_words, right_words, mountains):
                return True
            if psychologist and amsterdam_pause(expected, left_words, right_words, start, end, psychologist):
                return True
            if affiliation and aiden_indus_names.after_singh(affiliation,start,end,left_words,right_words):
                return True
            if sms is not None:
                return bool(left_words and right_words and aiden_sms.matches_transcript(left_words + right_words))
            if compound_spelling and left_words and right_words:
                pair = aiden_english_spelling.COMPOUNDS[tuple(expected)]
                join = aiden_english_spelling.compound_words
                normalize_spelling = aiden_english_spelling.normalized
                return normalize_spelling(join(left_words, pair) + join(right_words, pair)) == normalize_spelling(join(expected, pair))
            if (spelling_checks and left_words and right_words
                    and aiden_english_spelling.normalized(left_words + right_words) == aiden_english_spelling.normalized(expected)):
                return True
            if (voyage_term and voyage_term['term'] == 'taro' and left_words in (['their','livestock'], ['theyre','livestock'])
                    and right_words[:1] in (['taro'], ['tarot']) and right_words[1:] == expected[3:]
                    and end <= min(m['samples'][0] for m in voyage_term['measurements']) + round(.02*RATE)):
                return True
            if printed_name:
                return aiden_printed_names.pause_outside_name(expected,left_words,right_words,start,end,printed_name,audio)
            if ganzfeld:
                return pause_outside_name(expected,left_words,right_words,start,end,ganzfeld)
            if kite_names:
                return bool(left_words and right_words and kite_words(left_words + right_words) == expected)
            if welsh and pause_after_name(audio,start,end,expected,left_words,right_words,welsh):
                return True
            if zappaterra and start/RATE >= zappaterra['end']:
                left_words = zappaterra_words(left_words)
            if sevres and sevres.get('reviewed_recording') and left_words == expected[:-4]:
                from aiden_sevres import TOWN_SPELLINGS
                if len(right_words) == 4 and right_words[:3] == ['for','girls','in'] and right_words[-1] in TOWN_SPELLINGS:
                    return True
            if migration_names and pause_after_migration_names(expected,left_words,right_words,start,migration_names):
                return True
            if migration_names and pause_before_ancestral_groups(expected,left_words,right_words,end,migration_names):
                return True
            if chemists and confirmed_chemist_gap(start,expected,left_words,right_words,chemists):
                return True
            if dye and aiden_aniline.confirmed_pause(start,expected,left_words,right_words,dye):
                return True
            if india and end/RATE < india['start']:
                from aiden_india import TRANSCRIPT_ENDINGS
                for k in (2,1):
                    if ' '.join(right_words[-k:]) in TRANSCRIPT_ENDINGS:
                        right_words = [*right_words[:-k], 'ynde']
                        break
            # A later comma does not change the surname already checked on this
            # waveform. Keep every other word and the far side of the gap intact.
            if geographical and (start+end)/(2*RATE) > geographical['end'] and expected[0] == 'monbusho':
                # This exact waveform has already supplied all three vowels and the final shō.
                # Keep independent recognition of every word following the name.
                tail = next((i for i,token in enumerate(left_words[:4]) if token == expected[1]), None)
                if tail is not None and tail > 0:
                    left_words = ['monbusho', *left_words[tail:]]
                elif 0 < len(left_words) <= 3 and right_words == expected[1:]:
                    left_words = ['monbusho']
            if physicist and expected[0] == 'diels' and start/RATE > physicist['end'] and left_words and left_words[0] in diels_spellings:
                left_words = ['diels', *left_words[1:]]
            if historian and start/RATE > historian['end'] and left_words[:1] == ['mcfarlands']:
                left_words = ['macfarlanes', *left_words[1:]]
            return any(matches(expected[:i],left_words) and matches(expected[i:],right_words)
                       for i in range(1,len(expected)))
        if not split_matches(left,right):
            other_left=independent(audio[:start])
            other_right=independent(audio[end:])
            if not split_matches(other_left,other_right):
                if alternate is None:
                    alternate = independent(audio)
                inuit_gap = None
                if inuit_evidence:
                    from aiden_inuktitut import verify_pause_before_inuit
                    inuit_gap = verify_pause_before_inuit(audio,start,end,expected,left,right,inuit_evidence)
                if inuit_gap:
                    inuit_evidence['separate_words_after_pause'] = inuit_gap
                elif welsh and pause_before_evidence_clause(audio, end, expected, (left, other_left),
                                                            (right, other_right), welsh):
                    gaps_with_quiet_context.append([round(start/RATE,3), round(end/RATE,3)])
                elif cork_taint and verify_pause_before_locants(audio, start, end, expected, (left, other_left), cork_taint):
                    gaps_with_quiet_context.append([round(start/RATE,3), round(end/RATE,3)])
                elif complete_words_at_gap(audio, start, end, expected, transcript, alternate):
                    gaps_with_quiet_context.append([round(start/RATE,3), round(end/RATE,3)])
                else:
                    raise ValueError(f'Possible break inside a word at {start/RATE:.2f}–{end/RATE:.2f}s: {text!r} / '
                                     f'{left!r} | {right!r}; {other_left!r} | {other_right!r}')
        gaps.append([round(start/RATE,3),round(end/RATE,3)])
    result = {'text':text,'heard':transcript,'checked_internal_gaps':gaps}
    if fining_reading:
        result['fining_reading'] = fining_reading
    if royal_name:
        result['pachacuti_reading'] = royal_name
    if contextual_name is not None:
        result['contextual_name'] = contextual_name
    if reed_attribution is not None:
        result['reed_attribution'] = reed_attribution
    if voyage_term is not None:
        result['voyage_term'] = voyage_term
    if pagoda_name is not None:
        result['pagoda_name'] = pagoda_name
    if span := known_span(expected):
        result['word_detail'] = check_known_span(audio, span)
    if sectors:
        result['export_sectors_pronunciation'] = sectors
    if gaps_with_quiet_context:
        result['verified_with_quiet_context'] = gaps_with_quiet_context
    if historian is not None:
        result['historian_pronunciation'] = historian
    if alternate is not None:
        result['second_heard']=alternate
    if measured_name:
        result[measured_name['name']+'_pronunciation'] = measured_name
    if printed_name:
        key, proof = printed_name
        result[key] = proof
        if acquisition_transcript is not None and acquisition_transcript != transcript:
            result['acquisition_transcript'] = acquisition_transcript
    if pesticide_terms:
        result['pesticide_terms'] = pesticide_terms
    if affiliation:
        result['indus_affiliation'] = affiliation
    if meis_reading:
        result['meis_reading'] = meis_reading
    if name_evidence is not None:
        result['ceylonese_pronunciation']=name_evidence
    if star_groups is not None:
        result['decans_pronunciation'] = star_groups
    if india is not None:
        result['ynde_pronunciation'] = india
    if clock_evidence is not None:
        result['fusee_pronunciation']=clock_evidence
    if inuit_evidence is not None:
        result['inuktitut_pronunciation']=inuit_evidence
    if film_names is not None:
        result['film_surnames']=film_names
    if psychologist is not None:
        result['de_dreu_pronunciation']=psychologist
    if captain is not None:
        result['captain_pronunciation']=captain
    if arctic_advisor is not None:
        result['advisor_pronunciation']=arctic_advisor
    if soil_scientist is not None:
        result['floris_pronunciation'] = soil_scientist
    if geographical is not None:
        result['geographic_name'] = geographical
    if mountains is not None:
        result['mountain_names'] = mountains
    if migration_names is not None:
        result['migration_names'] = migration_names
    if physicist is not None:
        result['diels_pronunciation'] = physicist
    if ant_tools is not None:
        result['spoken_or_fingers'] = ant_tools
    if falkirk is not None:
        result['engineering_possessive']=falkirk
    if explorer is not None:
        result['heyerdahl_pronunciation']=explorer
    if turkish_word is not None:
        result['turkish_word']=turkish_word
    if chemists is not None:
        result['chemists_surnames']=chemists
    if tyrian is not None:
        result['tyrian_purple']=tyrian
    if dye is not None:
        result['aniline_reading'] = dye
    if cinchona is not None:
        result['cinchona_tree'] = cinchona
    if pullar is not None:
        result['robert_pullar'] = pullar
    if surname is not None:
        result['surname_pronunciation']=surname
    if kite_names:
        result['kite_researchers'] = kite_names
    if word_windows:
        result['word_listening'] = word_windows
    if spelling_checks:
        result['english_spellings'] = spelling_checks
    if compound_spelling:
        result['compound_spelling'] = compound_spelling
    if craftsmen is not None:
        result['craftsmen_pronunciation']=craftsmen
    if welsh is not None:
        result['welsh_name']=welsh
    if zappaterra is not None:
        result['physician_surname']=zappaterra
    if sevres is not None:
        result['sevres_pronunciation']=sevres
    if fish is not None:
        result['groundfish_list']=fish
    if sockeye is not None:
        result['sockeye_reading']=sockeye
    if sms is not None:
        result['sms_letters'] = sms
    if opening is not None:
        result['unpadded_opening_excerpt']=opening
    if ganzfeld is not None:
        result['ganzfeld_pronunciation']=ganzfeld
    if stepwell_tiers is not None:
        result['stepwell_tiers']=stepwell_tiers
    if cork_taint is not None:
        result['cork_taint_pronunciation']=cork_taint
    return result


def reference(audio):
    """10 ms energy in each intact take, retained independently of the compressed media."""
    import numpy as np
    block=RATE//100
    frames=audio[:len(audio)//block*block].reshape(-1,block)
    db=10*np.log10(np.mean(frames.astype('float64')**2,axis=1)+1e-14)
    rel=np.clip(np.rint(db-np.percentile(db,90)),-90,20).astype('int8')
    return {'samples16':len(audio),'energy10ms':base64.b64encode(rel.tobytes()).decode('ascii')}


def verify_reference(audio, original):
    import numpy as np
    if abs(len(audio)-original['samples16'])>RATE*.004:
        raise ValueError('The duration of this phrase differs from its intact recording')
    before=np.frombuffer(base64.b64decode(original['energy10ms']),dtype='int8').astype(int)
    after=np.frombuffer(base64.b64decode(reference(audio)['energy10ms']),dtype='int8').astype(int)
    length=min(len(before),len(after))
    if length<12:raise ValueError('Speech window too short for boundary verification')
    # Allow the fixed encoder latency. Never warp time across a suspected dropout.
    first=before[4:length-4]
    offsets=range(-4,5)
    lag=min(offsets,key=lambda i:np.mean(np.minimum(abs(first-after[4+i:length-4+i]),25)))
    second=after[4+lag:length-4+lag]
    missing=(first>-27)&(second<-47)
    # A 70 ms loss of clearly voiced material is longer than codec pre-echo or one RMS bin.
    if np.convolve(missing.astype(int),np.ones(7,dtype=int),'valid').max(initial=0)>=7:
        raise ValueError('An audible portion of the original phrase is missing from the encoded audio')
    return lag*10


@lru_cache(maxsize=1)
def whisper():
    import sherpa_onnx
    path=ROOT/'tools/tts/models/sherpa-onnx-whisper-base.en'
    return sherpa_onnx.OfflineRecognizer.from_whisper(encoder=str(path/'base.en-encoder.int8.onnx'),
        decoder=str(path/'base.en-decoder.int8.onnx'),tokens=str(path/'base.en-tokens.txt'),num_threads=3)


def independent(audio):
    rec=whisper();stream=rec.create_stream()
    stream.accept_waveform(RATE,audio)
    rec.decode_stream(stream)
    return stream.result.text


def verify_join(left,right):
    import aiden_pullar
    from aiden_tourism_names import MEIS, confirmed_opening
    from aiden_perkin import MENTOR, SUBSTITUTE, SINGULAR_VERBS, confirmed_hofmann_ending, confirmed_singular_opening
    def edge(item, index):
        target = words(item['text'])
        if index == 0 and target[:1] == ['zappaterra']:
            from aiden_surnames import confirmed_physician_opening
            return confirmed_physician_opening(item)
        if target == ['giel', 'ton']:
            proof = item.get('giel_ton_reading', {})
            return bool(proof.get('given') if index == 0 else proof.get('surname'))
        from aiden_pesticides import WEEVIL, confirmed_weevil_ending
        if index == -1 and tuple(target) == WEEVIL:
            return confirmed_weevil_ending(item)
        import aiden_encke
        if index == -1 and tuple(target) == aiden_encke.PHRASE:
            return aiden_encke.confirmed(item.get('encke_name', {}))
        from aiden_de_dreu import ACCORDING, confirmed_final_vowel
        if index == -1 and tuple(target) == ACCORDING:
            return confirmed_final_vowel(item.get('de_dreu_pronunciation', {}))
        if index == -1 and tuple(target) == aiden_pullar.PHRASE:
            return aiden_pullar.confirmed_ending(item)
        from aiden_tidal_names import EU_RESEARCH
        if index == 0 and tuple(target) == EU_RESEARCH:
            measured = item.get('eu_research_reading', {})
            return measured.get('opening', {}).get('phones', [])[1:2] == ['j'] and measured.get('quantity') == 106
        from aiden_lostcity_places import VITCOS, confirmed_vitcos_ending
        if index == -1 and tuple(target) == VITCOS:
            return confirmed_vitcos_ending(item)
        from aiden_pachacuti import TITLE, DESCENDANTS, confirmed_edge
        if (tuple(target), index) in ((TITLE, -1), (DESCENDANTS, 0)):
            return confirmed_edge(item, target, index)
        if index == -1 and tuple(target) in (MENTOR, SUBSTITUTE):
            return confirmed_hofmann_ending(item, target)
        if index == 0 and tuple(target) in SINGULAR_VERBS:
            return confirmed_singular_opening(item, target)
        if index == 0 and tuple(target) == MEIS:
            return confirmed_opening(item)
        for key in ('second_heard', 'heard'):
            heard = measured_words(words(item.get(key, '')), item)
            if heard and (matches([target[index]], [heard[index]]) or matches(target, heard)):
                return True
            if heard and any(row['printed'] == target[index] and row['transcribed'] == heard[index]
                             for row in item.get('english_spellings', [])):
                return True
        return False
    left_ref, right_ref = words(left['text']), words(right['text'])
    from aiden_kandy_nannie import confirmed_ending
    from aiden_printed_names import confirmed_cinema_ending, confirmed_name_at_pause
    from aiden_pronunciation import confirmed_craftsmen_ending
    from aiden_place_names import confirmed_aleut_ending
    from aiden_reed import confirmed as confirmed_reed
    from aiden_english_spelling import confirmed_compound_edge
    ends = (edge(left, -1) or confirmed_ending(left, left_ref) or confirmed_cinema_ending(left, left_ref)
            or confirmed_name_at_pause(left, left_ref, -1)
            or confirmed_reed(left) or confirmed_compound_edge(left, left_ref, -1)
            or confirmed_craftsmen_ending(left) or confirmed_aleut_ending(left, left_ref))
    starts = (edge(right, 0) or confirmed_name_at_pause(right, right_ref, 0)
              or confirmed_reed(right) or confirmed_compound_edge(right, right_ref, 0))
    if left_ref[-1:] == ['groundfish'] and right_ref == ['cod','sole','perch','and','pollock']:
        if ends and right.get('groundfish_list',{}).get('phones') == 'K AA D':
            return
        raise JoinError('The groundfish example needs a complete groundfish and an audible cod')
    if not (ends and starts):
        raise JoinError(f'An unconfirmed word borders the pause: {left["text"]!r} / {right["text"]!r}')


def save_returned_segment(segment, media, lesson, sentence, position, phrase, start, end, error):
    work = os.environ.get('IELTS_WORK')
    if not work:
        return
    import numpy as np

    directory = Path(work) / 'native-master-phrases'
    directory.mkdir(parents=True, exist_ok=True)
    pcm_hash = hashlib.sha256(segment).hexdigest()
    stem = f'{lesson}-{sentence}-{position}-{pcm_hash}'
    samples = directory / (stem + '.npy')
    if not samples.exists():
        np.save(samples, segment, allow_pickle=False)
    note = directory / (stem + '.json')
    detail = dict(media=Path(media).name, source_flac_sha256=phrase['sha256'], issue=error.reason)
    report = json.loads(note.read_bytes()) if note.is_file() else dict(
        lesson=lesson, sentence=sentence, phrase=position, printed=phrase['text'], rate=RATE,
        start=start, end=end, decoded_pcm_sha256=pcm_hash, samples=len(segment),
        dtype=segment.dtype.str, findings=[])
    # Recovery records the full finding, including the phrase address and time span.
    # Store that same string alongside the short acoustic description in an excerpt.
    finding = dict(detail, checkpoint_issue=str(error))
    if finding not in report['findings']:
        if detail in report['findings']:
            report['findings'].remove(detail)
        report['findings'].append(finding)
        note.write_text(json.dumps(report, ensure_ascii=False))


def check_media(path, timing, *, collect_failures=False, listening_cache=None):
    import numpy as np
    data = subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(path),'-map','0:a:0',
                                   '-ac','1','-ar',str(RATE),'-f','f32le','-'])
    audio = np.frombuffer(data,dtype='<f4')
    results=[]
    failures=[]
    for sentence in timing['sentences']:
        number = sentence['k']
        proof = timing['narration_review'][f'{timing["lesson"]}:{number}']
        phrases = proof['phrases']
        spans = sentence['parts']
        if len(phrases) != len(spans) or not phrases:
            raise ValueError(f'Sentence {number}: incomplete phrase timestamps')
        if words(' '.join(p['text'] for p in phrases)) != words(sentence['read']):
            raise ValueError(f'Sentence {number}: the recorded phrases do not reconstruct the source')
        previous=None
        for j,(phrase,(start,end)) in enumerate(zip(phrases,spans),1):
            if not 0 <= start < end <= len(audio)/RATE + .002:
                raise ValueError(f'Sentence {number}, phrase {j}: invalid audio interval')
            segment=audio[round(start*RATE):round(end*RATE)]
            following=None
            try:
                cached=None
                if listening_cache is not None:
                    identity=(phrase['text'], len(phrases)>1, hashlib.sha256(segment).digest())
                    cached=listening_cache.get((number,j))
                if cached is not None and cached[0]==identity:
                    item=cached[1].copy()
                else:
                    item=assess(segment,phrase['text'])
                    if len(phrases)>1 and 'second_heard' not in item:
                        item['second_heard']=independent(segment)
                    if listening_cache is not None:
                        listening_cache[number,j]=(identity,item.copy())
                item['source_lag_ms']=verify_reference(segment,phrase['reference'])
                following=item
                if previous is not None:
                    verify_join(previous,item)
            except ValueError as error:
                failure=MasteredPhraseError(number,j,start,end,error)
                if not collect_failures:
                    raise failure from error
                save_returned_segment(segment,path,timing['lesson'],number,j,phrase,start,end,failure)
                failures.append(failure)
            else:
                results.append(dict(sentence=number,phrase=j,start=start,end=end,**item))
            previous=following
    if failures:
        raise MasteredAudioErrors(failures)
    with Path(path).open('rb') as stream:
        digest = hashlib.file_digest(stream,'sha256').hexdigest()
    return {'policy':POLICY,'sha256':digest,'phrases':len(results),'checks':results,'passed':True}


if __name__ == '__main__':
    from lesson import PID, PROJECT, save
    media, report = map(Path,sys.argv[1:])
    timing = json.loads((PROJECT/'audio/timings.json').read_text())['cet4_male'][PID]
    save(report,check_media(media,timing))
