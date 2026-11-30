"""Check the Japanese names in the pagoda passage against the actual recorded sounds."""
from aiden_boundaries import RATE, interior_gaps, words
from aiden_ceylonese import timed_words
from aiden_indus_names import decode


PILLAR = tuple('the shinbashira running up through a hole in the center of the building'.split())
BUILDER = tuple('the master builder kobodaishi had no hesitation in sending his majestic toji '
                'pagoda soaring fifty five meters into the sky'.split())
PHRASES = {PILLAR, BUILDER}
PILLAR_VERSION = 'shinbashira-before-running-v2'
BUILDER_VERSION = 'kobo-daishi-and-toji-v1'
PILLAR_SPELLINGS = {'shinbashira', 'shimbashira', 'shinbashiara', 'shinde shira'}


def rechecked_hanshin_master(digest, printed, issue):
    # Three decodes of this exact take show that the old isolated window
    # captured the end of disastrous and stopped before the last syllable.
    return (digest == '2f6b94f13be7e4402d6f607ad6a155e84c814628a63d66ed012ea43bf04893ac' and
            printed == 'The disastrous Hanshin earthquake in nineteen ninety-five killed six thousand four hundred people,' and
            issue == 'Sentence 4, phrase 1, 27.060–32.705s: Incomplete or different pronunciation of hanshin: AH S AH N')


def verify_hanshin(audio, timed):
    import numpy as np
    from aiden_printed_names import CONTEXT, decoder
    from aiden_pronunciation import locate_sound

    choices, _, _, permitted, min_duration = CONTEXT['hanshin']
    # The ASR onset for earthquake can be 190 ms late on the mastered track.
    # Locate the name among its two complete neighbours before isolating it.
    context_stop = min(len(audio), timed[4][1] + round(.09*RATE))
    gaps = interior_gaps(audio)
    readings = []
    def compete(begin, end, context):
        label, score, first, last = locate_sound(audio[begin:end], decoder('hanshin', context), choices)
        start, stop = begin+first, begin+last
        if (label not in permitted or score < .16 or stop-start < min_duration*RATE or
                any(start < (a+b)/2 < stop for a,b in gaps)):
            raise ValueError(f'Incomplete or different pronunciation of Hanshin: {choices[label]}')
        readings.append(dict(phones=choices[label], confidence=round(score,3),
                             start=start/RATE, end=stop/RATE))
        return start, stop

    left, right = compete(0, context_stop, True)
    for lead, tail in ((.03,.04), (.01,.06)):
        start, stop = compete(max(0,left-round(lead*RATE)), min(len(audio),right+round(tail*RATE)), False)
        if (readings[-1]['phones'] != readings[0]['phones'] or
                max(abs(start-left),abs(stop-right)) > .07*RATE):
            raise ValueError('The contextual and isolated readings of Hanshin disagree')

    # An unrestricted decoder distinguishes sh from the ch/j in other takes.
    # A short window can write ʌ for the low vowel. The full clause, preceded
    # by one model frame of silence, must recover the low vowel itself. The
    # same test on a transplant from “hundred” retains ʌ and fails.
    japanese = readings[0]['phones'] == 'HH AA N SH IY N'
    first_vowels = {'ɑː','ɑ'} if japanese else {'æ'}
    second_vowel = 'iː' if japanese else 'ɪ'
    measures = []
    begin = max(0,left-round(.36*RATE))
    end = min(len(audio),right+round(.52*RATE))
    loose = first_vowels | ({'ʌ'} if japanese else set())
    frame = round(.02*RATE)
    for sample, offset, vowels in ((audio[:context_stop], 0, loose), (audio[begin:end], begin, loose),
                                   (np.pad(audio,(frame,0)), -frame, first_vowels)):
        frames = decode(sample)
        for i in range(len(frames)-6):
            phones = [phone for phone,_ in frames[i:i+7]]
            if (phones[0] == 'h' and phones[1] in vowels and
                    phones[2:] == ['n','ʃ',second_vowel,'n','ɜː']):
                start = offset/RATE + frames[i][1]
                stop = offset/RATE + frames[i+6][1]
                if max(abs(start-left/RATE),abs(stop-right/RATE)) <= .10:
                    measures.append(dict(phones=phones, start=start, end=stop))
                    break
        else:
            raise ValueError(f'Open phoneme reading of Hanshin before earthquake differs: {[p for p,_ in frames]}')
    return 'hanshin_reading', dict(name='hanshin', readings=readings, unprompted=measures)


def pillar_spelling(tokens):
    # Keep every English word on both sides, including the opening article.
    name_end = len(tokens) - len(PILLAR[2:])
    if (tokens[:1] != ['the'] or tuple(tokens[name_end:]) != PILLAR[2:] or
            ' '.join(tokens[1:name_end]) not in PILLAR_SPELLINGS):
        raise ValueError('The name shinbashira or its surrounding printed words differ')
    return name_end


