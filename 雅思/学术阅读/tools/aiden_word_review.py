"""Verify whole words in order in the original Aiden reading and its encoded audio."""
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import product
import os
from pathlib import Path
import re

POLICY = 'ordered-spoken-words-v1'


# The writing edition accepts ordinary English readings of proper names.
# Some recognizers split those names or spell the same sounds as English words.
# Keep the exception inside the essay and leave the printed subtitle untouched.
WRITING_NAMES = {
    'W1T4A1': {'chorleywood': {'chorley wood', 'chore lee wood', 'chor lee wood',
                               'chor li would', 'chorlewood', 'torley wood', 'truly wood'}},
    'W5T3A1': {'hindon': {'hinden', 'hindan'}, 'garlsdon': {'garlsden'},
               'bransdon': {'bransden'}, 'cransdon': {'cransden'}},
    'W20T1A1': {'staten': {'statten', 'statin'}},
    'W20T2A1': {'beechwood': {'beech wood', 'beach wood', 'beachwood'}},
    'W20T3A1': {'chalfont': {'chal font', 'chal funt', 'chalfant'}},
    'W20T4A2': {'seoul': {'soul'}},
    'W19T2A1': {'porth': {'port'}},
    'W18T1A1': {'thais': {'ties'}},
    'W17T1A1': {'norbiton': {'norbitton', 'nor biton', 'nor bit on', 'norbitan'}},
    'W15T1A1': {'brisbane': {'brisban', 'bris bane'}, 'hobart': {'ho bart'}},
}


# These are spelling changes in the printed books which preserve the pronunciation.
# In particular, keep tense, number, comparatives, negatives and spoken numbers intact.
SPELLINGS = {
    'racquet': 'racket', 'racquets': 'rackets',
    'labour':'labor', 'labours':'labors', 'labourer':'laborer', 'labourers':'laborers',
    'odour':'odor', 'odours':'odors', 'rigours':'rigors', 'valour':'valor',
    'neighbour':'neighbor', 'neighbours':'neighbors', 'harbour':'harbor', 'harbours':'harbors',
    'neighbourhood':'neighborhood', 'neighbouring':'neighboring', 'honour':'honor',
    'authorisation':'authorization',
    'storey':'story', 'storeys':'stories', 'judgement':'judgment', 'judgements':'judgments',
    'programme':'program', 'programmes':'programs', 'theatre':'theater', 'theatres':'theaters',
    'defence':'defense', 'defences':'defenses', 'practise':'practice', 'practises':'practices',
    'offence':'offense', 'offences':'offenses',
    'practised':'practiced', 'practising':'practicing',
    'channelled':'channeled', 'fuelled':'fueled', 'signalled':'signaled', 'labelled':'labeled',
    'modelled':'modeled', 'modelling':'modeling', 'millilitres':'milliliters', 'grey':'gray',
    'archaeologists':'archeologists', 'archaeologist':'archeologist',
    'artefacts':'artifacts', 'sceptical':'skeptical', 'skilful':'skillful',
    'unravelling':'unraveling', 'odourless':'odorless', 'meagre':'meager',
    'leukaemia':'leukemia', 'haemoglobin':'hemoglobin', 'yoghurt':'yogurt', 'archipelagoes':'archipelagos',
    'palaeontologist':'paleontologist',
    'litre':'liter', 'litres':'liters', 'flavour':'flavor', 'faecal':'fecal',
    'paediatrics':'pediatrics', 'manoeuvre':'maneuver', 'cocoanuts':'coconuts',
}

