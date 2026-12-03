"""Check all three names of the astronomer and the vowel before the next phrase."""
import re

PHRASE = ('johann', 'franz', 'encke')
VERSION = 'johann-franz-encke-v2'
PADDING_MS = (0, 80, 160)
# Cambridge gives Franz a voiceless ending and Encke a stressed first
# syllable followed by /ŋkə/. Read the whole name through to its last vowel.
SOUNDS = re.compile(r'j (?:oʊ|oː|o) h (?:a|ɑː?|æ) n f (?:ɹ|r|ʁ) (?:a|ɑː?|æ) n (?:t )?s ɛ ŋ k ə')


def name_words(tokens):
    if len(tokens) not in (2, 3) or tokens[0] not in {'johann', 'johan', 'yohan'}:
        return False
    # The second recognizer writes "Franzenka" for the connected names in the
    # mastered recording. The three phoneme windows still require /ns ɛŋkə/.
    following = ''.join(tokens[1:])
    return following in {'franzencke', 'franzenke', 'franzenka', 'franzanka', 'franzeenke', 'franzeenka'}


def confirmed(proof):
    windows = proof.get('windows', [])
    return (len(windows) == len(PADDING_MS)
            and [w.get('padding_ms') for w in windows] == list(PADDING_MS)
            and all(SOUNDS.fullmatch(w.get('phones', ''))
                    and 0 <= w.get('vowel', -1) <= w.get('speech_end', -1) - .06 for w in windows))


def verify(audio, text, first):
    import numpy as np
    from aiden_boundaries import RATE, independent, interior_gaps, words
    from aiden_ceylonese import timed_words
    from aiden_indus_names import decode

    if tuple(words(text)) != PHRASE or interior_gaps(audio):
        raise ValueError('The three names Johann Franz Encke must be one connected phrase')
    second = independent(audio)
    timed = [w for w, _ in timed_words(audio)]
    if not all(name_words(tokens) for tokens in (words(first), words(second), timed)):
        raise ValueError(f'The complete name Johann Franz Encke was not located: {first!r} / {second!r}')
    active = np.flatnonzero(np.abs(audio) > max(.002, .04 * float(np.max(np.abs(audio)))))
    if not active.size:
        raise ValueError('No audible name in the Encke excerpt')
    end = (int(active[-1]) + 1) / RATE
    windows = []
    for ms in PADDING_MS:
        pad = round(ms * RATE / 1000)
        symbols = decode(np.pad(audio, pad))
        phones = ' '.join(phone for phone, _ in symbols)
        if not SOUNDS.fullmatch(phones):
            raise ValueError(f'The sounds in Johann, Franz or Encke differ: {phones}')
        windows.append(dict(padding_ms=ms, phones=phones, vowel=symbols[-1][1] - pad/RATE, speech_end=end))
    proof = dict(windows=windows)
    if not confirmed(proof):
        raise ValueError('The last unstressed vowel of Encke is incomplete')
    return dict(text=text, heard=first, second_heard=second, checked_internal_gaps=[], encke_name=proof)
