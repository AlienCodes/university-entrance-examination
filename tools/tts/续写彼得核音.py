"""Verify all 18 spoken occurrences of 彼得 directly in the delivered x20 AAC stream."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
import parselmouth
from pypinyin import lazy_pinyin, Style

from 续写读音 import _align, _base, decoded_syllables, MODEL
from 续写韵母 import _float_pcm, _phones, CORONAL, FRONT_GLIDE, HIGH_FRONT, REVISION
from 续写配音复听 import turns, excerpt, RATE

BILABIAL = {'p', 'b', 'b̥', 'p.'}
FRONT_I = HIGH_FRONT | {'iː', 'ɪ5', 'i5'}
CENTRAL_BACK = {'ə', 'ə5', 'ɤ', 'ɤ5', 'ɐ', 'ɜ', 'ʌ', 'o', 'o5', 'ɔ', 'u', 'u5', 'uː', 'ʊ'}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def phone_measure(sound, pitch, formants, a, b):
    freq = pitch.selected_array['frequency']
    times = pitch.xs()
    chosen = (times >= a) & (times < b) & (freq > 0)
    times, freq = times[chosen], freq[chosen]
    if len(times) < 5:
        return None
    n = max(2, len(freq) // 4)
    a_f0, low, b_f0 = np.median(freq[:n]), np.percentile(freq, 10), np.median(freq[-n:])
    # A CTC emission may lie close to the release. Use the clearly audible part.
    amps = np.array([sound.get_rms(t-.004, t+.004) for t in times])
    band_times = times[amps >= np.percentile(amps, 30)]
    if len(band_times) < 4:
        return None
    n = max(2, len(band_times)//3)
    bands = [[np.nanmedian([formants.get_value_at_time(k, t) for t in sample])
              for k in (1, 2)] for sample in (band_times[:n], band_times[-n:])]
    if not np.all(np.isfinite(bands)):
        return None
    return dict(early_hz=round(float(a_f0), 1), low_hz=round(float(low), 1),
                late_hz=round(float(b_f0), 1),
                formants_hz=[[round(float(z)) for z in row] for row in bands],
                voiced_ms=round(len(freq)*5), from_s=round(float(times[0]), 3),
                to_s=round(float(times[-1]), 3))


def longest_quiet(x, left, right):
    frames = x[round(left*RATE):round(right*RATE)]
    frames = frames[:len(frames)//120*120].reshape(-1, 120)
    if not len(frames):
        return 0
    quiet = np.mean(frames**2, axis=1) < 10**(-52/10)
    edges = np.diff(np.r_[0, quiet.astype(int), 0])
    starts, stops = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
    return int(max(stops-starts, default=0))*5


def audit_turn(x, text, start):
    if not np.issubdtype(x.dtype, np.floating):
        x = _float_pcm(x)
    indices = [m.start() for m in re.finditer(r'[\u3400-\u9fff]', text)]
    written = lazy_pinyin(''.join(text[i] for i in indices), style=Style.TONE)
    words = decoded_syllables(x, RATE)
    mapping = _align(written, [token for token, _ in words])
    phones = _phones(x, RATE)
    sound = parselmouth.Sound(x, RATE)
    pitch = sound.to_pitch_ac(time_step=.005, pitch_floor=60, pitch_ceiling=385)
    formants = sound.to_formant_burg(maximum_formant=5000)
    rows = []
    for match in re.finditer('彼得', text):
        i = indices.index(match.start())
        row = dict(turn_start=round(start, 4), turn_text=text, character_index=match.start(),
                   expected=['bǐ', 'dé'], start=None, stop=None, matched=False)
        rows.append(row)
        if i not in mapping or i+1 not in mapping:
            row['reason'] = '语音未能对齐两个连续字'
            continue
        j, k = mapping[i], mapping[i+1]
        near = [n for n in (i-2, i-1, i+2, i+3) if n in mapping]
        anchors = [n for n in near if _base(written[n]) == _base(words[mapping[n]][0])]
        row['aligned_neighbors'] = len(anchors)
        row['decoded'] = [words[j][0], words[k][0]]
        if k != j+1 or (near and not anchors):
            row['reason'] = '名字或左右语音未连续对齐'
            continue
        estimate = words[k][1]
        candidates = []
        for d in range(2, len(phones)-1):
            dt, dp = phones[d]
            if dp not in CORONAL or abs(dt-estimate) > .20:
                continue
            for b in range(max(0,d-4), d-1):
                bt, bp = phones[b]
                if bp in BILABIAL and phones[b+1][1] in FRONT_I and .055 < dt-bt < .85:
                    candidates.append((abs(dt-estimate) + abs(bt-words[j][1])*.3, b, d))
        if not candidates:
            row['reason'] = '独立音素模型未检出相邻双唇音、i 和齿龈音'
            continue
        _, b, d = min(candidates)
        bt, dt = phones[b][0], phones[d][0]
        bv, dv = phones[b+1][0], phones[d+1][0]
        end = min(phones[d+2][0] if d+2<len(phones) else len(x)/RATE, dv+.52)
        row['start'], row['stop'] = round(start+bt, 4), round(start+end, 4)
        row['ipa'] = [phones[t][1] for t in (b,b+1,d,d+1)]
        bi = phone_measure(sound,pitch,formants,bv-.018,dt-.008)
        de = phone_measure(sound,pitch,formants,dv-.018,end-.004)
        row['bi'],row['de'] = bi,de
        row['internal_quiet_ms'] = longest_quiet(x,bv+.01,dv)
        if not bi or not de:
            row['reason'] = '有效浊音或元音共振峰不足'
            continue
        # The proper name carries lexical second tone dé, with a central/back rime.
        # A low ei is rejected even when the pinyin lexicon decodes it as dé.
        a, z = de['formants_hz']
        central = ((row['ipa'][-1] in CENTRAL_BACK or max(a[1], z[1]) < 1780)
                   and row['ipa'][-1] not in FRONT_GLIDE | FRONT_I
                   and not (z[1] >= 1860 and z[1]-a[1] > 105 and z[0] < a[0]*.9))
        third_dip = (bi['low_hz'] < bi['early_hz']*.94 and
                     bi['late_hz'] > max(bi['low_hz']*1.13, bi['early_hz']*1.04))
        first = words[j][0]=='bǐ' or third_dip
        rise = de['late_hz'] >= de['low_hz']*1.08 and de['late_hz'] >= de['early_hz']*.98
        # Rescore a short window with surrounding syllables. An endpoint near a
        # following pronoun is never picked out by text probability alone.
        a = max(0, bt-.40); z = min(len(x)/RATE,end+.42)
        local = decoded_syllables(x[round(a*RATE):round(z*RATE)], RATE)
        local_d = [(abs(a+t-estimate),syll) for syll,t in local
                   if abs(a+t-estimate)<.14 and _base(syll).startswith('d')]
        second_local = min(local_d)[1] if local_d else None
        row['local_second'] = second_local
        second = (words[k][0]=='dé' or second_local=='dé') and rise
        row['cues'] = dict(first_tone_and_vowel=bool(first), second_rime=bool(central),
                           second_tone=bool(second), continuous=row['internal_quiet_ms']<125)
        row['matched'] = all(row['cues'].values())
        if not row['matched']:
            row['reason'] = '需复听整句并核实元音、调型或词内停连'
    return rows


def verify(media, timeline, video_receipt, output, artifact_id):
    output.mkdir(parents=True, exist_ok=True)
    media_hash = digest(media)
    video = json.loads(video_receipt.read_text())
    if media_hash != video['sha256']:
        raise ValueError('x20 MP4 sha256 disagrees with its checked-video receipt')
    data = json.loads(timeline.read_text())
    report = dict(id='x20', source_artifact_id=artifact_id, media_sha256=media_hash,
                  timeline_sha256=digest(timeline), decoder=MODEL, ipa_revision=REVISION,
                  occurrences=[])
    with tempfile.TemporaryDirectory() as directory:
        pcm = Path(directory)/'audio.s16'
        subprocess.run(['ffmpeg','-v','error','-i',str(media),'-map','0:a:0','-vn','-ar',
                        str(RATE),'-ac','1','-f','s16le',str(pcm)],check=True)
        x = np.memmap(pcm, dtype='<i2', mode='r')
        for lang,text,a,b in turns(data,24):
            if lang != 'zh' or '彼得' not in text:
                continue
            if not 0 <= a < b <= len(x)/RATE+.025:
                raise ValueError('Invalid Chinese audio time range')
            turn = x[round(a*RATE):round(b*RATE)].astype('float32')/32768
            rows = audit_turn(turn,text,a)
            name = f"name-{len(report['occurrences'])+1:02}.wav"
            excerpt(x,a,b,output/name)
            for row in rows:
                row['file'] = name
                row['index'] = len(report['occurrences'])+1
                report['occurrences'].append(row)
        del x
    rows = report['occurrences']
    report['count'],report['passed'] = len(rows),sum(r['matched'] for r in rows)
    report['ok'] = (report['count']==report['passed']==18 and
                    all(i==0 or rows[i-1]['stop']<=r['start'] for i,r in enumerate(rows)))
    (output/'x20-pronunciation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ('media','timeline','video_receipt','output'):
        ap.add_argument(arg,type=Path)
    ap.add_argument('--artifact-id',required=True)
    args = ap.parse_args()
    result = verify(args.media,args.timeline,args.video_receipt,args.output,args.artifact_id)
    print(f"x20 实际MP4的18处彼得连读，检出 {result['count']}，声学通过 {result['passed']}")
    sys.exit(0 if result['ok'] else 1)