# Both spellings occur in the two recognizers' readings of these printed compounds.
# List the exact split so an arbitrary new word boundary cannot be accepted.
COMPOUND_SPELLINGS = {
    ('south', 'west'), ('south', 'east'), ('north', 'west'), ('north', 'east'),
    ('counter', 'productive'), ('counter', 'intuitively'), ('north', 'western'),
    ('south', 'western'), ('semi', 'circular'), ('re', 'tooling'), ('cork', 'strippers'),
    ('counter', 'intuitive'), ('re', 'enactment'), ('bar', 'code'), ('bar', 'codes'),
    ('best', 'selling'), ('brain', 'stem'), ('bow', 'strings'), ('code', 'names'),
    ('data', 'bank'), ('film', 'maker'), ('fire', 'fighting'), ('glass', 'house'), ('hand', 'woven'),
    ('glass', 'makers'), ('hard', 'wired'), ('main', 'spring'), ('micro', 'technology'),
    ('night', 'dress'), ('rain', 'forests'), ('sound', 'track'), ('steam', 'ships'),
    ('sub', 'continent'), ('super', 'colony'), ('super', 'hot'), ('super', 'viruses'),
    ('thunder', 'clouds'), ('time', 'keeping'), ('train', 'spotters'), ('train', 'spotting'),
    ('watch', 'towers'), ('wind', 'blown'), ('co', 'operate'), ('co', 'ordinate'), ('co', 'ordinated'),
    ('corn', 'flakes'), ('on', 'line'), ('anti', 'fungal'), ('anti', 'social'),
    ('re', 'routing'), ('re', 'directed'), ('blue', 'stocking'), ('for', 'ever'), ('steel', 'works'),
    ('over', 'direct'), ('roof', 'line'), ('school', 'days'), ('fair', 'trade'),
}


@lru_cache(maxsize=1)
def dictionary():
    try:
        from pocketsphinx import get_model_path
    except ModuleNotFoundError:
        return {}
    entries = {}
    data = Path(get_model_path()) / 'en-us/cmudict-en-us.dict'
    for line in data.read_text(encoding='utf-8').splitlines():
        token, _, phones = line.partition(' ')
        word = re.sub(r'\(\d+\)$', '', token)
        entries.setdefault(word, set()).add(phones)
    # The bundled lexicon gives singular "tern" the final z of the plural.
    # Merriam-Webster records singular tern and turn with the same final n.
    if entries.get('tern') == {'T ER N Z'}:
        entries['tern'] = {'T ER N'}
    return entries


@lru_cache(maxsize=8192)
def sounds(tokens):
    lexicon = dictionary()
    choices = [lexicon.get(token) for token in tokens]
    if any(not readings for readings in choices):
        return frozenset()
    return frozenset(' '.join(parts) for parts in product(*choices))


def same_words(expected, observed):
    if not expected or not observed:
        return False
    expected = tuple(SPELLINGS.get(t, t) for t in expected)
    observed = tuple(SPELLINGS.get(t, t) for t in observed)
    if expected == observed:
        return True
    names = WRITING_NAMES.get(os.environ.get('IELTS_LESSON'), {})

    @lru_cache(maxsize=None)
    def covers(i, j):
        if i == len(expected) or j == len(observed):
            return i == len(expected) and j == len(observed)
        left, right = expected[i], observed[j]
        for spelling in names.get(left, ()):
            variant = tuple(spelling.split())
            if observed[j:j+len(variant)] == variant and covers(i+1, j+len(variant)):
                return True
        prise_away = ({left, right} == {'prise', 'prize'}
                      and expected[i+1:i+2] == observed[j+1:j+2] == ('away',))
        # US "loch" and "lock" are both L AA K in CMUdict. The printed
        # Scottish phrase has the plural /s/ on both readings.
        sea_lochs = ({left, right} == {'lochs', 'locks'} and i > 0 and j > 0
                     and expected[i-1] == observed[j-1] == 'sea')
        if left == right or prise_away or sea_lochs or (sounds((left,)) and sounds((left,)) == sounds((right,))):
            if covers(i + 1, j + 1):
                return True
        # A compound may have been printed as one word and decoded as two (or vice versa).
        # Equal letters alone would also accept "nowhere" as "now here".
        for size in range(2, 5):
            for a, b in ((size, 1), (1, size)):
                x, y = expected[i:i+a], observed[j:j+b]
                if (len(x) == a and len(y) == b and ''.join(x) == ''.join(y)
                        and (x in COMPOUND_SPELLINGS or y in COMPOUND_SPELLINGS
                             or (sounds(x) and sounds(x) == sounds(y))) and covers(i+a, j+b)):
                    return True
        return False

    return covers(0, 0)


