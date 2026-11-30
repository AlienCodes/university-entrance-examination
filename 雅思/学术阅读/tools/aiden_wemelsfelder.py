"""Check both labiodental consonants and the surrounding words of the psychologist's name."""
from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode


PHRASE = tuple('psychologist francoise wemelsfelder speculates that our over connected '
               'lifestyles might even be a new source of boredom'.split())
VERSION = 'wemelsfelder-phonemes-v1'
GIVEN = 'f ɹ æ|a n s w ɑː z'.split()
# In both published radio introductions, the intervening sibilant may be /s/
# or /z/. The two /v/ sounds and the ending /ɛldɚ/ distinguish the surname.
SURNAME = 'v ɛ m əl s|z v ɛ l d ɚ'.split()
FOLLOWING = 's p ɛ k'.split()
SPELLINGS = {
    ('francoise', 'wemelsfelder'), ('francoise', 'vemelsfelder'),
    ('francoise', 'vemmelsfelder'), ('francoise', 'wemmelsfelder'),
    ('franz', 'waz', 'vemelswelder'), ('franz', 'waz', 'vimelswelder'),
}


def printed_words(tokens):
    tokens = list(tokens)
    if tokens[:1] != ['psychologist'] or tokens.count('speculates') != 1:
        return tokens
    following = tokens.index('speculates')
    if tuple(tokens[1:following]) in SPELLINGS:
        tokens[1:following] = ['francoise', 'wemelsfelder']
    for i in range(1, len(tokens) - 1):
        if tokens[i-1:i+2] == ['our', 'overconnected', 'lifestyles']:
            tokens[i:i+1] = ['over', 'connected']
            break
    return tokens


def measure(events, offset):
    # A syllabic l and a schwa followed by l are transcriptions of the same
    # unstressed syllable between the two voiced fricatives.
    joined = []
    for phone, onset in events:
        if phone == 'l' and joined and joined[-1][0] == 'ə':
            joined[-1] = ('əl', joined[-1][1])
        else:
            joined.append((phone, onset))
    expected = GIVEN + SURNAME + FOLLOWING
    matches = [i for i in range(len(joined) - len(expected) + 1)
               if all(joined[i+j][0] in choices.split('|') for j, choices in enumerate(expected))]
    if len(matches) != 1:
        raise ValueError('The given name, both v sounds, or the link to speculates is unclear: '
                         + ' '.join(p for p, _ in joined))
    i = matches[0]
    surname = i + len(GIVEN)
    following = surname + len(SURNAME)
    return dict(given_start=round(offset + joined[i][1], 3),
                start=round(offset + joined[surname][1], 3),
                second_v=round(offset + joined[surname+5][1], 3),
                end=round(offset + joined[following][1], 3),
                phones=' '.join(p for p, _ in joined[i:following]),
                next_word='speculates')


def verify(audio, first, second, timed):
    for tokens in (words(first), words(second), [w for w, _ in timed]):
        if tuple(printed_words(tokens)) != PHRASE:
            raise ValueError(f'The psychologist or the rest of the printed sentence differs: {tokens}')
    whole = measure(decode(audio), 0.)
    begin = max(0, round((whole['given_start'] - .19) * RATE))
    end = min(len(audio), round((whole['end'] + .60) * RATE))
    local = measure(decode(audio[begin:end]), begin / RATE)
    if any(abs(whole[k] - local[k]) > .09 for k in ('given_start', 'start', 'second_v', 'end')):
        raise ValueError('The two windows disagree on the boundaries of Françoise Wemelsfelder')
    if any(whole['given_start'] < (a+b)/(2*RATE) < whole['end'] for a, b in interior_gaps(audio)):
        raise ValueError('A pause interrupts the given name, the surname or its link to speculates')
    return 'wemelsfelder_reading', dict(name='wemelsfelder', readings=[whole, local],
                                        heard=[first, second],
                                        windows=[[0, len(audio)], [begin, end]])
