"""Verify the syllables of disputed names and terms in their printed context."""
from functools import lru_cache
import re

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms
from aiden_diels import FORMS as DIELS, NAMES as DIELS_SPELLINGS
from aiden_word_review import MEASURED_NAMES, same_words


# Each alternative changes an audible part of a name. Keep the alternatives in
# the decoder even where the two free transcriptions agree on a familiar spelling.
FOSSIL = {
    'full':'P IH TH IH K AE N TH R OW P AH S', 'schwa':'P IH TH AH K AE N TH R OW P AH S',
    'stop':'P IH TH IH K AE N T TH R OW P AH S', 'schwa-stop':'P IH TH AH K AE N T TH R OW P AH S',
    'long':'P IH TH IY K AE N TH R OW P AH S', 'reduced':'P IH TH IH K AE N TH R AH P AH S',
    'lost-th':'P IH TH AH K AE N T R OW P AH S', 'lost-first-th':'P IH T AH K AE N TH R OW P AH S',
    'short':'K AE N TH R OW P AH S', 'lost-ending':'P IH TH IH K AE N TH R OW',
    'anthropus':'AE N TH R OW P AH S', 'lost-s':'P IH TH IH K AE N TH R OW P AH',
    'pie':'P AY TH AH K AE N TH R OW P AH S', 'through':'P IH TH AH K AE N TH R UW P AH S',
}
ISLAND = {
    'english':'IH Z AH B EH L AH', 'unvoiced':'IH S AH B EH L AH', 'long':'IY Z AH B EH L AH',
    'spanish':'IY S AA B EH L AH', 'spanish-reduced':'IY S AH B EH L AH',
    'isabelle':'IH Z AH B EH L', 'bella':'B EH L AH', 'island':'AY L AH N D',
    'isabeela':'IH Z AH B IY L AH', 'izbel':'IH Z B EH L', 'isabel':'IY S AA B EH L',
    'lost-onset':'Z AH B EH L AH', 'lost-b':'IH Z AA L AH',
}
CLEMMONS = {
    'full':'K L EH M AH N Z IH Z', 'full-alt':'K L EH M IH N Z IH Z', 'schwa':'K L EH M AH N Z AH Z',
    'plain':'K L EH M AH N Z', 'alt-plain':'K L EH M IH N Z', 'lost-s':'K L EH M AH N',
    'unvoiced':'K L EH M AH N S', 'short':'K L EH M Z', 'lost-k':'L EH M AH N Z IH Z',
    'extra':'K L EH M AH N S AH N Z',
}
DOLLO = {
    'dollos':'D AA L OW Z', 'rounded':'D AO L OW Z', 'bare':'D AA L OW', 'bare-rounded':'D AO L OW',
    'doblo':'D AA B L OW Z', 'dole':'D OW L Z', 'dollars':'D AA L ER Z', 'dah-loss':'D AA L AO S',
    'dala':'D AA L AH Z', 'dallas':'D AE L AH S', 'dallow':'D AE L OW Z', 'doy':'D OY L OW Z',
    'tolo':'T OW L OW Z', 'tonlo':'T AA N L OW Z', 'donlo':'D AA N L OW Z', 'talo':'T AA L OW Z',
    'dullo':'D AH L OW Z', 'donlows':'D OW N L OW Z',
}
GHARIB = {
    'full':'G AH R IY B', 'ae':'G AE R IY B', 'eh':'G EH R IY B', 'short-i':'G AH R IH B',
    'lost-onset':'AH R IY B', 'unvoiced-g':'K AH R IY B', 'lost-b':'G AH R IY',
    'unvoiced-b':'G AH R IY P', 'lost-first-syllable':'R IY B', 'cluster':'G R IY B',
    'lost-ree':'G AH B', 'garban':'G AA R B AH N', 'grab':'G R AE B',
}
EXISTENT = forms(('IH G Z','EH G Z','IH K S','EH K S','G Z'),
                 ('IH S T','IH S','EH S T'), ('AH N T','N T','AH N','IH N','IH NG','AH N S',''))
HAULIERS = forms(('HH',''), ('AO','AA','AE','AH'), ('L IY ER','L Y ER','L IY AH','L IH ER','L ER','L Y','L IY'), ('Z','S',''))
TOELESS = forms(('T','D',''), ('OW','AO','UW','AA'),
                ('L AH S','L IH S','L IH Z','L S','L IH','L AY S','L AH','L IY S','D L AH S',''))
AUTOGANZFELD = forms(('AO T OW','AA T OW','AO T AH','AO T','OW T OW','AE T OW',''),
                     ('G AE N Z','G AA N Z','G AE N S','G AA N S','G AE N T S','G AA N T S','G EY N Z','JH EH N Z','G AE N',''),
                     ('F EH L D','F EH L T','F IY L D','F EH L','F EH D',''))
AUTOGANZFELD = {label: sound for label, sound in AUTOGANZFELD.items() if sound}
CINEMA_PHRASE = ('the','lumiere','brothers','opened','their','cinematographe')
PETOSKEY_PHRASE = ('born','in','nineteen','sixteen','in','petoskey','michigan')
HANSHIN_PHRASE = tuple('the disastrous hanshin earthquake in nineteen ninety five killed six thousand four hundred people'.split())
# Compare the dictionary's American reading and the Japanese はんしん with altered vowels,
# missing consonants and an affricate in place of the medial fricative.
hanshin_phones = forms(('HH',''), ('AE','AA','EH','AH'), ('N','NG',''), ('SH','S','CH','ZH'),
                      ('IH','IY','AH'), ('N','NG',''))
HANSHIN = {'v'+str(i): value for i,value in enumerate(sorted(set(hanshin_phones.values())))}
EPRI_PHRASE = ('epri','based','in','california')
EPRI_FUNDING = tuple('epri which is funded by power companies'.split())
EPRI_BACKED = tuple('which is backed by epri'.split())
EPRI_OTHER = {
    EPRI_FUNDING: 'which',
    tuple('manager of lightning projects at epri'.split()): 'at',
    EPRI_BACKED: 'by',
    tuple('but they have not yet come up with the five million dollars that epri says will be needed to develop a commercial system'.split()): 'says',
}
MAKETE_PHRASE = tuple('the makete integrated rural transport project'.split())
_makete = forms(('M AA','M AH','M AE','M EH','M OW','M',''),
                ('K EH','K EY','K AA','K AE','K IY','G EH','HH EH','K',''),
                ('T EH','T EY','T IY','D EH','D EY','D IY','T AH','T',''))
