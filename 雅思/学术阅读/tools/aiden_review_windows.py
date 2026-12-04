"""Recheck disputed words in the decoded final film, retaining both blind readings."""
from difflib import SequenceMatcher
import hashlib
import re

from aiden_boundaries import RATE, independent, isolated, verify_reference, words
import aiden_kandy_nannie
from aiden_ceylonese import timed_words
from aiden_word_review import check_known_span, dictionary, known_span, same_words


VERSION = 'two-reader-context-v1'


def review_version(text):
    import aiden_aniline
    import aiden_cinchona
    import aiden_pullar
    import aiden_stepwells
    import aiden_ollantaytambo
    import aiden_lostcity_places
    import aiden_pachacuti
    from aiden_perkin import HOFMANN_CONTEXTS, GIFTS, SINGULAR_VERBS, SINGULAR_VERSION
    from aiden_tourism_names import AUTHORS, AUTHORS_VERSION, MEIS, VERSION as MEIS_VERSION
    from aiden_toeless import PHRASE as TOED_SPECIES
    from aiden_tidal_names import BAHAJ, BAHAJ_VERSION, CAMPBELTOWN, EU_RESEARCH, EU_VERSION, LYNMOUTH, SIZEWELL, SIZEWELL_VERSION
    from aiden_indus_names import AFFILIATION
    from aiden_pagoda import BUILDER, BUILDER_VERSION, PILLAR, PILLAR_VERSION
    from aiden_english_spelling import COMPOUNDS, PETRIE_TEAM, SPELLINGS
    from aiden_printed_names import AMERIND_PHRASE, ANDREI_PHRASE, CINEMA_PHRASE, COLLECTOR_PHRASE, DIELS_PHRASES, EPRI_PHRASE, HANSHIN_PHRASE, HODELL_PHRASES, PETOSKEY_PHRASE, SYNOTT_PHRASE
    from aiden_sms import CLAUSE
    from aiden_de_dreu import ACCORDING, AMSTERDAM, VERSION as DREU_VERSION
    from aiden_declerck import PHRASE as ANTWERP, VERSION as ANTWERP_VERSION
    from aiden_shamay import PHRASE as HAIFA, VERSION as HAIFA_VERSION
    expected = tuple(words(text))
    from aiden_pesticides import PHRASE as CIBC, WEEVIL, FINAL_VERSION
    if expected in (CIBC, WEEVIL):
        return FINAL_VERSION
    if expected == ('shenggen', 'fan'):
        return 'shenggen-fan-final-v1'
    if 'zappaterra' in expected:
        return 'zappaterra-final-v1'
    if expected == ('giel', 'ton'):
        from aiden_place_names import GIEL_VERSION
        return GIEL_VERSION
    import aiden_le_gentil
    if expected in aiden_le_gentil.POSITIONS.values():
        return aiden_le_gentil.VERSION
    import aiden_encke
    if expected == aiden_encke.PHRASE:
        return aiden_encke.VERSION
    if expected == HAIFA:
        return HAIFA_VERSION
    if expected == ANTWERP:
        return ANTWERP_VERSION
    if expected in (AMSTERDAM, ACCORDING):
        return DREU_VERSION
    from aiden_numeration import CITATION, COUNTING, PHRASE as NUMERALS, VERSION as NUMERALS_VERSION
    if expected in (NUMERALS, CITATION, COUNTING):
        return NUMERALS_VERSION
    if expected == AUTHORS:
        return AUTHORS_VERSION
    from aiden_shore_kanevsky import PHRASE as GIFTED_AUTHORS, VERSION as GIFTED_AUTHORS_VERSION
    if expected == GIFTED_AUTHORS:
        return GIFTED_AUTHORS_VERSION
    from aiden_elshout import PHRASE as ELSHOUT, VERSION as ELSHOUT_VERSION
    if expected == ELSHOUT:
        return ELSHOUT_VERSION
    from aiden_boekaerts import PHRASE as BOEKAERTS, VERSION as BOEKAERTS_VERSION
    if expected == BOEKAERTS:
        return BOEKAERTS_VERSION
    from aiden_kite_citation import AUTHOR as KITE_AUTHOR, SITE as KITE_SITE
    if expected == KITE_AUTHOR:
        return 'wendrich-phonemes-v1'
    if expected == KITE_SITE:
        return 'saqqara-phonemes-v1'
    from aiden_ganzfeld import CREDIT, RESULTS, TYPICAL_STUDY
    if expected == CREDIT:
        return 'honorton-attribution-v2'
    if expected == RESULTS:
        return 'autoganzfeld-attribution-v1'
    if expected == TYPICAL_STUDY:
        return 'ganzfeld-study-v1'
    if expected in aiden_aniline.PHRASES:
        return aiden_aniline.VERSION
    if expected == aiden_cinchona.PHRASE:
        return aiden_cinchona.VERSION
    if expected == aiden_pullar.PHRASE:
        return aiden_pullar.VERSION
    if expected in aiden_lostcity_places.PHRASES:
        return aiden_lostcity_places.VERSION
    if expected in (aiden_stepwells.RANI, aiden_stepwells.QUEEN):
        return aiden_stepwells.RANI_VERSION
    if expected == aiden_stepwells.PATRON:
        return aiden_stepwells.PATRON_VERSION
    if expected == aiden_stepwells.PHRASE:
        return aiden_stepwells.VERSION
    if expected == aiden_ollantaytambo.PHRASE:
        return aiden_ollantaytambo.VERSION
    if expected in aiden_pachacuti.PHRASES:
        return aiden_pachacuti.VERSION
    if expected in SINGULAR_VERBS:
        return SINGULAR_VERSION
    if expected in HOFMANN_CONTEXTS or expected == GIFTS:
        return 'perkin-hofmann-recorded-names-v1'
    if expected == MEIS:
        return MEIS_VERSION
    from aiden_evolution_names import TARGETS as EVOLUTION_NAMES
    if expected in EVOLUTION_NAMES:
        return EVOLUTION_NAMES[expected] + '-phonemes-v1'
    if 'toohey' in expected:
        from aiden_toohey import PHRASE as TOOHEY_PHRASE, VERSION as TOOHEY_VERSION
        if expected == TOOHEY_PHRASE:
            return TOOHEY_VERSION
    if 'goetzs' in expected:
        from aiden_goetz import PHRASE as GOETZ_PHRASE, VERSION as GOETZ_VERSION
        if expected == GOETZ_PHRASE:
            return GOETZ_VERSION
    if 'wemelsfelder' in expected:
        from aiden_wemelsfelder import PHRASE, VERSION as surname_version
        if expected == PHRASE:
            return surname_version
    if expected == TOED_SPECIES:
        return 'toeless-phonemes-v1'
    if expected == LYNMOUTH:
        return 'lynmouth-phonemes-v1'
    if expected == CAMPBELTOWN:
        return 'campbeltown-phonemes-v1'
    if expected == EU_RESEARCH:
        return EU_VERSION
    if expected == SIZEWELL:
        return SIZEWELL_VERSION
    if expected == BAHAJ:
        return BAHAJ_VERSION
    if expected == AFFILIATION:
        return 'indus-university-phonemes-v2'
    if 'llewyn' in expected:
        return 'llewyn-welsh-onset-v1'
    if expected == PILLAR:
        return PILLAR_VERSION
    if expected == BUILDER:
        return BUILDER_VERSION
    if expected == PETRIE_TEAM:
        return 'petrie-and-singh-v1'
    from aiden_place_names import MIGRATION_EXCEPTION
    from aiden_printed_names import ATHOLL_PHRASE, EFATE_CHECKS, EFATE_VERSION
    if expected in EFATE_CHECKS.values():
        return EFATE_VERSION
    if expected == ATHOLL_PHRASE:
        return 'atholl-phonemes-v1'
    if expected == MIGRATION_EXCEPTION:
        return 'aleut-final-t-v1'
    if expected == AMERIND_PHRASE:
        return 'amerind-phonemes-v1'
    from aiden_printed_names import DIELS_UNIVERSITY, EPRI_BACKED, EPRI_OTHER, MAKETE_PHRASE
    if expected == MAKETE_PHRASE:
        return 'makete-phonemes-v1'
    if expected in (EPRI_BACKED, EPRI_PHRASE):
        return 'epri-phrase-v2'
    if expected == DIELS_UNIVERSITY:
        return 'diels-phrase-v2'
    if expected == EPRI_PHRASE or expected in EPRI_OTHER:
        return 'epri-phonemes-v1'
    if expected == HANSHIN_PHRASE:
        return 'hanshin-phonemes-v2'
    if expected == SYNOTT_PHRASE:
        return 'synott-phonemes-v1'
    if expected in DIELS_PHRASES:
        return 'diels-phonemes-v1'
    if expected == COLLECTOR_PHRASE:
        return 'archtophilist-phonemes-v1'
    if expected == CLAUSE:
        return 'sms-five-letters-v1'
    if expected == PETOSKEY_PHRASE:
        return 'petoskey-phonemes-v1'
    if expected == ANDREI_PHRASE:
        return 'andrei-phonemes-v1'
    if expected == ('reed', 'adds'):
        return 'reed-adds-pronunciation-v1'
    if expected == ('hodell', 'adds'):
        return 'hodell-attribution-phonemes-v2'
    if expected in HODELL_PHRASES:
        return 'hodell-phonemes-v1'
    if expected == ('the', 'ancient', 'craftsmen'):
        return 'craftsmen-plural-ending-v1'
    if expected == ('says', 'carl', 'cotman'):
        return 'cotman-pronunciation-v1'
    if expected == aiden_kandy_nannie.HEPBURN:
        return 'hepburn-pronunciation-v1'
    if expected in COMPOUNDS:
        return 'printed-compound-spelling-v1'
    if expected == CINEMA_PHRASE:
        return 'cinematographe-phonemes-v1'
    if any(word in SPELLINGS for word in expected):
        return 'printed-british-spelling-v1'
    if expected == ('at','butterley','engineerings','steelworks','in','derbyshire'):
        return 'butterley-possessive-v1'
    return 'kandy-nannie-v1' if expected in aiden_kandy_nannie.PHRASES else VERSION


