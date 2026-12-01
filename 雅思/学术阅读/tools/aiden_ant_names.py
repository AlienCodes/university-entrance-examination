"""Check the researchers and the scientific name in Ant Intelligence against the recordings."""
import re

from aiden_boundaries import RATE, interior_gaps, words
from aiden_indus_names import decode


PHRASE = tuple("yet hoelldobler and wilsons magnificent work for ant lovers".split())
SPELLINGS = ("hoelldobler", "holdobler", "holdoebler", "whole doebler", "hull dobler")
VERSION = "ant-authors-and-species-in-final-two-windows-v2"
VOWELS = {"oʊ", "oː", "ɔ", "ʌ"}


def matches_phrase(tokens):
    return any(tuple(tokens) == (PHRASE[0], *form.split(), *PHRASE[2:]) for form in SPELLINGS)


def surname_window(audio, start, stop):
    phones = decode(audio[start:stop])
    for i in range(len(phones) - 7):
        span = phones[i:i + 8]
        labels = [label for label, onset in span]
        if (labels[0] == "h" and labels[1] in VOWELS and labels[2:4] == ["l", "d"]
                and labels[4] in VOWELS and labels[5:] == ["b", "l", "ɚ"]):
            return {"start": round(start / RATE + span[0][1], 3),
                    "end": round(start / RATE + span[-1][1] + .02, 3),
                    "phones": labels, "window_samples": [start, stop]}
    raise ValueError(f"The opening, medial ld or ending of Hölldobler is missing: {phones}")


