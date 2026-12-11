"""Verify spoken words when the readers use a different spelling from the passage."""

from functools import lru_cache

PETRIE_TEAM = tuple(("petrie and singhs team is now examining archaeological records and trying to "
                     "understand details of how people led their lives in the region five millennia ago").split())

# The two Cambridge archaeologists are separated by a spoken conjunction. Long
# /i:/ is audible in the introduction of Cameron Petrie's Tides of History interview.
TEAM_SOUNDS = {
    'petrie': ('P EH T R IY', 'P IY T R IY', 'P AH T R IY', 'P EY T R IY', 'P EH T R IH',
               'P EH T IY', 'P EH R IY', 'EH T R IY', 'P EH T R', 'P EH T R IY AH N', 'P IY T R IY AH N'),
    'and': ('AE N D', 'AH N D', 'EH N D', 'AE N', 'AH N', 'N D', 'N', 'AH', 'D'),
    'singhs': ('S IH NG Z', 'S IH NG', 'S IH NG S', 'S IH N Z', 'S IH N', 'S IH NG G',
               'Z IH NG Z', 'IH NG Z', 'S IY NG Z'),
}


@lru_cache(maxsize=6)
def team_decoder(word, contextual):
    from aiden_pronunciation import grammar_decoder
    phones = {f'q{i}': phonemes for i, phonemes in enumerate(TEAM_SOUNDS[word])}
    contexts = {
        'petrie': ({'andfull':'AE N D', 'andweak':'AH N D', 'andn':'AH N', 'sings':'S IH NG Z', 'sing':'S IH NG'},
                   '{term} [andfull | andweak | andn] [sings | sing]'),
        'and': ({'petrie':'P EH T R IY', 'petri':'P IY T R IY', 'sings':'S IH NG Z', 'sing':'S IH NG'},
                '[petrie | petri] {term} [sings | sing]'),
        'singhs': ({'andfull':'AE N D', 'andweak':'AH N D', 'team':'T IY M', 'is':'IH Z'},
                   '[andfull | andweak] {term} [team] [is]'),
    }
    context, rule = contexts[word] if contextual else ({}, '{term}')
    return grammar_decoder(phones, context, rule), phones


def verify_petrie_team(audio, first, second, timed):
    from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
    from aiden_pronunciation import locate_sound

    def printed(tokens):
        result = normalized(tokens)
        if result and result[0] == 'petri':
            result[0] = 'petrie'
        return result

    target = normalized(PETRIE_TEAM)
    for reading in (words(first), words(second), [term for term, _ in timed]):
        if printed(reading) != target:
            raise ValueError('The two names, separate conjunction or the rest of the printed sentence differs')
    conjunction, surname, team, verb = (timed[i][1] for i in range(1, 5))
    # End the excerpt after "archaeological records", the first complete object.
    # Cutting at "team" made one blind reader truncate to "Pet" on the same MP3.
    first_clause = target.index('records') + 1
    prefix = audio[:timed[first_clause][1]]
    focused = [read(prefix) for read in (isolated, independent)]
    if any(printed(words(s)) != target[:first_clause] for s in focused):
        raise ValueError('The two isolated readings do not agree on Petrie and Singh’s team')
    windows = {
        'petrie': ((0, conjunction), (0, team)),
        'and': ((max(0, conjunction-400), surname+320), (0, team)),
        'singhs': ((max(0, surname-400), team), (max(0, conjunction-400), verb+400)),
    }
    allowed = {'petrie': {'P IY T R IY'}, 'and': {'AE N D', 'AH N D', 'EH N D'}, 'singhs': {'S IH NG Z'}}
    checks = []
    gaps = interior_gaps(audio)
    for word, pair in windows.items():
        spans = []
        for contextual, (left, right) in enumerate(pair):
            if word == 'and' and not contextual:
                # The mastered track's word timestamps move 80 ms into "and".
                # Anchor its left edge to the measured end of the preceding name.
                name_end = checks[-1]['windows'][1]['end']
                left = min(left, max(0, round((name_end-.02)*RATE)))
            decoder, candidates = team_decoder(word, bool(contextual))
            label, score, start, end = locate_sound(audio[left:right], decoder, candidates)
            start += left
            end += left
            if candidates[label] not in allowed[word] or any(start < (a+b)/2 < end for a,b in gaps):
                raise ValueError(f'Incomplete or interrupted {word} in the joint attribution: {candidates[label]}')
            spans.append(dict(phones=candidates[label], score=round(score,3), start=start/RATE, end=end/RATE))
        checks.append(dict(printed=word, transcribed=normalized([word])[0], windows=spans,
                           focused_readings=focused))
    return checks

