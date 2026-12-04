"""Read potentially difficult *whole phrases* before starting the lesson master."""
import argparse
from difflib import SequenceMatcher
from functools import lru_cache
import json
import os
from pathlib import Path
import re

import aiden_turkish
from aiden_word_review import dictionary
from aiden_recorded_reference import attempt_key, excluded_guides, recorded_examples
from lesson import PROJECT


TOKENS = re.compile(r"[^\W\d_]+(?:[-’'][^\W\d_]+)*")
MEASURE = re.compile(r"\b(?:per cent|percent|point|degrees|millimetres?|millimeters?|megahertz|cubic metres?)\b", re.I)
PRINTED_QUANTITY = re.compile(r"(?:[£$€]\s*)?\b\d[\d,.]*(?:\s*(?:%|°\s*[CF]|mm|cm|MHz|km|kg)(?!\w))?", re.I)
BOOK_PLAN = PROJECT / '审校/Aiden/13-6/阶段存档/待制篇目易错词预检.json'
READING_LIST = BOOK_PLAN.with_name('第13至6册待制作篇目首次试读词音.json')


def term_flags(phrase, original, marked, lexicon):
    printed = TOKENS.findall(original)
    names = {word.casefold() for word in printed[1:] if len(word) > 1 and
             (word[:1].isupper() or any(c.isupper() for c in word[1:]))}
    flags = {}
    for word in TOKENS.findall(phrase):
        lower = word.casefold()
        spelling = lower.replace('’', "'")
        if lower in marked and (len(lower) > 3 or word.isupper()):
            flags[word] = 'lexicon'
        elif lower in names:
            flags[word] = 'name or abbreviation'
        elif (lexicon and len(word) >= 4 and spelling not in lexicon
              and spelling.removesuffix("'s") not in lexicon):
            flags[word] = 'outside pronunciation dictionary'
    if re.search(r'\d', original):
        for measure in MEASURE.findall(phrase):
            flags.setdefault(measure, 'spoken measurement')
    return flags


@lru_cache(maxsize=1)
def saved_readings():
    return json.loads(READING_LIST.read_bytes()) if READING_LIST.is_file() else {}


def first_readings(terms, overrides, lexicon, phrase=''):
    result = {}
    saved = saved_readings()
    protected = set()
    # The paper plan checks the entire sentence; its first clause is the
    # example recorded on its own during the voice preflight.
    spelling = aiden_turkish.example_spelling(phrase.partition(',')[0])
    if spelling:
        result[spelling] = {'source': 'approved English reading',
                            'reading': 'Use the archived Aiden reading of this complete phrase.'}
        protected.add(spelling)
    for name, cue in saved.get('reviewed_phrases', {}).items():
        if re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', phrase, re.I):
            protected.update(w.casefold() for w in TOKENS.findall(name))
            result[name] = {'source': 'course reading', 'reading': cue}
    for word, kind in terms.items():
        key = word.casefold()
        if key in protected:
            continue
        if key in overrides and isinstance(overrides[key], str) and overrides[key].strip():
            result[word] = {'source': 'lesson IPA', 'reading': overrides[key]}
        elif kind == 'name or abbreviation' and not word.isupper():
            choices = lexicon.get(key, set())
            if len(choices) == 1:
                result[word] = {'source': 'CMUdict ARPAbet', 'reading': next(iter(choices))}
            elif not lexicon and key in saved.get('american_readings', {}):
                result[word] = {'source': 'CMUdict ARPAbet', 'reading': saved['american_readings'][key]}
    return result


def dictionary_contrast(phrase, heard, overrides):
    """A generation cue for a single disputed name, never a listening exemption."""
    from aiden_boundaries import words

    expected = words(phrase)
    observed = words(heard or '')
    if len(expected) != len(observed):
        return None
    differences = [(a,b) for a,b in zip(expected, observed) if a != b]
    if len(differences) != 1:
        return None
    name, other = differences[0]
    proper_names = {w.casefold() for w in TOKENS.findall(phrase) if w.istitle() or w[1:] != w[1:].lower()}
    if name not in proper_names or name in {w.casefold() for w in overrides}:
        return None
    lexicon = dictionary()
    left, right = lexicon.get(name, set()), lexicon.get(other, set())
    if len(left) == 1 and right and left.isdisjoint(right):
        return f'For {name}, use the American dictionary pronunciation {next(iter(left))} (ARPAbet).'
    return None


