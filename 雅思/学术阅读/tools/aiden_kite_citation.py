"""Measure Saqqara and the Dutch archaeologist's name in the pyramid passage."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound


SITE = tuple(words('A wooden artefact found on the step pyramid at Saqqara looks uncannily like a modern glider.'))
AUTHOR = ('says', 'willeke', 'wendrich')
SITE_FORMS = {'saqqara', 'sakkara', 'saccara', 'sakara'}
GIVEN_FORMS = {'willeke', 'willeka', 'villika', 'vilika', 'vilica', 'villeka', 'willica', 'willika', 'willicka'}
SURNAME_FORMS = {'wendrich', 'vendrich', 'wendrick', 'vendrick', 'vendrik'}

SITE_PHONES = {
    'saqqara':'S AH K AA R AH', 'initial_a':'S AA K AA R AH',
    'short':'S AH K AA', 'no_final_vowel':'S AH K AA R', 'no_r':'S AH K AA AH',
    'sakura':'S AH K UH R AH', 'zakara':'Z AH K AA R AH', 'voiced_stop':'S AH G AA R AH',
}
GIVEN_PHONES = {
    'soft':'V IH L AH K AH', 'short_i':'V IH L IH K AH',
    'english_w':'W IH L AH K AH', 'english_short_i':'W IH L IH K AH',
    'two_syllables':'V IH L IH K', 'cluster':'V IH L K AH', 'no_k':'V IH L AH AH',
    'ends_ee':'V IH L IH K IY', 'ends_oh':'V IH L IH K OW', 'no_onset':'IH L AH K AH',
}
SURNAME_PHONES = {
    'full':'V EH N D R IH K', 'english_w':'W EH N D R IH K',
    'missing_k':'V EH N D R IH', 'missing_d':'V EH N R IH K', 'missing_r':'V EH N D IH K',
    'vowel':'V IH N D R IH K', 'long_e':'V EH N D R IY K', 'short':'V EH N D R IH T',
}


def matches(tokens, phrase):
    if phrase == SITE:
        return (len(tokens) == len(SITE) and tokens[:2] == list(SITE[:2])
                and tokens[2] in {'artefact', 'artifact'} and tokens[3:6] == list(SITE[3:6])
                and tokens[6] in {'step', 'steppe'} and tokens[7:9] == list(SITE[7:9])
                and tokens[9] in SITE_FORMS and tuple(tokens[10:]) == SITE[10:])
    if phrase != AUTHOR or not tokens or tokens[0] != 'says':
        return False
    if len(tokens) == 3:
        return tokens[1] in GIVEN_FORMS and tokens[2] in SURNAME_FORMS
    return len(tokens) == 2 and any(tokens[1] == given + last for given in GIVEN_FORMS for last in SURNAME_FORMS)


@lru_cache(maxsize=3)
def decoder(label):
    choices = {'saqqara':SITE_PHONES, 'willeke':GIVEN_PHONES, 'wendrich':SURNAME_PHONES}[label]
    return grammar_decoder(choices, {}, '{term}'), choices


def measurements(audio, label, first, following, allowed):
    engine, choices = decoder(label)
    readings = []
    for left_pad, right_pad in ((.045,.015),(.065,.035)):
        left = max(0, round((first - left_pad) * RATE))
        right = min(len(audio), round((following - right_pad) * RATE)) if following < len(audio)/RATE else len(audio)
        picked, score, start, end = locate_sound(audio[left:right], engine, choices)
        if (picked not in allowed or score < .10 or end - start < .22 * RATE
                or any(start < (a+b)/2 < end for a,b in interior_gaps(audio[left:right]))):
            raise ValueError(f'Incomplete or different {label}: {choices[picked]}, {score:.3f}')
        readings.append(dict(phones=choices[picked], start=(left+start)/RATE, end=(left+end)/RATE,
                             window=[left,right], confidence=round(score,3)))
    return readings


def verify(audio, phrase, first, second):
    if not all(matches(words(s), phrase) for s in (first, second)):
        raise ValueError(f'The two readings do not preserve the words around the pyramid or its researcher: {first!r} / {second!r}')
    sequence=decode(audio)
    symbols=[s for s,_ in sequence]
    if phrase == SITE:
        # Two separately articulated stops in "step pyramid" precede the named site.
        step=next((i for i in range(len(symbols)-5) if symbols[i:i+5]==['s','t','ɛ','p','p']),None)
        town=next((i for i in range(len(symbols)-6) if symbols[i]=='s' and symbols[i+1] in {'ə','ɐ','a','ɑː'}
                   and symbols[i+2]=='k' and symbols[i+3] in {'ɑː','ɑːɹ','ɑ','aː','a'}
                   and symbols[i+4] in {'ɹ','r'} and symbols[i+5] in {'ə','ɐ','a'} and symbols[i+6]=='l'),None)
        if step is None or town is None or step>=town:
            raise ValueError('The stop in step pyramid or one of the three syllables in Saqqara is unclear')
        # Use the acoustic tail of the final vowel if a clause pause precedes "looks".
        end=sequence[town+6][1]
        for gap_start,gap_end in interior_gaps(audio):
            if sequence[town+5][1] < gap_start/RATE < end and gap_end/RATE <= end+.03:
                end=gap_start/RATE+.035
                break
        site=measurements(audio,'saqqara',sequence[town][1],end,{'saqqara','initial_a'})
        return dict(heard=[first,second], step=symbols[step:step+5], free=symbols[town:town+6], site=site)
    if phrase != AUTHOR:
        raise ValueError('Unexpected pyramid passage phrase')
    if (len(symbols)!=16 or symbols[:3]!=['s','ɛ','z'] or symbols[3] not in {'v','w','ʋ'}
            or symbols[4]!='ɪ' or symbols[5]!='l' or symbols[6] not in {'ə','ɪ','i','ᵻ'}
            or symbols[7]!='k' or symbols[8] not in {'ɐ','ə','a'}
            or symbols[9] not in {'v','w','ʋ'} or symbols[10:13]!=['ɛ','n','d']
            or symbols[13] not in {'ɹ','r'} or symbols[14:]!=['ɪ','k'] or interior_gaps(audio)):
        raise ValueError(f'The attribution is missing a syllable or consonant: {symbols}')
    given=measurements(audio,'willeke',sequence[3][1],sequence[9][1],{'soft','short_i','english_w','english_short_i'})
    last=measurements(audio,'wendrich',sequence[9][1],len(audio)/RATE,{'full','english_w'})
    return dict(heard=[first,second], free=symbols, given=given, surname=last)


def confirmed(item, phrase, tokens=None):
    if tuple(words(item.get('text', ''))) != phrase:
        return False
    proof = item.get('saqqara_reading' if phrase == SITE else 'wendrich_reading', {})
    heard = proof.get('heard', [])
    if len(heard) != 2 or not all(matches(words(text), phrase) for text in heard):
        return False
    if tokens is not None and list(tokens) not in [words(text) for text in heard]:
        return False
    if phrase == SITE:
        return (proof.get('step') == ['s','t','ɛ','p','p'] and len(proof.get('site', [])) == 2
                and all(r['phones'] in (SITE_PHONES['saqqara'], SITE_PHONES['initial_a']) for r in proof['site']))
    return (phrase == AUTHOR and len(proof.get('given', [])) == len(proof.get('surname', [])) == 2
            and all(r['phones'] in (GIVEN_PHONES[k] for k in ('soft','short_i','english_w','english_short_i')) for r in proof['given'])
            and all(r['phones'] in (SURNAME_PHONES['full'], SURNAME_PHONES['english_w']) for r in proof['surname']))
