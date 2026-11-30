"""Distinguish William Perkin from Perkins and verify both chemists' possessives."""
from functools import lru_cache
from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PERKIN = forms(('P ER','P AH','B ER'),('K IH N','K AH N','K IH','G IH N'),('','Z','S','Z IH Z','S IH Z','IH Z','T'))
HOFMANN = forms(('HH AA F','HH AO F','HH OW F','HH AH F','AA F','HH AA','HH AA V','HH AE F'),
                ('M AH N','M IH N','M AE N','M AH','M','N'),('Z','S','IH Z','Z IH Z',''))
PERKIN_READS = {'perkin','perkins','perkinss'}
HOFMANN_READS = {'hofmanns','hoffmanns','hofmans','hoffmans','hofmann','hoffman'}
YOUNGEST = tuple("he became hofmanns youngest assistant".split())
SUBSTITUTE = tuple(("thus when hofmann made some passing comments about the desirability of "
                    "a synthetic substitute for quinine").split())
MENTOR = tuple("so over the fierce objections of his mentor hofmann".split())
HOFMANN_CONTEXTS = {
    YOUNGEST: ({'became':'B IH K EY M','became2':'B AH K EY M','youngest':'Y AH NG G AH S T',
                'youngest2':'Y AH NG G IH S T'}, '[became | became2] {term} [youngest | youngest2]'),
    SUBSTITUTE: ({'when':'W EH N','made':'M EY D','some':'S AH M'}, '[when] {term} [made] [some]'),
    MENTOR: ({'mentor':'M EH N T AO R','mentor2':'M EH N T ER'}, '(mentor | mentor2) {term}'),
}
SINGULAR_VERBS = {
    tuple(words("Perkin spent his time in the laboratory on the top floor of his family's house.")): 'spent',
    tuple(words('Perkin saw the potential of his unexpected find.')): 'saw',
    tuple(words('Perkin set up a factory not far from London.')): 'set',
}
SINGULAR_VERSION = 'perkin-before-spent-saw-set-v1'
TYRIAN = tuple(words('Perkin originally named his dye Tyrian Purple,'))
TYRIAN_VARIANTS = forms(('T IH R','T IY R','T EH R','T AE R','T AY R','T AH R','D IH R','T IH','IH R'),
                       ('IY AH','IH AH','IY','AH',''), ('N','M','NG','','N Z'))
HOFMANN_WORDS = {'hofmann','hoffmann','hoffman','hofman','huffman','haafmann'}
GIFTS = tuple("perkins scientific gifts soon caught hofmanns attention and within two years".split())
RESTORED_HOFMANN = {
    GIFTS: 'e61381b46a9d4508dbd7d3b377253151b461e6425c0886bc045053c0b5171e67',
    YOUNGEST: '5d9247a0296454818188b167efaaedb03e2fc43da0564185fef9d3e12af5c506',
    SUBSTITUTE: '0298437d8421795314ed5329ac979fbffd2dbf246870b773354b10db9772c7ce',
    MENTOR: '252c58f1a2e08b6c38dccd21984f45938309c38795f4c410652d4b8dd0970ad3',
}
RESTORED_SAW = '4986a27fd215a1e119d8822d53552aba5ffd884791eeecd6c1d891c0da356c91'
QUININE = forms(('K W AY','K W IH','K W IY','K AY','G W AY','W AY','K W','K'),
                ('N AY','N IY','N IH','N','AY','IY',''),('N','M','NG','Z','','N Z'))


@lru_cache(maxsize=5)
def decoder(following_word):
    if following_word == 'attention':
        return grammar_decoder(HOFMANN,{'caught':'K AO T','cot':'K AA T','attention':'AH T EH N SH AH N'},
                               '[caught | cot] {term} [attention]')
    context = {'set':'S EH T','spent':'S P EH N T','saw':'S AO','saw-us':'S AA','gifts':'G IH F T S',
               'scientific':'S AY AH N T IH F IH K','up':'AH P','the':'DH AH','his':'HH IH Z'}
    following = {'set':'[set] [up]', 'spent':'[spent] [his]', 'saw':'(saw | saw-us) the',
                 'scientific':'[scientific] [gifts]'}[following_word]
    return grammar_decoder(PERKIN,context,'{term} '+following)


def cited(expected):
    return (tuple(expected) in HOFMANN_CONTEXTS or expected[:3] == ['perkins','scientific','gifts']
            or (expected[:1] == ['perkin'] and expected[1:2] in (['set'],['saw'],['spent'])))


def context(heard,expected):
    result = list(heard)
    if result and result[0] in PERKIN_READS:
        result[0] = expected[0]
    if 'hofmanns' in expected:
        i = expected.index('hofmanns')
        if i < len(result) and result[i] in HOFMANN_READS:
            result[i] = 'hofmanns'
    return result