def retry_text(printed, heard, overrides, attempt):
    """Change only the synthesis input for the word that the last take missed."""
    from aiden_boundaries import words
    from aiden_word_review import same_words

    if heard:
        for name, forms in saved_readings().get('retry_spellings', {}).items():
            match = re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', printed, re.I)
            if match:
                # The original phrase remains the reference for both recognizers.
                return printed[:match.start()] + forms[(attempt - 1) % len(forms)] + printed[match.end():]

    matches = list(TOKENS.finditer(printed))
    positions = [(word, match) for match in matches for word in words(match[0])]
    expected, observed = words(printed), words(heard or '')
    if not observed or [word for word, _ in positions] != expected:
        return printed
    protected = {name.casefold() for name in overrides}
    lexicon = dictionary()
    alternate_spellings = {'meis': ('Mees', 'Mease'), 'toohey': ('Tuohy',), 'in': ('inn',)}
    for tag, left, right, first, last in SequenceMatcher(None, expected, observed, autojunk=False).get_opcodes():
        if tag == 'equal' or right-left != 1 or same_words(expected[left:right], observed[first:last]):
            continue
        word, match = positions[left]
        if word in protected or words(match[0]) != [word]:
            continue
        forms = alternate_spellings.get(word, ())
        if forms:
            replacement = forms[attempt % len(forms)]
            if len(lexicon.get(word, ())) != 1 or lexicon[word] != lexicon.get(replacement.casefold()):
                continue
        elif word in {'than', 'then', 'its', 'not', 'and', 'the', 'of', 'to', 'an', 'at'} or (
                word.endswith('ed') and any(candidate in {word[:-1],word[:-2]} for candidate in observed[first:last])):
            replacement = match[0].upper()
        else:
            continue
        return printed[:match.start()] + replacement + printed[match.end():]
    return printed


def paper_plan(ids):
    from editions import lesson_ids

    if len(set(ids)) != len(ids) or set(ids) - set(lesson_ids(range(13, 5, -1))):
        raise ValueError('Expected unique 13–6 lesson IDs')
    lexicon = dictionary()
    # The lightweight GitHub planning runner can use the saved dictionary scan
    # even before the speech and recognition packages are installed.
    saved = {}
    if not lexicon and BOOK_PLAN.exists():
        for batch in json.loads(BOOK_PLAN.read_bytes())['batches']:
            for lesson in batch:
                saved[lesson['lesson']] = {r['sentence']: r for r in lesson['sentences']}
    pron_file = PROJECT.parents[1] / 'tools/tts/pronunciations.json'
    global_words = json.loads(pron_file.read_bytes())['global']
    lessons = []
    for pid in ids:
        paper = json.loads((PROJECT/'原稿'/(pid+'.json')).read_bytes())
        meta = json.loads((PROJECT/'篇目'/pid/'篇目信息.json').read_bytes())
        overrides = {w.casefold(): sound for w,sound in (global_words | meta.get('pronunciation', {})).items()}
        marked = set(overrides)
        returned = {}
        for key, phrase in previously_flagged(pid):
            label = f'意群 {phrase}' if isinstance(phrase, int) else phrase
            returned.setdefault(int(key.rsplit(':', 1)[1]), []).append(label)
        rows = []
        for n, sentence in enumerate((s for para in paper['paragraphs'] for s in para), 1):
            flags = term_flags(sentence, sentence, marked, lexicon)
            old = saved.get(pid, {}).get(n, {})
            if old.get('original') == sentence:
                flags.update({w: kind for w,kind in old['terms'].items() if kind == 'outside pronunciation dictionary'})
            for match in PRINTED_QUANTITY.finditer(sentence):
                flags[match[0].rstrip('.,')] = 'printed number or unit'
            if flags or n in returned:
                rows.append(dict(sentence=n, original=sentence, terms=flags, readings=first_readings(flags, overrides, lexicon, sentence),
                                 returned_phrases=sorted(returned.get(n, []))))
        lessons.append(dict(lesson=pid, printed_test=paper.get('printed_test', paper['test']),
                            title=paper['title'], sentences=rows))
    return dict(batches=[lessons[i:i+20] for i in range(0, len(lessons), 20)])


def previously_flagged(pid, folder=None):
    # These records rank work only. Aiden.take independently verifies the actual
    # source bytes and the full phrase before it admits any recording.
    prior = set()
    paper_review = PROJECT / '审校/Aiden/13-6/复验原声' / (pid + '.退回.json')
    if paper_review.is_file():
        for row in json.loads(paper_review.read_bytes())['takes']:
            prior.add((f"{pid}:{row['sentence']}", row.get('text') or row['phrase']))
    for file in (folder / 'rejected').glob('*.json') if folder else ():
        row = json.loads(file.read_bytes())
        if row.get('accepted') is False and row.get('key') and row.get('printed'):
            prior.add((row['key'], row['printed']))
    return prior


