"""Use the published 21–10 Aiden recording chain with the released 9–1 manuscripts."""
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
    '1-4-1': ('chorleywood station',
              ' Say Chorleywood Station as one natural place name. Start with the ch of chair. '
              'The first syllable is the English word chore. Join it smoothly to lee and wood, then say Station.'),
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
