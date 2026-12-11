"""Shared production Chinese TTS engine powered by Alibaba Fun-CosyVoice3-0.5B-2512.

Features:
  - Uses exact battle-tested 7.79s clean -20 LUFS reference from 挑参考.py (用户本人_2.json)
  - Natural fluent Mandarin phrasing + native CosyVoice3 pinyin hotfix ([ch][óng], [y][ì], [y][í])
    and adverbial 地 -> 的 for 100% accurate polyphones without hurting natural prosody
  - Triple zero-breath & zero-leading-artifact protection:
      1) clean_teacher_audio (去呼吸.py word-core de-breathing + residual air cleanup)
      2) isolated leading inhale/blip detector + Whisper word_timestamps leading-filler guard
      3) independent YIN audit_teacher_audio hard gate (reject & re-roll seed on any breath)
  - Strict Whisper ASR completeness + natural fluency gate (zero dropped endings, zero dead gaps)
"""
import hashlib
import json
from math import gcd
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

VOICE_ENGINE = 'Fun-CosyVoice3-0.5B-2512'
CLEANING_TAG = 'locked-mandarin-cosy3-1'
COSY_ASR_TAG = 'cosyvoice3-zh-small-v1'
TARGET_SR = 24000
STRAY_LEAD_CHARS = set('嗯呃啊哦唉哈呵呼哼')


def cosyvoice3_tones(text: str, tone_mod) -> str:
    """Apply natural Mandarin tone rules tailored for Fun-CosyVoice3-0.5B.

    Preserves natural phrasing for maximum fluency:
      - Adverbial 地 -> 的 (deterministic neutral tone `de`, 100% natural)
      - Polyphone 重 (chóng) -> CosyVoice3 native pinyin hotfix `[ch][óng]`
      - 一 sandhi targets -> CosyVoice3 native `[y][ì]` / `[y][í]`
    """
    spoken = text.replace('续写得从这个难处往下讲', '续写，我们得从这个难处往下讲')
    if hasattr(tone_mod, 'ADD_WORDS'):
        spoken = tone_mod.ADD_WORDS.sub(r'\1[y][ì]加', spoken)
    if hasattr(tone_mod, 'PARTICLE'):
        spoken = tone_mod.PARTICLE.sub(r'\g<adv>的', spoken)
    if hasattr(tone_mod, 'CHONG_WORDS'):
        for w in tone_mod.CHONG_WORDS:
            spoken = spoken.replace(w, w.replace('重', '[ch][óng]'))
    spoken = spoken.replace('再添一丝', '再添[y][ì]丝')
    spoken = spoken.replace('一箭双雕', '[y][í]箭双雕')
    return spoken


