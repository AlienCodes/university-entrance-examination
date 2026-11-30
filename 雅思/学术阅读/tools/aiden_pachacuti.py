"""Check the ruler's name and its possessive in their two printed contexts."""
from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode


TITLE = ('the', 'emperor', 'pachacuti')
DESCENDANTS = tuple('pachacutis descendants built other similar estates for their own use'.split())
PHRASES = (TITLE, DESCENDANTS)
VERSION = 'pachacuti-name-and-possessive-v1'
NAME_SOUNDS = ({'p'}, {'a', 'æ', 'ɑ'}, {'tʃ'}, {'ə', 'ɐ', 'ʌ'}, {'k'}, {'u'}, {'t', 'ɾ'}, {'i'})


def spelling(tokens):
    # Pachakuti is another spelling of the same ruler. A tapped American t
    # can be transcribed as d; its actual articulation is checked below.
    variants = {'pachakuti': 'pachacuti', 'pachakutis': 'pachacutis', 'pachakudis': 'pachacutis'}
    return [variants.get(w, w) for w in tokens]


def verify(audio, expected, first, second):
    possessive = tuple(expected) == DESCENDANTS
    pattern = NAME_SOUNDS + ({'z'}, {'d'}) if possessive else NAME_SOUNDS
    timed = timed_words(audio)
    readings = (words(first), words(second), [w for w, _ in timed])
    context = slice(1, None) if possessive else slice(None, -1)
    if len(timed) != len(expected) or readings[-1][context] != expected[context]:
        raise ValueError(f'Cannot locate Pachacuti between its printed neighbours: {readings[-1]}')
    if possessive:
        # Include the next word's onset, so its /d/ cannot supply the possessive.
        windows = [(0, timed[2][1] + RATE//2), (0, timed[2][1])]
    else:
        windows = [(0, len(audio)), (max(0, timed[-1][1] - RATE//5), len(audio))]
    checks = []
    for start, stop in windows:
        phones = [(p.rstrip('ː'), start+round(t*RATE)) for p, t in decode(audio[start:stop])]
        # Keep the /t/ or American tap between the stressed /u/ and final /i/.
        # Some shorter crops emit an extra rhotic label immediately after a tap.
        phones = [row for i, row in enumerate(phones) if not (i and row[0] == 'ɹ' and phones[i-1][0] == 'ɾ')]
        result = [i for i in range(len(phones)-len(pattern)+1)
                  if all(p in allowed for (p, _), allowed in zip(phones[i:], pattern))]
        if len(result) != 1:
            raise ValueError(f'Pachacuti needs four syllables and the printed ending: {phones}')
        i = result[0]
        if (possessive and i != 0) or (not possessive and i + len(pattern) != len(phones)):
            raise ValueError(f'Unexpected sound at the boundary of Pachacuti: {phones}')
        seq = phones[i:i+len(pattern)]
        checks.append(dict(window=[start, stop], phones=seq, samples=[seq[0][1], seq[-1][1]]))
    gaps = interior_gaps(audio)
    if not possessive and gaps:
        raise ValueError('A pause splits the short title and name the emperor Pachacuti')
    if any(a < (x+y)//2 < b for a,b in (m['samples'] for m in checks) for x,y in gaps):
        raise ValueError('A pause separates sounds inside Pachacuti or its possessive')
    if not all(spelling(tokens) == expected for tokens in readings):
        raise ValueError(f'The title, name, possessive or surrounding words differ: {first!r} / {second!r}')
    return dict(printed=expected[0] if possessive else expected[-1], possessive=possessive, readings=checks)


def confirmed_edge(item, expected, index):
    expected = tuple(expected)
    if ((expected, index) not in ((TITLE, -1), (DESCENDANTS, 0))
            or any(tuple(spelling(words(item.get(reader, '')))) != expected for reader in ('heard', 'second_heard'))):
        return False
    proof = item.get('pachacuti_reading', {})
    possessive = expected == DESCENDANTS
    pattern = NAME_SOUNDS + ({'z'}, {'d'}) if possessive else NAME_SOUNDS
    readings = proof.get('readings', [])
    return (proof.get('possessive') is possessive and len(readings) == 2
            and all(len(r['phones']) == len(pattern) and all(phone in group
                    for (phone, _), group in zip(r['phones'], pattern)) for r in readings))