def collect(passage, config, reader, folder):
    from aiden_audio import planned_takes

    pid = passage['id']
    prior = previously_flagged(pid, folder)
    lexicon = dictionary()
    marked = set(word.casefold() for word in reader.lexicon)
    rows = []
    sentences = (text for paragraph in passage['sents'] for text in paragraph)
    for number, original in enumerate(sentences, 1):
        key = f'{pid}:{number}'
        spoken = reader.read_text(original, key)
        for index, (phrase, variant) in enumerate(planned_takes(spoken, key, config)):
            flags = term_flags(phrase, original, marked, lexicon)
            returned = (key, phrase) in prior or (key, index+1) in prior
            rows.append(dict(key=key, position=index, variant=variant, text=phrase,
                             terms=flags, previous_issue=returned))
    return rows


def verified_examples(row, verified):
    """Find another use of the disputed name in a checked recording of this same passage."""
    printed = [w.casefold() for w in TOKENS.findall(row['text'])]
    heard = [w.casefold() for w in TOKENS.findall(row.get('last_heard') or '')]
    disputed = set()
    for op, start, end, _, _ in SequenceMatcher(None, printed, heard, autojunk=False).get_opcodes():
        if op != 'equal':
            disputed.update(printed[start:end])
    reason = row['issue'].partition(': ')[2].split(':', 1)[0]
    terms = [term for term in dict.fromkeys([*row['readings'], *row['terms']])
             if len(term) >= 3 and (term[0].isupper() or row['terms'].get(term) == 'lexicon')
             and (any(word.casefold() in disputed for word in TOKENS.findall(term))
                  or re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', reason, re.I))]
    examples = []
    seen = set()
    for term in terms:
        pattern = re.compile(r'(?<!\w)' + re.escape(term) + r'(?!\w)', re.I)
        target = pattern.search(row['text'])
        if not target:
            continue
        target_left = TOKENS.findall(row['text'][:target.start()].casefold())
        best_rank = None
        seeded = None
        for (key, position), (other, recording) in verified.items():
            if key == row['key'] and position == row['position']:
                continue
            if recording['sha256'] in excluded_guides():
                continue
            # The name must occur in both the printed example and its actual recognition.
            spoken = pattern.search(recording['transcript'])
            if not spoken:
                continue
            words = other.split()
            match = pattern.search(other)
            if match is None:
                continue
            at = len(other[:match.start()].split())
            quote = ' '.join(words[max(0, at-3):at+len(term.split())+4])
            identity = (term.casefold(), quote.casefold())
            if identity in seen:
                continue
            seen.add(identity)
            example = dict(term=term, spoken_form=spoken[0], quote=quote, key=key, phrase=position+1,
                           sha256=recording['sha256'])
            examples.append(example)
            # Prefer the same preceding word or two phrase-initial uses.
            # Reusing the seed does not copy any sound into the new target.
            left = TOKENS.findall(other[:match.start()].casefold())
            rank = (left[-1:] == target_left[-1:], -abs(len(left) - len(target_left)))
            seed = recording.get('seed')
            if type(seed) is int and seed >= 0 and (best_rank is None or rank > best_rank):
                best_rank = rank
                seeded = dict(example, mode='original-direction', seed=seed)
        if seeded:
            examples.insert(0, seeded)
    return examples


def prepare(engine, passage, config, reader):
    from aiden_audio import UnverifiedTake
    from aiden_checkpoint import rejected_seed

    rows = collect(passage, config, reader, engine.folder)
    lexicon = dictionary()
    overrides = {w.casefold(): reading for w,reading in reader.lexicon.items()}
    for row in rows:
        row['readings'] = first_readings(row['terms'], overrides, lexicon, row['text'])
    # Give a returned take its real neighbours as instructions only. The model
    # receives just the failed phrase in its text field and both readers check it.
    for i, row in enumerate(rows):
        neighbours = []
        if i:
            before = ' '.join(rows[i-1]['text'].split()[-6:])
            neighbours.append(f'The preceding passage ends with "{before}".')
        if i+1 < len(rows):
            after = ' '.join(rows[i+1]['text'].split()[:6])
            neighbours.append(f'The following passage begins with "{after}".')
        if neighbours:
            engine.retry_context[row['key'], row['text']] = ' '.join(
                [*neighbours, 'Use these neighbours for phrasing. Speak only the supplied text.'])
    risks = [row for row in rows if row['previous_issue'] or row['terms']]
    risks.sort(key=lambda row: not row['previous_issue'])
    report = engine.folder.parent / 'native-pronunciation.json'
    verified = {}
    failures = {}
    tried = set()
    for note in (engine.folder / 'rejected').glob('*.json'):
        entry = json.loads(note.read_bytes())
        examples = [e for e in [entry.get('source_example'), *entry.get('other_source_examples', [])] if e]
        if (examples and entry.get('sha256') == note.stem
                and rejected_seed(note, entry['key'], entry['printed']) is not None):
            for example in examples:
                tried.add(attempt_key(entry['key'], entry['printed'], example))

    def record():
        # Keep a readable checkpoint even when the runner is interrupted.
        temp = report.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(lesson=passage['id'], phrases=rows), ensure_ascii=False),
                        encoding='utf-8')
        temp.replace(report)

    def attempt(row, phase, example=None):
        try:
            reference = ', '.join(f"{w} ({v['reading']})" for w,v in row['readings'].items()
                                  if v['source'] == 'CMUdict ARPAbet')
            cues = [v['reading'] for v in row['readings'].values() if v['source'] == 'course reading']
            if reference:
                cues.append(f'American dictionary pronunciations in ARPAbet: {reference}.')
            cue = ' '.join(cues) or None
            _, recording = engine.take(row['text'], row['key'], row['variant'], reader, row['position'],
                                       phase=phase, initial_focus=next(iter(row['terms']), None),
                                       initial_pronunciation=cue, source_example=example)
        except UnverifiedTake as error:
            row.update(status='needs rereading', issue=str(error), last_heard=error.transcript)
            failures[row['key'], row['position']] = error
            record()
            return error
        row['status'] = 'source verified'
        row.pop('issue', None)
        row.pop('last_heard', None)
        row['source_sha256'] = recording['sha256']
        failures.pop((row['key'], row['position']), None)
        verified[row['key'],row['position']] = (row['text'], recording)
        engine.snapshots.after_sentence()
        return None

    def try_examples(row):
        for example in [*recorded_examples(row), *verified_examples(row, verified)]:
            identity = attempt_key(row['key'], row['text'], example)
            if identity in tried:
                continue
            tried.add(identity)
            row.setdefault('source_examples', []).append(example)
            if attempt(row, 'reference', example) is None:
                return True
            engine.snapshots.after_sentence()
        return False

    record()

    print(f"{passage['id']}: checking {len(risks)} priority phrases before mastering", flush=True)
    pending = [row for row in risks
               if attempt(row, 'restore' if row['previous_issue'] else 'probe') is not None]
    if pending:
        # Give every remaining phrase a turn before spending another synthesis
        # attempt on any one word. Preserve every success on the same runner.
        for row in rows:
            if 'status' not in row and attempt(row, 'probe') is not None:
                pending.append(row)
        pending = [row for row in pending if not try_examples(row)]
        engine.snapshots.after_sentence(force=True)
        phase = 'resume'
        while pending:
            unresolved = []
            for row in pending:
                error = attempt(row, phase)
                if error is not None:
                    unresolved.append(row)
            record()
            engine.snapshots.after_sentence(force=True)
            if len(unresolved) == len(pending):
                remaining = [row for row in unresolved if not try_examples(row)]
                engine.snapshots.after_sentence(force=True)
                if len(remaining) == len(unresolved):
                    errors = [failures[row['key'], row['position']] for row in remaining]
                    print('Unverified recordings still required before mastering:',
                          *errors, sep='\n', flush=True)
                    raise errors[0]
                unresolved = remaining
            if unresolved:
                print(f"{passage['id']}: verified {len(pending)-len(unresolved)} more phrases; "
                      f"continuing the remaining {len(unresolved)} on this runner", flush=True)
            pending = unresolved
            phase = 'repair'
    record()

def save_batch_plan(ids, destination):
    plan = paper_plan(ids)
    destination.write_text(json.dumps(plan, ensure_ascii=False, indent=1)+'\n', encoding='utf-8')
    print(f'Pronunciation preparation for {len(ids)} lessons, in {len(plan["batches"])} groups of at most 20')
    if summary := os.getenv('GITHUB_STEP_SUMMARY'):
        with open(summary, 'a', encoding='utf-8') as stream:
            for batch in plan['batches']:
                print('预检篇目 ' + '、'.join(row['lesson'] for row in batch), file=stream)
                print(file=stream)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('lessons', help='JSON array of printed lesson IDs')
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    save_batch_plan(json.loads(args.lessons), args.destination)
