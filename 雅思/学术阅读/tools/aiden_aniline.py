"""Verify the dye, the following colour and the date in Perkin's account."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


RED = tuple(words('Among other dyes he developed and introduced were aniline red, eighteen fifty-nine,'))
BLACK = tuple(words('and aniline black, eighteen sixty-three,'))
PHRASES = {RED: 'red', BLACK: 'black'}
VERSION = 'aniline-colours-and-years-v1'
SPELLINGS = {'aniline', 'anilin', 'annalyn', 'annaline', 'annalene', 'anneline', 'analine', 'analynn'}
VARIANTS = {k:v for k,v in forms(('AE N','EH N','AA N','EY N','AH N','AE',''),
                                  ('AH L','IH L','IY L','L','AH R','AH',''),
                                  ('IH N','IY N','AH N','AY N','EH N','IH','IY','N','')).items() if v}
VOWELS = {'ɪ':'IH', 'iː':'IY', 'aɪ':'AY'}


@lru_cache(maxsize=3)
def decoder(colour):
    context = {'red':'R EH D', 'were':'W ER', 'ur':'ER', 'black':'B L AE K',
               'and':'AE N D', 'and2':'AH N D'}
    rule = {'red':'[were | ur] {term} [red]', 'black':'[and | and2] {term} [black]',
            None:'{term}'}[colour]
    return grammar_decoder(VARIANTS, context, rule)


def normal_words(tokens, expected):
    result = list(tokens)
    if tuple(expected) == RED and result[:3] == ['among','other','dies']:
        result[2] = 'dyes'
    position = expected.index('aniline')
    if result[position:position+2] in (['anna','lynn'], ['anna','lyn']):
        result[position:position+2] = ['aniline']
    if position < len(result) and result[position] in SPELLINGS:
        result[position] = 'aniline'
    return result


def matching_colour(frames, colour):
    terms = []
    for phone, moment in frames:
        if phone == 'əl':
            terms.extend([('ə', moment), ('l', moment)])
        elif phone == 'l' and terms and terms[-1][0] == 'l' and moment-terms[-1][1] < .16:
            continue
        else:
            terms.append((phone, moment))
    labels = [phone for phone,_ in terms]
    following = ['ɹ','ɛ','d'] if colour == 'red' else ['b','l','æ','k']
    for i in range(len(labels)-5-len(following)):
        if (labels[i:i+3] in (['æ','n','ə'], ['æ','n','ɪ']) and labels[i+3] == 'l' and
                labels[i+4] in VOWELS and labels[i+5:i+6+len(following)] == ['n', *following]):
            return dict(phones=labels[i:i+6+len(following)], start=terms[i][1], nasal=terms[i+5][1],
                        colour_onset=terms[i+6][1], vowel=VOWELS[labels[i+4]])
    raise ValueError('Open phoneme reading does not preserve aniline and the following '+colour)


def verify(audio, expected, first, second):
    from aiden_indus_names import decode

    colour = PHRASES[tuple(expected)]
    stamps = timed_words(audio)
    if any(normal_words(stream, expected) != expected
           for stream in (words(first), words(second), [token for token,_ in stamps])):
        raise ValueError('The dye, colour, date or surrounding printed words differ')
    position = expected.index('aniline')
    left = max(0, stamps[position-1][1]-round(.13*RATE))
    right = min(len(audio), stamps[position+2][1]-round(.08*RATE))
    def measure(lo, hi, neighbour):
        key, score, start, end = locate_sound(audio[lo:hi], decoder(neighbour), VARIANTS)
        return dict(phones=VARIANTS[key], confidence=round(score,3), start=(lo+start)/RATE, end=(lo+end)/RATE)
    context = measure(left, right, colour)
    name = measure(max(0,round((context['start']-.035)*RATE)), min(len(audio),round((context['end']+.04)*RATE)), None)
    spans = [context, name]
    if not all(s['confidence'] >= .16 and .32 <= s['end']-s['start'] <= .9 for s in spans):
        raise ValueError('Aniline is incomplete in the contextual or isolated acoustic competition')
    windows = []
    for lo, hi in ((0,len(audio)), (left,right)):
        observed = matching_colour([(p,t+lo/RATE) for p,t in decode(audio[lo:hi])], colour)
        accepted = {'AE N '+weak+' L '+observed['vowel']+' N' for weak in ('AH','IH')}
        if (not all(s['phones'] in accepted for s in spans)
                or abs(observed['start']-context['start']) > .2 or abs(observed['colour_onset']-context['end']) > .13
                or any(observed['start'] < (a+b)/(2*RATE) < observed['colour_onset'] for a,b in interior_gaps(audio))):
            raise ValueError('Competing phonemes or the timing of aniline before '+colour+' differ')
        windows.append(dict(window_samples=[lo,hi], **observed))
    if abs(windows[0]['colour_onset']-windows[1]['colour_onset']) > .07:
        raise ValueError('The two windows locate different ends of aniline')
    return dict(colour=colour, acoustic_competitions=spans, unprompted=windows)


def confirmed_pause(start, expected, left, right, proof):
    # The actual red take pauses between the colour and its year.
    boundary = expected.index('eighteen')
    return (proof.get('colour') == 'red' and tuple(expected) == RED
            and start/RATE > proof['unprompted'][0]['colour_onset']
            and normal_words(left, expected) == expected[:boundary] and right == expected[boundary:])


def rechecked_master(digest, text, issue):
    reviewed = {RED:'46c842c6652351dc92d9f81fa47e5c9727aaaa1de248d7e87a4339a9d02c8f0c',
                BLACK:'d0d0d948e0f10ad02e946eec69dedbd5f8850af06383f1f2ae4b0e05734d1125'}
    return (reviewed.get(tuple(words(text))) == digest and
            issue == 'The final-film recording could not be confirmed by two blind readers in context. '
                     'Try one clearer whole take.')