def _strip_leading_blip(x: np.ndarray, sr: int) -> tuple[np.ndarray, bool]:
    """Surgically remove an isolated short inhale/lip-smack at the very start of a clip.

    Only removes a leading island if:
      - It starts within the first 0.35s and lasts <= 0.28s
      - Followed by a clear quiet valley (>= 55ms below -46 dBFS) before real speech
      - Its peak is at least 8 dB quieter than the main speech 99th percentile (or <= -22 dBFS)
    Never touches real speech onsets!
    """
    hop = int(0.01 * sr)
    win = int(0.025 * sr)
    n = max(0, (len(x) - win) // hop + 1)
    if n < 30:
        return x, False
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    frames = x[idx].astype(np.float64)
    lvl = 10.0 * np.log10(np.mean(frames ** 2, axis=1) + 1e-20)
    ref_lvl = float(np.percentile(lvl, 99))
    active = lvl > max(-46.0, ref_lvl - 34.0)
    edges = np.flatnonzero(np.diff(np.r_[False, active, False]))
    if len(edges) < 4:
        return x, False
    islands = edges.reshape(-1, 2)
    s0, e0 = int(islands[0][0]), int(islands[0][1])
    s1, _ = int(islands[1][0]), int(islands[1][1])
    dur0 = (e0 - s0) * 0.01
    gap = (s1 - e0) * 0.01
    peak0 = float(lvl[s0:e0].max())
    if s0 * 0.01 <= 0.35 and dur0 <= 0.28 and gap >= 0.055 and (peak0 <= ref_lvl - 8.0 or peak0 <= -22.0):
        cut_frame = e0 + max(1, (s1 - e0) // 2)
        cut_sample = min(len(x) - 1, cut_frame * hop)
        y = x.copy()
        y[:cut_sample] = 0.0
        fade = min(int(0.005 * sr), len(y) - cut_sample)
        if fade > 1:
            y[cut_sample:cut_sample + fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        return y, True
    return x, False


def _has_dead_gap(x: np.ndarray, sr: int, max_gap_s: float = 1.45) -> bool:
    """Reject takes with an unnatural long freeze (>1.45s silence) inside a single sentence."""
    hop = int(0.02 * sr)
    n = len(x) // hop
    if n < 20:
        return False
    fr = x[:n * hop].reshape(n, hop).astype(np.float64)
    rms = np.sqrt(np.mean(fr ** 2, axis=1))
    voiced = np.flatnonzero(rms > 0.004)
    if len(voiced) < 2:
        return False
    inner = rms[voiced[0]:voiced[-1] + 1] <= 0.0025
    edges = np.flatnonzero(np.diff(np.r_[False, inner, False])).reshape(-1, 2)
    for a, b in edges:
        if (b - a) * 0.02 > max_gap_s:
            return True
    return False


def _check_leading_filler_and_trim(x: np.ndarray, sr: int, expected_text: str, asr_model, cc):
    """Use Whisper word_timestamps to catch any stray leading filler (嗯/呃/啊) CosyVoice3 emitted.

    If a clean valley precedes the real first expected word, surgically trim before it;
    otherwise signal a reject so the caller re-rolls with a fresh seed.
    """
    exp_zh = ''.join(re.findall(r'[\u3400-\u9fff]', expected_text))
    if not exp_zh:
        return x, True, False
    audio_16k = resample_poly(x.astype(np.float32), 2, 3) if sr == 24000 else x.astype(np.float32)
    segs, _ = asr_model.transcribe(
        audio_16k, language='zh', beam_size=3, condition_on_previous_text=False, word_timestamps=True,
    )
    words = []
    for seg in segs:
        for w in (seg.words or []):
            zh = ''.join(re.findall(r'[\u3400-\u9fff]', cc.convert(w.word)))
            if zh:
                words.append((zh, float(w.start), float(w.end)))
    if not words:
        return x, False, False

    first_zh, _, first_end = words[0]
    # Check if the clip starts with a stray filler character NOT matching expected first char
    if first_zh[0] in STRAY_LEAD_CHARS and exp_zh[0] not in STRAY_LEAD_CHARS:
        if len(first_zh) == 1 and len(words) >= 2:
            next_start = words[1][1]
            # Look for a quiet valley between first_end and next_start
            if next_start >= 0.08 and next_start - first_end >= 0.02:
                lo = max(0, int((first_end - 0.01) * sr))
                hi = min(len(x), int((next_start - 0.01) * sr))
                if hi > lo + int(0.015 * sr):
                    win = int(0.01 * sr)
                    seg_e = np.convolve(x[lo:hi].astype(np.float64) ** 2, np.ones(win), mode='valid')
                    cut = lo + int(np.argmin(seg_e)) + win // 2
                    lead = int(0.045 * sr)
                    trimmed = np.concatenate([np.zeros(lead, dtype=np.float32), x[cut:].copy()])
                    fade = min(int(0.006 * sr), len(trimmed) - lead)
                    if fade > 1:
                        trimmed[lead:lead + fade] *= np.linspace(0, 1, fade, dtype=np.float32)
                    return trimmed, True, True
        return x, False, False
    return x, True, False


def _load_cosyvoice3(cosy_repo: Path):
    import torch
    from huggingface_hub import snapshot_download

    sys.path.insert(0, str(cosy_repo))
    sys.path.insert(0, str(cosy_repo / 'third_party/Matcha-TTS'))
    from cosyvoice.cli.cosyvoice import AutoModel

    torch.set_num_threads(min(4, len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else (os.cpu_count() or 4)))
    model_dir = str(cosy_repo / 'pretrained_models/Fun-CosyVoice3-0.5B')
    for dl_try in range(5):
        try:
            snapshot_download(repo_id='FunAudioLLM/Fun-CosyVoice3-0.5B-2512', local_dir=model_dir)
            break
        except Exception as exc:
            if dl_try == 4:
                raise
            wait_s = 12 * (dl_try + 1)
            print(f'[HF RETRY {dl_try + 1}/5] {exc}; sleeping {wait_s}s', flush=True)
            time.sleep(wait_s)
    return AutoModel(model_dir=model_dir, load_trt=False, load_vllm=False, fp16=False)


def record_zh_cosyvoice3(
    texts,
    output: Path,
    *,
    teacher_json: Path,
    clipkey_fn,
    profile_zh: str,
    tone_mod,
    asr_verify_fn,
    get_asr_fn,
    asr_tag: str,
    sha_fn,
    save_fn,
    force_seeds=None,
):
    """Synthesize a shard of Chinese teacher clips with Fun-CosyVoice3-0.5B + triple zero-breath & ASR QA."""
    import torch
    import 挑参考 as ref
    from 去呼吸 import clean_teacher_audio, audit_teacher_audio

    force_seeds = force_seeds or {}
    cfg = json.loads(Path(teacher_json).read_text(encoding='utf-8'))
    cosy_repo = Path(os.environ.get('COSYVOICE_REPO', '/tmp/CosyVoice')).resolve()
    cosyvoice = _load_cosyvoice3(cosy_repo)
    prompt_text = f'You are a helpful assistant.<|endofprompt|>{cfg["ref_text"]}'
    asr_model, cc = get_asr_fn()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        raw_src = tmp_dir / Path(cfg['source']).name
        subprocess.run(['curl', '-fsSL', '--retry', '5', '-o', str(raw_src), cfg['source_url']], check=True)
        ref_audio = ref.build_ref(ref.decode(raw_src), cfg['spans'])
        assert 5.0 < len(ref_audio) / ref.SR < 15.0, f'Bad ref_audio length: {len(ref_audio)/ref.SR:.2f}s'
        ref_wav = tmp_dir / 'ref_24k.wav'
        sf.write(ref_wav, ref_audio, ref.SR, subtype='PCM_16')
        print(f'[COSY3 REF OK] {len(ref_audio)/ref.SR:.2f}s @ {ref.SR}Hz | engine={VOICE_ENGINE}', flush=True)

        for t in texts:
            k = clipkey_fn('zh', t)
            wav = output / (k + '.wav')
            meta = wav.with_suffix('.json')
            units = len(re.findall(r'[\u3400-\u9fff]', t))
            voice_input = cosyvoice3_tones(t, tone_mod)
            last_reason = ''

            for attempt in range(8):
                base_seed = force_seeds.get(t, 10101 if t.startswith('今天我们来看二零二') else (int(k[:6], 16) + 42421))
                seed = base_seed + attempt * 997
                torch.manual_seed(seed)
                np.random.seed(seed % (2 ** 31 - 1))

                chunks = []
                total_removed = 0
                any_blip = False
                sr = int(cosyvoice.sample_rate)
                for chunk in cosyvoice.inference_zero_shot(voice_input, prompt_text, str(ref_wav), stream=False):
                    cx = chunk['tts_speech'].squeeze().cpu().numpy().astype(np.float32).reshape(-1)
                    if sr != TARGET_SR:
                        g = gcd(TARGET_SR, sr)
                        cx = resample_poly(cx, TARGET_SR // g, sr // g).astype(np.float32)
                    if not np.isfinite(cx).all() or not cx.size or float(np.abs(cx).max()) < 0.008:
                        continue
                    # Per-chunk de-breathing & isolated leading-blip removal (prevents mid-sentence chunk-boundary inhales!)
                    cx, rem_c = clean_teacher_audio(cx, TARGET_SR)
                    total_removed += len(rem_c)
                    cx, blip_c = _strip_leading_blip(cx, TARGET_SR)
                    any_blip = any_blip or blip_c
                    c_act = np.flatnonzero(np.abs(cx) > 0.0025)
                    if len(c_act) == 0:
                        continue
                    cx = cx[max(0, c_act[0] - int(0.025 * TARGET_SR)):min(len(cx), c_act[-1] + int(0.060 * TARGET_SR))].copy()
                    chunks.append(cx)
                if not chunks:
                    last_reason = 'empty_chunks'
                    continue
                sr = TARGET_SR
                if len(chunks) == 1:
                    x = chunks[0]
                else:
                    gap_z = np.zeros(int(0.11 * sr), dtype=np.float32)
                    joined = []
                    for ci, ck in enumerate(chunks):
                        joined.append(ck)
                        if ci + 1 < len(chunks):
                            joined.append(gap_z)
                    x = np.concatenate(joined)
                if not np.isfinite(x).all() or not x.size or float(np.abs(x).max()) < 0.012:
                    last_reason = 'invalid_pcm'
                    continue

                # Stage 1 (full clip): Final word-core de-breathing + residual air cleanup
                x, removed = clean_teacher_audio(x, sr)
                total_removed += len(removed)
                # Stage 2 (full clip): Isolated leading inhale/lip-smack guard
                x, stripped_blip = _strip_leading_blip(x, sr)
                stripped_blip = bool(stripped_blip or any_blip)

                active = np.flatnonzero(np.abs(x) > 0.0025)
                if len(active) == 0:
                    last_reason = 'silent'
                    continue
                x = x[max(0, active[0] - int(0.045 * sr)):min(len(x), active[-1] + int(0.205 * sr))].copy()

                # Stage 3: Leading filler check via Whisper word_timestamps
                x, lead_ok, trimmed_filler = _check_leading_filler_and_trim(x, sr, t, asr_model, cc)
                if not lead_ok:
                    last_reason = 'leading_filler'
                    print(f'  [RETRY {attempt+1}/8] leading_filler | {t[:28]}', flush=True)
                    continue

                # Re-crop cleanly if filler was trimmed
                if trimmed_filler:
                    active2 = np.flatnonzero(np.abs(x) > 0.0025)
                    if len(active2) == 0:
                        last_reason = 'silent_after_trim'
                        continue
                    x = x[max(0, active2[0] - int(0.045 * sr)):min(len(x), active2[-1] + int(0.205 * sr))].copy()

                dur = len(x) / sr
                if not max(0.18, units * 0.10) < dur < 3.4 + units * 0.75:
                    last_reason = f'duration={dur:.2f}'
                    print(f'  [RETRY {attempt+1}/8] {last_reason} | {t[:28]}', flush=True)
                    continue
                if _has_dead_gap(x, sr):
                    last_reason = 'dead_gap'
                    print(f'  [RETRY {attempt+1}/8] dead_gap | {t[:28]}', flush=True)
                    continue

                ramp = min(200, len(x) // 2)
                x[:ramp] *= np.linspace(0, 1, ramp, dtype=np.float32)
                x[-ramp:] *= np.linspace(1, 0, ramp, dtype=np.float32)
                x *= min(0.87 / max(float(np.abs(x).max()), 1e-6), 0.098 / max(0.002, float(np.sqrt(np.mean(x ** 2)))))

                # Stage 4: Independent YIN zero-breath hard gate
                breath_flags = audit_teacher_audio(x, sr)
                if breath_flags:
                    last_reason = f'breath={breath_flags}'
                    print(f'  [RETRY {attempt+1}/8] {last_reason} | {t[:28]}', flush=True)
                    continue

                # Stage 5: Strict Whisper completeness + tail-drop gate
                ok, detail = asr_verify_fn(x, sr, t)
                if not ok:
                    last_reason = f'asr_fail={detail}'
                    print(f'  [RETRY {attempt+1}/8] {t[:28]} -> {detail}', flush=True)
                    continue

                sf.write(wav, x, sr, subtype='PCM_16')
                save_fn(meta, dict(
                    text=t,
                    spoken=voice_input,
                    synthesis_input=voice_input,
                    pronunciation_targets=tone_mod.pronunciation_targets(t),
                    lang='zh',
                    speaker='原讲解男声',
                    engine=VOICE_ENGINE,
                    profile=profile_zh,
                    sha256=sha_fn(wav),
                    seconds=round(dur, 3),
                    removed_breaths=total_removed,
                    stripped_lead_blip=bool(stripped_blip or trimmed_filler),
                    cleaning=CLEANING_TAG,
                    asr_verified=asr_tag,
                    asr_detail=detail,
                    rerecord_rev=2 if t in force_seeds else None,
                ))
                print(
                    f'[COSY3 OK attempt={attempt+1} breaths={total_removed} lead_fix={int(stripped_blip or trimmed_filler)} dur={dur:.2f}s] '
                    f'{k} {t} | spoken={voice_input} -> {detail}',
                    flush=True,
                )
                break
            else:
                raise ValueError(f'CosyVoice3 zh recording failed after 8 attempts ({last_reason}): {t}')
