"""Align source quote appearance, keyword flashes, step wipes, 10 formula boards, and why-highlights via Whisper."""
import json
import os
from pathlib import Path
import re
import sys
from difflib import SequenceMatcher
import numpy as np
from faster_whisper import WhisperModel
from opencc import OpenCC
from scipy.signal import resample_poly
import soundfile as sf

from 编排 import edition
from 合轨 import recording_path

CITATION_RE = re.compile(r'原文第[一二三四五六七八九十0-9]+段第[一二三四五六七八九十0-9]+句')
PARA2_RE = re.compile(r'看(?:一[眼下](?:(?:续写)?题目(?:已经给出|给我们)的)?|一下(?:第二段)?(?:题目)?(?:已经给出|给我们)的)?第二段(?:题目)?(?:已经给出|给我们)?的?(?:开头|段首)')


def apply(directory, timeline):
    cues = json.loads(timeline.read_text(encoding='utf-8'))
    scripts = edition()[1]
    model = WhisperModel(os.getenv('SNOW_ZH_RECOGNIZER', 'small'), device='cpu', compute_type='int8', cpu_threads=3)
    cc = OpenCC('t2s')

    def strip(s):
        return ''.join(re.findall('[\u3400-\u9fff0-9]', cc.convert(s)))

    align_cache = {}

    def align_turn(text, wav_path):
        if text in align_cache:
            return align_cache[text]
        target = strip(text)
        wav, sr = sf.read(wav_path, dtype='float32')
        active = np.flatnonzero(abs(wav) > .0025)
        wav = wav[max(0, active[0] - 1100):min(len(wav), active[-1] + 5800)]
        results, _ = model.transcribe(
            resample_poly(wav, 2, 3), language='zh',
            condition_on_previous_text=False, beam_size=3, word_timestamps=True,
            initial_prompt='二零二一年十二月八省八校联考、读后续写、难忘的绕桶赛、牛仔、贝基、老红马、小棕马、绕桶赛、蓝丝带、起跑门、围栏、窃笑、发令员、哨声、木桶、金色尘土、播音员、看台、轻拍牛仔脖颈、倒数第二名、主语的前面、牛仔绕过第二个木桶、如雷般冲向第三个木桶、而且也赢得了所有人由衷的尊重、现在分词、伴随状语、伴随复合结构、强调句、过去分词短语、部分倒装、前倒后不倒、这五个字、完全倒装、表语前置、系动词、过去完成时、一般过去时、宾语从句、清清楚楚、明明白白、余韵悠长、严丝合缝、题目已经给出的第二段开头、地道表达。',
        )
        heard = []
        times = []
        end_times = []
        for seg in results:
            for w in seg.words:
                chars = strip(w.word)
                for k, ch in enumerate(chars):
                    heard.append(ch)
                    times.append(w.start + (w.end - w.start) * k / max(len(chars), 1))
                    end_times.append(w.start + (w.end - w.start) * (k + 1) / max(len(chars), 1))
        assert times
        lookup = {}
        end_lookup = {}
        for i, j, n in SequenceMatcher(None, target, ''.join(heard), autojunk=False).get_matching_blocks():
            for k in range(n):
                lookup[i + k] = times[j + k]
                end_lookup[i + k] = end_times[j + k]
        res = (target, lookup, len(wav) / sr, end_lookup)
        align_cache[text] = res
        return res

    def _interp_map(mp, pos, dur, total_len):
        if not mp:
            return dur * pos / max(total_len, 1)
        keys = sorted(mp)
        return float(np.interp(pos, keys, [mp[k] for k in keys]))

    def locate(target, lookup, anchor, caps, dur):
        needle = strip(anchor)
        begin = target.index(needle)
        closest = min(lookup, key=lambda ix: abs(ix - begin)) if lookup else 100000
        if abs(closest - begin) <= 5:
            return float(np.interp(begin, sorted(lookup), [lookup[k] for k in sorted(lookup)]))
        offset = 0
        for i, cap in enumerate(caps):
            part = strip(cap['text'])
            count = len(part)
            if offset <= begin < offset + count:
                end = caps[i + 1]['at'] if i + 1 < len(caps) else dur
                return cap['at'] + (end - cap['at']) * (begin - offset) / max(count, 1)
            offset += count
        return dur * begin / max(len(target), 1)

    for c, ss in zip(cues, scripts, strict=True):
        dur_total = c['frames'] / 24
        if c.get('marks'):
            original = ss[0]
            target, lookup, dur, _ = align_turn(original, recording_path(directory, original))
            for mark in c['marks']:
                at = locate(target, lookup, mark['anchor'], c['captions'], dur)
                mark['at'] = round(max(.08, at - .10), 3)
                assert mark['at'] + 1.05 < dur_total, (c['heading'], mark['at'], dur_total)
                print(c['heading'], mark['anchor'], mark['at'], flush=True)
            if c['kind'] == 'evidence':
                mark_at = c['marks'][0]['at']
                m_cite = CITATION_RE.search(original)
                if m_cite:
                    cite_at = locate(target, lookup, m_cite.group(), c['captions'], dur)
                    quote_at = round(max(0.15, min(mark_at - 0.15, cite_at - 0.18)), 3)
                else:
                    quote_at = round(max(0.15, mark_at - 0.40), 3)
                c['quoteAt'] = quote_at
                m_p2 = PARA2_RE.search(original) if c.get('para2Preview') else None
                if m_p2:
                    p2_at = locate(target, lookup, m_p2.group(), c['captions'], dur)
                    c['para2At'] = round(max(0.15, min(quote_at - 1.0, p2_at - 0.18)), 3)
                    print('  para2At=', c['para2At'], 'quoteAt=', quote_at, flush=True)
                else:
                    print('  quoteAt=', quote_at, flush=True)
                anchors = c.get('stepAnchors') or []
                if anchors:
                    raw_times = [locate(target, lookup, a, c['captions'], dur) for a in anchors]
                    step_times = []
                    for idx, rt in enumerate(raw_times):
                        t_val = max(0.35, rt - 0.08)
                        if idx > 0:
                            t_val = max(step_times[-1] + 0.85, t_val)
                        t_val = min(dur_total - 0.55 - (len(anchors) - 1 - idx) * 0.45, t_val)
                        step_times.append(round(t_val, 3))
                    c['stepTimes'] = step_times
                    print('  stepTimes=', step_times, flush=True)
                gb = c.get('grammarBoard')
                if gb:
                    gb_keys = [
                        ('boardAnchor', 'grammarBoardAt'),
                        ('exampleAnchor', 'gbStep1At'),
                        ('step1Anchor', 'gbStep2At'),
                        ('step2Anchor', 'gbStep3At'),
                    ]
                    if gb.get('step3Anchor'):
                        gb_keys.append(('step3Anchor', 'gbStep4At'))
                    prev_t = max(quote_at + 1.5, step_times[0] + 1.0 if anchors else 2.0)
                    for src_k, dst_k in gb_keys:
                        rt = locate(target, lookup, gb[src_k], c['captions'], dur)
                        tv = round(min(dur_total - 0.6, max(prev_t, rt - 0.12)), 3)
                        c[dst_k] = tv
                        prev_t = tv + 0.35
                    print('  grammarBoard=', c['num'], {dst_k: c[dst_k] for _, dst_k in gb_keys}, flush=True)
            elif c['kind'] == 'given' and c.get('para2Preview') and len(ss) >= 2 and len(c.get('turns', [])) >= 2:
                turn1_text = ss[1]
                t1_at = c['turns'][1]['at']
                target1, lookup1, dur1, _ = align_turn(turn1_text, recording_path(directory, turn1_text))
                p2_anc = c.get('para2Anchor') or '第二段开头'
                p2_local = locate(target1, lookup1, p2_anc, [], dur1)
                c['para2At'] = round(t1_at + max(0.05, p2_local - 0.18), 3)
                p2_mark_anc = c.get('para2MarkAnchor') or c['para2Preview'][1]
                p2_mark_local = locate(target1, lookup1, p2_mark_anc, [], dur1)
                c['para2MarkAt'] = round(max(c['para2At'] + 0.15, t1_at + max(0.08, p2_mark_local - 0.12)), 3)
                if c.get('para2HintAnchor'):
                    p2_hint_local = locate(target1, lookup1, c['para2HintAnchor'], [], dur1)
                    c['para2HintAt'] = round(max(c['para2MarkAt'] + 0.35, t1_at + max(0.15, p2_hint_local - 0.12)), 3)
                if c.get('para2EndAnchor'):
                    p2_end_local = locate(target1, lookup1, c['para2EndAnchor'], [], dur1)
                    min_end = max(c['para2MarkAt'] + 1.8, (c.get('para2HintAt') or c['para2MarkAt']) + 1.2)
                    c['para2End'] = round(min(dur_total - 2.0, max(min_end, t1_at + max(0.20, p2_end_local - 0.15))), 3)
                    c['logicAt'] = c['para2End']
                print('  given para2At=', c['para2At'], 'para2MarkAt=', c['para2MarkAt'],
                      'para2HintAt=', c.get('para2HintAt'), 'para2End=', c.get('para2End'), flush=True)
        elif c['kind'] == 'check' and c.get('whyHighlights') and c.get('turns'):
            last_turn = c['turns'][-1]
            if last_turn['lang'] == 'zh':
                turn_text = last_turn['text']
                target, lookup, dur, _ = align_turn(turn_text, recording_path(directory, turn_text))
                hl_times = {}
                for kw in c['whyHighlights']:
                    clean_kw = strip(kw)
                    if clean_kw and clean_kw in target:
                        local_t = locate(target, lookup, kw, [], dur)
                        hl_times[kw] = round(last_turn['at'] + max(0.05, local_t - 0.08), 3)
                c['whyHighlightTimes'] = hl_times
                print('check', c['num'], 'whyHighlightTimes=', hl_times, flush=True)

    synced_turns = 0
    synced_bounds = 0
    for c in cues:
        caps = c.get('captions') or []
        for turn in c.get('turns') or []:
            if turn.get('lang') != 'zh':
                continue
            t_at = float(turn['at'])
            t_end = float(turn['end'])
            idxs = [i for i, cp in enumerate(caps)
                    if not cp.get('meaning') and (t_at - 0.06) <= float(cp['at']) < (t_end - 0.05)]
            if len(idxs) < 2:
                continue
            target, lookup, dur, end_lookup = align_turn(turn['text'], recording_path(directory, turn['text']))
            if not target or not lookup:
                continue
            cursor = 0
            starts = []
            for ix in idxs:
                clean = strip(caps[ix]['text'])
                if not clean:
                    starts.append(cursor)
                    continue
                pos = target.find(clean, cursor)
                if pos < 0:
                    pos = target.find(clean[:min(6, len(clean))], cursor)
                if pos < 0:
                    pos = cursor
                starts.append(pos)
                cursor = min(len(target), pos + len(clean))
            synced_turns += 1
            for k in range(1, len(idxs)):
                ix = idxs[k]
                prev_ix = idxs[k - 1]
                begin = starts[k]
                t_cur = _interp_map(lookup, begin, dur, len(target))
                t_prev_end = _interp_map(end_lookup, max(0, begin - 1), dur, len(target))
                local_switch = max(t_prev_end + 0.05, t_cur - 0.02)
                new_at = t_at + local_switch
                min_at = float(caps[prev_ix]['at']) + 0.30
                max_at = t_end - 0.18 * (len(idxs) - k)
                new_at = max(min_at, min(max_at, new_at))
                caps[ix]['at'] = round(new_at, 4)
                synced_bounds += 1
            # Speech-rate sanity repair: prevent Whisper repeated-clause misalignments
            # from ever crushing a caption below natural speaking duration (e.g. 19 zh in 0.38s).
            turn_cap_ends = [float(caps[idxs[k + 1]]['at']) if k + 1 < len(idxs) else t_end for k in range(len(idxs))]
            zh_lens = [max(1, len(re.findall(r'[\u3400-\u9fff0-9]', caps[ix]['text']))) for ix in idxs]
            for _pass in range(3):
                repaired = False
                for k in range(len(idxs)):
                    ix = idxs[k]
                    c_start = float(caps[ix]['at'])
                    c_end = float(caps[idxs[k + 1]]['at']) if k + 1 < len(idxs) else t_end
                    min_dur = max(0.75, zh_lens[k] * 0.115) if zh_lens[k] >= 6 else 0.35
                    if (c_end - c_start) < min_dur:
                        lo = max(0, k - 1)
                        hi = min(len(idxs) - 1, k + 1)
                        span_start = float(caps[idxs[lo]]['at'])
                        span_end = float(caps[idxs[hi + 1]]['at']) if hi + 1 < len(idxs) else t_end
                        total_zh = sum(zh_lens[m] for m in range(lo, hi + 1))
                        acc = 0
                        for m in range(lo + 1, hi + 1):
                            acc += zh_lens[m - 1]
                            caps[idxs[m]]['at'] = round(span_start + (span_end - span_start) * acc / max(1, total_zh), 4)
                        repaired = True
                if not repaired:
                    break
            for k in range(len(idxs)):
                ix = idxs[k]
                c_start = float(caps[ix]['at'])
                c_end = float(caps[idxs[k + 1]]['at']) if k + 1 < len(idxs) else t_end
                if zh_lens[k] >= 6 and (c_end - c_start) < max(0.55, zh_lens[k] * 0.095):
                    print(f'  [CAPTION RATE WARN] S{c.get("num")} cap={caps[ix]["text"]} dur={c_end-c_start:.2f}s zh={zh_lens[k]}', flush=True)
    print(f'Whisper-synced {synced_bounds} subtitle boundaries across {synced_turns} multi-caption turns', flush=True)

    timeline.write_text(json.dumps(cues, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    apply(Path(sys.argv[1]), Path(sys.argv[2]))
