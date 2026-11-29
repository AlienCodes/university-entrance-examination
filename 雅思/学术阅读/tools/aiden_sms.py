"""Verify the five spoken letters in the text-message example in C9T3P3."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_pronunciation import grammar_decoder, locate_sound


INTRO = ('as', 'mobile', 'phone', 'text', 'messages', 'like')
CLAUSE = (*INTRO, 'i', 'cn', 'c', 'u', 'show')
LETTERS = ('AY', 'S IY', 'EH N', 'S IY', 'Y UW')
FORMS = {'complete': ' '.join(LETTERS), 'expanded': 'AY K AE N S IY Y UW',
         'reduced': 'AY K AH N S IY Y UW', 'transposed': 'AY EH N S IY S IY Y UW',
         'bare_n': 'AY S IY N S IY Y UW'}
for i in range(len(LETTERS)):
    FORMS[f'missing{i}'] = ' '.join(LETTERS[:i] + LETTERS[i + 1:])


def matches_transcript(tokens):
    if tuple(tokens[:len(INTRO)]) != INTRO or tokens[-1:] != ['show']:
        return False
    spelled = {'eye': 'i', 'see': 'c', 'en': 'n', 'you': 'u'}
    return ''.join(spelled.get(t, t) for t in tokens[len(INTRO):-1]) == 'icncu'


@lru_cache(maxsize=2)
def decoder(in_context):
    context = {'like': 'L AY K', 'show': 'SH OW'} if in_context else {}
    return grammar_decoder(FORMS, context, 'like {term} show' if in_context else '{term}')


def verify(audio, first, second):
    timed = timed_words(audio)
    if not all(matches_transcript(tokens) for tokens in (words(first), words(second), [t for t, _ in timed])):
        raise ValueError('The two full readings and the timed reading must contain I C N C U and its full printed context')
    onset, following = timed[len(INTRO)][1], timed[-1][1]
    windows = ((False, max(0, onset-round(.11*RATE)), min(len(audio), following+round(.05*RATE))),
               (True, max(0, timed[len(INTRO)-1][1]-round(.13*RATE)), len(audio)))
    spans = []
    for in_context, low, high in windows:
        choice, _, start, end = locate_sound(audio[low:high], decoder(in_context), FORMS)
        if choice != 'complete':
            raise ValueError(f'The SMS recording matches {choice} in the five-letter comparison')
        spans.append([low+start, low+end])
    if any(abs(a-b) > round(.12*RATE) for a, b in zip(*spans)):
        raise ValueError('The two measured five-letter spans disagree')
    start, end = min(s[0] for s in spans), max(s[1] for s in spans)
    if any(start+round(.02*RATE) < (a+b)/2 < end-round(.02*RATE) for a,b in interior_gaps(audio)):
        raise ValueError('The SMS letters have a sustained interruption inside the recorded sequence')
    return dict(letters='I C N C U', phones=FORMS['complete'], windows=spans,
                seconds=[round(start/RATE, 3), round(end/RATE, 3)])