def pillar_window(audio, start, end):
    heard = decode(audio[start:end])
    labels = [phone for phone, _ in heard]
    try:
        onset = labels.index('ʃ')
    except ValueError as error:
        raise ValueError('Missing the opening sh of shinbashira') from error
    if labels[:onset] not in ([], ['ə'], ['ð','ə'], ['ð','ɪ']):
        raise ValueError('Unexpected sound between the article and shinbashira')
    phones = labels[onset:]
    middle = phones[5:6] == ['ʃ']
    vowel = 6 if middle else 5
    if (phones[:2] != ['ʃ','ɪ'] or phones[2:3] not in (['n'], ['m']) or
            phones[3:4] != ['b'] or phones[4:5] not in (['ə'], ['ɑː'], ['ɐ']) or
            phones[vowel:vowel+1] not in (['i'], ['iː'], ['ɪ']) or
            phones[vowel+1:vowel+2] not in (['ɹ'], ['ɾ']) or
            phones[vowel+2:vowel+3] not in (['ə'], ['ɐ'], ['ɑː']) or
            phones[vowel+3:vowel+6] != ['ɹ','ʌ','n']):
        raise ValueError(f'The complete shinbashira and its transition into running differ: {labels}')
    times = [start/RATE + t for _, t in heard[onset:]]
    record = dict(window=[start,end], phones=phones[:vowel+3], start=times[0], end=times[vowel+3])
    if middle:
        record['middle_sh'] = times[5]
        record['following_vowel'] = times[vowel]
        record['frication'] = pillar_frication(audio, record)
    return record


def pillar_frication(audio, reading):
    import numpy as np

    # A context model can supply sh over silence. Demand sustained, audible
    # high-frequency frication between the weak vowel and the following i.
    hop, width = RATE//100, RATE//40
    start = max(0, round((reading['middle_sh']-.04)*RATE))
    end = min(len(audio), round((reading['following_vowel']+.02)*RATE))
    name = audio[round(reading['start']*RATE):round(reading['end']*RATE)]
    reference = float(np.mean(name.astype('float64')**2))
    taper = np.hanning(width)
    high = np.fft.rfftfreq(width,1/RATE) >= 2000
    streak = best = 0
    measured = None
    for pos in range(start, end-width+1, hop):
        frame = audio[pos:pos+width].astype('float64')
        power = np.abs(np.fft.rfft(frame*taper))**2
        if (np.mean(frame**2) >= max(1.e-8,reference*.01) and
                power[high].sum() >= .80*max(1.e-15,power.sum())):
            streak += 1
            if streak > best:
                best = streak
                measured = [(pos-(streak-1)*hop)/RATE, (pos+width)/RATE]
        else:
            streak = 0
    if best < 5:
        raise ValueError('No sustained middle sh frication in the actual samples of shinbashira')
    return measured


def pillar_readings(audio, primary, additional):
    observed = [pillar_window(audio, start, end) for start,end in primary]
    recovered = [reading for reading in observed if 'middle_sh' in reading]
    # Quantized CTC can skip just this symbol on a real fricative as the right
    # edge moves. Both primary windows must preserve every other sound. Two
    # other full readings and the physical frication must confirm any omission.
    if len(recovered) < 2:
        extra = []
        for start,end in additional:
            if (start,end) in primary:
                continue
            try:
                reading = pillar_window(audio, start, end)
            except ValueError:
                continue
            if 'middle_sh' in reading:
                extra.append(reading)
            if len(extra) == 2:
                break
        if len(extra) < 2:
            raise ValueError('Two additional open windows did not hear the middle sh in shinbashira')
        recovered.extend(extra)
    gaps = interior_gaps(audio)
    if any(abs(r[k]-recovered[0][k]) > .08 for r in observed for k in ('start','end')):
        raise ValueError('The contextual windows locate different word boundaries in shinbashira')
    for reading in recovered:
        if any(abs(reading[k]-recovered[0][k]) > .08 for k in ('start','middle_sh','end')):
            raise ValueError('The phoneme windows locate different sounds in shinbashira')
        if any(reading['start'] < (a+b)/(2*RATE) < reading['end'] for a,b in gaps):
            raise ValueError('An internal pause interrupts shinbashira')
    return dict(term='shinbashira', readings=recovered,
                omitted_middle_sh=[r for r in observed if 'middle_sh' not in r])


def verify_pillar(audio, first, second):
    for transcript in (first, second):
        pillar_spelling(words(transcript))
    timed = timed_words(audio)
    running = pillar_spelling([word for word, _ in timed])
    # Tokyo 心柱 is [ɕĩmba̠ɕiɾa̠]. Keep the entire name and the opening of
    # running in every context, while moving only the exterior boundaries.
    name, up, through = timed[1][1], timed[running+1][1], timed[running+2][1]
    primary = [(0, up+round(.18*RATE)), (max(0,name-round(.06*RATE)), through+round(.16*RATE))]
    additional = [(0,up+round(.06*RATE)), (max(0,name-round(.08*RATE)),up+round(.23*RATE)),
                  (0,through+round(.06*RATE)), (max(0,name-round(.04*RATE)),through+round(.20*RATE))]
    return pillar_readings(audio, primary, additional)


