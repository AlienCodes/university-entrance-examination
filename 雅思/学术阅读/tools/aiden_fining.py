"""Check the fine/find contrast in the sentence about recycling penalties."""
from functools import lru_cache

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode
from aiden_pronunciation import grammar_decoder, locate_sound

PHRASE = tuple('fining residents before providing those facilities'.split())
LEAD = 'The council can impose a fine.'
CONTRAST = {'fining': 'F AY N IH NG', 'finding': 'F AY N D IH NG',
            'fine': 'F AY N', 'find': 'F AY N D', 'fighting': 'F AY T IH NG'}


@lru_cache(maxsize=1)
def contrast_decoder():
    return grammar_decoder(CONTRAST, {'residents': 'R EH Z IH D AH N T S'}, '{term} residents')


def verify(audio, first, second):
    heard = [words(first), words(second)]
    if all(tuple(row) == PHRASE for row in heard):
        return None
    if any(len(row) != len(PHRASE) or row[0] not in ('finding', 'fining')
           or tuple(row[1:]) != PHRASE[1:] for row in heard):
        raise ValueError(f'The two readings disagree on residents or the rest of the clause: {heard}')
    sounds = decode(audio)
    labels = [phone for phone, _ in sounds]
    if labels[:6] != ['f', 'aɪ', 'n', 'ɪ', 'ŋ', 'ɹ'] or 'b' not in labels[6:]:
        raise ValueError(f'The independent phonemes do not resolve fining before residents: {labels}')
    before = labels.index('b', 6)
    if labels[before-3:before] != ['n', 't', 's'] or 'z' not in labels[6:before]:
        raise ValueError(f'The plural ending of residents was not heard before the next word: {labels}')
    boundary = round(sounds[before][1] * RATE)
    label, score, start, end = locate_sound(audio[:boundary], contrast_decoder(), CONTRAST)
    if label != 'fining' or score < .5 or not .20 * RATE <= end - start <= 1.2 * RATE:
        raise ValueError(f'Competing English pronunciations did not confirm fining: {label}, {score:.3f}')
    if any(start < (a + b) / 2 < end for a, b in interior_gaps(audio)):
        raise ValueError('The two syllables of fining contain a break')
    return dict(word=label, score=round(score, 4), phones=labels[:before],
                plural_sample=round(sounds[before-1][1] * RATE), samples=[start, end])


def confirmed(tokens, evidence):
    proof = evidence.get('fining_reading', {})
    phones = proof.get('phones', [])
    return (tuple(words(evidence['text'])) == PHRASE and proof.get('word') == 'fining'
            and proof.get('score', 0) >= .5 and phones[:6] == ['f', 'aɪ', 'n', 'ɪ', 'ŋ', 'ɹ']
            and phones[-3:] == ['n', 't', 's'] and len(tokens) == len(PHRASE)
            and tokens[0] in ('fining', 'finding') and tuple(tokens[1:]) == PHRASE[1:])


def after_cue(wave):
    """Remove the rehearsal at a measured silent pause, retaining all target samples."""
    import soxr
    from aiden_boundaries import independent, isolated
    from aiden_ceylonese import timed_words

    audio = soxr.resample(wave, 24000, RATE)
    timed = timed_words(audio)
    length = len(words(LEAD))
    if (len(timed) <= length or [w for w, _ in timed[:length]] != words(LEAD)
            or timed[length][0] not in ('fining', 'finding', 'fine')):
        raise ValueError('Cannot locate the complete spoken rehearsal and the start of the target')
    last_cue, target = timed[length-1][1], timed[length][1]
    for start, end in interior_gaps(audio):
        cut = (start + end) // 2
        # Require the complete lead both in the timed utterance and to the left of the cut.
        # The retained suffix then goes through the normal printed-word checks on its own.
        if last_cue < cut < target and any(words(listen(audio[:cut])) == words(LEAD)
                                            for listen in (isolated, independent)):
            sample = round(cut * 24000 / RATE)
            return wave[sample:], sample
    raise ValueError('A distinct silent boundary after the complete rehearsal was not found')
