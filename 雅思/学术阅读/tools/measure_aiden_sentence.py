"""Measure the production voice and recognizer separately on a specified printed sentence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import time
from unittest.mock import patch

from audio_lesson import LESSON, PID, Reader, cet, load
import aiden_audio
from aiden_profile import IDENTITY
from lesson import save


def measure(number, output, engine=None, reader=None, sentences=None, *, keep_rendered=False, phrase=None, fresh_seed=None):
    if fresh_seed is not None and (phrase is None or type(fresh_seed) is not int or fresh_seed < 1):
        raise ValueError('A fresh seed requires exactly one phrase and a positive seed')
    if sentences is None:
        sentences = [row['en'] for paragraph in load()['paras'] for row in paragraph]
    if not 1 <= number <= len(sentences):
        raise ValueError('Sentence number is outside this passage')
    original = sentences[number - 1]
    if reader is None:
        reader = Reader()
        reader.lexicon.update(json.loads((LESSON / '篇目信息.json').read_text())['pronunciation'])
    config = json.loads((cet.G.HERE / 'voices.json').read_text())[cet.VOICE]
    key = f'{PID}:{number}'
    reading = reader.read_text(original, key)
    if engine is None:
        engine = aiden_audio.Aiden()
    result = dict(lesson=PID, sentence=number, model=IDENTITY, text=original, read=reading,
                  groups=cet.narration_phrases(reading, key, config['clause_pause']),
                  cores=len(os.sched_getaffinity(0)), calls=[])
    if phrase is not None:
        plan = aiden_audio.planned_takes(reading, key, config)
        if not 1 <= phrase <= len(plan):
            raise ValueError('Phrase number is outside this sentence')
        result.update(scope='phrase', phrase=phrase, phrase_passed=False)
        if fresh_seed is not None:
            result['fresh_seed'] = fresh_seed
    generate = engine.render
    recognize = aiden_audio.recognize

    def timed_render(text, seed, pron, *, focus=None, pronunciation_cue=None):
        now = time.monotonic()
        wav = generate(text, seed, pron, focus=focus, pronunciation_cue=pronunciation_cue)
        row = dict(phase='generate', seed=seed, seconds=round(time.monotonic()-now, 3),
                   audio_seconds=round(len(wav)/24000, 3), text=text)
        if keep_rendered:
            folder = output.parent / 'rendered'
            folder.mkdir(exist_ok=True)
            path = folder / f'{PID}-{number}-{len(result["calls"])}-{seed}.flac'
            aiden_audio.save_raw_take(path, wav)
            row['recording'] = path.relative_to(output.parent).as_posix()
            row['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        result['calls'].append(row)
        save(output, result)
        print(row, flush=True)
        return wav

    def timed_recognize(wav):
        now = time.monotonic()
        transcript, tokens = recognize(wav)
        row = dict(phase='recognize', seconds=round(time.monotonic()-now, 3), transcript=transcript)
        result['calls'].append(row)
        save(output, result)
        print(row, flush=True)
        return transcript, tokens

    start = time.monotonic()
    try:
        with patch.object(engine, 'render', timed_render), patch.object(aiden_audio, 'recognize', timed_recognize):
            if phrase is None:
                audio, spans = engine.sentence(reading,key,engine,reader,engine.style(config['style']),config['speed'],config)
                result.update(passed=True, review=engine.review[key], seconds_of_sentence=len(audio)/cet.G.SR,
                              measured_groups=len(spans))
            else:
                text, variant = plan[phrase - 1]
                options = {} if fresh_seed is None else {'fresh_seed': fresh_seed}
                audio, checked = engine.take(text, key, variant, reader, phrase - 1, **options)
                if fresh_seed is not None and not any(call['phase'] == 'generate' for call in result['calls']):
                    raise ValueError('The requested new phrase has no generated audio')
                result.update(phrase_passed=True, phrase_text=text, source=checked,
                              seconds_of_phrase=len(audio)/24000, measured_groups=1)
    except Exception as error:
        result.update(passed=False, error=f'{type(error).__name__}: {error}')
        raise
    finally:
        result.update(wall_seconds=round(time.monotonic()-start,3),
                      max_rss_gib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20,3))
        save(output, result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('sentence', type=int)
    parser.add_argument('output', type=Path)
    parser.add_argument('--keep-rendered', action='store_true')
    parser.add_argument('--phrase', type=int, help='Only recover this complete phrase, numbered from one')
    parser.add_argument('--fresh-seed', type=int, help='Record a new take of this phrase starting at this seed or later')
    args = parser.parse_args()
    measure(args.sentence, args.output, keep_rendered=args.keep_rendered, phrase=args.phrase, fresh_seed=args.fresh_seed)
