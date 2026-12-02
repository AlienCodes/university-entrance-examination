"""Verify both names in the Antwerp attribution, including the unstressed particle."""
import re

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode


START = ('studies', 'conducted', 'by')
END = ('of', 'the', 'university', 'of', 'antwerp')
PHRASE = (*START, 'carolyn', 'declerck', *END)
VERSION = 'declerck-antwerp-v1'
SURNAMES = {('declerck',), ('deklerk',), ('declerk',), ('de', 'clerck'), ('de', 'clerk'),
            ('de', 'klerk'), ('de', 'clerc')}
# Cambridge's US Carolyn ends in /lɪn/. The US dictionary reading of
# de Klerk has a weak particle and both stops around the stressed syllable.
NAME = re.compile(r'(?<=aɪ )k æ [ɹr] (?:ɪ|ə) l ɪ n d ə k l (?:ɜː|ɝ|ɚ) k(?= (?:ʌ|ə|ɐ)(?: |$))')


def matches_credit(tokens):
    return (tuple(tokens[:3]) == START and tuple(tokens[-5:]) == END
            and tokens[3:4] in (['carolyn'], ['caroline']) and tuple(tokens[4:-5]) in SURNAMES)


def verify(audio, text, first):
    second = independent(audio)
    timed = timed_words(audio)
    if not all(matches_credit(tokens) for tokens in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError('The speaker, wording or university in the Antwerp attribution differs')
    before, after = timed[2][1], timed[-5][1]
    windows = []
    for lead, tail in ((-.12, .04), (.08, .08)):
        start = max(0, before + round(lead * RATE))
        stop = min(len(audio), after + round(tail * RATE))
        phones = decode(audio[start:stop])
        phonetic = ' '.join(phone for phone, _ in phones)
        match = NAME.search(phonetic)
        if match is None:
            raise ValueError(f'Incomplete or different Carolyn DeClerck between by and of: {phonetic}')
        index = len(phonetic[:match.start()].split())
        last = index + len(match.group().split())
        windows.append(dict(start_sample=start, stop_sample=stop, phones=match.group(),
                            start=start / RATE + phones[index][1],
                            end=start / RATE + phones[last][1]))
    pauses = []
    for begin, finish in interior_gaps(audio):
        if begin / RATE < max(w['end'] for w in windows) and finish / RATE > min(w['start'] for w in windows):
            raise ValueError('A pause interrupts Carolyn DeClerck')
        pad = min(round(.08 * RATE), (finish - begin) // 2)
        for read in (isolated, independent):
            left = words(read(audio[:begin + pad]))
            right = words(read(audio[finish - pad:]))
            if not left or not right or not matches_credit(left + right):
                raise ValueError('Unconfirmed words at a pause in the Antwerp attribution')
        pauses.append([begin / RATE, finish / RATE])
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=pauses,
                antwerp_name=dict(windows=windows))