def clip_review_version(clip):
    import aiden_art_names
    import aiden_synnott
    if aiden_art_names.applies(clip):
        return aiden_art_names.VERSION
    if aiden_synnott.applies(clip):
        return aiden_synnott.VERSION
    return review_version(clip['text'])


def needs_review(clip):
    from aiden_stepwells import PATRON_VERSION, RANI_VERSION, VERSION as STEPWELL_VERSION
    from aiden_lostcity_places import VERSION as LOST_CITY_VERSION
    from aiden_tidal_names import BAHAJ_VERSION, SIZEWELL_VERSION
    from aiden_printed_names import EFATE_VERSION
    version = clip_review_version(clip)
    from aiden_shamay import VERSION as HAIFA_VERSION
    from aiden_pesticides import FINAL_VERSION as PEST_VERSION
    from aiden_place_names import GIEL_VERSION
    from aiden_declerck import VERSION as ANTWERP_VERSION
    from aiden_le_gentil import VERSION as LE_GENTIL_VERSION
    from aiden_encke import VERSION as ENCKE_VERSION
    return ((not clip['passed'] or version in (PATRON_VERSION, RANI_VERSION, STEPWELL_VERSION, LOST_CITY_VERSION, 'campbeltown-phonemes-v1', SIZEWELL_VERSION, BAHAJ_VERSION, EFATE_VERSION, HAIFA_VERSION, ANTWERP_VERSION, LE_GENTIL_VERSION, ENCKE_VERSION, PEST_VERSION, GIEL_VERSION, 'shenggen-fan-final-v1', 'de-dreu-amsterdam-v2'))
            and clip.get('window_review', {}).get('version') != version)


