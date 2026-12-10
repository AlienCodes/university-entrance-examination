"""Locate a signed subtitle cut at a word onset in the recorded sentence."""
import math
import re


def _words(text):
    from aiden_boundaries import words
    from aiden_word_review import SPELLINGS

    # Use the recording pipeline's currency, year, percent and unit readings.
    text = re.sub(r'(?<=\d)\s*[–-]\s*(?=[£€$]?\d)', ' to ', text)
    text = re.sub(r'(?<=\d)\s+%', '%', text)
    text = re.sub(r'\bU\.?\s*K\b\.?', 'U K', text, flags=re.I)
    for british, american in (('yoghurt', 'yogurt'), ('enrolment', 'enrollment'),
                              ('neighbourhood', 'neighborhood')):
        text = re.sub(r'\b' + british + r'(s?)\b', american + r'\1', text, flags=re.I)
    return [SPELLINGS.get(w, w) for w in words(text)]


def _edit_row(reference, observed):
    """Word edit distance from the reference to every prefix of the transcript."""
    row = list(range(len(observed) + 1))
    for word in reference:
        following = [row[0] + 1]
        for j, heard in enumerate(observed, 1):
            following.append(min(following[-1] + 1, row[j] + 1, row[j-1] + (word != heard)))
        row = following
    return row


def _run(reference, observed):
    count = 0
    for word, heard in zip(reference, observed):
        if word != heard:
            break
        count += 1
    return count


def _locate(printed, offset, timed):
    if not 0 < offset < len(printed) or not printed[offset-1].isspace() or printed[offset].isspace():
        raise ValueError(f'Cut {offset} must select the start of a printed word in {printed!r}')
    left, right = _words(printed[:offset]), _words(printed[offset:])
    raw = [w for w, _ in timed]
    heard = _words(' '.join(raw))
    left_cost = _edit_row(left, heard)
    right_cost = _edit_row(right[::-1], heard[::-1])[::-1]
    cost = [a + b for a, b in zip(left_cost, right_cost)]
    best = min(cost)
    evidence = f'expected {left[-6:]} | {right[:6]}; ASR {timed!r}; sentence edits {best}'
    if not left or not right or not heard or best > max(2, (len(left) + len(right)) // 4):
        raise ValueError('Insufficient agreement with the full sentence: ' + evidence)

    matches = []
    for i in range(1, len(raw)):
        if timed[i][1] <= timed[i-1][1]:
            continue  # Several spoken words may share a single ASR number/time stamp.
        prefix = _words(' '.join(raw[:i]))
        j = len(prefix)
        if j > len(heard) or cost[j] != best or prefix != heard[:j]:
            continue
        before = _run(reversed(left), reversed(prefix))
        after = _run(right, heard[j:])
        if (before < min(2, len(left)) or after < min(2, len(right))
                or before + after < min(6, len(left) + len(right))):
            continue
        # Reject a cut inside a single normalized expression such as "per cent".
        if _words(' '.join(raw[i:])) == heard[j:]:
            matches.append((i, before, after))
    if len(matches) != 1:
        raise ValueError(f'Expected one corroborated word onset, found {matches!r}: ' + evidence)

    i, before, after = matches[0]
    proof = dict(printed_offset=offset, sentence_word_edits=best, printed_words=len(left) + len(right),
                 left_anchor=left[-min(6, before):], right_anchor=right[:min(6, after)],
                 asr_word_index=i, asr_left=[list(pair) for pair in timed[max(0, i-6):i]],
                 asr_right=[list(pair) for pair in timed[i:i+6]], asr_time_basis='seconds from sentence start')
    return timed[i][1], proof


def _join_pieces(tokens, times):
    words = []
    for token, t in zip(tokens, times, strict=True):
        if not words or token.startswith((' ', '▁')):
            words.append([token.lstrip(' ▁'), t])
        else:
            words[-1][0] += token
    return words


def cut_time(theme, mp3, spoken_item, printed, offset):
    """Return (absolute onset in seconds, serializable ASR evidence) for the right page."""
    segment, recognition = theme.asr_words(mp3, spoken_item)
    if any('▁' in word for word, _ in recognition):
        # Older layout code only treats a literal space as a SentencePiece word start.
        from aiden_boundaries import RATE
        from 听对 import recognizer
        decoder = recognizer()
        stream = decoder.create_stream()
        stream.accept_waveform(RATE, segment)
        decoder.decode_stream(stream)
        # Keep raw numbers and units together until the complete phrase is normalized.
        recognition = _join_pieces(stream.result.tokens, stream.result.timestamps)
    timed = [(str(word), float(t)) for word, t in recognition if re.search(r'[\w£€$%]', word)]
    if any(not math.isfinite(t) for _, t in timed) or any(a[1] > b[1] for a, b in zip(timed, timed[1:])):
        raise ValueError(f'Invalid ASR word times for {printed!r}: {timed!r}')
    onset, proof = _locate(printed, offset, timed)
    start, end = float(spoken_item['start']), float(spoken_item['end'])
    if not 0 < onset < end - start:
        raise ValueError(f'ASR onset {onset} falls outside sentence {start}–{end}: {proof!r}')
    proof.update(sentence=spoken_item['k'], sentence_start=start, asr_onset=onset, switch_time=start + onset)
    return start + onset, proof