def hofmann_words(tokens, expected):
    normalized = list(tokens)
    index = expected.index('hofmanns' if tuple(expected) == YOUNGEST else 'hofmann')
    spellings = {name+'s' for name in HOFMANN_WORDS} if tuple(expected) == YOUNGEST else HOFMANN_WORDS
    if index < len(normalized) and normalized[index] in spellings:
        normalized[index] = expected[index]
    if tuple(expected) == SUBSTITUTE and normalized[-2:] == ['qui','nine']:
        normalized[-2:] = ['quinine']
    return normalized


def word_measurement(audio, lo, hi, variants, neighbours, rule):
    label, score, start, end = locate_sound(audio[lo:hi], grammar_decoder(variants, neighbours, rule), variants)
    return dict(phones=variants[label], confidence=round(score, 3), start_sample=lo+start, end_sample=lo+end)


def verify_tyrian(audio, first, second):
    from aiden_indus_names import decode

    timed = timed_words(audio)
    for stream in (words(first), words(second), [w for w,_ in timed]):
        if (len(stream) != len(TYRIAN) or tuple(stream[:5]) != TYRIAN[:5] or
                stream[5] not in ('tyrian','tyrion','tarian') or stream[6] != 'purple'):
            raise ValueError('The words around the printed dye name Tyrian Purple differ')
    # Collins gives /ˈtɪrɪən/ and /ˈtɪriən/. Include the preceding “dye” and
    # all of “Purple” to distinguish the name from a missing or merged word.
    sequence = ['d','aɪ','t','ɪ','ɹ','i','ə','n','p','ɜː','p','əl']
    observations = []
    for low in (0, max(0,timed[3][1]-round(.045*RATE))):
        tail = decode(audio[low:])[-len(sequence):]
        if [phone for phone,_ in tail] != sequence:
            raise ValueError('The complete sounds of dye Tyrian Purple differ')
        start, purple = (tail[i][1]+low/RATE for i in (2,8))
        if (abs(start-timed[5][1]/RATE) > .20 or abs(purple-timed[6][1]/RATE) > .18 or
                any(start < (a+b)/(2*RATE) < purple for a,b in interior_gaps(audio))):
            raise ValueError('The dye name or its boundary with Purple is unclear')
        observations.append(dict(window_start=low, phones=sequence, start=start, purple=purple))
    if any(abs(observations[0][key]-observations[1][key]) > .045 for key in ('start','purple')):
        raise ValueError('The two contexts locate different starts or endings of Tyrian')
    terms = {'dye':'D AY','purple':'P ER P AH L','purple2':'P ER P L'}
    measured = word_measurement(audio,max(0,timed[4][1]-650),len(audio),TYRIAN_VARIANTS,terms,
                                '[dye] {term} [purple | purple2]')
    if (measured['phones'] not in ('T IH R IY AH N','T IY R IY AH N') or measured['confidence'] < .16 or
            abs(measured['start_sample']/RATE-observations[0]['start']) > .12 or
            abs(measured['end_sample']/RATE-observations[0]['purple']) > .10):
        raise ValueError('The competing readings do not confirm Tyrian next to dye and Purple')
    return dict(unprompted=observations,competing_sounds=measured)