def hear_differences(audio, text, secondary, observations=None):
    """Listen to a differing word with real neighbouring words on both sides."""
    from aiden_boundaries import RATE, independent, isolated, words
    from aiden_ceylonese import timed_words

    expected = words(text)
    times = timed_words(audio)
    heard = [t for t, _ in times]
    if same_words(expected, heard):
        # Timing comes from the primary recognizer. Require an independent whole reading as well.
        if same_words(expected, words(secondary)):
            return {'timed_and_independent': True}
        return None
    ops = SequenceMatcher(None, expected, heard, autojunk=False).get_opcodes()
    evidence = []
    for index, (operation, a, b, c, d) in enumerate(ops):
        if operation == 'equal' or same_words(expected[a:b], heard[c:d]):
            continue
        left = min(3, a - ops[index-1][1]) if index and ops[index-1][0] == 'equal' else 0
        right = min(3, ops[index+1][2] - b) if index+1 < len(ops) and ops[index+1][0] == 'equal' else 0
        if not left and not right:
            return None
        goal = expected[a-left:b+right]
        begin = max(0, times[c-left][1] - round(.045*RATE)) if c-left < len(times) else len(audio)
        stop = min(len(audio), times[d+right][1]) if d+right < len(times) else len(audio)
        if stop <= begin:
            return None
        window = audio[begin:stop]
        first, second = isolated(window), independent(window)
        item = {'printed_words': [a, b], 'checked_words': [a-left, b+right], 'expected_window':' '.join(goal),
                'start_sample': begin, 'end_sample': stop, 'heard': first, 'second_heard': second}
        if observations is not None:
            observations.append(item)
        if not all(same_words(goal, words(h)) for h in (first, second)):
            return None
        evidence.append(item)
    return {'windows': evidence} if evidence else None


# These spellings occur in speech-recognition output from the verified name checkers.
# Apply a spelling only when that checker has measured the sounds on this very phrase.
MEASURED_NAMES = {
    'honorton_reading': dict.fromkeys(('honerton', 'onerton', 'onorton', 'onurton'), 'honorton'),
    'makete_reading': dict.fromkeys(('makate','makati','maketi','makatay','makatee','makitae',
                                     'makiti','makute','mukate','mcatee','makede','makedi','maka te'), 'makete'),
    'epri_reading': dict.fromkeys(('epry','eppry','epprey','eppri','eppree','apri','apree',
                                   'appry','apry','aperi','apery','appre','apre','app re','app ree'), 'epri'),
    'pithecanthropus_reading': dict.fromkeys(
        ('pithocanthropus','pithacanthropus','pythacanthropus','pythakantropus','pithakentropus',
         'pithicanthropus','pythocanthropus','pythaganthropus'), 'pithecanthropus'),
    'isabela_reading': {'isabella':'isabela'},
    'clemmonss_reading': dict.fromkeys(('clemens','clemenss','clemons','clemonss','clemmons'), 'clemmonss'),
    'dollos_reading': dict.fromkeys(('dalos','dallos','dollows','dallows'), 'dollos'),
    'gharib_reading': {'garib':'gharib'},
    'existent_reading': {'existing':'existent'},
    'hauliers_reading': dict.fromkeys(('halliers','halleers','holliers','haulers'), 'hauliers'),
    'toeless_reading': dict.fromkeys(('tolless','tollis','toless','toalous','tolus'), 'toeless'),
    'autoganzfeld_reading': {prefix+suffix:'autoganzfeld' for prefix in ('otto','auto','otto ','auto ')
                             for suffix in ('ganzfeld','gansfeld','gensfeld','ganz feld','gans feld','gens feld')},
    'halley_pronunciation': {'hallie':'halley'},
    'eigg_pronunciation': {'egg':'eigg', 'eig':'eigg'},
    'ganzfeld_pronunciation': {'gansfeld':'ganzfeld', 'gensfeld':'ganzfeld'},
    'stepwell_tiers': {'tears':'tiers'},
    'surname_pronunciation': {'koole':'kuhl', 'holly':'hawley', 'jansen':'janzen', 'amagoalick':'amagoalik'},
    'floris_pronunciation': {'florus':'floris', 'floress':'floriss'},
    'diels_pronunciation': {'deals':'diels'},
    'advisor_pronunciation': {'zommercorn':'sommerkorn'},
    'film_surnames': {'sobchak':'sobchack'},
    'ceylonese_pronunciation': {'silanese':'ceylonese'},
    'fusee_pronunciation': {'fuse':'fusee'},
    'captain_pronunciation': {'dao man':'dowman'},
    'geographic_name': {'mon boo show':'monbusho', 'na dani':'na dene'},
    'migration_names': {'eliut':'aleut', 'nadenese':'na denes', 'nade ni':'na dene'},
    'heyerdahl_pronunciation': {'door hired all':'thor heyerdahl'},
    'inuktitut_pronunciation': {'koyi maya tok nit':'qaujimajatuqangit'},
    'kite_researchers': {'clemens':'clemmons','clemons':'clemmons','garib':'gharib'},
}


