"""Verify Peter Toohey's name and the following university affiliation."""
from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode


PHRASE = tuple('peter toohey at the university of calgary'.split())
VERSION = 'toohey-phonemes-v1'
SPELLINGS = {'toohey', 'tuy', 'tui', 'tuwey', 'tuwe', 'tuewe'}


def measure(events, offset):
    phones = [p for p, _ in events]
    if phones[:6] != ['p', 'iː', 'ɾ', 'ɚ', 't', 'uː'] or phones[6:7] not in (['i'], ['iː']):
        raise ValueError(f'Peter Toohey needs connected /tuːi/ after the given name: {phones}')
    if phones[7:8] not in (['æ'], ['ə']):
        raise ValueError(f'The surname does not link to the vowel in at: {phones}')
    # The weak article can merge with the stop in "at the University".
    for link in (['t','ð','ə','j','uː'], ['t','ə','j','uː'], ['ð','ə','j','uː']):
        if phones[8:8+len(link)] == link:
            university = 8 + len(link) - 2
            return dict(surname=round(offset+events[4][1], 3),
                        last_vowel=round(offset+events[6][1], 3),
                        at=round(offset+events[7][1], 3),
                        university=round(offset+events[university][1], 3),
                        phones=' '.join(phones[:university+2]))
    raise ValueError(f'The link from Peter Toohey to the University is unclear: {phones}')


def verify(audio, first, second, timed):
    for stream in (words(first), words(second), [w for w, _ in timed]):
        if (len(stream) != len(PHRASE) or stream[0] != 'peter' or stream[1] not in SPELLINGS
                or tuple(stream[2:]) != PHRASE[2:]):
            raise ValueError(f'The printed name or the University of Calgary attribution differs: {stream}')
    whole = measure(decode(audio), 0.)
    stop = min(len(audio), round((whole['university'] + .50)*RATE))
    local = measure(decode(audio[:stop]), 0.)
    if any(abs(whole[k] - local[k]) > .09 for k in ('surname','last_vowel','at','university')):
        raise ValueError('The two waveform windows disagree on the name or its following words')
    if any(whole['surname'] < (a+b)/(2*RATE) < whole['university'] for a,b in interior_gaps(audio)):
        raise ValueError('A pause separates the name from the university affiliation')
    return 'toohey_reading', dict(name='toohey', readings=[whole, local], heard=[first, second],
                                 windows=[[0,len(audio)], [0,stop]])
