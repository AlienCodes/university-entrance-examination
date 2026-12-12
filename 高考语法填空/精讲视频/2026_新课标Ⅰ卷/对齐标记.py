"""Align step reveals, method cards, and answer reveals to exact Whisper word timestamps."""
import json
import os
from pathlib import Path
import re
from difflib import SequenceMatcher
import numpy as np
from faster_whisper import WhisperModel
from opencc import OpenCC
from scipy.signal import resample_poly
import soundfile as sf

from 合轨 import recording_path


def apply(directory, timeline_path):
    cues = json.loads(timeline_path.read_text(encoding='utf-8'))
    model = WhisperModel(os.getenv('GRAMMAR_ALIGN_MODEL', 'base'), device='cpu', compute_type='int8', cpu_threads=3)
    cc = OpenCC('t2s')

    def strip_zh(s):
        return ''.join(re.findall(r'[\u3400-\u9fff0-9]', cc.convert(s)))

    def align_turn(text, wav_path):
        target = strip_zh(text)
        wav, sr = sf.read(wav_path, dtype='float32')
        active = np.flatnonzero(abs(wav) > .0025)
        wav = wav[max(0, active[0] - 1100):min(len(wav), active[-1] + 4200)]
        results, _ = model.transcribe(
            resample_poly(wav, 2, 3),
            language='zh',
            condition_on_previous_text=False,
            beam_size=3,
            word_timestamps=True,
            initial_prompt='语法填空、提示词、词性、谓语、非谓语、不定式、被动语态、定冠词、介词、关系代词、先行词、比较级、动名词、现在分词、过去分词、大集、汉朝、日常必需品、街头美食、句首大写。',
        )
        heard, times = [], []
        for seg in results:
            for w in seg.words or []:
                chars = strip_zh(w.word)
                for k, ch in enumerate(chars):
                    heard.append(ch)
                    times.append(w.start + (w.end - w.start) * k / max(len(chars), 1))
        if not times:
            return target, {}, len(wav) / sr
        lookup = {}
        for i, j, n in SequenceMatcher(None, target, ''.join(heard), autojunk=False).get_matching_blocks():
            for k in range(n):
                lookup[i + k] = times[j + k]
        return target, lookup, len(wav) / sr

    def locate_in_cue(cue, anchor):
        needle = strip_zh(anchor)
        for tr in cue['turns']:
            if tr['lang'] != 'zh':
                continue
            target_plain = strip_zh(tr['text'])
            if needle in target_plain:
                target, lookup, dur = align_turn(tr['text'], recording_path(directory, tr['text']))
                begin = target.index(needle)
                if lookup:
                    closest = min(lookup, key=lambda ix: abs(ix - begin))
                    if abs(closest - begin) <= 6:
                        local_t = float(np.interp(begin, sorted(lookup), [lookup[k] for k in sorted(lookup)]))
                        return round(tr['at'] + max(0.0, local_t - 0.12), 3)
                local_t = dur * begin / max(len(target), 1)
                return round(tr['at'] + max(0.0, local_t - 0.12), 3)
        raise ValueError(f"Anchor '{anchor}' not found in cue {cue['id']}")

    for c in cues:
        dur_total = c['frames'] / 24.0
        if c['kind'] == 'method':
            times = []
            for sc in c['stepCards']:
                t_val = locate_in_cue(c, sc['anchor'])
                if times:
                    t_val = max(times[-1] + 0.5, t_val)
                times.append(round(min(dur_total - 1.0, t_val), 3))
            c['cardTimes'] = times
            print(c['id'], 'cardTimes=', times, flush=True)
        elif c['kind'] == 'q_solve':
            times = []
            for anc in c['stepAnchors']:
                t_val = locate_in_cue(c, anc)
                if times:
                    t_val = max(times[-1] + 0.5, t_val)
                times.append(round(min(dur_total - 1.5, t_val), 3))
            c['stepTimes'] = times
            # Trap box reveals slightly after step 3 starts (or near last third of step 3)
            last_zh_end = max(tr['end'] for tr in c['turns'])
            trap_t = min(last_zh_end - 1.2, times[-1] + max(1.8, (last_zh_end - times[-1]) * 0.45))
            c['trapTime'] = round(max(times[-1] + 0.6, trap_t), 3)
            print(c['id'], 'stepTimes=', times, 'trapTime=', c['trapTime'], flush=True)
        elif c['kind'] == 'q_answer':
            en_turns = [tr for tr in c['turns'] if tr['lang'] == 'en']
            c['answerAt'] = round(en_turns[0]['at'] - 0.10, 3) if en_turns else 0.8
            c['fullReadAt'] = round(en_turns[-1]['at'] - 0.10, 3) if en_turns else 3.0
            last_zh = [tr for tr in c['turns'] if tr['lang'] == 'zh'][-1]
            c['mnemonicAt'] = round(max(c['fullReadAt'] + 0.8, last_zh['at'] - 0.10), 3)
            print(c['id'], 'answerAt=', c['answerAt'], 'fullReadAt=', c['fullReadAt'], 'mnemonicAt=', c['mnemonicAt'], flush=True)
        elif c['kind'] == 'q_read':
            en_turns = [tr for tr in c['turns'] if tr['lang'] == 'en']
            c['readEnAt'] = round(en_turns[0]['at'], 3) if en_turns else 0.5
            # Hint reveal right when teacher starts talking about the bracket / hint (after first Chinese translation turn)
            zh_turns = [tr for tr in c['turns'] if tr['lang'] == 'zh']
            if len(zh_turns) >= 3:
                c['hintAt'] = round(zh_turns[2]['at'] - 0.10, 3)
            else:
                c['hintAt'] = round(dur_total * 0.55, 3)
            print(c['id'], 'readEnAt=', c['readEnAt'], 'hintAt=', c['hintAt'], flush=True)
        elif c['kind'] == 'fullread':
            en_turns = [tr for tr in c['turns'] if tr['lang'] == 'en']
            c['sentTimes'] = [round(tr['at'], 3) for tr in en_turns]
            c['sentEnds'] = [round(tr['end'], 3) for tr in en_turns]
            print(c['id'], 'sentTimes=', c['sentTimes'], flush=True)

    timeline_path.write_text(json.dumps(cues, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    import sys
    apply(Path(sys.argv[1]), Path(sys.argv[2]))