MAKETE = {f'f{i}': sound for i,sound in enumerate(sorted(set(_makete.values()) - {''}))}
AMERIND_PHRASE = tuple('argued that all native american languages belong to a single amerind family'.split())
ATHOLL_PHRASE = ('says', 'atholl', 'anderson')
# Cambridge gives /ˈæθ.əl/. Contrast the two syllables with Ethel, an /f/
# or /d/ in place of /θ/, and the missing or altered ending.
ATHOLL = {f'q{i}': phones for i, phones in enumerate((
    'AE TH AH L', 'AE TH AO L', 'AE TH AA L', 'AE TH L', 'EH TH AH L', 'AH TH AH L',
    'EH TH EH L', 'AE D AH L', 'AE T AH L', 'AE S AH L', 'AE F AH L', 'AE TH',
    'AE L', 'AE DH AH L', 'AO TH AH L', 'EH TH AO L', 'AE TH ER', 'AE TH AH',
    'AO TH AO L', 'AE TH AH L D', 'AE TH AH N',
))}
# Collins and American Heritage give a short i and a final /nd/.
AMERIND = {'v'+str(i): phones for i, phones in enumerate(sorted((
    'AE M ER IH N D', 'AE M AH R IH N D', 'AE M ER EH N D', 'AE M ER AH N D',
    'AE M ER IH N', 'AE M ER IH NG', 'AE M ER AE N TH', 'AE M ER AE N T',
    'AE M AH R AE N TH', 'AE M ER AE N D', 'AE M ER IY N', 'AE M ER IY N D',
    'AE M ER IH N T', 'AE M ER AE N', 'AE M ER IH T', 'AE M EH R IH N D',
    'AH M EH R IH N D', 'AE M ER AO N D', 'AE M ER AH N TH',
)))}
SYNOTT_PHRASE = ('a','survey','conducted','by','anthony','synott')
# The paper prints Synott. Concordia spells the scholar's name Synnott.
# CMUdict transcribes Synnott and Sinnott as S IH1 N AH0 T.
SYNOTT = forms(('S','SH',''), ('IH','EH','IY','AE'), ('N','M',''),
               ('AH T','IH T','AA T','AO T','AH D','IH D','AA D','AH',''))
EPRI = forms(('AE','EH','IH','IY','AH','EY',''), ('P R','P','R','B R','V R','P L'), ('IY','AY','IH',''))
EPRI.update(initials='IY P IY AA R AY', every='EH V ER IY')
# The narrator can insert a third syllable or a t in the middle of the name.
EPRI.update({f'inserted-{i}': 'AE ' + phones + ' IY' for i, phones in enumerate(
    ('P T ER', 'P T R', 'P T AH R', 'P AH R', 'P IH R', 'P EH R', 'P ER'))})
PETOSKEY = forms(('P AH','P IH','P IY','P AE','P EH','P','B AH','AH'),
                 ('T AA','T AO','T OW','T AE','T AH','D AA','AA'),
                 ('S K IY','S K IH','S IY','S K','K IY','S T IY','Z K IY','S K AY'))
ANDREI_PHRASE = ('yet','the','russian','director','andrei','tarkovsky')
ANDREI = forms(('AE N','AH N','AA N','AO N','AE M','EH N','AE',''),
               ('D R','D','R'), ('EY','IY','UW','IH','AY','EH','AE'))
DIELS_DESCRIPTION = tuple('diels is trying to cut down the size and says that a laser around the size of a small table is in the offing'.split())
DIELS_UNIVERSITY = tuple('points out jean claude diels of the university of new mexico'.split())
LASER_FULL_PHRASES = {EPRI_PHRASE, EPRI_FUNDING, EPRI_BACKED, DIELS_UNIVERSITY}
DIELS_PHRASES = {('diels','is','leading','a','project'), ('says','diels'), DIELS_DESCRIPTION, DIELS_UNIVERSITY}
COLLECTOR_PHRASE = ('an','archtophilist','collects','teddy','bears')
# The paper spells the name archtophilist. Collins transcribes the same term
# as arctophilist, /ɑːkˈtɒfɪlɪst/. Test the stop, medial f and complete -list.
COLLECTOR = forms(('AA R K','AA K','AA R CH','AA CH','AA R','AA R T CH'),
                  ('T AA F','T AO F','T OW F','T UH F','T AH F','T AA P','T AA','T AA B'),
                  ('IH L IH S T','AH L IH S T','IH L AH S T','AH L AH S T',
                   'AH L IH S','IH L IH S','IH S T','AY L IH S T','IH L IY S T'))
CINEMA_READINGS = forms(('S IH N AH','S IH N IH'), ('M AE T AH','M AE D AH'), ('G R AE F','G R AA F'))
# Compete the English forms heard in the dictionaries against changes to the
# initial syllables, stressed vowel and final consonants, and against related words.
CINEMA = {
    **CINEMA_READINGS,
    'long-i':'S IH N IY M AE T AH G R AE F', 'lost-vowel':'S IH N M AE T AH G R AE F',
    'sine':'S AY N AH M AE T AH G R AE F', 'sen':'S EH N AH M AE T AH G R AE F',
    'sh':'SH IH N AH M AE T AH G R AE F', 'no-s':'IH N AH M AE T AH G R AE F',
    'weak-first':'S AH N AH M AE T AH G R AE F',
    'maht':'S IH N AH M AA T AH G R AE F', 'maht-uk':'S IH N AH M AA T AH G R AA F',
    'mayt':'S IH N AH M EY T AH G R AE F', 'weak-stress':'S IH N AH M AH T AH G R AE F',
    'missing-t':'S IH N AH M AE AH G R AE F', 'short-middle':'S IH N AH M AE T G R AE F',
    'no-middle':'S IH N AH G R AE F', 'weak-final':'S IH N AH M AE T AH G R AH F',
    'no-f':'S IH N AH M AE T AH G R AE', 'no-f-uk':'S IH N AH M AE T AH G R AA',
    'no-g':'S IH N AH M AE T AH R AE F', 'grayf':'S IH N AH M AE T AH G R EY F',
    'grass':'S IH N AH M AE T AH G R AE S', 'cinema':'S IH N AH M AH',
    'short':'S IH N AH M AE T AH', 'grapher':'S IH N AH M AE T AH G R AE F ER',
    'graphy':'S IH N AH M AE T AH G R AE F IY', 'graphic':'S IH N AH M AE T AH G R AE F IH K',
}

EPRI.update({'spelt-ap-ree': 'EY P IY R IY', 'spelt-e-p-ree': 'IY P IY R IY'})
EPRI.update(atpre='AE T P R IY', ipray='AY P R EY', apray='AH P R EY', epry='EH P R AY')
# WHYY's Iberian Margin expedition report names the Cambridge researcher twice.
# Retain the actual competing readings from the Aiden sources, including a lost h.
HODELL_PHRASES = {('hodell','adds'), tuple('now research published by doctor yama dixit and professor david hodell'.split())}
EFATE_PHRASE = tuple('but efate expands the volume of data available to researchers dramatically'.split())
EFATE_INTRO = tuple(('an important archaeological discovery on the island of efate in the pacific '
                    'archipelago of vanuatu has revealed traces of an ancient seafaring people').split())
EFATE_CHECKS = {(2, 1): EFATE_INTRO, (10, 2): EFATE_PHRASE}
EFATE_VERSION = 'efate-two-occurrences-v5'
# Merriam-Webster's US island entry has three syllables. The recorded takes also
# include an inserted L, a dental fricative in place of F, and a final D IY.
EFATE = {f'v{i}': sound for i, sound in enumerate((
    'EY F AA T EY', 'EH F AA T EY', 'IH F AA T EY', 'EY F AH T EY', 'IY F EY T',
    'IH F EY T', 'IY F EY D', 'EH F EY T', 'EY F EY T', 'EH F AA T', 'F AA T EY',
    'EY F AA EY', 'EY F AA T IY', 'EY F EY', 'AY F AA T EY', 'EY F IH F T IY',
    'EY F EY S T IY', 'EY F EY D', 'EY F T EY', 'IY F AA T EY', 'AE F AA T EY',
    'AH F AA T EY', 'AA F AA T EY', 'AY F EY T', 'AH F EY T', 'IY P R EY T EY',
    'AY F IY AE SH T EY', 'EY F AA L T EY', 'EY TH AA T EY', 'EY F AE D IY',
    'EY F AA R T EY', 'EY F AE HH EY'))}