def measured_words(tokens, evidence):
    if 'fining_reading' in evidence:
        from aiden_fining import PHRASE, confirmed
        if confirmed(tokens, evidence):
            return list(PHRASE)
    if evidence.get('approved_english_reading') or evidence.get('rechecked_master_source'):
        from aiden_approved_readings import checked_words
        return checked_words(tokens, evidence)
    surname = evidence.get('surname_pronunciation', {})
    if surname.get('name') == 'Pury':
        from aiden_place_names import PURY_SENTENCE, PURY_SOUNDS
        if (tuple(surname.get('phones', ())) in PURY_SOUNDS and surname.get('following') == 'also'
                and tokens[:1] in (['pury'], ['puri'], ['purry']) and tuple(tokens[1:]) == PURY_SENTENCE[1:]):
            return list(PURY_SENTENCE)
    if 'rani_reading' in evidence:
        from aiden_boundaries import words
        from aiden_stepwells import confirmed_rani
        if confirmed_rani(evidence, tokens):
            return words(evidence['text'])
    if 'stepwell_patron' in evidence:
        from aiden_stepwells import PATRON, confirmed_patron
        if confirmed_patron(evidence, tokens):
            return list(PATRON)
    if 'neemrana_reading' in evidence:
        from aiden_stepwells import PHRASE, confirmed
        if confirmed(evidence, tokens):
            return list(PHRASE)
    if 'hund_teontig' in evidence:
        from aiden_numeration import CITATION, confirmed_citation
        if confirmed_citation(evidence, tokens):
            return list(CITATION)
    if 'numeration_reading' in evidence:
        from aiden_numeration import PHRASE, confirmed
        if confirmed(evidence, tokens):
            return list(PHRASE)
    if 'tourism_authors' in evidence:
        from aiden_tourism_names import AUTHORS, confirmed_authors
        if confirmed_authors(evidence, tokens):
            return list(AUTHORS)
    if 'shore_kanevsky_reading' in evidence:
        from aiden_shore_kanevsky import PHRASE, confirmed
        if confirmed(evidence, tokens):
            return list(PHRASE)
    if 'elshout_reading' in evidence:
        from aiden_elshout import PHRASE, confirmed
        if confirmed(evidence, tokens):
            return list(PHRASE)
    if 'boekaerts_reading' in evidence:
        from aiden_boekaerts import PHRASE, confirmed
        if confirmed(evidence, tokens):
            return list(PHRASE)
    if 'wendrich_reading' in evidence or 'saqqara_reading' in evidence:
        from aiden_kite_citation import AUTHOR, SITE, confirmed
        phrase = AUTHOR if 'wendrich_reading' in evidence else SITE
        if confirmed(evidence, phrase, tokens):
            return list(phrase)
    island = evidence.get('isabela_reading', {})
    if island.get('town'):
        from aiden_boundaries import words
        from aiden_villamil import PHRASE, SHA256
        if (island.get('source_sha256') == SHA256 and tuple(words(evidence.get('text', ''))) == PHRASE
                and len(island.get('connections', [])) >= 2
                and any(tokens == words(heard) for heard in island['heard'])):
            return list(PHRASE)
    mountains = evidence.get('mountain_names', {})
    if (mountains and len(tokens) == 11 and tokens[0] == 'the'
            and tokens[2:7] == ['in', 'eastern', 'france', 'and', 'the']
            and tokens[8:] == ['mountains', 'in', 'germany']):
        vosges = [window.get('phones') for window in mountains.get('vosges', [])]
        harz = [window.get('phones') for window in mountains.get('harz', [])]
        if vosges == ['V OW ZH'] * 2 and harz == ['HH AA R T S'] * 2:
            return ['the', 'vosges', *tokens[2:7], 'harz', *tokens[8:]]
    place = evidence.get('geographic_name', {})
    if place.get('name') == 'aleyska' and place.get('isolated_name'):
        # Both acoustic windows must have found Alyeska, including the final
        # syllable. Only the final proper name and the spacing of land mass vary.
        for land in (['landmass'], ['land','mass']):
            ending = ['this', *land]
            if (tokens[-len(ending)-1:-1] == ending
                    and tokens[-1] in {'alyeska','aleyska','aliska','aliesca','aliaska','aliasca'}):
                return tokens[:-len(ending)-1] + ['this','land','mass','aleyska']
    ynde = evidence.get('ynde_pronunciation', {})
    if (ynde.get('phones') in {'IH N D', 'AY N D'} and ynde.get('confidence', 0) >= .16
            and tokens[-3:] in (['notes', 'of', 'ind'], ['notes', 'of', 'inde'])):
        tokens = tokens[:-1] + ['ynde']
    # The free recognizers write this two-word name as “Quircus Subar” even when
    # the phonetic check detects both K W ER K AH S and S UW B ER on the same audio.
    oak = evidence.get('botanical_pronunciation', {})
    if (evidence.get('text', '').strip(' ,.;:').casefold() == 'quercus suber'
            and oak.get('heard') == ['quercus', 'suber'] and len(tokens) == 2
            and tokens[0] in {'quercus', 'quircus', 'quirkus', 'quirkous'}
            and tokens[1] in {'suber', 'subar', 'subaru'}):
        return ['quercus', 'suber']
    value = ' ' + ' '.join(tokens) + ' '
    for key, spellings in MEASURED_NAMES.items():
        if evidence.get(key):
            for heard, written in spellings.items():
                value = value.replace(' '+heard+' ', ' '+written+' ')
    return value.split()


