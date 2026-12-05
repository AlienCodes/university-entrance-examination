"""从已编码视频中导出中文疑似气流和读音复听片段，同时保留原时间、原电平。

python 续写配音复听.py lesson.mp4 timeline.json review-directory
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import wave

import numpy as np

from 去呼吸 import audit_teacher_audio

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '高考续写/动画微课/雪夜被困/自然配音'))
from 讲课变调 import pronunciation_targets
from 续写得字语流 import write_turn, write_manifest

RATE = 24000


def turns(pages, fps):
    for page in pages:
        start = page['first'] / fps
        if 'turns' in page:
            for t in page['turns']:
                if 'at' in t and 'end' in t:  # Snow lesson: seconds, relative to the shot.
                    first, last = t['at'], t['end']
                else:                          # Remaining lessons: samples at 24 kHz.
                    first, last = t['start'] / RATE, t['stop'] / RATE
                yield (t['lang'], t['text'], start + first, start + last)
        else:
            caps = page['captions']
            runs = []
            for cap in caps:
                text = cap['text']
                lang = 'zh' if re.search(r'[\u3400-\u9fff]', text) else 'en'
                # Captions may split mid-word. Only changes of speaker give a
                # safe clip boundary when a legacy timeline lacks audio turns.
                if runs and lang == runs[-1][0]:
                    runs[-1][1] += text
                else:
                    runs.append([lang, text, cap['at']])
            for i, (lang, text, when) in enumerate(runs):
                end = runs[i+1][2] if i+1 < len(runs) else page['frames'] / fps
                yield (lang, text, start + when, start + end)


def excerpt(x, start, stop, path):
    i = max(0, round(start * RATE))
    j = min(len(x), round(stop * RATE))
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes(x[i:j].tobytes())


def review(media, timeline, output, fps, verify_readings=False, de_only=False):
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        pcm = Path(td) / 'decode.s16'
        subprocess.run(['ffmpeg', '-v', 'error', '-i', str(media), '-map', '0:a:0',
                        '-ac', '1', '-ar', str(RATE), '-f', 's16le', str(pcm)], check=True)
        x = np.memmap(pcm, dtype='<i2', mode='r')
        duration = len(x) / RATE
        spans = list(turns(json.loads(timeline.read_text()), fps))
        found = []
        tones = []
        de_turns = []
        for n, (lang, text, start, stop) in enumerate(spans):
            if lang != 'zh':
                continue
            next_start = spans[n+1][2] if n+1 < len(spans) else duration
            if not (0 <= start < stop <= duration + .1 and next_start >= stop - .01):
                raise ValueError('Invalid timeline near: ' + text)
            a, b = round(start * RATE), min(len(x), round(next_start * RATE))
            speech = x[a:round(stop * RATE)]
            acoustic = None
            if '得' in text:
                if verify_readings:
                    from 续写读音 import check_teacher_readings
                    acoustic = check_teacher_readings(speech, RATE, text)
                de_turns.append(write_turn(output/'de-context-review', len(de_turns)+1, speech,
                                           RATE, text, start, acoustic or []))
            if de_only:
                continue
            for left, right, peak in audit_teacher_audio(x[a:b], RATE):
                t0, t1 = round(start + left, 3), round(start + right, 3)
                name = f'pause-{len(found)+1:03}.wav'
                excerpt(x, t0-.8, t1+.8, output / name)
                found.append(dict(start=t0, stop=t1, peak_rms_dbfs=peak, text=text, file=name))
            targets = pronunciation_targets(text)
            if targets:
                name = f'tone-{len(tones)+1:03}.wav'
                excerpt(x, start, min(stop + .12, next_start), output / name)
                turn = dict(start=round(start, 3), stop=round(stop, 3), text=text,
                            targets=targets, file=name)
                if verify_readings:
                    from 续写读音 import check_teacher_readings
                    turn['acoustic'] = check_teacher_readings(speech, RATE, text) if acoustic is None else acoustic
                tones.append(turn)
        del x
    write_manifest(output/'de-context-review', media, de_turns)
    result = dict(breath_audit=not de_only, de_context_turns=len(de_turns), media=media.name, rate=RATE, fps=fps, turns=sum(t[0]=='zh' for t in spans),
                  pause_candidates=found, pronunciation_review=tones)
    (output / 'review.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('media', type=Path)
    p.add_argument('timeline', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--fps', type=float, default=24)
    p.add_argument('--verify-readings', action='store_true',
                   help='独立核对下载成品中的实际声母、韵母、声调，随回放导出定位证据')
    p.add_argument('--de-context-only', action='store_true',
                   help='只从已有成片保留所有得字的完整语流，输出待复听清单。需要 pypinyin。')
    args = p.parse_args()
    result = review(args.media, args.timeline, args.output, args.fps, args.verify_readings, args.de_context_only)
    if args.de_context_only:
        print(f"中文 {result['turns']} 段，得字整句 {result['de_context_turns']} 段。")
        sys.exit(0)
    print(f"中文 {result['turns']} 段，待复听气流 {len(result['pause_candidates'])} 处，"
          f"目标读音 {len(result['pronunciation_review'])} 段，得字整句 {result['de_context_turns']} 段。")
