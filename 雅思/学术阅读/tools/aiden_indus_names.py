"""Check the two disputed proper-name passages in the Indus reading."""
from pathlib import Path

import numpy as np

from aiden_boundaries import RATE, interior_gaps, words
from aiden_turkish import recognizer


MODEL = Path(__file__).resolve().parents[3] / 'tools/tts/models/ielts-phoneme-ctc'
SURNAME = ['h', 'oʊ', 'd', 'ɛ', 'l']
ATTRIBUTION = SURNAME + ['æ', 'd', 'z']
AFFILIATION = tuple('together with doctor ravindanath singh of banaras hindu university in india'.split())


def decode(audio):
    if len(audio) < 400:
        raise ValueError('The clipped surname contains less than one model frame')
    session, vocab = recognizer(MODEL)
    samples = ((audio - audio.mean()) / np.sqrt(audio.var() + 1e-7))[None].astype('float32')
    inputs = {'input_values': samples}
    if any(port.name == 'attention_mask' for port in session.get_inputs()):
        inputs['attention_mask'] = np.ones(samples.shape, dtype='int64')
    logits = session.run(None, inputs)[0][0]
    symbols = logits.argmax(axis=1)
    onsets = np.flatnonzero(np.r_[True, symbols[1:] != symbols[:-1]] & (symbols != 0))
    return [(vocab[int(symbols[i])], int(i)*320/RATE) for i in onsets]


def verify_attribution(audio, first, second, timed):
    readings = [words(first), words(second), [w for w, _ in timed]]
    names = {'hodell', 'hodel', 'hoddell', 'hodele', 'hodill', 'haudel'}
    for reading in readings:
        if len(reading) != 2 or reading[0] not in names | {'odell', 'podel'} or reading[1] != 'adds':
            raise ValueError(f'Unclear name or missing “adds” in {reading!r}')
    if not any(reading[0] in names for reading in readings[:2]):
        raise ValueError('Both full readings lost the initial h of Hodell')

    # Keep the transition into the next vowel in both windows. Cutting at the
    # nominal ASR boundary alone can change how CTC transcribes the vowel.
    full = decode(audio)
    if [phone for phone, _ in full] != ATTRIBUTION:
        raise ValueError(f'The complete unprompted reading differs: {full}')
    # Start the second decode at the same real onset and end midway through
    # the vowel in “adds”, keeping the surname whole and omitting the final dz.
    cut = round((full[5][1] + full[6][1])*RATE/2)
    if not 0 < cut < len(audio):
        raise ValueError('The two words cannot be measured in distinct windows')
    guards = interior_gaps(audio)
    measurements = []
    for phones, full_phrase in ((full, True), (decode(audio[:cut]), False)):
        labels = [phone for phone, onset in phones]
        if ((full_phrase and labels != ATTRIBUTION) or
                (not full_phrase and (len(labels) < 6 or labels != ATTRIBUTION[:len(labels)]))):
            raise ValueError(f'Unprompted phoneme reading of “Hodell adds” differs: {labels}')
        start, end = phones[0][1], phones[5][1]
        if end - start < .25 or any(start < (a+b)/(2*RATE) < end for a,b in guards):
            raise ValueError('The recorded surname is shortened or contains an internal pause')
        measurements.append(dict(phones='HH OW D EH L', start=start, end=end, unprompted=phones))
    return 'hodell_reading', dict(name='hodell', readings=measurements, heard=[first, second])


def affiliation_words(tokens):
    spelling = {'ravindana': 'ravindanath', 'sing': 'singh', 'benaras': 'banaras',
                'benares': 'banaras', 'hindoo': 'hindu'}
    return tuple(spelling.get(token, token) for token in tokens)


class IncompleteAffiliation(ValueError):
    pass


def affiliation_span(sample, offset):
    spans = decode(sample)
    labels = [phone for phone, _ in spans]
    # The window may begin inside “Doctor”. Anchor on the dental ending of
    # the given name, the nasal in Singh and both sounds of the following “of”.
    for i in range(9, len(labels) - 18):
        if labels[i:i+4] != ['θ', 's', 'ɪ', 'ŋ'] or labels[i+4:i+6] not in (['ʌ', 'v'], ['ə', 'v']):
            continue
        personal = labels[i-9:i]
        if (personal[0] != 'ɹ' or personal[1] not in {'ə', 'ɪ'} or
                personal[2:8] != ['v', 'ɪ', 'n', 'd', 'ə', 'n'] or personal[8] not in {'æ', 'ɑː'}):
            continue
        college = labels[i+6:i+18]
        if (college[0] != 'b' or college[1] not in {'ə', 'ʌ'} or college[2] != 'n'
                or college[3] not in {'ɑː', 'aː'} or college[4:] != ['ɹ','ə','s','h','ɪ','n','d','uː']
                or labels[i+18] != 'j'):
            continue
        time = lambda index: offset + spans[index][1]
        return dict(person_start=time(i-9), nasal=time(i+3), of_start=time(i+4),
                    college_start=time(i+6), university_start=time(i+18),
                    phones=labels[i-9:i+18])
    raise IncompleteAffiliation('The complete given name, Singh, of, Banaras and Hindu were not heard in sequence')


def verify_affiliation(audio, first, second):
    from aiden_ceylonese import timed_words
    timed = timed_words(audio)
    streams = [words(first), words(second), [w for w, _ in timed]]
    if (any(affiliation_words(row) != AFFILIATION for row in streams)
            or not any(row[3] == 'ravindanath' for row in streams[:2])):
        raise ValueError(f'The name or its sentence context differs: {first!r} / {second!r}')
    with_start = timed[1][1]
    india_start = timed[-1][1]
    if not 0 < with_start < timed[2][1] < timed[8][1] < india_start < len(audio):
        raise ValueError('Cannot locate independent windows around the names')
    # Cutting inside “University” caused the phoneme recognizer to miss the
    # unstressed vowel in “Banaras” on the mastered MP3. Retain whole words.
    windows = [affiliation_span(audio, 0)]
    for start, end in ((0, india_start), (with_start, len(audio))):
        try:
            reading = affiliation_span(audio[start:end], start/RATE)
        except IncompleteAffiliation:
            continue
        windows.append(reading)
    if len(windows) < 2:
        raise ValueError('An independent whole-word window did not confirm the full name and affiliation')
    gaps = interior_gaps(audio)
    for window in windows:
        for left, right in gaps:
            midpoint = (left+right)/(2*RATE)
            if (window['person_start'] < midpoint < window['nasal']+.035
                    or window['college_start'] < midpoint < window['university_start']):
                raise ValueError('A pause falls inside the name or university affiliation')
    return dict(windows=windows, heard=[first, second])


def after_singh(proof, start, end, before, after):
    return (affiliation_words(before) == AFFILIATION[:5] and affiliation_words(after) == AFFILIATION[5:]
            and all(win['nasal']+.035 <= start/RATE and end/RATE <= win['of_start']+.025
                    for win in proof['windows']))