SPELLINGS = {
    'armoury': 'armory',
    'catalyse': 'catalyze',
    'clamoured': 'clamored',
    'encyclopaedic': 'encyclopedic',
    'enrolment': 'enrollment',
    'fulfilment': 'fulfillment',
    'laboured': 'labored',
    'offence': 'offense',
    'offences': 'offenses',
    # The word tokenizer drops possessive apostrophes. CMUdict gives both
    # Singh's and Sing's exactly S IH NG Z, including the final z.
    'singhs': 'sings',
    'tasselled': 'tasseled',
    'unrivalled': 'unrivaled',
}

# Both readers split or join these exact printed compounds. Keep surrounding
# words and inflections exact, including the final plural in "forests".
COMPOUNDS = {
    tuple(('conversely teachers who have a tendency to overdirect can diminish '
           'their gifted pupils learning autonomy').split()): ('over', 'direct'),
    tuple('and has re established itself in many more places'.split()): ('re', 'established'),
    tuple('equipped with an armoury of lasers that they will be pointing towards the heavens to discharge thunderclouds before lightning can strike'.split()): ('thunder','clouds'),
    tuple('the topics discussed included the co ordinated study of the destruction of forests'.split()): ('co', 'ordinated'),
    tuple('and successfully made the switchover'.split()): ('switch', 'over'),
    ('called', 'eurosilva'): ('euro', 'silva'),
    tuple('their final text commits them to on going discussion between government representatives with responsibility for forests'.split()): ('on', 'going'),
}


def joined_tokens(timed, pair):
    merged = []
    for word, onset in timed:
        if word == pair[1] and merged and merged[-1][0] == pair[0]:
            merged[-1] = (''.join(pair), merged[-1][1])
        else:
            merged.append((word, onset))
    return merged


def compound_words(tokens, pair):
    return [word for word, _ in joined_tokens(((token, None) for token in tokens), pair)]


def verify_compound(audio, expected, first, second):
    from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
    from aiden_ceylonese import timed_words
    pair = COMPOUNDS[tuple(expected)]
    printed = normalized(compound_words(expected, pair))
    joined = ''.join(pair)
    timed = joined_tokens(timed_words(audio), pair)
    if (any(normalized(compound_words(words(s), pair)) != printed for s in (first, second))
            or normalized([word for word, _ in timed]) != printed):
        raise ValueError(f'The full words surrounding {joined} were not confirmed')
    index = printed.index(joined)
    start = timed[index][1]
    end = timed[index+1][1] if index+1 < len(timed) else len(audio)
    if any(start < (a+b)/2 < end-round(.04*RATE) for a,b in interior_gaps(audio)):
        raise ValueError(f'A pause interrupts {joined}')
    # Include "made the" at the end of the switchover sentence. Starting at
    # the weak article alone cuts the previous sound in the original recording.
    # In the mastered gifted-children passage "to overdirect can" is too
    # short for both readers. Include "tendency" and "diminish" in the check.
    before = 2 if index+1 == len(timed) or joined == 'overdirect' else 1
    after = 2 if joined == 'overdirect' else 1
    left = max(0, timed[max(0, index-before)][1] - round(.05*RATE))
    next_index = index + after + 1
    right = timed[next_index][1] if next_index < len(timed) else len(audio)
    excerpts = [read(audio[left:right]) for read in (isolated, independent)]
    if any(joined not in compound_words(words(s), pair) for s in excerpts):
        raise ValueError(f'The two focused readings do not confirm {joined}')
    result = dict(word=joined, start=start/RATE, end=end/RATE, full_readings=[first,second], focused_readings=excerpts)
    if any(word in SPELLINGS for word in expected):
        result['spelling_checks'] = verify(audio,expected,first,second,pair=pair)
    return result