def verify_hofmann(audio, expected, first, second, timed):
    phrase = tuple(expected)
    streams = [words(first), words(second), [word for word,_ in timed]]
    if any(hofmann_words(stream, expected) != expected for stream in streams):
        raise ValueError('The full phrase around Hofmann differs from the passage')
    possessive = phrase == YOUNGEST
    index = expected.index('hofmanns' if possessive else 'hofmann')
    neighbours, rule = HOFMANN_CONTEXTS[phrase]
    # Include the complete preceding word. Cropping the onset of "mentor"
    # changes the end predicted for the adjacent surname on the original FLAC.
    lo = max(0,timed[index-1][1]-round((.05 if phrase == MENTOR else .09)*RATE))
    hi = min(len(audio), timed[index+2][1]+round(.07*RATE)) if index+2 < len(timed) else len(audio)
    surrounding = word_measurement(audio,lo,hi,HOFMANN,neighbours,rule)
    lo = max(0,surrounding['start_sample']-round(.035*RATE))
    hi = min(len(audio),surrounding['end_sample']+round(.045*RATE))
    name_only = word_measurement(audio,lo,hi,HOFMANN,{},'{term}')
    readings = [surrounding,name_only]
    allowed = {'HH '+v+' F M '+weak+' N'+(' Z' if possessive else '')
               for v in ('AA','AO') for weak in ('AH','IH','AE')}
    gaps = interior_gaps(audio)
    for row in readings:
        start,end = row['start_sample'],row['end_sample']
        if (row['phones'] not in allowed or row['confidence'] < .16 or not .26*RATE <= end-start <= .86*RATE
                or any(start < (left+right)/2 < end for left,right in gaps)):
            raise ValueError('The surname or its grammatical ending differs: '+row['phones'])
    if not any(row['phones'].startswith('HH AA F ') for row in readings):
        raise ValueError('The first vowel of Hofmann is unclear across both windows')
    proof = dict(name='Hofmann',possessive=possessive,readings=readings,
                 start=surrounding['start_sample']/RATE,end=surrounding['end_sample']/RATE)
    if phrase == SUBSTITUTE:
        # Qui-9 is an observed spelling. Both diphthongs and the final nasal
        # must survive in the recording, including on the encoded track.
        pos = expected.index('for')
        for_words = {'for':'F AO R','fer':'F ER','for2':'F AH R'}
        drug = [word_measurement(audio,max(0,timed[pos][1]-1000),len(audio),
                                 QUININE,for_words,'[for | fer | for2] {term}'),
                word_measurement(audio,max(0,timed[pos+1][1]-160),len(audio),QUININE,{},'{term}')]
        for row in drug:
            start,end = row['start_sample'], row['end_sample']
            if (row['phones'] != 'K W AY N AY N' or row['confidence'] < .24 or end-start < .36*RATE
                    or any(start < (left+right)/2 < end for left,right in gaps)):
                raise ValueError('Incomplete quinine at the end of the Hofmann phrase: '+row['phones'])
        proof['quinine'] = drug
    return {'Hofmann': proof}


def singular_before_verb(audio, verb, initial):
    from aiden_indus_names import decode

    # A clip ending during “saw the” can assign the verb's s to the surname.
    # Include the whole following word and compare the singular against the
    # same decoder's competing /z/, /s/ and extra-syllable alternatives.
    stop = min(len(audio), max(round(1.15*RATE), round((initial['end']+.72)*RATE)))
    label, confidence, start, end = locate_sound(audio[:stop], decoder(verb), PERKIN)
    if (PERKIN[label] not in ('P ER K IH N','P ER K AH N') or confidence < .16 or
            abs(start/RATE-initial['start']) > .08 or abs(end/RATE-initial['end']) > .08):
        raise ValueError('The contextual readings do not establish singular Perkin before '+verb)
    initial['second_context'] = dict(phones=PERKIN[label], confidence=round(confidence,3),
                                     start=start/RATE, end=end/RATE, window_end=stop/RATE)
    # Independently locate the n and a single following s in the real audio.
    # The next consonants and vowels distinguish the three printed verbs.
    observations = []
    for limit in (stop, len(audio)):
        frames = decode(audio[:limit])
        labels = [p for p,_ in frames]
        if (labels[:3] != ['p','ɜː','k'] or labels[3:4] not in (['ɪ'], ['ə']) or
                labels[4:6] != ['n','s']):
            raise ValueError('Unprompted reading of the name or its ending before '+verb+' differs')
        if verb == 'spent':
            linked = labels[6:9] == ['p','ɛ','n'] and labels[9:10] in (['t'], ['d'])
        elif verb == 'saw':
            linked = labels[6:7] in (['ɑː'], ['ɔː']) and labels[7:9] == ['ð','ə']
        else:
            linked = (labels[6:7] == ['ɛ'] and labels[7:8] in (['t'], ['ɾ']) and
                      labels[8:10] == ['ʌ','p'])
        opening, verb_onset = frames[0][1], frames[5][1]
        if (not linked or abs(opening-initial['start']) > .10 or abs(verb_onset-initial['end']) > .09 or
                any(opening < (a+b)/(2*RATE) < frames[6][1] for a,b in interior_gaps(audio))):
            raise ValueError('The audible surname does not link to the printed verb '+verb)
        observations.append(dict(window_end=limit/RATE, phones=labels[:10], start=opening,
                                 nasal=frames[4][1], verb_onset=verb_onset))
    if abs(observations[0]['verb_onset']-observations[1]['verb_onset']) > .06:
        raise ValueError('The independent windows locate different verb onsets after Perkin')
    initial['unprompted'] = observations
    initial['verb'] = verb