def builder_positions(tokens):
    try:
        had = tokens.index('had', 3)
        majestic = tokens.index('majestic', had)
        pagoda = tokens.index('pagoda', majestic)
    except ValueError as error:
        raise ValueError('Missing the English words surrounding Kōbō Daishi or Tōji') from error
    if (tuple(tokens[:3]) != BUILDER[:3] or
            ' '.join(tokens[3:had]) not in {'kobodaishi','kobo daishi','kubo daishi'} or
            tuple(tokens[had:majestic+1]) != BUILDER[4:11] or
            ' '.join(tokens[majestic+1:pagoda]) not in {'toji','tohji','togi'} or
            tuple(tokens[pagoda:]) != BUILDER[12:]):
        raise ValueError('The title Kōbō Daishi, Tōji or their printed context differs')
    return had, majestic, pagoda


def continuous_dai(audio, start, end):
    import numpy as np

    # A sustained high end of /aɪ/ can yield a separate i in the open
    # decoder. Check that it is reached within the same voiced nucleus.
    if not .07 <= end-start <= .36:
        raise ValueError('The ai in Daishi is shortened or separated')
    hop = RATE // 100
    # Exclude the leading closure and the frication of the following shi.
    levels = [10*np.log10(np.mean(audio[i:i+2*hop].astype('float64')**2)+1e-12)
              for i in range(round(start*RATE), round(end*RATE)-3*hop, hop)]
    valley = max((min(max(levels[:i]),max(levels[i+1:]))-levels[i]
                  for i in range(1,len(levels)-1)), default=0.)
    if valley > 7:
        raise ValueError('A second vocal onset interrupts the diphthong in Daishi')
    return round(max(0.,float(valley)),2)


def builder_sound(audio, low, high, temple):
    raw = decode(audio[low:high])
    labels = [phone for phone,_ in raw]
    # Both excerpts include the preceding noun and the next word. In
    # particular, reject the recorded /diɪʃi/ and /deɪʃi/ for Daishi.
    for i in range(1,len(labels)):
        if temple:
            term = labels[i:i+4]
            if (len(term) != 4 or labels[i-1] != 'k' or term[0] != 't' or
                    term[1] not in {'oʊ','oː'} or term[2] != 'dʒ' or
                    term[3] not in {'i','iː'} or labels[i+4:i+5] != ['p']):
                continue
            end = i+4
        else:
            if (labels[i-1] not in {'ɚ','ɹ'} or labels[i:i+1] != ['k'] or
                    labels[i+1:i+2] not in (['oʊ'],['oː']) or labels[i+2:i+3] != ['b'] or
                    labels[i+3:i+4] not in (['oʊ'],['oː']) or labels[i+4:i+6] != ['d','aɪ']):
                continue
            shi = i+6
            if labels[shi:shi+1] in (['i'],['ɪ'],['iː']):
                shi += 1
            end = shi+2
            if (labels[shi:shi+1] != ['ʃ'] or labels[shi+1:end] not in (['i'],['iː']) or
                    labels[end:end+3] != ['h','æ','d']):
                continue
        left, right = low/RATE+raw[i][1], low/RATE+raw[end][1]
        if any(left < (a+b)/(2*RATE) < right for a,b in interior_gaps(audio)):
            raise ValueError('An internal pause interrupts the Japanese name')
        measured = dict(window=[low,high], phones=labels[i:end], start=left, end=right)
        if not temple:
            measured['dai_vowel_valley_db'] = continuous_dai(audio, low/RATE+raw[i+5][1],
                                                              low/RATE+raw[shi][1])
        return measured
    raise ValueError(f'The name or its transition into the next printed word differs: {labels}')


def verify_builder(audio, first, second):
    for heard in (first,second):
        builder_positions(words(heard))
    timed = timed_words(audio)
    had, majestic, pagoda = builder_positions([word for word,_ in timed])
    checks = {}
    for name, windows in (
            ('kobo_daishi',[(0,timed[had+1][1]+round(.20*RATE)),
                            (timed[2][1]-round(.08*RATE),timed[had+1][1]+round(.06*RATE))]),
            ('toji',[(timed[majestic][1]-round(.12*RATE),timed[pagoda+1][1]),
                     (timed[majestic][1]+round(.04*RATE),timed[pagoda][1]+round(.32*RATE))])):
        checked = [builder_sound(audio,max(0,low),min(len(audio),high),name=='toji') for low,high in windows]
        if any(abs(checked[0][edge]-checked[1][edge])>.08 for edge in ('start','end')):
            raise ValueError(f'The two phoneme windows locate different sounds for {name}')
        checks[name] = checked
    return checks


def builder_gap(left, right, start, end, measurements):
    if not left or not right:
        return False
    try:
        had, majestic, pagoda = builder_positions(left+right)
    except ValueError:
        return False
    for name, first_word, after_name in (('kobo_daishi',3,had), ('toji',majestic+1,pagoda)):
        checks = measurements[name]
        if len(left) <= first_word and end <= min(row['start'] for row in checks)*RATE:
            continue
        if len(left) >= after_name and start >= max(row['end'] for row in checks)*RATE:
            continue
        return False
    return True
