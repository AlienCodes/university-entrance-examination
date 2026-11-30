"""Hear the verb inflection and the contrasting toe words in the lizard passage."""
from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_word_review import same_words


PHRASE = tuple('the toed species re evolved toes from toeless ancestors and'.split())
# The final /d/ of re-evolved precedes the /t/ of toes. Toads would add
# a second /d/ between the diphthong and the following /z/.
CORE = ('ɹ iː ɪ v ɑː|ɔː l v d t oʊ z f ɹ ʌ|ə m t oʊ l ɪ|ə s æ n').split()
OPENING = 'ð ə t oʊ d s p iː s|ʃ i z'.split()
ENDING = 'æ n s ɛ s t ɚ z æ|ə n d'.split()


def matches(phones, expected):
    return len(phones) == len(expected) and all(p in e.split('|') for p, e in zip(phones, expected))


def spoken_context(tokens):
    if (not same_words(['the', 'toed', 'species'], tokens[:3]) or tokens[-4:-3] != ['from']
            or tokens[-2:] != ['ancestors', 'and']):
        raise ValueError(f'The surrounding words of the lizard phrase differ: {tokens}')
    verb = ''.join(tokens[3:-5])
    if (verb not in {'reevolved', 'reevolve', 'revolved', 'revolve'}
            or tokens[-5] not in {'toes', 'tows', 'toad', 'toads'}
            or tokens[-3] not in {'toeless', 'tolless', 'tollis', 'toless', 'tolis',
                                 'toalous', 'tolus', 'tollus', 'toelus', 'tolas', 'toaless'}):
        raise ValueError(f'The verb or toe words of the lizard phrase differ: {tokens}')
    return verb == 'reevolved' and tokens[-5] in {'toes', 'tows'}


def measure(events, offset):
    labels = [p for p, _ in events]
    starts = [i for i, p in enumerate(labels) if p == 'ɹ' and matches(labels[i:i+len(CORE)], CORE)]
    if len(starts) != 1:
        raise ValueError('Cannot confirm re-evolved toes from toeless ancestors: ' + ' '.join(labels))
    start = starts[0]
    result = {}
    for word, left, right in (('re-evolved', 0, 8), ('toes', 8, 11), ('from', 11, 15), ('toeless', 15, 20)):
        section = events[start+left:start+right]
        result[word] = dict(phones=' '.join(phone for phone, _ in section),
                            start=round(offset+section[0][1], 3),
                            last_phone=round(offset+section[-1][1], 3),
                            end=round(offset+events[start+right][1], 3))
    return start, result


def verify(audio, first, second, timed):
    transcriptions = [words(first), words(second), [word for word, _ in timed]]
    readings = [spoken_context(tokens) for tokens in transcriptions]
    if not any(readings[:2]):
        raise ValueError('Neither complete reading heard the printed past tense followed by toes')

    whole = decode(audio)
    labels = [p for p, _ in whole]
    index, full = measure(whole, 0.)
    if not matches(labels[:index], OPENING) or not matches(labels[index+20:], ENDING):
        raise ValueError('The opening or ending of the lizard phrase is incomplete: ' + ' '.join(labels))
    # Clip inside species and ancestors. The independent decode retains a
    # neighbour across both transitions and the complete central four words.
    left = max(0, round((whole[index-1][1]-.08)*RATE))
    right = min(len(audio), round((whole[index+22][1]+.04)*RATE))
    _, middle = measure(decode(audio[left:right]), left/RATE)
    gaps = [(a+b)/(2*RATE) for a, b in interior_gaps(audio)]
    for word in full:
        if any(abs(full[word][edge]-middle[word][edge]) > .08 for edge in ('start', 'last_phone', 'end')):
            raise ValueError(f'The two acoustic windows disagree on the sounds of {word}')
        if any(row[word]['start'] < gap < row[word]['last_phone'] for row in (full, middle) for gap in gaps):
            raise ValueError(f'An internal pause interrupts {word}')
    return 'toeless_reading', dict(name='toeless', readings=[full['toeless'], middle['toeless']],
                                   windows=[dict(start=0., end=len(audio)/RATE, words=full),
                                            dict(start=left/RATE, end=right/RATE, words=middle)])