HODELL = {f'v{i}': sound for i, sound in enumerate((
    'HH OW D AH L', 'HH OW D EH L', 'HH OW D IH L', 'HH AA D AH L', 'HH AH D EH L',
    'HH AA D EH L', 'HH AO D EH L', 'HH AW D AH L', 'HH AO D AH L', 'HH AH D AH L',
    'OW D AH L', 'OW D EH L', 'AA D AH L', 'AH D EH L', 'HH OW T EH L', 'HH OW T AH L',
    'HH OW D', 'HH OW D EY', 'HH OW AH L', 'HH OW D AH', 'HH AH T EH L', 'P OW D AH L',
    'K OW D EH L', 'HH AH D L', 'HH OW D L', 'HH AA D L', 'AA D EH L', 'UH D EH L'))}
CONTEXT = {
    'makete': (MAKETE, {'the':'DH AH','thee':'DH IY','integrated':'IH N T AH G R EY T IH D',
                        'integ':'IH N T IH G R EY T IH D','flap':'IH N AH G R EY T IH D'},
               '(the | thee) {term} (integrated | integ | flap)',
               {k for k,v in MAKETE.items() if v in ('M AA K EH T EH','M AA K EH T EY')}, .35),
    'efate': (EFATE, {'but':'B AH T', 'expand':'IH K S P AE N D Z',
                      'expand2':'EH K S P AE N D Z', 'the':'DH AH', 'thee':'DH IY'},
              '[but] {term} (expand | expand2) [the | thee]', {'v0'}, .33),
    'hodell': (HODELL, {'adds':'AE D Z','add':'AE D','at':'AE T','ates':'EY T S'},
               '{term} (adds | add | at | ates)',
               {key for key, sound in HODELL.items() if sound == 'HH AH D EH L'}, .25),
    'atholl': (ATHOLL, {'says':'S EH Z','sez':'S EH S','saze':'S EY Z',
                       'anderson':'AE N D ER S AH N','andersen':'AE N ER S AH N'},
               '[says | sez | saze] {term} [anderson | andersen]', {'q0'}, .18),
    'amerind': (AMERIND, {'single':'S IH NG G AH L','family':'F AE M AH L IY','famly':'F AE M L IY'},
                '[single] {term} [family | famly]',
                {key for key, sound in AMERIND.items() if sound in ('AE M ER IH N D','AE M AH R IH N D')}, .28),
    'hanshin': (HANSHIN, {'left':'D IH Z AE S T R AH S','next':'ER TH K W EY K','the':'DH AH'},
                '[the] [left] {term} [next]',
                {key for key,v in HANSHIN.items() if v in ('HH AE N SH IH N','HH AA N SH IY N')}, .37),
    'synott': (SYNOTT, {'anthony':'AE N TH AH N IY'}, '[anthony] {term}',
               {key for key,sound in SYNOTT.items() if sound == 'S IH N AH T'}, .18),
    # The institute's own speakers use two connected syllables in EPRI Current.
    'epri': (EPRI, {'based':'B EY S T','in':'IH N'}, '{term} [based] [in]',
             {key for key,sound in EPRI.items() if sound == 'AE P R IY'}, .27),
    'diels': (DIELS, {'says':'S EH Z','is':'IH Z','leading':'L IY D IH NG'},
              '[says] {term} [is] [leading]', {'name'}, .19),
    'archtophilist': (COLLECTOR, {'an':'AE N','weak':'AH N','collects':'K AH L EH K T S'},
                     '[an | weak] {term} [collects]',
                     {key for key,sound in COLLECTOR.items()
                      if sound in ('AA R K T AA F IH L IH S T','AA R K T AO F IH L IH S T')}, .62),
    'andrei': (ANDREI, {'director':'D ER EH K T ER','direct':'D AY R EH K T ER',
                        'surname':'T AA R K AA F S K IY','surname2':'T AA R K AO F S K IY',
                        'surname3':'T AA R K AA V S K IY'},
               '[director | direct] {term} [surname | surname2 | surname3]',
               {key for key, sound in ANDREI.items() if sound in ('AE N D R EY','AA N D R EY','AH N D R EY')}, .25),
    # The Michigan Braille and Talking Book Library gives pə-TOS-kē.
    'petoskey': (PETOSKEY, {'in':'IH N','michigan':'M IH SH IH G AH N'}, '[in] {term} [michigan]',
                 {key for key, sound in PETOSKEY.items() if sound in ('P AH T AA S K IY','P AH T AO S K IY')}, .34),
    'cinematographe': (CINEMA, {'their':'DH EH R'}, '[their] {term}',
                       set(CINEMA_READINGS), .57),
    'pithecanthropus': (FOSSIL, {'erectus':'IH R EH K T AH S','is':'IH Z'}, '{term} [erectus] [is]',
                        {'full','schwa','stop','schwa-stop','reduced'}, .5),
    'isabela': (ISLAND, {}, '{term}', {'english','unvoiced','long','spanish','spanish-reduced'}, .33),
    'clemmonss': (CLEMMONS, {'sparked':'S P AA R K T','interest':'IH N T R AH S T',
                             'put':'P UH T','unlikely':'AH N L AY K L IY'},
                  '[sparked | put] {term} [interest | unlikely]', {'full','full-alt','schwa'}, .38),
    'dollos': (DOLLO, {'as':'AE Z','if':'IH F','law':'L AO'}, '[as | if] {term} [law]',
               {'dollos','rounded'}, .24),
    'gharib': (GHARIB, {'and':'AE N D','shortand':'AH N','graff':'G R AE F','set':'S EH T'},
               '{term} [and | shortand] [graff] [set]', {'full','ae','eh'}, .25),
    'existent': (EXISTENT, {'the':'DH AH','thee':'DH IY','organisms':'AO R G AH N IH Z AH M Z'},
                 '[the | thee] {term} [organisms]',
                 {key for key,sound in EXISTENT.items() if sound in
                  {'IH G Z IH S T AH N T','EH G Z IH S T AH N T','IH G Z IH S T N T','EH G Z IH S T N T'}}, .30),
    'hauliers': (HAULIERS, {'road':'R OW D','and':'AE N D','weakand':'AH N D'},
                 '[road] {term} [and | weakand]',
                 {key for key, sound in HAULIERS.items() if sound.startswith(('HH AA L','HH AO L'))
                  and sound.endswith(('L IY ER Z','L Y ER Z','L IY AH Z'))}, .28),
    'toeless': (TOELESS, {'from':'F R AH M','ancestors':'AE N S EH S T ER Z'},
                '[from] {term} [ancestors]',
                {key for key,sound in TOELESS.items() if sound in {'T OW L AH S','T OW L IH S'}}, .24),
    'autoganzfeld': (AUTOGANZFELD, {'to':'T UW','weakto':'T AH','of':'AH V','in':'IH N','tests':'T EH S T S','trials':'T R AY AH L Z'},
                     '[to | weakto | of | in] {term} [tests | trials]',
                     {key for key,sound in AUTOGANZFELD.items()
                      if sound.startswith(('AO T OW G','AA T OW G')) and sound.endswith(('F EH L D','F EH L T'))
                      and any(mid in sound for mid in ('G AE N Z F','G AA N Z F','G AE N S F','G AA N S F','G AE N T S F','G AA N T S F'))}, .56),
}