def known_span(tokens):
    speech = ' ' + ' '.join(SPELLINGS.get(w, w) for w in tokens) + ' '
    for span in ('with modeled birds', 'appreciate the mathematical way'):
        if ' ' + span + ' ' in speech:
            return span
    return None


def check_known_span(audio, span):
    """Read the affected words from audio between their two spoken neighbours."""
    from aiden_boundaries import RATE, independent, isolated, words
    from aiden_ceylonese import timed_words
    from aiden_pronunciation import grammar_decoder, locate_sound

    target = span.split()
    timed = timed_words(audio)
    tokens = [w for w, _ in timed]
    pairs = [(a,b) for a,w in enumerate(tokens) if w == target[0]
             for b in range(a+1,min(len(tokens), a+len(target)+2)) if tokens[b] == target[-1]]
    if len(pairs) != 1:
        raise ValueError(f'Could not locate both spoken neighbours of {span!r}')
    left, right = pairs[0]
    begin = max(0, timed[left][1]-round(.045*RATE))
    end = min(len(audio),timed[right+1][1]) if right+1 < len(timed) else len(audio)
    segment = audio[begin:end]
    first, second = isolated(segment), independent(segment)
    # Word timestamps can include the preceding "to" or the start of "arranged".
    # Accept neighbouring printed words, while requiring the entire target in both readings.
    def contains_target(reading):
        heard = words(reading)
        return any(same_words(target, heard[i:i+len(target)]) for i in range(len(heard)-len(target)+1))

    if not all(contains_target(t) for t in (first, second)):
        raise ValueError(f'Incomplete {span!r} in the recording: {first!r} / {second!r}')
    if span == 'with modeled birds':
        forms = {'complete':'M AA D AH L D','bare':'M AA D AH L','plural':'M AA D AH L Z'}
        context = {'with':'W IH DH','birds':'B ER D Z','arranged':'ER EY N JH D'}
        grammar = '[with] {term} [birds] [arranged]'
    else:
        forms = {'complete':'DH AH M AE TH AH M AE T IH K AH L',
                 'weak':'DH IH M AE TH AH M AE T IH K AH L',
                 'reduced':'AH M AE TH AH M AE T IH K AH L',
                 'bare':'M AE TH AH M AE T IH K AH L','bare-short':'M AE TH M AE T IH K AH L'}
        context = {'to':'T UW','appreciate':'AH P R IY SH IY EY T','way':'W EY','of':'AH V'}
        grammar = '[to] [appreciate] {term} [way] [of]'
    decoder = grammar_decoder(forms, context, grammar)
    form, score, _, _ = locate_sound(segment, decoder, forms)
    if form not in {'complete','weak','reduced'}:
        raise ValueError(f'The final consonant or unstressed article in {span!r} is unclear: {form}')
    return dict(span=span, start_sample=begin, end_sample=end, heard=first, second_heard=second,
                pronunciation=forms[form], score=round(score,4))


