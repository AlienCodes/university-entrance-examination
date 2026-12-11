"""Pronunciation targets for names in the geography, education and language passages."""
from functools import lru_cache
import re

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound


PURY_SENTENCE = ('pury', 'also', 'believes', 'that', 'people', 'can', 'acquire', 'courage')
PURY_SOUNDS = {('p', vowel, 'ɹ', 'i') for vowel in ('ɚ', 'ɜː', 'ɝ')}


def verify_pury(audio, first, second):
    import numpy as np
    from aiden_indus_names import decode

    spellings = {'pury', 'puri', 'purry'}
    for reading in (first, second):
        tokens = words(reading)
        if not tokens or tokens[0] not in spellings or tuple(tokens[1:]) != PURY_SENTENCE[1:]:
            raise ValueError(f'Incomplete wording around Pury: {reading!r}')
    times = timed_words(audio)
    if len(times) < 2 or times[0][0] not in spellings or times[1][0] != 'also':
        raise ValueError('Cannot locate Pury before also')
    # Kim Mills introduces Cynthia Pury as PURR-ee on the APA programme.
    # Five Aiden takes all transcribed as Puri have different opening sounds.
    window = audio[:times[1][1] + round(.09 * RATE)]
    phones = [ph for ph, _ in decode(np.pad(window, RATE // 10))]
    if tuple(phones[:4]) not in PURY_SOUNDS:
        raise ValueError(f'Different or incomplete opening surname Pury: {phones}')
    return {'name': 'Pury', 'phones': phones[:4], 'following': 'also'}


GIEL_VERSION = 'giel-ton-recorded-name-v1'


def verify_giel_ton(audio, text, first):
    import numpy as np
    from aiden_indus_names import decode

    second = independent(audio)
    for reading in (first, second):
        tokens = words(reading)
        if (len(tokens) != 2 or tokens[0] not in {'giel', 'heel', 'keel'}
                or tokens[1] not in {'ton', 'tan', 'tun'}):
            raise ValueError(f'Unclear reading of Giel Ton: {reading!r}')
    phones = decode(audio)
    seq = [ph for ph, _ in phones]
    # The World Bank guest introduction has a fricative, ee and l,
    # followed by a single open vowel and n in the surname.
    if (len(seq) != 6 or seq[0] not in {'h', 'x', 'ɣ'} or seq[1] not in {'i', 'iː'}
            or seq[2:4] != ['l', 't'] or seq[4] not in {'a', 'aː', 'ɑ', 'ɑː', 'ɔ', 'ɔː', 'ɒ'}
            or seq[5] != 'n' or interior_gaps(audio)):
        raise ValueError(f'Incomplete or different sounds in Giel Ton: {seq}')
    onset = round(phones[3][1] * RATE)
    given = decode(np.pad(audio[:onset - RATE // 40], RATE // 10))
    surname_audio = audio[onset - round(.02 * RATE):]
    surname = decode(np.pad(surname_audio, RATE // 10))
    name = [ph for ph, _ in given]
    last = [ph for ph, _ in surname]
    if (len(name) != 3 or name[0] != seq[0] or name[1] not in {'i', 'iː'} or name[2] != 'l'
            or last != seq[3:]):
        raise ValueError(f'Unclear isolated names: {name} / {last}')
    surname_readings = [words(reader(surname_audio)) for reader in (isolated, independent)]
    if ['ton'] not in surname_readings or any(r not in (['ton'], ['tun']) for r in surname_readings):
        raise ValueError(f'Unconfirmed surname Ton: {surname_readings}')
    proof = dict(whole=phones, given=given, surname=surname, surname_readings=surname_readings)
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[], giel_ton_reading=proof)


READINGS = {
    'Chorleywood Station': (
        ('Chorleywood Station', 'Chorley Wood Station', 'Chore-lee-wood Station',
         'Chore Lee Wood Station', 'CHORE-lee-wood Station'),
        'Say the English name as three connected syllables, CHORE-lee-wood. '
        'Begin with the ch sound in chair and keep the first syllable stressed. Then say Station.'),
    'Pury': (
        ('Pury', 'Purry', 'Purr-ee', 'Purrie', 'Purr-ee'),
        'Pronounce Dr. Pury as PURR-ee. Begin with p and the stressed vowel of purr; '
        'finish with an unstressed ee syllable and then continue with the printed words.'),
    'INHERE': (
        ('INHERE', 'In-hair', 'Inhair', 'In-hehr', 'In-hair'),
        'Say the two syllables of the institute name, in-HAIR, as one connected name. '
        'Use a short i in the first syllable and sound the h in the second. Then say India.'),
    'Vernooij': (
        ('Vernooij', 'Ver-nooy', 'Vernooy', 'Ver-noy', 'Vernoy'),
        'Keep the two syllables of Vernooij connected. Finish the surname on the vowel glide, '
        'then say the separate word and. Do not add a d or j sound at the end of the surname.'),
    'Beukeboom': (
        ('Beukeboom', 'Berkabohm', 'Burkaboam', 'Beurkabome', 'Burkabohm'),
        'In Marcel Beukeboom, start the surname directly on b with a rounded front vowel, '
        'followed by a short kuh, then bohm with the vowel of home and a final m.'),
    'Proganochelys': (
        ('Proganochelys', 'pro-gan-oh-kell-iss', 'proh-GAN-oh-KELL-iss', 'Proganokellis', 'proh-gan-oh-kellis'),
        'Say the turtle genus in five connected syllables: pro-GAN-oh-KELL-iss. '
        'Start KELL with a clear k as in kettle. Finish the l and iss before starting the species name.'),
    'Palaeochersis': (
        ('Palaeochersis', 'pay-lee-oh-cher-sis', 'pay-le-o-cher-sis', 'Payleeochersis', 'pay-lee-oh-chersis'),
        'Keep all five syllables of the second turtle genus together, pay-le-o-cher-sis. '
        'Follow it with the complete species name talampayensis.'),
    'Nwanze': (
        ('Nwanze', 'Nwahn-zay', 'Nwanzay', 'Nwan-zay', 'Nwahnzay'),
        'Begin Nwanze with n flowing through w into an open ah, then n. '
        'Use a voiced z and finish with the vowel of day. Read the whole surname before the following comma.'),
    'Giel Ton': (
        ('Giel Ton', 'Khiel Tonn', 'Kheel Tonn', 'Ghiel Tonn', 'Giel Tonn'),
        'Say the Dutch researcher’s two monosyllabic names. Start Giel with the soft back-of-mouth '
        'friction of Dutch g, flowing into ee and a clear l. Start Ton with t and use one short, open '
        'rounded vowel before n. Keep the surname distinct from the English word tone.'),
    'Kobodaishi': (
        ('Kobodaishi', 'Kōbō Daishi', 'Kobo Daishi', 'Kohboh Daishi', 'Kōbō Daishi'),
        'Read the Japanese title Kōbō Daishi as koh-boh dye-shee, and Tōji as toh-jee. '
        'Carry the title into “had no hesitation in sending” at the same pace.'),
    'Sizewell B': (
        ('Sizewell B', 'Size-wuhl B', 'Sizewəl Bee', 'Size-wuhl Bee', 'Sizewəl B'),
        'Read Sizewell with stress on SIZE, then a short unstressed w plus schwa and l, '
        'as in /ˈsaɪz.wəl/. Link the syllables in one word. Follow with the letter B, bee /biː/.'),
    'EPRI': (
        ('EPRI', 'app ree', 'app Ree', 'app-ree', 'app reeh'),
        'Begin the institute name with the first three sounds of apprehend, /æ p ɹ/. '
        'Carry that cluster directly into the long ee in free. '
        'Stress the opening vowel and say /ˈæp.ɹiː/ as one word.'),
    'Petoskey': (
        ('Petoskey', 'puh-TOSS-key', 'puh-toss-kee', 'pə-TOSS-kee', 'Petoskey'),
        'In the Michigan place name Petoskey, use three joined syllables, puh-TOSS-kee. '
        'Sound the short unstressed first vowel, stress TOSS, and finish on kee before Michigan.'),
    "Petrie and Singh's": (
        ("Petrie and Singh's", "Petrie AND Singh's", "Petrie AND Sing's", "Petrie and Sing's", "Petrie AND Singh's"),
        'These are two archaeologists. Say Petrie, then the separate conjunction and with its full vowel and d. '
        'Link and to the surname naturally. Finish the possessive Singh’s with the z of sings before team.'),
    'Henri Becquerel': (
        ('Henri Becquerel', 'Ahn-ree Becquerel', 'Onree Becquerel',
         'ahn-REE Becquerel', 'On-ree Beck-er-ell'),
        'Read the French physicist’s given name Henri as two linked syllables, '
        'ahn-REE /ɑ̃.ʁi/, starting directly on the vowel. '
        'Pronounce the surname /ˌbɛk.əˈrɛl/ in English and keep any possessive ending.'),
    'Monbusho': (
        ('Monbusho','Mohn-boo-shoh','Mombushō','mohn-boo-shoh','Monbushō'),
        'Read the former Japanese ministry Monbushō as one name: mo-n-bu-shō. '
        'Round the opening o, keep the light bu syllable, and lengthen the final shō.'),
    'Aleyska': (
        ('Aleyska','Alyeska','al-ee-ES-kah','Alyeska','al-ee-ES-kuh'),
        'The historical name here is Alyeska. Link al-ee-ES-kah in one word, with the stressed short e of yes.'),
    'Makete': (
        ('Makete','mah-KEH-teh','Ma-ke-te','mah-KEH-teh','Makete'),
        'Read the Tanzanian district of Makete in three connected Swahili syllables: mah-KEH-teh. '
        'Both written e vowels are sounded.'),
    'Na-Dene': (
        ('Na-Dene','Nah-day-nee','Na-Dené','nah-DAY-nee','nah-day-NAY','Na Day Nee','Na-Dene'),
        'Na-Dene is the language-family name. Read the three connected syllables nah-DAY-nee, '
        'with DAY in the middle and an audible final vowel.'),
    'Na-Denes': (
        ('Na-Denes','nah-DAY-neez','Nah-day-neez','nah-day-NAYZ','Nah Day Neez','Nahdayneez','Na-Denes'),
        'Read the printed plural in three connected syllables, nah-DAY-neez. Finish on a voiced z.'),
    'Aleut': (
        ('Aleut','Alley-oot','AL-ee-oot','Allyoot','uh-LOOT','Alleyoot','Aleut'),
        'Read Aleut continuously. For the two-syllable form say uh-LOOT. '
        'For the three-syllable form link AL-ee-oot. Finish with a clear t.'),
}

JAPANESE = {
    'mon':'M OW N B UW SH OW','mon-back':'M AO N B UW SH OW','mom':'M OW M B UW SH OW',
    'mom-back':'M AO M B UW SH OW','mon-u':'M OW N B UH SH OW','mon-u-back':'M AO N B UH SH OW',
    'rounded':'M UW N B UW SH OW','missing-bu-vowel':'M AO N B SH OW','man':'M AE N B UW SH OW',
    'mam':'M AE M B UW SH OW','mah':'M AA N B UW SH OW','mun':'M AH N B UW SH OW',
    'mim':'M IH M B UW SH OW','so':'M AO N B UW S OW','missing-sho':'M AO N B UW',
    'missing-bu':'M AO N SH OW','shu':'M AO N B UW SH UW',
}
JAPANESE_OK = {'mon','mon-back','mom','mom-back','mon-u','mon-u-back','rounded'}
ALASKAN = {
    'al-ee-es-ka':'AE L IY EH S K AH','al-ee-es-ka-light':'AH L IY EH S K AH',
    'al-ih-es-ka':'AE L IH EH S K AH','al-yes-ka':'AE L Y EH S K AH',
    'uh-lee-yess-ka':'AH L IY Y EH S K AH','al-ee-yess-ka':'AE L IY Y EH S K AH',
    'alaska':'AH L AE S K AH','alaska-dark':'AH L AA S K AH','olaska':'AO L AE S K AH',
    'aleeska':'AH L IY S K AH','a-lis-ka':'AH L IH S K AH','without-ka':'AE L IY EH S',
    'without-es':'AE L IY K AH','without-s':'AE L IY EH K AH',
}
ALASKAN_OK = {'al-ee-es-ka','al-ee-es-ka-light','al-ih-es-ka','al-yes-ka','uh-lee-yess-ka','al-ee-yess-ka'}

NA_DENE = {
    'na-day-nee':'N AA D EY N IY', 'na-day-nay':'N AA D EY N EY',
    'na-den-ee':'N AA D EH N IY', 'na-den-ay':'N AA D EH N EY',
    'nah-dee-n':'N AA D IY N', 'nadine':'N AH D IY N', 'naydeen':'N EY D IY N',
    'no-final-vowel':'N AA D EY N', 'not-n':'N AA D EY', 'weak':'N AH D AH N', 'no-first':'D EY N IY',
    'denay':'D EY N EY', 'n-dee':'N D IY', 'none':'N AH',
}

NA_NUMBERS = {**NA_DENE, **{k+'-plural':v+' Z' for k,v in NA_DENE.items()},
              **{k+'-s':v+' S' for k,v in NA_DENE.items()}}
ALEUT = {
    'uh-loot':'AH L UW T','al-ee-oot':'AE L IY UW T','al-yoot':'AE L Y UW T',
    'ee-loot':'IH L UW T','ay-loot':'EY L UW T','ah-loot':'AA L UW T','yah':'Y AH L UW T',
    'uh-lut':'AH L AH T','loot':'L UW T','uh-loo':'AH L UW','ee-lude':'IH L UW D',
    'uh-lude':'AH L UW D','allot':'AH L AA T','ay-luh':'EY L AH','ell':'EH L',
    'uh-li-ot':'AH L IY AA T','elit':'AH L IY T',
}
ALEUT_ENDINGS = {**ALEUT, 'al-yood':'AE L Y UW D', 'al-ee-ood':'AE L IY UW D',
                 'al-yoo':'AE L Y UW', 'al-ee-oo':'AE L IY UW'}


@lru_cache(maxsize=5)
def migration_decoder(name):
    if name == 'na':
        return grammar_decoder(NA_NUMBERS, {'of':'AH V','for':'F AO R','and':'AE N D'}, '[of | for] {term} and')
    if name == 'na-only':
        return grammar_decoder(NA_NUMBERS, {}, '{term}')
    if name == 'aleut-only':
        return grammar_decoder(ALEUT_ENDINGS, {}, '{term}')
    if name == 'aleut-ending':
        return grammar_decoder(ALEUT_ENDINGS, {'eskimo':'EH S K AH M OW','and':'AE N D'}, '[eskimo] [and] {term}')
    return grammar_decoder(ALEUT, {'eskimo':'EH S K AH M OW','and':'AE N D'}, '[eskimo] [and] {term}')


@lru_cache(maxsize=12)
def migration_context(expected):
    # Keep every printed word around the names. Different tokenizations of the
    # names are resolved by their own competing acoustic readings below.
    pattern = re.escape(' '.join(expected)).replace(r'\ ', ' ')
    for printed in ('na denes','na dene','aleut'):
        if printed in pattern:
            pattern = pattern.replace(printed, r'(?:[\w\x27]+ ){0,2}[\w\x27]+', 1)
    return re.compile(pattern)


def verify_migration_names(audio, expected, first, second):
    timed = timed_words(audio)
    observed = [word for word,_ in timed]
    context = migration_context(tuple(expected))
    if not all(context.fullmatch(' '.join(tokenized)) for tokenized in (observed, words(first), words(second))):
        raise ValueError('The words surrounding the migration names differ from the paper')
    evidence = {}
    def inspect(name, forms, allowed, lo, hi, *, model=None):
        key, score, onset, offset = locate_sound(audio[lo:hi], migration_decoder(model or name), forms)
        onset, offset = lo+onset, lo+offset
        if (key not in allowed or score < .25 or offset-onset < .24*RATE
                or any(onset < (a+b)/2 < offset for a,b in interior_gaps(audio))):
            raise ValueError(f'Incomplete migration name {name}: {forms[key]}')
        evidence[name] = dict(phones=forms[key], confidence=round(score,3),
                              start=round(onset/RATE,3), end=round(offset/RATE,3))
    if 'na' in expected:
        name = expected.index('na')
        prep = expected[name-1]
        where = max(i for i,w in enumerate(observed) if w == prep)
        eskimo = observed.index('eskimo',where+1)
        number = '-plural' if expected[name+1] == 'denes' else ''
        allowed = {'na-day-nee'+number,'na-day-nay'+number}
        # In “migrations of Na-Denes” starting before “of” can make the
        # recognizer score the end of “migrations” as if it were the name.
        begin = timed[where][1] if number else max(0,timed[where][1]-950)
        inspect('na', NA_NUMBERS, allowed, begin, min(len(audio),timed[eskimo][1]+550))
        if number:
            conjunction = observed.index('and',where+1,eskimo)
            lo = max(0,timed[where+1][1]-round(.09*RATE))
            hi = min(len(audio),timed[conjunction][1]+round(.04*RATE))
            key,score,b,e = locate_sound(audio[lo:hi],migration_decoder('na-only'),NA_NUMBERS)
            contextual = evidence['na']
            if (key not in allowed or score < .25 or (e-b)/RATE < .24
                    or abs((lo+b)/RATE-contextual['start']) > .14 or abs((lo+e)/RATE-contextual['end']) > .12):
                raise ValueError('The isolated plural Na-Denes differs from its surrounding phrase: '+NA_NUMBERS[key])
            contextual['isolated_phones'] = NA_NUMBERS[key]
            contextual['isolated_confidence'] = round(score,3)
    anchor = observed.index('eskimo') if 'eskimo' in expected else observed.index('and')
    following = expected[expected.index('aleut')+1:]
    hi = timed[observed.index(following[0],anchor+1)][1]+300 if following else len(audio)
    allowed_aleut = {'uh-loot','al-ee-oot','al-yoot'}
    is_exception_list = expected[:2] == ['except', 'for']
    inspect('aleut', ALEUT_ENDINGS if is_exception_list else ALEUT, allowed_aleut,
            max(0,timed[anchor][1]-300), min(hi,len(audio)), model='aleut-ending' if is_exception_list else 'aleut')
    if is_exception_list and not following:
        # On the returned film, the same vowels plus /d/ beat the required /t/.
        contextual = evidence['aleut']
        lo = max(0, round(contextual['start']*RATE)-480)
        hi = min(len(audio), round(contextual['end']*RATE)+240)
        key,score,start,end = locate_sound(audio[lo:hi],migration_decoder('aleut-only'),ALEUT_ENDINGS)
        if (key not in allowed_aleut or score < .25 or end-start < .24*RATE
                or abs((lo+end)/RATE-contextual['end']) > .12):
            raise ValueError('Unclear final t in Eskimo-Aleut: '+ALEUT_ENDINGS[key])
        contextual.update(isolated_phones=ALEUT_ENDINGS[key],isolated_confidence=round(score,3))
    return evidence


MIGRATION_EXCEPTION = ('except', 'for', 'na', 'dene', 'and', 'eskimo', 'aleut')


def confirmed_aleut_ending(item, expected):
    if tuple(expected) != MIGRATION_EXCEPTION:
        return False
    names = item.get('migration_names') or {}
    na = names.get('na', {})
    aleut = names.get('aleut', {})
    accepted = {'AH L UW T','AE L IY UW T','AE L Y UW T'}
    return (na.get('phones') in ('N AA D EY N IY', 'N AA D EY N EY') and na.get('confidence', 0) >= .25
            and aleut.get('phones') in accepted and aleut.get('isolated_phones') in accepted
            and aleut.get('confidence', 0) >= .25 and aleut.get('isolated_confidence', 0) >= .25
            and round(aleut.get('end', 0) - aleut.get('start', 0), 3) >= .24)


def rechecked_aleut_join(digest, printed, issue):
    left = 'except for Na-Dene and Eskimo-Aleut —'
    right = 'a view that gives credence to the idea of three main migrations.'
    recorded = {left: '04092e6061402cac0e7bc348130d1e4de0a45ab4ad4e915beec9a0b59f64d47e',
                right: '56b973c156c6abf0f62dd3c9dbeb39120f68e8d1b65ff468bbef2b7ba186ac80'}
    return (digest == recorded.get(printed) and issue.startswith('Sentence 28, phrase 5, ')
            and issue.endswith(f": An unconfirmed word borders the pause: {left!r} / {right!r}"))


def pause_after_migration_names(expected, left, right, start, evidence):
    split = expected.index('aleut')+1
    return (start/RATE >= evidence['aleut']['end']-.01 and right == expected[split:]
            and migration_context(tuple(expected[:split])).fullmatch(' '.join(left)) is not None)


def pause_before_ancestral_groups(expected, left, right, end, evidence):
    # The same complete Aleut has already been measured near the end of
    # this waveform. The earlier pause is between Asia and of. Check every
    # other word on the two independent pieces across that earlier pause.
    if expected[-4:] != ['modern','eskimo','and','aleut'] or 'asia' not in expected:
        return False
    split = expected.index('asia')+1
    return (expected[split:split+2] == ['of','groups'] and left == expected[:split]
            and end/RATE < evidence['aleut']['start']-.20
            and migration_context(tuple(expected[split:])).fullmatch(' '.join(right)) is not None)


@lru_cache(maxsize=5)
def decoder(context):
    if context == 'hunters':
        return grammar_decoder(NA_DENE, {'brought':'B R AO T', 'hunters':'HH AH N T ER Z'},
                               'brought {term} hunters')
    if context == 'aleut-name':
        return grammar_decoder(ALASKAN, {}, '{term}')
    if context == 'mass':
        return grammar_decoder(ALASKAN, {'mass':'M AE S','land':'L AE N D'}, '[land] [mass] {term}')
    if context == 'as':
        return grammar_decoder(JAPANESE, {'as':'AE Z','uz':'AH Z','part':'P AA R T'}, '{term} [as | uz] [part]')
    return grammar_decoder(JAPANESE, {'also':'AO L S OW','decides':'D IH S AY D Z'}, '{term} [also] [decides]')


MOUNTAINS = 'the vosges in eastern france and the harz mountains in germany'.split()
MOUNTAIN_SOUNDS = {
    'vosges': (
        {'vozh':'V OW ZH','back':'V AO ZH','vosh':'V OW SH','vawsh':'V AO SH','vos':'V OW S',
         'voz':'V OW Z','vo':'V OW','vouch':'V AW CH','voches':'V OW CH IH Z','vauches':'V AO CH IH Z',
         'vouchers':'V AW CH ER Z','vojes':'V OW JH IH Z','voshes':'V OW SH IH Z','vazhes':'V AO ZH IH Z'},
        {'the':'DH AH','thee':'DH IY','in':'IH N'}, '[the | thee] {term} [in]', 'V OW ZH'),
    'harz': (
        {'harts':'HH AA R T S','nonrhotic':'HH AA T S','hars':'HH AA R S','hahs':'HH AA S',
         'harsh':'HH AA R SH','harz':'HH AA R Z','hurts':'HH ER T S','hardz':'HH AA R D Z',
         'har':'HH AA R','hart':'HH AA R T','arts':'AA R T S','hash':'HH AE SH'},
        {'the':'DH AH','thee':'DH IY','mountains':'M AW N T AH N Z','mountns':'M AW N AH N Z'},
        '[the | thee] {term} [mountains | mountns]', 'HH AA R T S'),
}


@lru_cache(maxsize=4)
def mountain_decoder(name, context):
    forms, neighbours, grammar, _ = MOUNTAIN_SOUNDS[name]
    return grammar_decoder(forms, neighbours if context else {}, grammar if context else '{term}')


def verify_mountains(audio, first, second):
    timed = timed_words(audio)
    secondary = words(second)
    # In these takes Whisper joins "Vosges in" into a single word. The other
    # full reading and timed alignment must still contain the preposition.
    joined = (len(secondary) == 10 and secondary[0] == 'the'
              and secondary[1] in {'volusian', 'vosian', 'vojian'})
    if joined:
        secondary = [*secondary[:2], 'in', *secondary[2:]]
    for tokens in (words(first), secondary, [w for w,_ in timed]):
        if (len(tokens) != len(MOUNTAINS) or tokens[0] != 'the'
                or tokens[2:7] != MOUNTAINS[2:7] or tokens[8:] != MOUNTAINS[8:]):
            raise ValueError('The words surrounding the Vosges or the Harz differ from the page')
    result = {}
    gaps = interior_gaps(audio)
    for i in (1, 7):
        name = MOUNTAINS[i]
        forms, _, _, wanted = MOUNTAIN_SOUNDS[name]
        readings = []
        for context, begin, end in ((True,timed[i-1][1]-640,timed[i+2][1]),
                                    (False,timed[i][1]-640,timed[i+1][1]+320)):
            begin = max(0,begin)
            key, score, left, right = locate_sound(audio[begin:end],mountain_decoder(name,context),forms)
            if (forms[key] != wanted or score < .15 or right-left < .17*RATE
                    or any(begin+left < (a+b)/2 < begin+right for a,b in gaps)):
                raise ValueError(f'The printed mountain name {name} is unclear: {forms[key]}')
            readings.append(dict(phones=forms[key], confidence=round(score,3),
                                 start=(left+begin)/RATE, end=(right+begin)/RATE))
        result[name] = readings
    if joined:
        # Use the independently located end of the mountain name, not the
        # word timestamp of "in", which can already cut into its vowel.
        end_of_name = round(result['vosges'][0]['end'] * RATE)
        end_of_france = timed[5][1] - round(.02 * RATE)
        for offset in (-.04, 0, .04):
            excerpt = audio[max(0, end_of_name + round(offset * RATE)):end_of_france]
            heard = [isolated(excerpt), independent(excerpt)]
            if all(words(text) == ['in', 'eastern', 'france'] for text in heard):
                result['in_eastern_france'] = dict(heard=heard, start=max(0, end_of_name/RATE + offset),
                                                   end=end_of_france/RATE)
                break
        else:
            raise ValueError('Cannot hear the complete preposition in “Vosges in eastern France”')
    return result


def pause_after_france(audio, start, end, left, right, names):
    if not (max(window['end'] for window in names['vosges']) < start/RATE
            and end/RATE < min(window['start'] for window in names['harz'])):
        return False
    if not (len(left) == 5 and left[0] == 'the' and left[1] in {'vosges', 'voj'}
            and left[2:] == ['in', 'eastern', 'france']
            and len(right) == 6 and right[:2] == ['and', 'the']
            and right[2] in {'harz', 'hartz', 'harts', 'hearts'}
            and right[3:] == ['mountains', 'in', 'germany']):
        return False
    from aiden_indus_names import decode
    before = decode(audio[:start])[-5:]
    after = decode(audio[end:])[:4]
    if ([p for p, _ in before] != ['f', 'ɹ', 'æ', 'n', 's']
            or [p for p, _ in after] not in (['æ', 'n', 'd', 'ð'], ['ə', 'n', 'd', 'ð'])):
        return False
    names['pause_after_france'] = dict(start=start/RATE, end=end/RATE, left=before, right=after)
    return True


def verify_na_dene(audio, first, second):
    for transcript in (first, second):
        heard = words(transcript)
        if not (3 <= len(heard) <= 5 and heard[0] == 'brought' and heard[-1] == 'hunters'):
            raise ValueError('The words around Na-Dene differ from the passage')
    key, confidence, begin, end = locate_sound(audio, decoder('hunters'), NA_DENE)
    if (key not in ('na-day-nee', 'na-day-nay') or confidence < .30
            or end-begin < .30*RATE or any(begin < (a+b)/2 < end for a,b in interior_gaps(audio))):
        raise ValueError(f'Incomplete three-syllable reading of Na-Dene: {NA_DENE[key]}')
    return dict(name='Na-Dene', phones=NA_DENE[key], confidence=round(confidence,3),
                start=round(begin/RATE,3), end=round(end/RATE,3))


def verify(audio, expected, first, second):
    japan = expected[0]=='monbusho'
    index = 0 if japan else len(expected)-1
    alaska = expected[-4:] == ['this','land','mass','aleyska']
    def printed_context(hypothesis):
        if alaska:
            return [w for token in hypothesis for w in (('land','mass') if token=='landmass' else (token,))]
        return hypothesis
    def unchanged_context(hypothesis):
        count = len(hypothesis) - len(expected) + 1
        return (1 <= count <= 3 and hypothesis[:index] == expected[:index]
                and hypothesis[index+count:] == expected[index+1:])
    heard = [printed_context(words(first)),printed_context(words(second))]
    surrounding = expected[:index]+expected[index+1:]
    # A recognizer may omit a non-English name. One must retain the name, both
    # must retain every surrounding word, and the acoustic tests must find it.
    if (not any(unchanged_context(tokens) for tokens in heard)
            or any(tokens != surrounding and not unchanged_context(tokens) for tokens in heard)):
        raise ValueError(f'The words surrounding {expected[index]} differ from the source')
    timed = timed_words(audio)
    if not unchanged_context(printed_context([w for w,t in timed])):
        raise ValueError(f'Cannot locate {expected[index]} in the recording')
    timed_index = index - int(alaska and any(w == 'landmass' for w, _ in timed))
    if japan:
        context = expected[1]
        count = len(timed) - len(expected) + 1
        if context not in ('as','also'):
            raise ValueError('Unrecognised Monbusho context')
        lo, hi = 0, min(len(audio),timed[count+1][1]+round(.30*RATE))
        forms, permitted = JAPANESE, JAPANESE_OK
    else:
        context = 'mass'
        lo, hi = max(0,timed[timed_index-1][1] - round(.0625*RATE)), len(audio)
        forms, permitted = ALASKAN, ALASKAN_OK
    key, confidence, begin, finish = locate_sound(audio[lo:hi], decoder(context), forms)
    begin, finish = lo+begin, lo+finish
    if not japan:
        # The context decoder can supply a missing stressed vowel after "mass",
        # or stop early after "yes". Check the name separately up to its actual end.
        isolated_start = max(0, timed[timed_index][1] - round(.14*RATE))
        isolated_key, isolated_score, start, end = locate_sound(audio[isolated_start:], decoder('aleut-name'), forms)
        if isolated_key not in permitted or isolated_score < .20:
            raise ValueError(f'Incomplete isolated pronunciation of Aleyska: {forms[isolated_key]}')
        if key == 'without-ka' and isolated_start + end - finish >= .12*RATE:
            key, confidence = isolated_key, isolated_score
            begin, finish = isolated_start + start, isolated_start + end
    if (key not in permitted or confidence < .15 or finish-begin < .40*RATE
            or any(begin < (a+b)/2 < finish for a,b in interior_gaps(audio))):
        raise ValueError(f'Incomplete or incorrect pronunciation of {expected[index]}: {forms[key]}')
    result = dict(name=expected[index], phones=forms[key], confidence=round(confidence,3),
                  start=round(begin/RATE,3), end=round(finish/RATE,3))
    if not japan:
        result['isolated_name'] = dict(phones=forms[isolated_key], confidence=round(isolated_score,3),
                                       start=round((isolated_start+start)/RATE,3),
                                       end=round((isolated_start+end)/RATE,3))
    return result