def confirmed_compound_edge(item, expected, index):
    from aiden_boundaries import words
    pair = COMPOUNDS.get(tuple(expected))
    evidence = item.get('compound_spelling', {})
    if not pair or evidence.get('word') != ''.join(pair):
        return False
    printed = compound_words(expected, pair)
    readings = evidence.get('full_readings', [])
    return (printed[index] == ''.join(pair) and len(readings) == 2
            and all(normalized(compound_words(words(text), pair)) == normalized(printed) for text in readings))


def normalized(tokens):
    return [SPELLINGS.get(token, token) for token in tokens]


def verify(audio, expected, first, second, *, pair=None):
    from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
    from aiden_ceylonese import timed_words

    timed = timed_words(audio)
    if tuple(expected) == PETRIE_TEAM:
        return verify_petrie_team(audio, first, second, timed)
    readings = [words(first), words(second)]
    if pair:
        expected = compound_words(expected,pair)
        readings = [compound_words(row,pair) for row in readings]
        timed = joined_tokens(timed,pair)
    printed = normalized(expected)
    for observed in (*readings, [word for word, _ in timed]):
        # In the astronomy passage both Venus and venous are V IY N AH S.
        if (printed[:2] == ['but', 'astronomers'] and printed[-4:] == ['to', 'observe', 'venus', 'transits']
                and observed[-4:] == ['to', 'observe', 'venous', 'transits']):
            observed = [*observed[:-2], 'venus', 'transits']
        if normalized(observed) != printed:
            raise ValueError('The two full readings or the timed words differ beyond the spelling')
    checks = []
    gaps = interior_gaps(audio)
    for index, term in enumerate(expected):
        if term not in SPELLINGS:
            continue
        start = timed[index][1]
        end = timed[index+1][1] if index+1 < len(timed) else len(audio)
        # The next word's onset can include a natural pause after this word.
        # Check the audio on either side separately before accepting that boundary.
        for a, b in gaps:
            if not start < (a+b)/2 < end-round(.04*RATE):
                continue
            if term not in ('offence', 'offences') or index+1 == len(printed):
                raise ValueError(f'A possible interruption within {term} needs another reading')
            margin = min(round(.08*RATE), (b-a)//2)
            for listen in (isolated, independent):
                before = normalized(words(listen(audio[:a+margin])))
                after = normalized(words(listen(audio[b-margin:])))
                if before != printed[:index+1] or after != printed[index+1:]:
                    raise ValueError(f'Unconfirmed pause after {term}: {before!r} / {after!r}')
        # Repeat the recognition on the word with its immediate neighbours,
        # independently of the context available in the whole sentence.
        left = max(0, timed[max(0,index-1)][1]-round(.05*RATE)) if index > 1 else 0
        right = timed[index+2][1] if index+2 < len(timed) else len(audio)
        cat_ears = expected[max(0,index-2):index+2] == ['cat','with','tasselled','ears']
        if cat_ears:
            # Starting at “with” changes the vowel heard in the short excerpt.
            # Include the noun and require both readers to recover the ending.
            left = max(0, timed[index-2][1]-round(.05*RATE))
        excerpt = audio[left:right]
        readings = (isolated(excerpt), independent(excerpt))
        observed = [normalized(words(reading)) for reading in readings]
        if (any(SPELLINGS[term] not in tokens for tokens in observed) or
                cat_ears and any(tokens[-3:] != ['with','tasseled','ears'] for tokens in observed)):
            raise ValueError(f'The focused readings did not both identify {term}')
        checks.append(dict(printed=term, transcribed=SPELLINGS[term], start=start/RATE,
                           end=end/RATE, focused_readings=readings))
    if not checks:
        raise ValueError('No reviewed spelling occurs in the printed phrase')
    return checks