def contains_words(tokens, phrase):
    return any(same_words(phrase, tokens[i:i+len(phrase)]) for i in range(len(tokens)-len(phrase)+1))


def word_windows(audio, clip, timed):
    text = clip['text']
    printed = words(text)
    heard = [word for word, _ in timed]
    changes = SequenceMatcher(None, printed, heard, autojunk=False).get_opcodes()
    results = []
    for index, (kind, a, b, c, d) in enumerate(changes):
        if kind == 'equal' or same_words(printed[a:b], heard[c:d]):
            continue
        left = a - changes[index-1][1] if index and changes[index-1][0] == 'equal' else 0
        right = changes[index+1][2] - b if index+1 < len(changes) and changes[index+1][0] == 'equal' else 0
        result = dict(printed=printed[a:b], heard=heard[c:d], confirmed=False, windows=[])
        results.append(result)
        if (a and not left) or (b < len(printed) and not right) or not (left or right):
            continue
        used = set()
        consistent = set()
        nearby = printed[a-min(1,left):a] + heard[c:d] + printed[b:b+min(1,right)]
        if nearby and all(contains_words(words(clip[k]), nearby) for k in ('heard', 'second_heard')):
            consistent.add((0, len(audio)))
        for before, after in ((2, 2), (2, 1), (1, 2), (1, 1)):
            l, r = min(before, left), min(after, right)
            low = max(0, timed[c-l][1] - round(.035*RATE)) if c-l else 0
            high = timed[d+r][1] if d+r < len(timed) else len(audio)
            if (low, high) in used or high <= low:
                continue
            used.add((low, high))
            goal = printed[a-l:b+r]
            snippet = audio[low:high]
            first, second = isolated(snippet), independent(snippet)
            observations = [words(first), words(second)]
            result['windows'].append(dict(samples=[low, high], expected=goal, first=first, second=second))
            if all(same_words(goal, observation) for observation in observations):
                result['confirmed'] = True
                break
            if nearby and all(contains_words(observation, nearby) for observation in observations):
                consistent.add((low, high))
        # Only send a common printed word for rereading when two differently bounded
        # excerpts give the same specific discrepancy with both independent readers.
        if (not result['confirmed'] and len(consistent) >= 2 and b == a+1
                and d-c <= 1 and printed[a] in dictionary()
                and all(word in dictionary() for word in heard[c:d])
                and re.search(r'\b' + re.escape(printed[a]) + r'\b', text)):
            result['reread'] = True
    return results


