"""Add silence at verified Mandarin phrase boundaries without time-stretching speech."""
import re

import numpy as np


METHOD = 'mandarin-anchored-pauses-v1'
HAN = re.compile(r'[\u3400-\u9fff]')
INTERNAL = re.compile(r'[。！？!?；;，,：:]')
SENTENCE = re.compile(r'[。！？!?；;]')


def _mono(x):
    if x.dtype == np.int16:
        return x.astype(np.float32) / 32768
    return np.asarray(x, dtype=np.float32)


def quiet_runs(x, sr, *, mastered=False):
    """4 ms RMS + peak gate relative to this recording's speech level."""
    x = _mono(x)
    hop = round(.004 * sr)
    frames = x[:len(x) // hop * hop].reshape(-1, hop)
    if not len(frames):
        return np.empty((0, 2), dtype=int)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    voiced = rms[rms > .008]
    q = np.clip((.037 if mastered else .026) * (np.percentile(voiced, 85) if len(voiced) else .12),
                .0015, .012)
    low = (rms <= q) & (abs(frames).max(axis=1) <= 4.2 * q)
    edges = np.flatnonzero(np.diff(np.r_[False, low, False])).reshape(-1, 2) * hop
    if len(edges) and edges[-1, 1] == len(frames)*hop:
        edges[-1, 1] = len(x) if np.max(np.abs(x[edges[-1, 0]:]), initial=0) <= 4.2*q else edges[-1, 1]
    return edges


def edge_silence(x, sr, *, head):
    # Measure the quiet already in the take before allocating a between-turn gap.
    limit = min(len(x), sr//2)
    end = x[:limit] if head else x[-limit:]
    spans = quiet_runs(end, sr)
    if not len(spans):
        return 0
    a, b = spans[0] if head else spans[-1]
    return int(b-a) if (a == 0 if head else b == limit) else 0


def transition_ms(lang, text, next_lang, changed_page):
    if text.rstrip().endswith(('？','?','！','!')):
        return 410
    if lang != next_lang:
        return 345 if lang == 'zh' else 305
    if text.rstrip().endswith(('，',',','：',':')):
        return 190
    return 365 if changed_page else 310


def _acoustic_boundary(spans, sr, left, right):
    # The recognizer locates syllables on a coarse 40 ms grid. A pause must
    # lie after the previous vowel and immediately in front of the next syllable.
    # In particular, a low-energy plosive closure elsewhere in a word is unsafe.
    plausible = []
    for a, b in spans:
        length = (b-a)/sr
        if length < .024 or a/sr < left-.065 or b/sr <= left+.038:
            continue
        if right-.180 <= b/sr <= right+.045 and a/sr <= right-.008:
            plausible.append((a,b))
    return max(plausible, key=lambda r: (r[1]-r[0], r[1]), default=None)


def _concat(x, insertions):
    pieces = []
    last = 0
    for position, extra in insertions:
        pieces.extend((x[last:position], np.zeros(extra, dtype=x.dtype)))
        last = position
    pieces.append(x[last:])
    return np.concatenate(pieces) if insertions else x


def _rushes(times, marks, spans, sr, length):
    # A slow single clause or one missed ASR syllable should not trigger a
    # retake. Require sustained syllable density and more than one thought.
    breaks = [(0,0), *((a/sr,b/sr) for a,b in spans if b-a >= .13*sr), (length,length)]
    risks = []
    for (_, start), (stop, _) in zip(breaks, breaks[1:]):
        if stop-start < 7.5:
            continue
        n = sum(start <= at < stop for at in times)
        if n/(stop-start) >= 4.8 and sum(start+.5 < at < stop-.5 for at in marks) >= 2:
            risks.append(dict(start=round(start,3), stop=round(stop,3), syllables=n))
    return risks


def pace_take(x, sr, text):
    """Return PCM with only zero insertions, a set of acoustic anchors and remaining risks."""
    from pypinyin import lazy_pinyin, Style
    from 续写读音 import decoded_syllables, _align, _base
    idx = [m.start() for m in HAN.finditer(text)]
    if len(idx) < 16 or len(x) < 4.0*sr:
        return x, [], []
    boundaries = []
    for i, (a,b) in enumerate(zip(idx, idx[1:])):
        separator = text[a+1:b]
        mark = INTERNAL.search(separator)
        if mark and not re.search('[A-Za-z0-9]', separator):
            boundaries.append((i,mark[0]))
    if not boundaries:
        return x, [], []
    words = decoded_syllables(x,sr)
    names = [_base(w) for w,_ in words]
    written = [_base(w) for w in lazy_pinyin(''.join(text[i] for i in idx), style=Style.TONE)]
    matches = _align(written, names)
    times = [t for _, t in words]
    spans = quiet_runs(x,sr)
    insertions, events, marks = [], [], []
    prev_index, prev_spoken = -1, 0
    shift = 0
    for i, mark in boundaries:
        prev, prev_index = prev_index, i
        j, k = matches.get(i), matches.get(i+1)
        if j is None or k != j+1:
            continue
        time = times[k]
        marks.append(time)
        # Require aligned syllables on both sides. A substitution needs two
        # confirmed neighbors; an isolated approximate phone is insufficient.
        exact = lambda h: h in matches and written[h] == names[matches[h]]
        trusted = ((exact(i) or (exact(i-1) and exact(i-2))) and
                   (exact(i+1) or (exact(i+2) and exact(i+3))) and (exact(i) or exact(i+1)))
        if not trusted:
            continue
        window = _acoustic_boundary(spans,sr,times[j],time)
        if window is None:
            continue
        a,b = map(int, window)
        if insertions and a <= insertions[-1][0]:
            continue
        quiet = (b-a)*1000/sr
        strong = bool(SENTENCE.search(mark))
        clause = i-prev
        # Compact discourse markers and lists flow through. Short existing
        # pauses can still be observed without imposing identical timing.
        extend = strong or (clause >= 5 and time-prev_spoken >= 1.40)
        goal = (286 + min(clause,16)*5 + (28 if mark in '？?!！' else 0) if strong
                else 127 + min(clause,16)*5)
        extra = round((goal-quiet)*sr/1000) if extend and goal-quiet >= 26 else 0
        # Split only deep inside the existing quiet bed, far from either phone.
        lo,hi = a+(b-a)//3, b-(b-a)//3
        cut = int(lo + np.argmin(np.abs(_mono(x[lo:hi]))))
        if extra:
            insertions.append((cut,extra))
        events.append(dict(kind='sentence' if strong else 'comma', index=idx[i]+1,
                           center=cut+shift+extra//2, target_ms=int(goal),
                           added_ms=round(extra*1000/sr,2), native_ms=round(quiet,2)))
        if quiet + extra*1000/sr >= 115:
            prev_spoken = time
        shift += extra
    y = _concat(x,insertions)
    def shifted(t):
        return t+sum(extra for cut,extra in insertions if cut < t*sr)/sr
    risks = _rushes([shifted(t) for t in times], [shifted(t) for t in marks],
                    quiet_runs(y,sr), sr, len(y)/sr)
    return y, events, risks


def acoustic_subtitles(cues, events, sr):
    """Use the measured end of a spoken phrase when its exact subtitle break matches."""
    marks = {e['index']: e for e in events if 'index' in e}
    result = []
    length = 0
    for at, line in cues:
        if result:
            # align with the first character of punctuation, allowing closing quotation marks
            boundary = length-len(result[-1][1])+len(result[-1][1].rstrip('，。？！；：、!?;,:”’」』'))
            event = marks.get(boundary)
            if event is not None:
                at = event['center']/sr + max(0,(event['native_ms']+event['added_ms'])/2000-.04)
            if at <= result[-1][0]:
                return cues
        result.append((at,line))
        length += len(line)
    return result


def measured_pause(pcm, sr, center, *, radius=1):
    """Locate decoded quiet spanning a known acoustic center, in absolute samples."""
    lo=max(0, center-round(radius*sr))
    hi=min(len(pcm), center+round(radius*sr))
    for a,b in quiet_runs(pcm[lo:hi],sr,mastered=True):
        if lo+a <= center < lo+b:
            return int(lo+a),int(lo+b)
    return center,center


def measure(pcm, sr, pages, fps):
    last = (pages[-1]['first'] + pages[-1]['frames']) * (sr//fps)
    parts = {k:dict(turns=0, observations=0) for k in ('first','second')}
    events = []
    failed = {}
    for page in pages:
        base = page['first']*(sr//fps)
        for turn in page['turns']:
            begin = base+turn['start']
            if turn['lang'] == 'zh':
                midpoint = (begin + base + turn['stop'])/2
                parts['first' if midpoint < last/2 else 'second']['turns'] += 1
                if turn['pacing_risks']:
                    failed[turn['text']] = True
            for e in turn['pacing']:
                center = begin+e['center']
                a,b = measured_pause(pcm,sr,center)
                actual = round((b-a)*1000/sr,2)
                part = 'first' if center < last/2 else 'second'
                parts[part]['observations'] += 1
                row = dict(part=part, kind=e['kind'], at=round(center/sr,6),
                           quiet_start=a, quiet_end=b, quiet_ms=actual,
                           target_ms=e['target_ms'], added_ms=e['added_ms'])
                if e.get('index') is not None:
                    row['index'] = e['index']
                if e['kind'] == 'transition':
                    # Page quantization can add at most a single video frame.
                    if actual+12 < e['target_ms']:
                        failed[turn['text']] = True
                elif e['added_ms'] and actual+12 < e['target_ms']:
                    failed[turn['text']] = True
                events.append(row)
    return dict(schema=1,method=METHOD,sample_rate=sr,parts=parts,events=events),list(failed)