def target(tokens):
    from aiden_numeration import CITATION, COUNTING, PHRASE as NUMERALS
    if tuple(tokens) == NUMERALS:
        return 'numeration_reading'
    if tuple(tokens) == COUNTING:
        return 'counting_reading'
    if tuple(tokens) == CITATION:
        return 'hund_teontig'
    from aiden_tourism_names import AUTHORS
    if tuple(tokens) == AUTHORS:
        return 'tourism_authors'
    from aiden_shore_kanevsky import PHRASE as GIFTED_AUTHORS
    if tuple(tokens) == GIFTED_AUTHORS:
        return 'shore_kanevsky'
    from aiden_elshout import PHRASE as ELSHOUT
    if tuple(tokens) == ELSHOUT:
        return 'elshout'
    from aiden_boekaerts import PHRASE as BOEKAERTS
    if tuple(tokens) == BOEKAERTS:
        return 'boekaerts'
    from aiden_kite_citation import AUTHOR, SITE
    if tuple(tokens) == SITE:
        return 'saqqara'
    if tuple(tokens) == AUTHOR:
        return 'wendrich'
    from aiden_ant_names import COLONY, PHRASE as ANT_CREDIT, RESEARCH as ANT_RESEARCH
    if tuple(tokens) == COLONY:
        return 'ant_species'
    if tuple(tokens) == ANT_RESEARCH:
        return 'ant_researchers'
    if tuple(tokens) == ANT_CREDIT:
        return 'hoelldobler'
    from aiden_ganzfeld import CREDIT
    if tuple(tokens) == CREDIT:
        return 'honorton'
    from aiden_toohey import PHRASE as TOOHEY_PHRASE
    if tuple(tokens) == TOOHEY_PHRASE:
        return 'toohey'
    from aiden_goetz import PHRASE as GOETZ_PHRASE
    if tuple(tokens) == GOETZ_PHRASE:
        return 'goetz'
    from aiden_wemelsfelder import PHRASE as PSYCHOLOGIST_PHRASE
    if tuple(tokens) == PSYCHOLOGIST_PHRASE:
        return 'wemelsfelder'
    from aiden_evolution_names import TARGETS
    if tuple(tokens) in TARGETS:
        return TARGETS[tuple(tokens)]
    from aiden_tidal_names import BAHAJ, CAMPBELTOWN, LYNMOUTH, SIZEWELL
    if tuple(tokens) == BAHAJ:
        return 'bahaj'
    if tuple(tokens) == CAMPBELTOWN:
        return 'campbeltown'
    if tuple(tokens) == LYNMOUTH:
        return 'lynmouth'
    if tuple(tokens) == SIZEWELL:
        return 'sizewell'
    if tuple(tokens) in EFATE_CHECKS.values():
        return 'efate'
    if tuple(tokens) in HODELL_PHRASES:
        return 'hodell'
    if tuple(tokens) == ATHOLL_PHRASE:
        return 'atholl'
    if tuple(tokens) == AMERIND_PHRASE:
        return 'amerind'
    if tuple(tokens) == HANSHIN_PHRASE:
        return 'hanshin'
    if tuple(tokens) == SYNOTT_PHRASE:
        return 'synott'
    if tuple(tokens) == MAKETE_PHRASE:
        return 'makete'
    if tuple(tokens) == EPRI_PHRASE or tuple(tokens) in EPRI_OTHER:
        return 'epri'
    if tuple(tokens) in DIELS_PHRASES:
        return 'diels'
    if tuple(tokens) == COLLECTOR_PHRASE:
        return 'archtophilist'
    if tuple(tokens) == ANDREI_PHRASE:
        return 'andrei'
    if tuple(tokens) == PETOSKEY_PHRASE:
        return 'petoskey'
    if tuple(tokens) == CINEMA_PHRASE:
        return 'cinematographe'
    if tokens[:2] == ['pithecanthropus','erectus']:
        return 'pithecanthropus'
    if 'isabela' in tokens:
        return 'isabela'
    if tokens[-2:] == ['clemmonss','interest'] or tokens[:5] == ['the','team','put','clemmonss','unlikely']:
        return 'clemmonss'
    if tokens[:2] == ['the','existent']:
        return 'existent'
    if tokens[-4:] == ['road','hauliers','and','railways']:
        return 'hauliers'
    if 'toeless' in tokens and tokens[:3] == ['the','toed','species']:
        return 'toeless'
    if 'autoganzfeld' in tokens:
        return 'autoganzfeld'
    if (tokens[:4] == ['gharib','and','graff','set'] or tokens[-2:] in
            (['gharib','says'], ['says','gharib'], ['gharib','realized'])):
        return 'gharib'
    if any(tokens[i:i+2] == ['dollos','law'] for i in range(len(tokens)-1)):
        return 'dollos'
    return None


def join_compound(parts):
    joined = []
    for word, time in parts:
        if (word == 'feld' and len(joined) >= 2 and joined[-2][0] in ('auto', 'otto')
                and joined[-1][0] in ('ganz', 'gans', 'gens')):
            prefix, onset = joined[-2]
            joined[-2:] = [(prefix + joined[-1][0] + word, onset)]
        elif joined and joined[-1][0] in ('auto','otto') and word in ('ganzfeld','gansfeld','gensfeld'):
            prefix, onset = joined[-1]
            joined[-1] = (prefix+word, onset)
        else:
            joined.append((word, time))
    return joined


def collector_tokens(parts):
    combined = []
    for word, onset in parts:
        if word in ('tophilist','toffilist') and combined and combined[-1][0] in ('arch','arc','ark'):
            combined[-1] = ('archtophilist', combined[-1][1])
        else:
            combined.append((word,onset))
    return combined


def compound_words(tokens):
    return [word for word,_ in join_compound((token,0) for token in tokens)]


def printed_syllables(parts, name, verbatim_reading=False):
    from aiden_english_spelling import joined_tokens
    parts = list(parts)
    if name == 'hanshin':
        return joined_tokens(parts, ('han','shin'))
    if name == 'makete':
        for i in range(len(parts)-1):
            if (parts[i][0], parts[i+1][0]) == ('maka', 'te'):
                return [*parts[:i], ('makete', parts[i][1]), *parts[i+2:]]
        return parts
    if name == 'efate':
        for i, (left, onset) in enumerate(parts[:-1]):
            right = parts[i+1][0]
            if ((left in ('a', 'if') and right in ('fate', 'fatte', 'fatay', 'faté'))
                    or (verbatim_reading and left == 'e' and right == 'fate')
                    or (left in ('afa', 'apha') and right in ('t', 'ta', 'tay'))):
                return [*parts[:i], ('efate', onset), *parts[i+2:]]
        return parts
    # These were transcriptions of real recordings. The competing phone decoder
    # below still has to confirm APP-ree twice, including its unvoiced stop.
    labels = tuple(w for w, _ in parts)
    if verbatim_reading and name == 'epri' and labels[:1] == ('eppery',):
        return [('epri', parts[0][1]), *parts[1:]]
    for i in range(len(parts)):
        for spelling in (('a','p','ree'), ('ap','ree'), ('ap','re'), ('e','pre'), ('a','pre'),
                         ('a','prae'), ('a','pri'), ('app','re'), ('app','ree')):
            if labels[i:i+len(spelling)] == spelling:
                return [*parts[:i], ('epri', parts[i][1]), *parts[i+len(spelling):]]
    return parts


