"""Replay the source, dictionary and speaker comparisons for the two art researchers."""
import hashlib
import json
from pathlib import Path

from aiden_boundaries import RATE, independent, interior_gaps, isolated, words
from aiden_word_review import same_words


VERSION = 'art-researchers-recorded-names-v1'
EVIDENCE = Path('审校/Aiden/13-6/阶段存档/11月30日艺术篇两位研究者与成片原音复核.json')
SOURCES = {
    15: ('df220f8e8d3e014ad7ae53f3dcaff21d56543da0742c1469e6f9f18ad966fd2e',
         'fdaab5c4a02b710ed89298a5c6189b51d130d129bc1f8d923df8125e56072111'),
    25: ('84a91a0376cef1c8fe42b8b3a996d841981b98c2aff1a33f0c6369b91c9cad9c',
         'adce919216e0e75dd2fc2d91fe07be7ac2df02fb260be3e699a485ce3628ec6c'),
}


def applies(clip):
    return (clip.get('phrase') == 2 and clip.get('sentence') in SOURCES and
            (clip.get('source_take_sha256'), clip.get('decoded_sha256')) == SOURCES[clip['sentence']])


def check_phones(number, windows):
    if len(windows) != 2 or windows[0]['stop'] == windows[1]['stop']:
        raise ValueError('The name needs two distinct acoustic readings')
    consonants = set()
    for window in windows:
        phones = [p for p, _ in window['phones']]
        if number == 25:
            if phones[:12] != ['æ','l','ɪ','k','s','f','ɔːɹ','s','aɪ','θ','ʌ','v']:
                raise ValueError('The full name Alex Forsythe or its transition into “of” differs')
            continue
        if phones[:7] != ['p','ɛ','p','ɚ','ɹ','ᵻ','l'] or phones[7:9] not in (['ə','n'], ['æ','n']):
            raise ValueError('Pepperell or the onset of “and” differs')
        end = next((i for i in range(9, min(12, len(phones))) if phones[i:i+3] == ['ɪ','z','k']), None)
        if end is None or phones[9:end] not in (['d','h'], ['d'], ['h'], []):
            raise ValueError('The pronoun or the transition into “collaborators” differs')
        consonants.update(phones[9:end])
    if number == 15 and not {'d','h'} <= consonants:
        raise ValueError('The two readings do not confirm both “and” and “his”')


def check_final_th(audio, phones):
    import numpy as np
    from scipy.signal import butter, sosfilt

    # The open recognizer still reported a theta after removing it from the
    # real clip. Verify the sustained unvoiced friction before the vowel in “of”.
    high = sosfilt(butter(3, [950, 7400], fs=RATE, btype='bandpass', output='sos'), audio)
    frame = round(.02 * RATE)
    begin = round(phones[9][1] * RATE) - frame
    end = round(phones[10][1] * RATE)
    consecutive = longest = 0
    for start in range(begin, end-frame+1, frame):
        part = slice(start, start+frame)
        power = float(np.mean(high[part] ** 2))
        total = float(np.mean(audio[part] ** 2))
        if power >= 10 ** -6.2 and power >= .25 * total:
            consecutive += 1
            longest = max(longest, consecutive)
        else:
            consecutive = 0
    if longest < 3:
        raise ValueError('The last th of Forsythe lacks the measured frication before “of”')
    return longest * 20


def verify(clip, audio):
    number = clip['sentence']
    digest = hashlib.sha256(audio.astype('<f4').tobytes()).hexdigest()
    if not applies(clip) or digest != clip['decoded_sha256']:
        raise ValueError('Different final samples require a fresh review')
    data = (Path(__file__).resolve().parents[1] / EVIDENCE).read_bytes()
    proof = json.loads(data)
    layers = proof['recordings']
    if (layers[f'{number}/FLAC']['file_sha256'], layers[f'{number}/AAC']['pcm_sha256']) != SOURCES[number]:
        raise ValueError('The measured source and final audio differ from this clip')
    for kind in ('FLAC', 'MP3', 'AAC'):
        check_phones(number, layers[f'{number}/{kind}']['windows'])
    # Both names occur at the start. The following vowel marks the end of the name.
    window = layers[f'{number}/AAC']['windows'][0]
    limit = window['phones'][7 if number == 15 else 10][1]
    if any(left / RATE < limit for left, _ in interior_gaps(audio)):
        raise ValueError('Silence interrupts the name in the final AAC')
    first, second = isolated(audio), independent(audio)
    a, b, target = words(first), words(second), words(clip['text'])
    if number == 25:
        check_final_th(audio, window['phones'])
        for heard in (a,b):
            if (heard[:2] != ['alex','forsyth'] or target[:2] != ['alex','forsythe'] or
                    not same_words(target[2:], heard[2:])):
                raise ValueError('The full reading differs outside the measured Forsythe spelling')
    elif (not a or a[0] not in {'pepperel','pepperil','pepperell'} or target[:4] != ['pepperell','and','his','collaborators']
          or not same_words(target[1:], a[1:]) or 'collaborators' not in b
          or not same_words(target[3:], b[b.index('collaborators'):])):
        raise ValueError('The full reading differs outside the measured Pepperell attribution')
    return dict(heard=[first, second], evidence=EVIDENCE.as_posix(), evidence_sha256=hashlib.sha256(data).hexdigest())