def report_words(lesson, narration):
    """Reuse full word readings only across matching MP3 and AAC waveforms."""
    from aiden_boundaries import words
    mp3, aac = narration['mp3_check'], narration['mp4_check']
    if (not mp3['passed'] or not aac['passed'] or aac['reference_mp3_sha256'] != mp3['sha256']
            or aac['phrases'] != mp3['phrases'] or len(aac['checks']) != aac['phrases']):
        raise ValueError('Inconsistent MP3 and AAC listening evidence')
    originals = [((n, j), phrase) for n in range(1, len(narration['sentences'])+1)
                 for j, phrase in enumerate(narration['sentences'][f'{lesson}:{n}']['phrases'], 1)]
    pending = []
    total = 0
    for (address, raw), source, encoded in zip(originals, mp3['checks'], aac['checks'], strict=True):
        wave = encoded['mp3_waveform']
        if (any((r['sentence'], r['phrase']) != address or r['text'] != raw['text'] for r in (source, encoded))
                or (source['start'], source['end']) != (encoded['start'], encoded['end'])
                or wave['worst_window_correlation'] < .93 or wave['average_correlation'] < .985
                or wave['max_level_difference_db'] > 1.6):
            raise ValueError(f'{lesson} {address} has inconsistent text, timing or AAC evidence')
        text = raw['text']
        if lesson == 'C6T4P1' and address == (10, 1):
            # The paper prints “a few $1,000 honoraria”. Older narration
            # metadata expanded the attributive amount with a plural dollar.
            text = text.replace('one thousand dollars honoraria', 'one thousand dollar honoraria')
        expected = words(text)
        if not expected:
            raise ValueError(f'{lesson} {address} has an empty spoken phrase')
        total += len(expected)
        span = known_span(expected)
        intact = not span or all(row.get('word_detail',{}).get('span') == span for row in (source, encoded))
        if not intact or not any(same_words(expected, measured_words(words(row[key]), row))
                                 for row in (source, encoded) for key in ('heard', 'second_heard') if row.get(key)):
            pending.append({'sentence':address[0], 'phrase':address[1], 'text':text,
                            'source_take_sha256':raw['sha256'], 'start':encoded['start'], 'end':encoded['end']})
    return {'phrases':len(originals), 'spoken_words':total, 'to_listen':pending}