def recheck(clip, audio, raw):
    import aiden_encke
    import aiden_aniline
    import aiden_cinchona
    import aiden_le_gentil
    import aiden_pullar
    digest = hashlib.sha256(audio.astype('<f4').tobytes()).hexdigest()
    if digest != clip['decoded_sha256'] or raw['sha256'] != clip['source_take_sha256']:
        raise ValueError('The disputed excerpt differs from the signed final-film samples')
    lag = verify_reference(audio, raw['reference'])
    from aiden_voyages import TARO, VOYAGES, verify
    from aiden_tourism_names import AUTHORS_VERSION, VERSION as MEIS_VERSION
    from aiden_numeration import VERSION as NUMERALS_VERSION
    from aiden_tidal_names import EU_VERSION
    from aiden_printed_names import EFATE_VERSION
    from aiden_pagoda import BUILDER_VERSION, PILLAR_VERSION
    from aiden_perkin import SINGULAR_VERSION
    import aiden_stepwells
    import aiden_ollantaytambo
    import aiden_lostcity_places
    import aiden_pachacuti
    expected = words(clip['text'])
    version = clip_review_version(clip)
    if version != VERSION or expected in (TARO, VOYAGES):
        try:
            from aiden_pesticides import FINAL_VERSION as PEST_VERSION, PHRASE as CIBC
            from aiden_place_names import GIEL_VERSION
            if version == 'shenggen-fan-final-v1':
                from aiden_surnames import verify_shenggen
                measured = verify_shenggen(audio, clip['heard'], clip['second_heard'])
            elif version == 'zappaterra-final-v1':
                from aiden_surnames import verify_zappaterra
                measured = verify_zappaterra(audio, expected, clip['heard'], clip['second_heard'])
            elif version in (PEST_VERSION, GIEL_VERSION):
                from aiden_boundaries import assess
                item = assess(audio, clip['text'], recheck=True)
                key = ('giel_ton_reading' if version == GIEL_VERSION else
                       'pesticide_terms' if tuple(expected) == CIBC else 'weevil_pronunciation')
                measured = item[key]
            elif version == aiden_stepwells.RANI_VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['rani_reading']
            elif version == aiden_stepwells.PATRON_VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['stepwell_patron']
            elif version == aiden_stepwells.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['neemrana_reading']
            elif version == aiden_ollantaytambo.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['ollantaytambo_reading']
            elif version == aiden_pachacuti.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['pachacuti_reading']
            elif version == aiden_aniline.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['aniline_reading']
            elif version == aiden_cinchona.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['cinchona_tree']
            elif version == aiden_pullar.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['robert_pullar']
            elif version in ('perkin-hofmann-recorded-names-v1', SINGULAR_VERSION):
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['chemists_surnames']
            elif version == 'art-researchers-recorded-names-v1':
                import aiden_art_names
                measured = aiden_art_names.verify(clip, audio)
            elif version == aiden_lostcity_places.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['lost_city_place']
            elif version == 'shore-kanevsky-citation-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['shore_kanevsky_reading']
            elif version == 'declerck-antwerp-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['antwerp_name']
            elif version == aiden_le_gentil.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['le_gentil']
            elif version == aiden_encke.VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['encke_name']
            elif version == 'de-dreu-amsterdam-v2':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['de_dreu_pronunciation']
            elif version == 'shamay-tsoory-haifa-v2':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['haifa_name']
            elif version == 'elshout-citation-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['elshout_reading']
            elif version == 'boekaerts-citation-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['boekaerts_reading']
            elif version in ('saqqara-phonemes-v1', 'wendrich-phonemes-v1'):
                from aiden_boundaries import assess
                item = assess(audio, clip['text'], recheck=True)
                field = version.split('-', 1)[0] + '_reading'
                measured = item[field] if field in item else item['kite_researchers']
            elif version == NUMERALS_VERSION:
                from aiden_boundaries import assess
                from aiden_printed_names import target
                measured = assess(audio, clip['text'], recheck=True)[target(expected)]
            elif version == AUTHORS_VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['tourism_authors']
            elif version == MEIS_VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['meis_reading']
            elif version == EFATE_VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['efate_reading']
            elif version == EU_VERSION:
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['eu_research_reading']
            elif version == 'synnott-connected-speech-v1':
                import aiden_synnott
                measured = aiden_synnott.verify(audio)
            elif version == 'indus-university-phonemes-v2':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['indus_affiliation']
            elif version == 'llewyn-welsh-onset-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['welsh_name']
            elif version in (PILLAR_VERSION, BUILDER_VERSION):
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['pagoda_name']
            elif version == 'makete-phonemes-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['makete_reading']
            elif version == 'sms-five-letters-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['sms_letters']
            elif version == 'ganzfeld-study-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['ganzfeld_pronunciation']
            elif version in ('bahaj-phonemes-v1', 'sizewell-phonemes-v2', 'campbeltown-phonemes-v1', 'epri-phrase-v2', 'diels-phrase-v2', 'honorton-attribution-v2', 'autoganzfeld-attribution-v1',
                             'petoskey-phonemes-v1', 'andrei-phonemes-v1', 'archtophilist-phonemes-v1', 'diels-phonemes-v1', 'synott-phonemes-v1', 'hanshin-phonemes-v2', 'lynmouth-phonemes-v1', 'sizewell-phonemes-v1', 'epri-phonemes-v1', 'amerind-phonemes-v1', 'atholl-phonemes-v1', 'hodell-phonemes-v1', 'hodell-attribution-phonemes-v2', 'toeless-phonemes-v1', 'toohey-phonemes-v1', 'goetz-phonemes-v1', 'wemelsfelder-phonemes-v1', 'dollo-phonemes-v1', 'raffs-phonemes-v1', 'wagner-phonemes-v1', 'bachia-phonemes-v1', 'atavus-phonemes-v1'):
                from aiden_boundaries import assess
                field = version.split('-', 1)[0] + '_reading'
                measured = assess(audio, clip['text'], recheck=True)[field]
            elif version == 'reed-adds-pronunciation-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['reed_attribution']
            elif version == 'aleut-final-t-v1':
                from aiden_boundaries import assess
                from aiden_place_names import confirmed_aleut_ending
                reading = assess(audio, clip['text'], recheck=True)
                if not confirmed_aleut_ending(reading, expected):
                    raise ValueError('The complete Na-Dene and final t of Aleut were not heard')
                measured = reading['migration_names']
            elif version == 'craftsmen-plural-ending-v1':
                from aiden_boundaries import assess
                from aiden_pronunciation import confirmed_craftsmen_ending
                reading = assess(audio, clip['text'], recheck=True)
                if not confirmed_craftsmen_ending(reading):
                    raise ValueError('The two readers and the measured plural ending disagree')
                measured = reading['craftsmen_pronunciation']
            elif version == 'printed-compound-spelling-v1':
                from aiden_boundaries import assess
                measured = assess(audio, clip['text'], recheck=True)['compound_spelling']
            elif version in ('butterley-possessive-v1','cinematographe-phonemes-v1'):
                from aiden_boundaries import assess
                key = 'engineering_possessive' if version == 'butterley-possessive-v1' else 'cinematographe_reading'
                measured = assess(audio, clip['text'], recheck=True)[key]
            elif version in ('printed-british-spelling-v1','petrie-and-singh-v1'):
                import aiden_english_spelling
                from aiden_boundaries import assess
                detail = assess(audio, clip['text'], recheck=True)
                measured = detail.get('english_spellings') or aiden_english_spelling.verify(
                    audio, expected, detail['heard'], detail.get('second_heard') or independent(audio))
            elif version in ('kandy-nannie-v1', 'cotman-pronunciation-v1', 'hepburn-pronunciation-v1'):
                measured = aiden_kandy_nannie.verify(audio, expected)
            else:
                measured = verify(audio, expected)
        except ValueError as error:
            clip['window_review'] = dict(version=version, source_lag_ms=lag, pronunciation_issue=str(error))
            clip['passed'] = False
        else:
            clip['window_review'] = dict(version=version, source_lag_ms=lag, pronunciation=measured)
            clip['passed'] = True
        return
    timed = timed_words(audio)
    changes = word_windows(audio, clip, timed)
    passed = bool(changes) and all(change['confirmed'] for change in changes)
    if not changes:
        # A recognizer giving the expected result with different outer padding
        # alone cannot overrule a disputed word.
        passed = same_words(words(clip['text']), [w for w,_ in timed]) and same_words(
            words(clip['text']), words(independent(audio)))
    span = known_span(words(clip['text']))
    if span:
        try:
            detail = check_known_span(audio, span)
        except ValueError as error:
            clip['word_detail_issue'] = str(error)
            passed = False
        else:
            clip['word_detail'] = detail
            clip.pop('word_detail_issue', None)
    clip['window_review'] = dict(version=VERSION, source_lag_ms=lag, differences=changes)
    clip['passed'] = passed


def retake_reason(clip):
    if issue := clip.get('window_review', {}).get('pronunciation_issue'):
        return issue
    for result in clip.get('window_review', {}).get('differences', []):
        if result.get('reread'):
            observed = ' '.join(result['heard']) or '(omitted)'
            return (f"Two independent readers in two windows of the final AAC heard {observed!r} "
                    f"for printed {' '.join(result['printed'])!r}; reread this complete phrase.")
    return None