def verify(audio, first, second, timed):
    if not all(matches_phrase(tokens) for tokens in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError(f"The printed phrase about Hölldobler and Wilson differs: {first!r} / {second!r}")
    following = next(onset for token, onset in timed if token == "and")
    # Keep the two independent contexts local to the name. Alignment timestamps
    # can lag a weak h or extend into the next word in a mastered recording.
    windows = [(0, min(len(audio), following + round(.40 * RATE))),
               (max(0, timed[1][1] - round(.16 * RATE)),
                min(len(audio), following + round(.15 * RATE)))]
    if windows[0] == windows[1]:
        raise ValueError("The surname cannot be checked in two distinct contexts")
    readings = [surname_window(audio, start, stop) for start, stop in windows]
    if any(abs(readings[0][edge] - readings[1][edge]) > .065 for edge in ("start", "end")):
        raise ValueError("The two acoustic windows disagree on the recorded surname")
    if any(readings[0]["start"] < (a + b) / (2 * RATE) < readings[0]["end"]
           for a, b in interior_gaps(audio)):
        raise ValueError("The recording stops within Hölldobler")
    return "hoelldobler_reading", {"name": PHRASE[1], "readings": readings, "heard": [first, second]}


def pause(before, after, start, end, proof):
    if not (before and after and matches_phrase(before + after)):
        return False
    if before == ["yet"]:
        return end <= min(round(row["start"] * RATE) for row in proof["readings"])
    return "and" in before or (after[0] == "and" and
                                start >= max(round(row["end"] * RATE) for row in proof["readings"]))


RESEARCH = tuple("ryabko and reznikova have found evidence that ants can transmit very complex messages".split())
RHOTICS = {"ɹ", "r", "rʲ", "ɾ"}
ROUNDED = {"o", "oː", "oʊ", "ɔ", "ɔː"}


def research_words(tokens):
    # Locate the two names even when a reader splits a surname. Every other
    # word, including the conjunction, must match in order in both readings.
    if tuple(tokens[-len(RESEARCH[3:]):]) != RESEARCH[3:]:
        return False
    names = tokens[:-len(RESEARCH[3:])]
    if names.count("and") != 1:
        return False
    middle = names.index("and")
    return 1 <= middle <= 2 and 1 <= len(names) - middle - 1 <= 3


def researcher_span(audio, start, stop, name):
    phones = decode(audio[start:stop])
    for i, (initial, onset) in enumerate(phones):
        if initial not in RHOTICS:
            continue
        labels = [label for label, t in phones[i:]]
        if name == "ryabko":
            glide = len(labels) > 2 and labels[1] in {"j", "i", "iː", "ɪ"}
            k = 2 if glide else 1
            if glide and labels[1] != "j" and phones[i+2][1] - phones[i+1][1] > .061:
                continue
            if (len(labels) < k + 4 or labels[k] not in {"a", "ɑ", "aː", "ɑː", "æ", "ʌ", "ɐ"}
                    or labels[k+1] not in {"p", "b"} or labels[k+2] != "k" or labels[k+3] not in ROUNDED):
                continue
            last = k+3
        else:
            if (len(labels) < 9 or labels[1] not in {"e", "ɛ", "ɪ", "i"} or labels[2] not in {"z", "s"}
                    or labels[3] not in {"n", "nʲ"} or labels[4] not in {"ɪ", "i", "ə"}
                    or labels[5] != "k" or labels[6] not in ROUNDED | {"ʌ", "ə"}
                    or labels[7] != "v" or labels[8] not in {"a", "ɐ", "ə", "ʌ", "ɑː"}):
                continue
            last = 8
        return {"start": round(start/RATE + onset, 3), "end": round(start/RATE + phones[i+last][1] + .02, 3),
                "phones": labels[:last+1], "window_samples": [start, stop]}
    raise ValueError(f"The actual syllables of {name} differ from the reference in this window: {phones}")


def verify_research(audio, first, second, timed):
    if not all(research_words(tokens) for tokens in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError(f"The clause about Ryabko and Reznikova differs from the paper: {first!r} / {second!r}")
    following = next(t for w, t in timed if w == 'have')
    conjunction = next(t for w, t in timed if w == 'and')
    spans = {
        'ryabko': [(0, conjunction + round(.19*RATE)), (0, following)],
        'reznikova': [(0, following + round(.22*RATE)), (max(0, conjunction - round(.06*RATE)), following + round(.12*RATE))],
    }
    readings = {}
    for name, windows in spans.items():
        pair = [researcher_span(audio, lo, min(len(audio), hi), name) for lo, hi in windows]
        if any(abs(pair[0][edge] - pair[1][edge]) > .065 for edge in ('start', 'end')):
            raise ValueError(f"The two acoustic windows disagree on {name}")
        if any(pair[0]['start'] < (a+b)/(2*RATE) < pair[0]['end'] for a,b in interior_gaps(audio)):
            raise ValueError(f"The recording pauses within {name}")
        readings[name] = pair
    return 'ant_researchers_reading', dict(readings=readings, heard=[first, second])


def confirmed_research_opening(clip):
    proof = clip.get('ant_researchers_reading', {})
    heard = proof.get('heard', ())
    if len(heard) != 2 or not all(research_words(words(text)) for text in heard):
        return False
    names = proof.get('readings', {})
    first, second = names.get('ryabko', ()), names.get('reznikova', ())
    for pair in (first, second):
        if (len(pair) != 2 or pair[0]['window_samples'] == pair[1]['window_samples']
                or any(abs(pair[0][edge] - pair[1][edge]) > .065 for edge in ('start', 'end'))):
            return False
    # Both onset windows begin at the intact recording's first sample. Each
    # captures the complete first surname before the other researcher is named.
    return all(a['window_samples'][0] == 0 and a['phones'][0] in RHOTICS
               and a['phones'][-2] == 'k' and a['phones'][-1] in ROUNDED
               and 0 <= a['start'] < a['end'] < b['start'] < b['end']
               for a, b in zip(first, second))


def research_pause(before, after, start, end, proof):
    if not (before and after and research_words(before + after)):
        return False
    if before[-1] == 'and' and 'have' in after:
        return end <= min(round(row['start']*RATE) for row in proof['readings']['reznikova'])
    if after[0] == 'and':
        return start >= max(round(row['end']*RATE) for row in proof['readings']['ryabko'])
    if 'have' in before or after[0] == 'have':
        return start >= max(round(row['end']*RATE) for row in proof['readings']['reznikova'])
    return False


COLONY = tuple("describes a supercolony of the ant formica yessensis on the ishikari coast of hokkaido".split())
COAST = COLONY[8:]


def colony_words(tokens):
    return bool(re.fullmatch(r"describes a super ?colony of the (?:ant|aunt) ?formica "
                             r"(?:yessensis|yesensis|yescensis|yacensis|yasensis|yessences|yes census) "
                             r"on the ishikari coast of hokkaido", " ".join(tokens)))


def colony_window(audio, lo, hi):
    phones = decode(audio[lo:hi])
    for i in range(len(phones) - 16):
        span = phones[i:i+17]
        labels = [label for label, _ in span]
        # BugGuide records for-MY-kuh and FOR-micka for the genus. Require
        # the front vowel of Yesso, and every consonant of the epithet ending.
        if (labels[:4] == ['æ', 'n', 't', 'f'] and labels[4] in {'ɔːɹ', 'oːɹ'}
                and labels[5] == 'm' and labels[6] in {'aɪ', 'ɪ', 'i'} and labels[7] == 'k'
                and labels[8] in {'ə', 'ɐ'} and labels[9:] == ['j', 'ɛ', 's', 'ɛ', 'n', 's', 'ɪ', 's']):
            return dict(start=round(lo / RATE + span[0][1], 3), genus=round(lo / RATE + span[3][1], 3),
                        epithet=round(lo / RATE + span[9][1], 3), end=round(lo / RATE + span[-1][1] + .02, 3),
                        phones=labels, window_samples=[lo, hi])
    raise ValueError(f"The sounds of ant Formica yessensis differ from the printed name: {phones}")


def verify_colony(audio, first, second, timed):
    if not all(colony_words(tokens) for tokens in (words(first), words(second), [w for w, _ in timed])):
        raise ValueError(f"The description or Ishikari Coast of Hokkaido differs: {first!r} / {second!r}")
    article = next(t for (previous, _), (w, t) in zip(timed, timed[1:])
                   if (previous, w) == ('of', 'the'))
    coast = next(t for w, t in timed if w == 'on')
    windows = [(0, min(len(audio), coast + round(.22 * RATE))),
               (max(0, article - round(.10 * RATE)), min(len(audio), coast + round(.12 * RATE)))]
    pair = [colony_window(audio, lo, hi) for lo, hi in windows]
    if (windows[0] == windows[1] or any(abs(pair[0][k] - pair[1][k]) > .065
                                        for k in ('start', 'genus', 'epithet', 'end'))):
        raise ValueError("The two acoustic windows disagree on the ant species")
    if any(pair[0]['start'] < (a + b) / (2 * RATE) < pair[0]['end'] for a, b in interior_gaps(audio)):
        raise ValueError("The recording pauses within the ant species name")
    return 'ant_species_reading', dict(readings=pair, heard=[first, second])


FINAL_READINGS = {(29, 1): ("hoelldobler_reading", PHRASE, verify),
                  (29, 3): ("ant_species_reading", COLONY, verify_colony),
                  (39, 2): ("ant_researchers_reading", RESEARCH, verify_research)}


def complete_final_checks(clips):
    by_location = {(clip["sentence"], clip["phrase"]): clip for clip in clips}
    credit = by_location.get((29, 1), {}).get("hoelldobler_reading", {}).get("readings", ())
    species = by_location.get((29, 3), {}).get("ant_species_reading", {}).get("readings", ())
    return len(credit) == 2 and len(species) == 2 and confirmed_research_opening(by_location.get((39, 2), {}))