def recognized_spellings(key):
    if key == 'efate_reading':
        return dict.fromkeys(('efate', 'ifadi', 'iffati', 'efati', 'afate', 'efait', 'efatay', 'ayfahtay',
                              'afeite', 'effate', 'eifate', 'aifate', 'efeite', 'efeate', 'efeathe', 'eiffate'), 'efate')
    if key == 'hodell_reading':
        return dict.fromkeys(('hodel', 'hoddal', 'hoddell'), 'hodell')
    if key == 'atholl_reading':
        return dict.fromkeys(('atholl', 'athol', 'athel'), 'atholl')
    if key == 'campbeltown_reading':
        from aiden_tidal_names import CAMP_SPELLINGS
        return dict.fromkeys(CAMP_SPELLINGS, 'campbeltown')
    if key == 'lynmouth_reading':
        from aiden_tidal_names import LYNMOUTH_SPELLINGS
        return dict.fromkeys(LYNMOUTH_SPELLINGS, 'lynmouth')
    if key == 'amerind_reading':
        return dict.fromkeys(('amerind','amarind','emmerind','amorind','amorand','amaranth','amaranred','amorund','amorin','emmerin','amarin','amaran'), 'amerind')
    if key == 'hanshin_reading':
        return dict.fromkeys(('hanshin','hansin','hanschine','hanxin'), 'hanshin')
    if key == 'synott_reading':
        return dict.fromkeys(('synnott','sinnott','sinott','sinot','sinnett','sinat'), 'synott')
    if key == 'diels_reading':
        return {word:'diels' for word in DIELS_SPELLINGS}
    if key == 'archtophilist_reading':
        return {'arctophilist':'archtophilist'}
    if key == 'andrei_reading':
        return {'andrey':'andrei','andre':'andrei'}
    if key == 'petoskey_reading':
        return {word: 'petoskey' for word in ('petosky','patoskey','pitosky','potoski','potoskey','potosky')}
    if key == 'cinematographe_reading':
        return {'cinematograph':'cinematographe'}
    return MEASURED_NAMES[key]


def confirmed_cinema_ending(item, expected):
    if tuple(expected) != CINEMA_PHRASE:
        return False
    proof = item.get('cinematographe_reading', {})
    readings = proof.get('readings', [])
    return (proof.get('name') == 'cinematographe' and len(readings) == 2
            and all(row['phones'] in CINEMA_READINGS.values() and row['confidence'] >= .16
                    and row['end'] - row['start'] >= .57 for row in readings))


def confirmed_name_at_pause(item, expected, edge):
    if item.get('tourism_authors'):
        from aiden_tourism_names import AUTHORS, confirmed_authors
        return tuple(expected) == AUTHORS and confirmed_authors(item)
    if item.get('shore_kanevsky_reading'):
        from aiden_shore_kanevsky import PHRASE, confirmed
        return tuple(expected) == PHRASE and confirmed(item)
    if edge == 0 and item.get('elshout_reading'):
        from aiden_elshout import PHRASE, confirmed
        return tuple(expected) == PHRASE and confirmed(item)
    if edge == -1 and item.get('boekaerts_reading'):
        from aiden_boekaerts import PHRASE, confirmed
        return tuple(expected) == PHRASE and confirmed(item)
    if edge == -1 and item.get('wendrich_reading'):
        from aiden_kite_citation import AUTHOR, confirmed
        return tuple(expected) == AUTHOR and confirmed(item, AUTHOR)
    if edge == -1 and expected[-3:] == ['villamil', 'on', 'isabela']:
        from aiden_villamil import PHRASE, SHA256
        proof = item.get('isabela_reading', {})
        if tuple(expected) == PHRASE and proof.get('source_sha256') == SHA256:
            return len(proof.get('connections', [])) >= 2 and len(proof.get('readings', [])) == 2
    from aiden_ant_names import RESEARCH, confirmed_research_opening
    if edge == 0 and tuple(expected) == RESEARCH:
        return confirmed_research_opening(item)
    from aiden_evolution_names import ATAVUS_LATIN, confirmed_atavus_ending
    if edge == -1 and tuple(expected) == ATAVUS_LATIN:
        return confirmed_atavus_ending(item)
    from aiden_tidal_names import BAHAJ, SIZEWELL, bahaj_surname, confirmed_sizewell
    if tuple(expected) == SIZEWELL:
        return confirmed_sizewell(item.get('sizewell_reading', {}))
    if edge == -1 and tuple(expected) == BAHAJ:
        proof = item.get('bahaj_reading', {})
        competing = proof.get('competing', {})
        return (bool(proof.get('independent_reading')) and bahaj_surname(tuple(proof.get('surname', ())))
                and competing.get('phones', '').endswith(' JH') and competing.get('confidence', 0) >= .25)
    if edge == -1 and expected == ['says', 'diels']:
        name = 'diels'
    elif edge == -1 and tuple(expected) == SYNOTT_PHRASE:
        name = 'synott'
    elif edge == 0 and tuple(expected) == EPRI_PHRASE:
        name = 'epri'
    else:
        return False
    forms, _, _, allowed, duration = CONTEXT[name]
    allowed_phones = {forms[label] for label in allowed}
    proof = item.get(name + '_reading', {})
    readings = proof.get('readings', [])
    return (proof.get('name') == name and len(readings) == 2 and
            all(row['phones'] in allowed_phones and row['confidence'] >= .16
                and row['end'] - row['start'] >= duration for row in readings))