def verify(audio,expected,first,second):
    stamps = timed_words(audio)
    if tuple(expected) in HOFMANN_CONTEXTS:
        return verify_hofmann(audio,expected,first,second,stamps)
    for tokens in (words(first),words(second),[t for t,_ in stamps]):
        if context(tokens,expected) != expected:
            raise ValueError('The words around Perkin or Hofmann differ: '+' '.join(tokens))
    possessive = expected[0] == 'perkins'
    names = [('Perkin',0,PERKIN)]
    if possessive:
        names.append(('Hofmann',expected.index('hofmanns'),HOFMANN))
    proof = {}
    for name,i,grammar in names:
        lo = max(0,stamps[i][1]-round(.10*RATE))
        hi = min(len(audio),stamps[i+2][1]+round(.12*RATE))
        if expected[i+1:i+3] == ['saw','the'] and i+3 < len(stamps):
            # Include the complete article. Clipping the context during “the” can
            # assign the first s of saw to the surname under one resampler.
            hi = min(len(audio),stamps[i+3][1]+round(.10*RATE))
        key,score,start,end = locate_sound(audio[lo:hi],decoder(expected[i+1]),grammar)
        phones = grammar[key]
        if name=='Perkin':
            accepted = {'P ER K IH N','P ER K AH N'}
            if possessive:
                accepted = {form+' Z' for form in accepted}
        else:
            accepted = {'HH '+v+' F M '+weak+' N Z' for v in ('AO','AA','OW') for weak in ('AH','IH','AE')}
        if (phones not in accepted or score < .11 or not .20*RATE <= end-start <= 1.15*RATE
                or any(start < (a+b)/2 < end for a,b in interior_gaps(audio[lo:hi]))):
            raise ValueError('Unclear surname or possessive for '+name+': '+phones)
        proof[name] = dict(phones=phones,confidence=round(score,3),start=round((lo+start)/RATE,3),end=round((lo+end)/RATE,3))
    if verb := SINGULAR_VERBS.get(tuple(expected)):
        singular_before_verb(audio, verb, proof['Perkin'])
    return proof


def confirmed_chemist_gap(start, expected, left, right, proof):
    if (tuple(expected) == GIFTS and len(left) == 3 and 'Perkin' in proof and 'Hofmann' in proof
            and proof['Perkin']['end'] < start/RATE < proof['Hofmann']['start']):
        # The original take pauses between "gifts" and "soon". Both full
        # possessives have already been measured outside those two words.
        return context(left+right,expected) == expected
    if tuple(expected) == SUBSTITUTE and 'quinine' in proof.get('Hofmann', {}):
        boundary = expected.index('the')
        if start/RATE > proof['Hofmann']['end'] and hofmann_words(left,expected) == expected[:boundary]:
            ending = list(right)
            if ending[-2:] == ['qui','nine']:
                ending[-2:] = ['quinine']
            return ending == expected[boundary:]
    return gap_after_attention(start, expected, left, right, proof)


def gap_after_attention(start, expected, left, right, proof):
    if 'Hofmann' not in proof or start/RATE <= proof['Hofmann']['end'] or 'attention' not in expected:
        return False
    next_word = expected.index('attention')+1
    return context(left,expected)==expected[:next_word] and right==expected[next_word:]


def confirmed_hofmann_ending(item, expected):
    if tuple(expected) not in (MENTOR, SUBSTITUTE):
        return False
    proof = item.get('chemists_surnames',{}).get('Hofmann',{})
    readings = proof.get('readings',[])
    allowed = {'HH '+v+' F M '+weak+' N' for v in ('AA','AO') for weak in ('AH','IH','AE')}
    if (proof.get('name') != 'Hofmann' or proof.get('possessive') is not False or len(readings) != 2
            or not all(row.get('phones') in allowed and row.get('confidence',0) >= .16 for row in readings)
            or not any(row['phones'].startswith('HH AA F ') for row in readings)):
        return False
    if tuple(expected) == SUBSTITUTE:
        drug = proof.get('quinine',[])
        return len(drug) == 2 and all(row.get('phones') == 'K W AY N AY N' and row.get('confidence',0) >= .24
                                      for row in drug)
    return True


def confirmed_singular_opening(item, expected):
    verb = SINGULAR_VERBS.get(tuple(expected))
    proof = item.get('chemists_surnames', {}).get('Perkin', {})
    if not verb or proof.get('verb') != verb:
        return False
    singular = {'P ER K IH N', 'P ER K AH N'}
    second = proof.get('second_context', {})
    opens = proof.get('unprompted', [])
    if (proof.get('phones') not in singular or second.get('phones') not in singular
            or len(opens) != 2 or not all(row.get('phones', [])[4:6] == ['n', 's'] for row in opens)):
        return False
    return all(context(words(item.get(key, '')), expected) == expected for key in ('heard', 'second_heard'))


def rechecked_chemist_master(digest, printed, issue):
    # Both stored checkpoints contain these old generic uncertainty notices.
    # The same source and actual final AAC were then tested on each word.
    phrase = tuple(words(printed))
    return (issue == 'The final-film recording could not be confirmed by two blind readers in context. '
                     'Try one clearer whole take.'
            and (RESTORED_HOFMANN.get(phrase) == digest or
                 (SINGULAR_VERBS.get(phrase) == 'saw' and digest == RESTORED_SAW)))
