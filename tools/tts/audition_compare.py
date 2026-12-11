"""1-minute Chinese voice cloning comparison: Qwen3-TTS vs F5-TTS vs CosyVoice3 vs IndexTTS-2.

Uses the exact battle-tested reference extractor (挑参考.py -> 7.79s clean -20 LUFS clip from 05.wav),
synthesizes the same ~1-minute realistic Gaokao Continuation Writing teaching script across each model,
normalizes all outputs to -16 LUFS 192kbps MP3, and runs Whisper ASR + loudness verification.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/tts'))
sys.path.insert(0, str(ROOT / '高考语法填空/tools'))
sys.path.insert(0, str(ROOT / '高考续写/动画微课/化整为零的闯关记'))

LINES = [
    '今天我们来看二零二四年浙江卷一月的读后续写，我们先来回顾一下原题的剧情。',
    '刚升入高中的第一周，伊娃忙得焦头烂额、勉强应付。最让她头疼的一件事，就是在这座六层高的大教学楼里认清路线。',
    '在正式构思第一段之前，我们先顺便瞄一眼题目已经给出的第二段开头：伊娃决定用同样的小窍门来应对这座教学楼。',
    '她喘着气回头一看，猛然意识到。在这里，我们使用现在分词配了两个连贯的动作，立刻把画面活灵活现地呈现了出来。',
    '当皮特教练赞许地点点头时，她重新找回了面对困难的勇气；接下来要弄清楚其他的功能区，一步一步把大挑战拆成小步骤。',
    '好，以上就是这篇续写的所有内容，希望你能有所收获，我们下一篇再见。',
]


def prepare_reference(work_dir: Path):
    """Extract the exact 7.79s clean reference clip using 挑参考.py (never manual slice)."""
    import 挑参考 as ref

    cfg = json.loads((ROOT / '高考语法填空/tts/音色/用户本人_2.json').read_text(encoding='utf-8'))
    raw_path = work_dir / Path(cfg['source']).name
    if not raw_path.is_file():
        subprocess.run(['curl', '-fsSL', '--retry', '5', '-o', str(raw_path), cfg['source_url']], check=True)
    ref_audio = ref.build_ref(ref.decode(raw_path), cfg['spans'])
    dur = len(ref_audio) / ref.SR
    assert 5.0 < dur < 15.0, f'Unexpected reference duration: {dur:.2f}s'
    ref_wav = work_dir / 'ref_24k.wav'
    sf.write(ref_wav, ref_audio, ref.SR, subtype='PCM_16')
    print(f'[REF OK] {ref_wav} | {dur:.2f}s @ {ref.SR}Hz | text={cfg["ref_text"]}', flush=True)
    return ref_audio, ref.SR, ref_wav, cfg['ref_text']


def trim_and_pad(x: np.ndarray, sr: int, lead_s=0.04, tail_s=0.18):
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    assert np.isfinite(x).all() and x.size > 0 and float(np.abs(x).max()) > 0.008, 'Silent or invalid audio'
    active = np.flatnonzero(np.abs(x) > 0.0025)
    assert len(active) > 0, 'No active audio frames'
    x = x[max(0, active[0] - int(lead_s * sr)):min(len(x), active[-1] + int(tail_s * sr))].copy()
    ramp = min(200, len(x) // 2)
    if ramp > 0:
        x[:ramp] *= np.linspace(0, 1, ramp, dtype=np.float32)
        x[-ramp:] *= np.linspace(1, 0, ramp, dtype=np.float32)
    rms = float(np.sqrt(np.mean(x ** 2)))
    peak = float(np.abs(x).max())
    x *= min(0.87 / max(peak, 1e-6), 0.10 / max(rms, 0.002))
    return x


def encode_loudnorm_mp3(wav_path: Path, mp3_path: Path):
    subprocess.run([
        'ffmpeg', '-y', '-loglevel', 'error', '-i', str(wav_path),
        '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11',
        '-ar', '48000', '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '192k',
        str(mp3_path),
    ], check=True)
    probe = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration,size', '-of', 'json', str(mp3_path)
    ]))
    return float(probe['format']['duration']), int(probe['format']['size'])


def whisper_check(wav_path: Path):
    try:
        from faster_whisper import WhisperModel
        from opencc import OpenCC
        from scipy.signal import resample_poly

        x, sr = sf.read(wav_path, dtype='float32')
        if x.ndim > 1:
            x = x.mean(axis=1)
        if sr != 16000:
            from math import gcd
            g = gcd(16000, sr)
            x = resample_poly(x, 16000 // g, sr // g).astype(np.float32)
        model = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=4)
        cc = OpenCC('t2s')
        segs, _ = model.transcribe(x, language='zh', beam_size=3, condition_on_previous_text=False)
        heard = cc.convert(''.join(s.text for s in segs))
        return heard
    except Exception as exc:
        return f'[whisper_skipped: {exc}]'


def run_qwen3(ref_audio, ref_sr, ref_wav: Path, ref_text: str, out_dir: Path):
    import torch
    from qwen_tts import Qwen3TTSModel
    from 去呼吸 import clean_teacher_audio
    from 讲课变调 import teaching_tones

    # Also export original user reference voice for direct side-by-side comparison
    ref_mp3 = out_dir / '00-user-reference-original.mp3'
    ref_dur, ref_size = encode_loudnorm_mp3(ref_wav, ref_mp3)
    print(f'[REF MP3] {ref_mp3.name} ({ref_dur:.2f}s, {ref_size} bytes)', flush=True)

    torch.set_num_threads(min(4, os.cpu_count() or 4))
    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(
        'Qwen/Qwen3-TTS-12Hz-1.7B-Base',
        device_map='cpu', dtype=torch.float32, attn_implementation='sdpa',
    )
    prompt = model.create_voice_clone_prompt(ref_audio=(ref_audio, ref_sr), ref_text=ref_text)
    t_load = time.time() - t0

    t_gen0 = time.time()
    parts = []
    out_sr = 24000
    for idx, line in enumerate(LINES):
        voice_input = teaching_tones(line)
        torch.manual_seed(10101 if idx == 0 else (42421 + idx * 997))
        with torch.inference_mode():
            audio, sr = model.generate_voice_clone(
                text=voice_input, language='Chinese', voice_clone_prompt=prompt,
                max_new_tokens=min(2000, 150 + 14 * len(line)),
            )
        out_sr = sr
        x = np.asarray(audio[0], dtype=np.float32)
        x, _ = clean_teacher_audio(x, sr)
        x = trim_and_pad(x, sr)
        parts.append(x)
        parts.append(np.zeros(int(0.36 * sr), dtype=np.float32))
        print(f'  [qwen3 {idx+1}/{len(LINES)}] {len(x)/sr:.2f}s | {line[:22]}...', flush=True)
    gen_sec = time.time() - t_gen0
    full = np.concatenate(parts)
    wav_path = out_dir / '01-qwen3-tts-baseline.wav'
    mp3_path = out_dir / '01-qwen3-tts-baseline.mp3'
    sf.write(wav_path, full, out_sr, subtype='PCM_16')
    dur, size = encode_loudnorm_mp3(wav_path, mp3_path)
    heard = whisper_check(wav_path)
    wav_path.unlink(missing_ok=True)
    return dict(
        engine='qwen3-tts-1.7b', label='当前基线 · Qwen3-TTS-1.7B', file=mp3_path.name,
        duration_s=round(dur, 2), size_bytes=size, load_s=round(t_load, 1),
        gen_s=round(gen_sec, 1), rtf=round(gen_sec / max(dur, 0.1), 2), whisper_heard=heard,
    )


def run_f5tts(ref_audio, ref_sr, ref_wav: Path, ref_text: str, out_dir: Path):
    import torch
    from f5_tts.api import F5TTS

    torch.set_num_threads(min(4, os.cpu_count() or 4))
    t0 = time.time()
    tts = F5TTS(model='F5TTS_v1_Base', device='cpu')
    t_load = time.time() - t0

    t_gen0 = time.time()
    parts = []
    out_sr = 24000
    for idx, line in enumerate(LINES):
        wav, sr, _ = tts.infer(
            ref_file=str(ref_wav),
            ref_text=ref_text,
            gen_text=line,
            seed=10101 + idx,
            remove_silence=False,
        )
        out_sr = sr
        x = trim_and_pad(wav, sr)
        parts.append(x)
        parts.append(np.zeros(int(0.36 * sr), dtype=np.float32))
        print(f'  [f5tts {idx+1}/{len(LINES)}] {len(x)/sr:.2f}s | {line[:22]}...', flush=True)
    gen_sec = time.time() - t_gen0
    full = np.concatenate(parts)
    wav_path = out_dir / '02-f5-tts-v1.wav'
    mp3_path = out_dir / '02-f5-tts-v1.mp3'
    sf.write(wav_path, full, out_sr, subtype='PCM_16')
    dur, size = encode_loudnorm_mp3(wav_path, mp3_path)
    heard = whisper_check(wav_path)
    wav_path.unlink(missing_ok=True)
    return dict(
        engine='f5-tts-v1', label='候选 A · F5-TTS v1 Base (流匹配)', file=mp3_path.name,
        duration_s=round(dur, 2), size_bytes=size, load_s=round(t_load, 1),
        gen_s=round(gen_sec, 1), rtf=round(gen_sec / max(dur, 0.1), 2), whisper_heard=heard,
    )


def run_cosyvoice3(ref_audio, ref_sr, ref_wav: Path, ref_text: str, out_dir: Path):
    import torch
    from huggingface_hub import snapshot_download

    cosy_repo = Path(os.environ['COSYVOICE_REPO']).resolve()
    sys.path.insert(0, str(cosy_repo))
    sys.path.insert(0, str(cosy_repo / 'third_party/Matcha-TTS'))
    from cosyvoice.cli.cosyvoice import AutoModel

    torch.set_num_threads(min(4, os.cpu_count() or 4))
    t0 = time.time()
    model_dir = str(cosy_repo / 'pretrained_models/Fun-CosyVoice3-0.5B')
    snapshot_download(repo_id='FunAudioLLM/Fun-CosyVoice3-0.5B-2512', local_dir=model_dir)
    cosyvoice = AutoModel(model_dir=model_dir, load_trt=False, load_vllm=False, fp16=False)
    t_load = time.time() - t0

    t_gen0 = time.time()
    parts = []
    out_sr = cosyvoice.sample_rate
    prompt_text = f'You are a helpful assistant.<|endofprompt|>{ref_text}'
    for idx, line in enumerate(LINES):
        torch.manual_seed(10101 + idx)
        chunks = []
        for out in cosyvoice.inference_zero_shot(line, prompt_text, str(ref_wav), stream=False):
            chunks.append(out['tts_speech'].squeeze().cpu().numpy().astype(np.float32))
        assert chunks, f'CosyVoice3 produced empty output for line {idx}'
        x = trim_and_pad(np.concatenate(chunks), out_sr)
        parts.append(x)
        parts.append(np.zeros(int(0.36 * out_sr), dtype=np.float32))
        print(f'  [cosyvoice3 {idx+1}/{len(LINES)}] {len(x)/out_sr:.2f}s | {line[:22]}...', flush=True)
    gen_sec = time.time() - t_gen0
    full = np.concatenate(parts)
    wav_path = out_dir / '03-cosyvoice3-0.5b.wav'
    mp3_path = out_dir / '03-cosyvoice3-0.5b.mp3'
    sf.write(wav_path, full, out_sr, subtype='PCM_16')
    dur, size = encode_loudnorm_mp3(wav_path, mp3_path)
    heard = whisper_check(wav_path)
    wav_path.unlink(missing_ok=True)
    return dict(
        engine='cosyvoice3-0.5b', label='候选 B · 阿里 Fun-CosyVoice3-0.5B', file=mp3_path.name,
        duration_s=round(dur, 2), size_bytes=size, load_s=round(t_load, 1),
        gen_s=round(gen_sec, 1), rtf=round(gen_sec / max(dur, 0.1), 2), whisper_heard=heard,
    )


def run_indextts2(ref_audio, ref_sr, ref_wav: Path, ref_text: str, out_dir: Path):
    import torch
    from huggingface_hub import snapshot_download

    idx_repo = Path(os.environ['INDEXTTS_REPO']).resolve()
    sys.path.insert(0, str(idx_repo))
    from indextts.infer_v2 import IndexTTS2

    torch.set_num_threads(min(4, os.cpu_count() or 4))
    t0 = time.time()
    ckpt_dir = idx_repo / 'checkpoints'
    snapshot_download(
        repo_id='IndexTeam/IndexTTS-2',
        local_dir=str(ckpt_dir),
        ignore_patterns=['qwen0.6bemo4-merge/*'],
    )
    tts = IndexTTS2(
        cfg_path=str(ckpt_dir / 'config.yaml'),
        model_dir=str(ckpt_dir),
        use_fp16=False,
        device='cpu',
        use_cuda_kernel=False,
        use_deepspeed=False,
        use_accel=False,
        use_torch_compile=False,
        use_qwen_emo=False,
    )
    t_load = time.time() - t0

    t_gen0 = time.time()
    parts = []
    out_sr = 22050
    with tempfile.TemporaryDirectory() as tmp:
        for idx, line in enumerate(LINES):
            seg_wav = Path(tmp) / f'seg_{idx}.wav'
            tts.infer(
                spk_audio_prompt=str(ref_wav),
                text=line,
                output_path=str(seg_wav),
                use_emo_text=False,
                verbose=False,
            )
            x, sr = sf.read(seg_wav, dtype='float32')
            out_sr = sr
            x = trim_and_pad(x, sr)
            parts.append(x)
            parts.append(np.zeros(int(0.36 * sr), dtype=np.float32))
            print(f'  [indextts2 {idx+1}/{len(LINES)}] {len(x)/sr:.2f}s | {line[:22]}...', flush=True)
    gen_sec = time.time() - t_gen0
    full = np.concatenate(parts)
    wav_path = out_dir / '04-indextts2.wav'
    mp3_path = out_dir / '04-indextts2.mp3'
    sf.write(wav_path, full, out_sr, subtype='PCM_16')
    dur, size = encode_loudnorm_mp3(wav_path, mp3_path)
    heard = whisper_check(wav_path)
    wav_path.unlink(missing_ok=True)
    return dict(
        engine='indextts-2', label='候选 C · B站 IndexTTS-2', file=mp3_path.name,
        duration_s=round(dur, 2), size_bytes=size, load_s=round(t_load, 1),
        gen_s=round(gen_sec, 1), rtf=round(gen_sec / max(dur, 0.1), 2), whisper_heard=heard,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('engine', choices=['qwen3', 'f5tts', 'cosyvoice3', 'indextts2'])
    parser.add_argument('out_dir', type=Path)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ref_audio, ref_sr, ref_wav, ref_text = prepare_reference(Path(tmp))
        fn = {
            'qwen3': run_qwen3,
            'f5tts': run_f5tts,
            'cosyvoice3': run_cosyvoice3,
            'indextts2': run_indextts2,
        }[args.engine]
        report = fn(ref_audio, ref_sr, ref_wav, ref_text, args.out_dir)

    assert report['duration_s'] >= 30.0, f'Output audio too short: {report}'
    assert report['size_bytes'] >= 200_000, f'Output MP3 too small: {report}'
    (args.out_dir / f'{args.engine}.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
    )
    print('AUDITION_RESULT=' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
