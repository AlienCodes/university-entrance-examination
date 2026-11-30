"""Check the distinct dictionary readings of cinchona tree in the Perkin passage."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound
from aiden_surnames import forms


PHRASE = tuple(words('The drug is derived from the bark of the cinchona tree,'))
VERSION = 'cinchona-tree-in-perkin-v2'
VARIANTS = {k:v for k,v in forms(('S IH NG','S IH N','S IH','SH IH N','JH IH N','S AE N','S EH N',''),
                                  ('K OW','CH OW','K AA','K AH','K IY','G OW','OW',''),
                                  ('N AH','N IH','N','AH','')).items() if v}


@lru_cache(maxsize=2)
def decoder(surrounding):
    context = {'the':'DH AH', 'of':'AH V', 'tree':'T R IY'}
    return grammar_decoder(VARIANTS, context, '[of] [the] {term} [tree]' if surrounding else '{term}')


def normal_words(tokens):
    if tokens[-1:] == ['synconatry']:
        return [*tokens[:-1], 'cinchona', 'tree']
    if tokens[-2:] in (['cincona','tree'], ['sincona','tree']):
        return [*tokens[:-2], 'cinchona', 'tree']
    return tokens


def verify(audio, first, second):
    import numpy as np
    from aiden_indus_names import decode

    stamps = timed_words(audio)
    if any(tuple(normal_words(stream)) != PHRASE
           for stream in (words(first), words(second), [p for p,_ in stamps])):
        raise ValueError('The words around cinchona tree differ from the printed passage')
    left = max(0, stamps[-3][1]-round(.015*RATE))
    def measure(lo, hi, context):
        key, score, start, end = locate_sound(audio[lo:hi], decoder(context), VARIANTS)
        return dict(phones=VARIANTS[key], confidence=round(score,3), start=(lo+start)/RATE, end=(lo+end)/RATE)
    context = measure(left,len(audio),True)
    name = measure(max(0,round((context['start']-.03)*RATE)),min(len(audio),round((context['end']+.04)*RATE)),False)
    spans = [context,name]
    allowed = {f'S IH {nasal} {stop} OW N {weak}' for nasal in ('N','NG') for stop in ('K','CH') for weak in ('IH','AH')}
    if any(s['phones'] not in allowed or s['confidence'] < .14 or not .39 <= s['end']-s['start'] <= 1.05 for s in spans):
        raise ValueError('The competing readings do not establish the consonants and stressed vowel of cinchona: '+
                         ', '.join(s['phones'] for s in spans))
    windows = []
    for lo in (0,left):
        obs = [(p,t+lo/RATE) for p,t in decode(audio[lo:])]
        vowel_transition = None
        if ([p for p,_ in obs[-2:]] == ['iː','i'] and
                0 < obs[-1][1] - obs[-2][1] <= .021):
            # On the full AAC the open model changes its length mark in one
            # frame of the sustained vowel in “tree”. Check for continuous
            # energy around the change before counting both labels as one.
            middle = round(obs[-1][1]*RATE)
            samples = audio[middle-320:middle+320]
            if len(samples) == 640:
                power = np.mean(samples.reshape(4,160).astype('float64')**2,axis=1)
                if power.min() > max(1e-5, power.max()*.1):
                    vowel_transition = dict(labels=obs[-2:], rms_dbfs=[round(float(10*np.log10(v)),2) for v in power])
                    obs = obs[:-1]
        ph = [p for p,_ in obs]
        if (len(ph) < 10 or ph[-10:-8] != ['s','ɪ'] or ph[-8] not in ('n','ŋ') or ph[-7] not in ('k','tʃ')
                or ph[-6:-4] != ['oʊ','n'] or ph[-4] not in ('ə','ɐ') or ph[-3:-1] != ['t','ɹ']
                or ph[-1] not in ('i','iː')):
            raise ValueError('Open phonemes do not establish the complete cinchona tree')
        stop = 'K' if ph[-7] == 'k' else 'CH'
        if (any(s['phones'].split()[3] != stop for s in spans)
                or abs(obs[-10][1]-context['start']) > .12 or abs(obs[-3][1]-context['end']) > .12
                or any(obs[-10][1] < (a+b)/(2*RATE) < obs[-3][1] for a,b in interior_gaps(audio))):
            raise ValueError('The cinchona consonant or its timing disagrees across the two acoustic methods')
        windows.append(dict(start_sample=lo, phones=ph[-10:], start=obs[-10][1],
                            stressed_vowel=obs[-6][1], tree_onset=obs[-3][1]))
        if vowel_transition is not None:
            windows[-1]['tree_vowel_length_labels'] = vowel_transition
    if abs(windows[0]['stressed_vowel']-windows[1]['stressed_vowel']) > .065:
        raise ValueError('The windows locate different stresses in cinchona')
    return dict(acoustic_competitions=spans,unprompted=windows)
