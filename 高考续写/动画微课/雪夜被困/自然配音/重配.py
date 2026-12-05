"""Record this lesson with the archived teacher reference and the approved IELTS narrator."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from 详讲编排 import edition
from 讲课变调 import teaching_tones, take_text, pronunciation_targets

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REFERENCE = ROOT / '高考语法填空/tts/音色/用户本人_2.json'
BASE = 'Qwen/Qwen3-TTS-12Hz-1.7B-Base'
VERSION = 'teacher-m-aiden-1'
sys.path.insert(0, str(ROOT / '雅思/学术阅读/tools'))
from aiden_profile import SPEAKER, IDENTITY, DIRECTION


def language(text):
    if re.search('[A-Za-z]', text):
        if re.search('[\u3400-\u9fff]', text):
            raise ValueError('Separate the two speakers: ' + text)
        return 'en'
    return 'zh'


def clip_id(text):
    return hashlib.sha256((VERSION + '\n' + take_text(text)).encode()).hexdigest()[:20]


def sentences():
    cues, scripts = edition()
    unique = {}
    for cue, script in zip(cues, scripts, strict=True):
        values = [cue['en']] if script == '整句' else script
        for text in values:
            if isinstance(text, str):
                unique[text] = language(text)
    assert list(unique.values()).count('en') == 33
    return unique


def voice_text(text):
    text = teaching_tones(text)
    # Use neutral-tone 的 only as a spoken cue. The written subtitle retains 地.
    for word in ('轻轻地', '温暖地', '静静地', '焦急地'):
        text = text.replace(word, word[:-1] + '的')
    remaining = re.sub('目的地|原地|地点|地方', '', text)
    if '地' in remaining:
        raise ValueError('Review 地 in context: ' + text)
    return text


def record(lang, part, count, out, evidence_only=False, editorial_only=False):
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(min(4, len(os.sched_getaffinity(0))))
    out.mkdir(parents=True, exist_ok=True)
    options = dict(device_map='cpu', dtype=torch.float32, attn_implementation='sdpa')
    if lang == 'zh':
        sys.path.insert(0, str(ROOT / '高考语法填空/tools'))
        import 挑参考 as ref
        cfg = json.loads(REFERENCE.read_text())
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / cfg['source']
            subprocess.run(['curl', '-fsSL', '--retry', '4', '-o', str(path), cfg['source_url']], check=True)
            waveform = ref.build_ref(ref.decode(path), cfg['spans'])
        model = Qwen3TTSModel.from_pretrained(BASE, **options)
        prompt = model.create_voice_clone_prompt(ref_audio=(waveform, ref.SR), ref_text=cfg['ref_text'])
        identity = hashlib.sha256(REFERENCE.read_bytes()).hexdigest()
    else:
        from aiden_model import restore
        model = Qwen3TTSModel.from_pretrained(str(restore(Path(os.environ['RUNNER_TEMP']) / 'ielts-aiden-model')), **options)
        identity = IDENTITY
    texts = [t for t, l in sentences().items() if l == lang]
    if evidence_only:
        cues, scripts = edition()
        text_set = {t for c, ss in zip(cues,scripts,strict=True) if c['kind'] in ('sourceOverview','evidence') for t in ss}
        assert len(text_set) == sum(c['kind'] in ('sourceOverview','evidence') for c in cues) and lang=='zh'
        texts=[t for t in texts if t in text_set]
    if editorial_only:
        approved=set(json.loads((HERE/'中文补录.json').read_text()))
        # Allow archived editorial selections to address their newly directed takes.
        old_id = lambda t: hashlib.sha256((VERSION + '\n' + t).encode()).hexdigest()[:20]
        assert lang=='zh' and approved.issubset({clip_id(t) for t in texts}|{old_id(t) for t in texts})
        texts=[t for t in texts if clip_id(t) in approved or old_id(t) in approved]
    texts=texts[part::count]
    for text in texts:
        cid = clip_id(text)
        torch.manual_seed(12050 + int(cid[:6], 16))
        with torch.inference_mode():
            if lang == 'zh':
                audio, rate = model.generate_voice_clone(text=voice_text(text), language='Chinese',
                    voice_clone_prompt=prompt, max_new_tokens=min(1300, 64 + 11 * len(text)))
            else:
                direction = DIRECTION
                if 'card that read' in text:
                    direction += ' Use the past tense read, pronounced red, where the card bore a message.'
                audio, rate = model.generate_custom_voice(text=text, speaker=SPEAKER,
                    language='English', instruct=direction, max_new_tokens=90 + 15 * len(text.split()))
        samples = np.asarray(audio[0], dtype=np.float32)
        seconds = len(samples) / rate
        units = len(re.findall(r'[\u3400-\u9fff]',text)) if lang == 'zh' else len(text.split())
        if rate != 24000 or not np.isfinite(samples).all() or np.max(np.abs(samples)) < .015 or not max(.15, units * (.10 if lang=='zh' else .13)) < seconds < 4 + units * (.85 if lang=='zh' else 1.15):
            raise ValueError((text, seconds))
        wav = out / (cid + '.wav')
        sf.write(wav, samples, rate, subtype='PCM_16')
        meta = dict(text=text, pronunciation_targets=pronunciation_targets(text), spoken=voice_text(text) if lang=='zh' else text, lang=lang, speaker='原讲解男声' if lang=='zh' else SPEAKER,
                    profile=identity, sha256=hashlib.sha256(wav.read_bytes()).hexdigest(), seconds=seconds)
        wav.with_suffix('.json').write_text(json.dumps(meta, ensure_ascii=False))
        print(cid,round(seconds,2),text,flush=True)


if __name__ == '__main__':
    a=argparse.ArgumentParser()
    a.add_argument('lang',choices=['en','zh']);a.add_argument('part',type=int);a.add_argument('count',type=int);a.add_argument('out',type=Path)
    a.add_argument('--evidence-only',action='store_true');a.add_argument('--editorial-only',action='store_true')
    args=a.parse_args()
    record(args.lang,args.part,args.count,args.out,args.evidence_only,args.editorial_only)