def pause_outside_name(expected, before, after, start, end, result, audio=None):
    if result[0] == 'elshout_reading':
        from aiden_elshout import PHRASE, matches
        proof = result[1]
        # At the comma the isolated left reader heard “Else how”. Both
        # full-window measurements identify the final t in the quiet release.
        spelling = matches(before + after) or tuple(before) in {('else', 'how'), ('elsehaut',)}
        return (tuple(after) == PHRASE[1:] and spelling
                and start >= round((proof['stop'] - .03) * RATE)
                and start + round(.06 * RATE) >= max(round(row['end'] * RATE) for row in proof['readings'])
                and end <= round((proof['year_start'] + .03) * RATE))
    if result[0] == 'saqqara_reading':
        from aiden_kite_citation import SITE, matches
        return (len(before) == 10 and matches(before + after, SITE)
                and start / RATE >= max(row['end'] for row in result[1]['site']) - .02)
    key, proof = result
    if key == 'numeration_reading':
        from aiden_numeration import pause_before_hund
        return pause_before_hund(before, after, start, end, proof)
    if key == 'counting_reading':
        if before and after and before + after == expected:
            return True
        from aiden_numeration import counting_pause
        return counting_pause(audio, start, end, *proof['heard'])
    if key == 'ant_species_reading':
        from aiden_ant_names import COAST, colony_words
        return (tuple(after) == COAST and colony_words(before + after)
                and start >= max(round(row['end'] * RATE) for row in proof['readings']))
    if key == 'ant_researchers_reading':
        from aiden_ant_names import research_pause
        return research_pause(before, after, start, end, proof)
    if key == 'hoelldobler_reading':
        from aiden_ant_names import pause
        return pause(before, after, start, end, proof)
    if key == 'bahaj_reading':
        from aiden_tidal_names import GIVEN_SPELLINGS
        return (tuple(before) in GIVEN_SPELLINGS and after in (['bahaj'], ['bahaaj'])
                and any((start, end) == tuple(gap) for gap in proof.get('between_names', ())))
    if key == 'goetz_reading':
        from aiden_goetz import after_group
        return after_group(before, after, start, proof)
    if key in ('dollo_reading', 'raffs_reading', 'wagner_reading', 'bachia_reading', 'atavus_reading'):
        from aiden_evolution_names import pause
        return pause(tuple(expected), before, after, start, end, proof)
    if key == 'sizewell_reading':
        from aiden_tidal_names import B_SPELLINGS, SIZEWELL_SPELLINGS, confirmed_sizewell
        return (confirmed_sizewell(proof) and tuple(before) in SIZEWELL_SPELLINGS and
                len(after) == 1 and after[0] in B_SPELLINGS and
                start >= proof['isolated_name']['samples'][1] and end <= proof['letter_b']['onset'])
    if (tuple(expected) == EPRI_PHRASE and before == ['april'] and after == list(EPRI_PHRASE[1:])
            and audio is not None and confirmed_name_at_pause({key: proof}, expected, 0)):
        # In the released master's split readings only the first reader recovers
        # “based”. Check its “April” against the complete name before the comma.
        return (max(row['end'] for row in proof['readings'])*RATE <= start + round(.025*RATE)
                and epri_ends_before_gap(audio, start))
    index = expected.index(proof['name'])
    if proof['name'] in ('epri','hanshin','efate','makete'):
        before, after = ([w for w,_ in printed_syllables(zip(tokens,range(len(tokens))),proof['name'],
                                                        proof.get('verbatim_reading', False))]
                         for tokens in (before,after))
    if proof['name'] == 'autoganzfeld':
        before, after = compound_words(before), compound_words(after)
    if key == 'campbeltown_reading':
        from aiden_tidal_names import campbeltown_words
        before, after = campbeltown_words(before, allow_tone=True), campbeltown_words(after, allow_tone=True)
    joined = before + after
    if not before or not after or len(joined) != len(expected):
        return False
    joined[index] = recognized_spellings(key).get(joined[index], joined[index])
    if not same_words(expected, joined):
        return False
    observations = proof['readings']
    on_right = len(before) <= index
    if key == 'efate_reading' and before == ['but'] and tuple(expected) == EFATE_PHRASE:
        # The HMM can include the last quiet 10 ms before the vowel. The open
        # decoder must independently place the actual vowel after this pause.
        return (end <= round(proof['open_phones'][0][1] * RATE)
                and end <= min(round(row['start'] * RATE) for row in observations) + round(.02 * RATE))
    if on_right and end <= min(round(row['start']*RATE) for row in observations):
        return True
    if not on_right and start >= max(round(row['end']*RATE) for row in observations):
        return True
    if (audio is not None and tuple(expected) == EPRI_PHRASE and len(before) == 1
            and max(row['end'] for row in observations)*RATE <= start + round(.025*RATE)):
        return epri_ends_before_gap(audio, start)
    if proof['name'] != 'gharib' or audio is None or len(before) not in (index,index+1):
        return False
    # Low-energy bins can include a soft stop onset. Keep its end of the gap,
    # as complete_words_at_gap does, without crossing the middle of the gap.
    margin = min((end-start)//2, round(.08*RATE))
    side, printed = (audio[end-margin:], expected[index:]) if on_right else (audio[:start+margin],expected[:index+1])
    try:
        verify(side,'gharib',printed,isolated(side),independent(side))
    except ValueError:
        return False
    return True


@lru_cache(maxsize=24)
def decoder(name, context, attribution=False):
    forms, neighbours, rule, _, _ = CONTEXT[name]
    if name == 'hodell' and context and attribution:
        neighbours = {'david':'D EY V IH D','david2':'D EY V AH D'}
        rule = '(david | david2) {term}'
    if name == 'diels' and context and attribution:
        neighbours = {'claude':'K L AO D','clad':'K L AA D','of':'AH V','weak':'AH','the':'DH AH'}
        rule = '[claude | clad] {term} [of | weak] [the]'
    if name == 'gharib' and context and attribution:
        neighbours = {'says':'S EH Z','stunned':'S T AH N D','force':'F AO R S','matter':'M AE T ER',
                      'method':'M EH TH AH D','realised':'R IY AH L AY Z D'}
        rule = '[stunned | force | matter | method | says] {term} [says | realised]'
    return grammar_decoder(forms, neighbours if context else {}, rule if context else '{term}')


@lru_cache(maxsize=4)
def epri_context(neighbour):
    vocabulary = {'which':'W IH CH','is':'IH Z','at':'AE T','by':'B AY',
                  'that':'DH AE T','says':'S EH Z'}
    weak, rule = {'which': ('AH Z','{term} which [is | weak]'),
                  'at': ('AH T','[at | weak] {term}'), 'by': ('B AH','[by | weak] {term}'),
                  'says': ('DH AH T','[that | weak] {term} says')}[neighbour]
    return grammar_decoder(EPRI, dict(vocabulary, weak=weak), rule)


@lru_cache(maxsize=4)
def laser_phrase_decoders(phrase):
    # Fit the printed neighbours before measuring the name alone. In “Diels of”
    # the vowel of the preposition can otherwise be assigned to a possessive.
    from aiden_word_review import dictionary

    name = 'diels' if phrase == DIELS_UNIVERSITY else 'epri'
    sounds = DIELS if name == 'diels' else EPRI
    if phrase in (EPRI_PHRASE, EPRI_BACKED):
        sounds = dict(sounds, apray='AE P R EY', apraye='EH P R EY', aprayweak='AH P R EY',
                      reduced='AH P R EH', april='EY P R AH L', april2='EY P R IH L',
                      april3='AE P R IH L', extra_l='AE P R IY L', april4='EY P R IY L',
                      apriley='AE P R AH L')
    neighbours = {}
    rule = []
    for index, word in enumerate(phrase):
        if word == name:
            rule.append('{term}')
            continue
        pronunciations = {re.sub(r'[012]', '', phones) for phones in dictionary()[word]}
        if phrase == DIELS_UNIVERSITY and word == 'jean':
            pronunciations.update(('ZH AA N', 'ZH AH N'))
        if phrase == DIELS_UNIVERSITY and word == 'of':
            pronunciations.update(('AH', 'IH V'))
        labels = []
        for variant, phones in enumerate(sorted(pronunciations)):
            label = f'w{index}p{variant}'
            neighbours[label] = phones
            labels.append(label)
        rule.append('(' + ' | '.join(labels) + ')')
    return sounds, grammar_decoder(sounds, neighbours, ' '.join(rule)), grammar_decoder(sounds, {}, '{term}')


def epri_ends_before_gap(audio, start):
    # Check the samples strictly before the pause. A recognizer's frame can
    # extend into silence after the final vowel has audibly faded.
    import numpy as np

    if start < .30*RATE:
        return False
    tail = audio[start-160:start]
    vowel = audio[start-960:start-480]
    tail_power = np.mean(tail**2)
    if tail_power > 1e-4 or tail_power > .10*np.mean(vowel**2):
        return False
    sounds, _, model = laser_phrase_decoders(EPRI_PHRASE)
    for stop in (start, start-80):
        try:
            label, score, left, right = locate_sound(audio[:stop], model, sounds)
        except ValueError:
            return False
        if sounds[label] != 'AE P R IY' or score < .16 or right-left < .27*RATE or right >= start:
            return False
    return True


@lru_cache(maxsize=2)
def diels_is_decoder(with_context):
    # Both the possessive "Diels's" and the printed "Diels is" can contain /lzɪz/.
    # Check the two printed words together so the decoder accounts for /ɪz/ once.
    rivals = sorted({(name+' '+ending).strip() for name in DIELS.values()
                     for ending in ('IH Z','AH Z','Z','IH S','IY Z','','IH Z IH Z')})
    choices = {f'pair{i}': sound for i,sound in enumerate(rivals)}
    after = {'trying':'T R AY IH NG','to':'T AH','too':'T UW','cut':'K AH T'}
    return grammar_decoder(choices, after if with_context else {},
                           '{term} [trying] [to | too] [cut]' if with_context else '{term}'), choices


def diels_is_reading(audio, timed):
    measurements = []
    for end,with_context in ((timed[2][1]+200,False), (timed[4][1]+700,True)):
        decoder, choices = diels_is_decoder(with_context)
        label,confidence,start,stop = locate_sound(audio[:end], decoder, choices)
        if (choices[label] != 'D IY L Z IH Z' or confidence < .16 or stop-start < .35*RATE
                or any(start < (a+b)/2 < stop for a,b in interior_gaps(audio[:end]))):
            raise ValueError('Unclear or repeated sounds in Diels is: '+choices[label])
        measurements.append(dict(phones=choices[label],confidence=round(confidence,3),start=start/RATE,end=stop/RATE))
    return 'diels_reading', dict(name='diels',printed_words=['Diels','is'],readings=measurements)


def verify(audio, name, expected, first, second):
    if name == 'hund_teontig':
        from aiden_numeration import verify_citation
        return name, verify_citation(audio, first, second)
    if name == 'numeration_reading':
        from aiden_numeration import verify as check_numerals
        return name, check_numerals(audio, first, second)
    if name == 'counting_reading':
        from aiden_numeration import COUNTING
        if not all(tuple(words(line)) == COUNTING for line in (first, second)):
            raise ValueError(f'The spoken counting sequence differs: {first!r} / {second!r}')
        return name, dict(heard=[first, second])
    if name == 'tourism_authors':
        from aiden_tourism_names import verify_authors
        return name, verify_authors(audio, first, second)
    if name == 'shore_kanevsky':
        from aiden_shore_kanevsky import verify as verify_authors
        return 'shore_kanevsky_reading', verify_authors(audio, first, second)
    if name == 'elshout':
        from aiden_elshout import verify as verify_elshout
        return 'elshout_reading', verify_elshout(audio, first, second)
    if name == 'boekaerts':
        from aiden_boekaerts import verify as verify_boekaerts
        return 'boekaerts_reading', verify_boekaerts(audio, first, second)
    if name in ('wendrich', 'saqqara'):
        from aiden_kite_citation import verify as verify_citation
        try:
            return name + '_reading', verify_citation(audio, tuple(expected), first, second)
        except ValueError:
            if name != 'wendrich':
                raise
            from aiden_kite_names import verify as verify_original_attribution
            return 'kite_researchers', verify_original_attribution(audio, expected, first, second)
    if name == 'isabela':
        from aiden_villamil import PHRASE, verify_recording
        if tuple(expected) == PHRASE:
            recorded = verify_recording(audio, first, second)
            if recorded:
                return recorded
    if name == 'ant_species':
        from aiden_ant_names import verify_colony
        return verify_colony(audio, first, second, timed_words(audio))
    if name == 'ant_researchers':
        from aiden_ant_names import verify_research
        return verify_research(audio, first, second, timed_words(audio))
    if name == 'hoelldobler':
        from aiden_ant_names import verify as verify_ant_credit
        return verify_ant_credit(audio, first, second, timed_words(audio))
    if name == 'honorton':
        from aiden_ganzfeld import verify_credit
        return verify_credit(audio, first, second)
    if name == 'atavus':
        from aiden_evolution_names import atavus_reading
        return atavus_reading(audio, first, second)
    if name == 'toohey':
        from aiden_toohey import verify as verify_classicist
        return verify_classicist(audio, first, second, timed_words(audio))
    if name == 'goetz':
        from aiden_goetz import verify as verify_possessive
        return verify_possessive(audio, first, second, timed_words(audio))
    if name == 'wemelsfelder':
        from aiden_wemelsfelder import verify as verify_psychologist
        return verify_psychologist(audio, first, second, timed_words(audio))
    if name in ('dollo', 'raffs', 'wagner', 'bachia'):
        from aiden_evolution_names import verify as verify_evolution_name
        return verify_evolution_name(audio, tuple(expected), first, second, timed_words(audio))
    if name == 'bahaj':
        from aiden_tidal_names import verify_bahaj
        return verify_bahaj(audio, first, second, timed_words(audio))
    if name == 'sizewell':
        from aiden_tidal_names import verify_sizewell
        return verify_sizewell(audio, first, second, timed_words(audio))
    if name == 'campbeltown':
        from aiden_tidal_names import verify_campbeltown
        return verify_campbeltown(audio, first, second, timed_words(audio))
    if name == 'lynmouth':
        from aiden_tidal_names import verify_lynmouth
        return verify_lynmouth(audio, first, second, timed_words(audio))
    index = expected.index(name)
    key = name + '_reading'
    spellings = recognized_spellings(key)
    timed = timed_words(audio)
    readings = [words(first), words(second)]
    if name == 'toeless':
        import aiden_toeless
        if tuple(expected) == aiden_toeless.PHRASE:
            return aiden_toeless.verify(audio, first, second, timed)
    if tuple(expected) == ('hodell', 'adds'):
        from aiden_indus_names import verify_attribution
        return verify_attribution(audio, isolated(audio), second, timed)
    if name == 'existent' and not any(name in tokens for tokens in readings):
        raise ValueError('Neither independent full-phrase reading identified existent')
    if name == 'archtophilist':
        timed = collector_tokens(timed)
        readings = [[word for word,_ in collector_tokens((w,0) for w in tokens)] for tokens in readings]
    verbatim_reading = name in ('epri', 'efate') and any(tuple(tokens) == tuple(expected) for tokens in readings)
    if name in ('epri','hanshin','efate','makete'):
        # Localize a disputed spelling only when an independent reading matched the
        # whole printed phrase. Both acoustic windows still decide the pronunciation.
        timed = printed_syllables(timed,name,verbatim_reading)
        readings = [[w for w,_ in printed_syllables(zip(tokens,range(len(tokens))),name,verbatim_reading)] for tokens in readings]
    if name == 'autoganzfeld':
        timed = join_compound(timed)
        readings = [compound_words(tokens) for tokens in readings]
    from aiden_ganzfeld import RESULTS, HONORTON_SPELLINGS, honorton_readings
    surname = None
    if tuple(expected) == RESULTS:
        author = RESULTS.index('honorton')
        if not any(len(tokens) == len(expected) and tokens[author] == 'honorton' for tokens in readings):
            raise ValueError('Neither full-phrase reader identified Honorton')
        surname = honorton_readings(audio, timed, RESULTS)
    if name == 'hodell' and [w for w,_ in timed[5:7]] == ['yama','dixit']:
        # The alternate reader sometimes joins the two fully timed printed names.
        readings = [[*tokens[:5],'yama','dixit',*tokens[6:]] if tokens[5:6] == ['yamadixit'] else tokens
                    for tokens in readings]
    phrase = tuple(expected)
    if phrase == EPRI_BACKED and any(tokens[:-1] == expected[:-1] and
                                      spellings.get(tokens[-1], tokens[-1]) == name for tokens in readings):
        # The other reader can spell the final word “apray” on the encoded audio.
        # Its /eɪ/ is an explicit rival in both waveform tests below.
        spellings = dict(spellings, apray=name)
    streams = [*readings, [w for w,_ in timed]]
    verb_check = None
    if name == 'amerind' and any('belonged' in tokens for tokens in streams):
        # The final film's original take was heard as both belong and belonged.
        # Recheck the tense with the neighbouring words, independently of the rare name.
        if len(timed) != len(expected):
            raise ValueError('Unclear word boundaries around belong')
        low = max(0, timed[3][1] - round(.045*RATE))
        high = timed[index][1]
        window = audio[low:high]
        heard = [isolated(window), independent(window)]
        # The timed start of "Native" can include the preceding "all".
        if any(words(line) not in (expected[2:index], expected[3:index]) for line in heard):
            raise ValueError(f'The printed present tense of belong is unclear: {heard}')
        verb_check = dict(start_sample=low, end_sample=high, heard=heard)
    for tokens in streams:
        if surname and len(tokens) == len(expected) and tokens[author] in HONORTON_SPELLINGS:
            tokens = [*tokens[:author], 'honorton', *tokens[author+1:]]
        if verb_check and len(tokens) == len(expected) and tokens[6] == 'belonged':
            tokens = [*tokens[:6], 'belong', *tokens[7:]]
        if (len(tokens) != len(expected) or spellings.get(tokens[index],tokens[index]) != name
                or not same_words(expected, tokens[:index] + [name] + tokens[index+1:])):
            raise ValueError(f'The name or its surrounding words differ: {first!r} / {second!r}')
    if name == 'hanshin':
        from aiden_pagoda import verify_hanshin
        return verify_hanshin(audio, timed)
    if tuple(expected) == DIELS_DESCRIPTION:
        return diels_is_reading(audio,timed)
    start = max(0,timed[index][1] - round(.04*RATE))
    stop = timed[index+1][1] if index+1 < len(timed) else len(audio)
    gharib_intro = name == 'gharib' and expected[:4] == ['gharib','and','graff','set']
    university = tuple(expected) == DIELS_UNIVERSITY
    if name == 'makete':
        windows = [(0, min(len(audio), timed[index+2][1]+320), True)]
    elif name == 'efate':
        left = max(0, timed[index-1][1]-480) if tuple(expected) == EFATE_INTRO else 0
        windows = [(left,timed[index+3][1],True), (max(0,timed[index][1]-320),stop+480,False)]
    elif name == 'hodell':
        if index == 0:
            windows = [(0,len(audio),True),(0,min(len(audio),stop+300),False)]
        else:
            windows = [(max(0,timed[index-1][1]-350),len(audio),True),(start,len(audio),False)]
    elif name == 'atholl':
        windows = [(0, len(audio), True), (start, min(len(audio), stop + round(.02*RATE)), False)]
    elif name == 'amerind':
        windows = [(max(0,timed[index-1][1]-round(.06*RATE)),len(audio),True),
                   (start,min(len(audio),stop+round(.025*RATE)),False)]
    elif phrase in LASER_FULL_PHRASES:
        windows = [(0, len(audio), True)]
    elif name == 'epri' and tuple(expected) in EPRI_OTHER:
        left = max(0, timed[index-1][1]-320) if index else 0
        end_word = index+3 if index == 0 else index+2
        right = min(len(audio),timed[end_word][1]+320) if end_word < len(timed) else len(audio)
        windows = [(left,right,True), (start,stop,False)]
    elif name == 'epri':
        windows = [(0, min(len(audio),timed[index+2][1]+320),True), (0,stop,False)]
    elif name == 'diels':
        upper = len(audio) if index else min(len(audio),timed[2][1]+round(.24*RATE))
        windows = [(0,upper,True),(max(0,timed[index][1]-round(.08*RATE)),min(len(audio),stop+320),False)]
    elif name == 'archtophilist':
        windows = [(max(0,timed[index][1]-400),min(len(audio),stop+480),False),
                   (0,min(len(audio),stop+round(.4*RATE)),True)]
    elif name == 'cinematographe':
        windows = [(max(0,timed[index-1][1]-400),len(audio),True),(max(0,start-400),len(audio),False)]
    elif name == 'pithecanthropus':
        windows = [(0,timed[2][1] + round(.14*RATE),True),(0,stop,False)]
    elif name == 'isabela':
        windows = [(max(0,start-round(.04*RATE)),stop,False),(start,stop+round(.05*RATE),False)]
    elif gharib_intro:
        windows = [(0,timed[3][1]+round(.05*RATE),True),(0,stop+round(.01*RATE),False)]
    elif name in ('petoskey','andrei'):
        windows = [(max(0,timed[index-1][1]-round(.05*RATE)),len(audio),True),
                   (start,min(len(audio),stop+round(.04*RATE)),False)]
    elif name in ('autoganzfeld','existent','toeless','hauliers'):
        lead = max(0,timed[index-1][1]-round(.04*RATE)) if index else 0
        tail = timed[index+2][1] if index+2 < len(timed) else len(audio)
        windows = [(lead,tail,True),(max(0,start-round(.02*RATE)),min(len(audio),stop+round(.02*RATE)),False)]
    else:
        lead = max(0,timed[index-1][1]-round(.08*RATE)) if index else 0
        tail = timed[index+2][1] if index+2 < len(timed) else len(audio)
        windows = [(lead,tail,True),(start,stop,False)]
    forms, _, _, permitted, min_seconds = CONTEXT[name]
    if phrase in LASER_FULL_PHRASES:
        forms, full_model, isolated_model = laser_phrase_decoders(phrase)
    gaps = interior_gaps(audio)
    proof = []
    for begin,end,with_context in windows:
        if phrase in LASER_FULL_PHRASES:
            model = full_model if with_context else isolated_model
        elif with_context and phrase == EFATE_INTRO:
            model = grammar_decoder(forms, {'of':'AH V','in':'IH N','the':'DH AH'}, '[of] {term} in [the]')
        elif with_context and name == 'epri' and tuple(expected) in EPRI_OTHER:
            model = epri_context(EPRI_OTHER[tuple(expected)])
        else:
            model = decoder(name,with_context,university or (name == 'gharib' and not gharib_intro)
                            or (name == 'hodell' and index > 0))
        label, score, left, right = locate_sound(audio[begin:end], model, forms)
        if (label not in permitted or score < .16 or right-left < min_seconds*RATE
                or any(begin+left < (a+b)/2 < begin+right for a,b in gaps)):
            raise ValueError(f'Incomplete or different pronunciation of {name}: {forms[label]}')
        proof.append(dict(phones=forms[label],confidence=round(score,3),start=(begin+left)/RATE,end=(begin+right)/RATE))
        if with_context and (name == 'makete' or phrase in LASER_FULL_PHRASES):
            windows.append((max(0, begin+left-400), min(len(audio), begin+right+400), False))
    if phrase in LASER_FULL_PHRASES:
        if any(abs(proof[0][edge] - proof[1][edge]) > .10 for edge in ('start', 'end')):
            raise ValueError(f'The {name} boundaries disagree across the two acoustic windows')
    if name == 'amerind':
        if (min(row['confidence'] for row in proof) < .25 or
                abs(proof[0]['end'] - proof[1]['end']) > .12 or abs(proof[0]['start'] - proof[1]['start']) > .12):
            raise ValueError('The two measured Amerind word boundaries or confidence scores disagree')
    result = dict(name=name, readings=proof)
    if name == 'efate':
        from aiden_voyages import island_phones
        result['open_phones'] = island_phones(audio, windows[0][0], windows[0][1], proof[0],
                                              intro=phrase == EFATE_INTRO)
    if surname:
        result['honorton'] = surname
    if verbatim_reading:
        result['verbatim_reading'] = True
    if verb_check:
        result['present_tense'] = verb_check
    return key, result
