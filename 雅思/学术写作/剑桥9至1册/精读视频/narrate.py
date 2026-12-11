"""Use the published 21–10 Aiden recording chain with the released 9–1 manuscripts."""
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BOOKS = HERE.parent
SHARED = BOOKS.parent / '精读视频'
sys.path.insert(0, str(SHARED))
IDS = [f'{b}-{t}-{k}' for b in range(9, 0, -1) for t in range(1, 5) for k in (1, 2)]


DIRECTIONS = {
    '1-4-1': ('chorleywood',
              ' Pronounce Chorleywood as the three connected syllables CHORE-lee-wood. '
              'Continue the joined syllables of the original opening take, with the ch of chalk.'),
    '5-3-1': ('hindon',
              ' Read the English place name Hindon with two syllables, HIN-duhn. '
              'Start with a clear h as in hill and finish with the unstressed last syllable of London. '
              'Join the two syllables without a pause, then read every following word and number naturally.'),
    '2-1-2': ('for contraception',
              ' Read "share responsibility for contraception" as one natural phrase. '
              'Link the end of "for" directly to the initial k sound of "contraception". '
              'Keep the words together at a comfortable pace.'),
}


def master_suffix(key):
    cue = DIRECTIONS.get(key)
    if not cue:
        return ''
    return '-' + hashlib.sha256(json.dumps(cue).encode()).hexdigest()[:16]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def manuscript(key):
    if key not in IDS:
        raise ValueError(key)
    folder = BOOKS / '精读译稿'
    index_path = folder / '精读清单.json'
    edition = read(BOOKS / '精读交付签名.json')
    if hashlib.sha256(index_path.read_bytes()).hexdigest() != edition['files']['精读译稿/精读清单.json']:
        raise ValueError('精读清单与正式出版签名不同')
    proof = next(p for p in read(index_path)['lessons'] if p['id'] == key)
    file = folder / (key + '.json')
    if hashlib.sha256(file.read_bytes()).hexdigest() != proof['json_sha256']:
        raise ValueError(key + ' 逐句稿与已发布定稿不同')
    row = read(file)
    row['aligned'] = [[(s['en'], s['zh']) for s in g] for g in row['paragraphs']]
    row['en'] = [' '.join(en for en,_ in g) for g in row['aligned']]
    if hashlib.sha256('\n\n'.join(row['en']).encode()).hexdigest() != proof['english_sha256']:
        raise ValueError(key + ' 英文录音输入与定稿不同')
    return row, proof


@contextmanager
def chorleywood_reference():
    import aiden_audio
    from aiden_recorded_reference import MODE, recorded_examples, reference_wave

    # One isolated GitHub worker reads this essay. Only these two complete
    # phrases use the opening sentence as a voice prompt; the output is newly spoken.
    phrases = [
        ('W1T4A1:3', 1, 'close to what the map identifies as Chorleywood Park and Golf Course.', 'park and golf course'),
        ('W1T4A1:5', 3, 'where Chorleywood Station was located.', 'station was located'),
    ]
    examples = {
        ending: next(ref for ref in recorded_examples(dict(key=key, position=position, text=text))
                     if ref['mode'] == MODE)
        for key, position, text, ending in phrases
    }
    opening = examples['station was located']
    original = aiden_audio.Aiden

    class MapReader(original):
        def render(self, script, seed, pron, **settings):
            phrase = script.casefold().rstrip('.,:; ')
            if phrase == opening['quote'].casefold().rstrip('.,:; '):
                # This complete take was already accepted by both final MP4 decoders.
                # Reuse its samples and send it through the normal word and AAC checks.
                print('复用已核准的完整开场意群', opening['sha256'], flush=True)
                return reference_wave(opening)
            for ending, example in examples.items():
                if phrase.endswith(ending):
                    settings['recorded_example'] = example
                    break
            return super().render(script, seed, pron, **settings)

    aiden_audio.Aiden = MapReader
    try:
        yield
    finally:
        aiden_audio.Aiden = original


def record(key, work):
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    row, _ = manuscript(key)
    lesson = f"W{row['book']}T{row['test']}A{row['task']}"
    # The shared imports bind the lesson and select the matching CET speech modules.
    os.environ.update(IELTS_NARRATOR='Aiden', IELTS_LESSON=lesson, IELTS_WORK=str(work))
    import writing_video
    from aiden_profile import confirm
    if key in DIRECTIONS:
        from audio_lesson import PID
        from aiden_audio import WRITING_DIRECTIONS
        if PID != lesson:
            raise ValueError(f'录音模块载入了 {PID}，本篇应为 {lesson}')
        WRITING_DIRECTIONS[lesson] = DIRECTIONS[key]
    with chorleywood_reference() if key == '1-4-1' else nullcontext():
        writing_video.record(row, work, tail=1.5 if row['task'] == 1 else 2.5)
    timing = read(work / 'audio.json')
    confirm(timing)
    if [s['text'] for s in timing['sentences']] != [en for g in row['aligned'] for en,_ in g]:
        raise ValueError(key + ' 配音合成文稿不一致')
    print(lesson, timing['narrator'], len(timing['sentences']), 'sentences', flush=True)


if __name__ == '__main__':
    if sys.argv[1] == '--master-suffix':
        print(master_suffix(sys.argv[2]))
    else:
        record(sys.argv[1], Path(sys.argv[2]))
