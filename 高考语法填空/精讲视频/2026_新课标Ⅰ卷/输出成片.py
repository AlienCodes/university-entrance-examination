"""Render 4K UHD (3840x2160) 24fps master video with live layout overflow check & native chapters."""
import argparse
import base64
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from 原文与脚本 import CHAPTER_TITLES, FULL_PARAGRAPHS, PAPER_META

FPS = 24


def render(timeline, audio, output, preview=None):
    q = json.loads(timeline.read_text(encoding='utf-8'))
    total = q[-1]['first'] + q[-1]['frames']
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
        browser = pw.chromium.launch(
            executable_path=shutil.which('chromium') or shutil.which('google-chrome') or pw.chromium.executable_path,
            args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
        )
        page = browser.new_page()
        page.set_content((HERE / '画面.html').read_text(encoding='utf-8'))
        page.add_script_tag(content=(HERE / '画面.js').read_text(encoding='utf-8'))
        page.evaluate('fp => window.FULL_PARAGRAPHS = fp', FULL_PARAGRAPHS)
        page.evaluate('tl => window.timeline = tl', q)
        page.evaluate('() => { draw(0, timeline); return document.fonts.ready; }')

        if preview:
            preview.mkdir(parents=True, exist_ok=True)
            # Live canvas fillText overflow detector across ALL rendered preview frames!
            page.evaluate("""() => {
              window.layoutIssues = [];
              const orig = g.fillText.bind(g);
              g.fillText = function(s, x, y, ...args) {
                const m = g.getTransform();
                const w = g.measureText(s).width;
                const px = m.a * x + m.e;
                const py = m.d * y + m.f;
                const pw = m.a * w;
                if (g.textAlign === 'left' && (px < -1 || px + pw > 3841)) {
                  layoutIssues.push('LEFT_OVERFLOW:' + Math.round(px) + '+' + Math.round(pw) + ':' + s.slice(0, 28));
                } else if (g.textAlign === 'center' && (px - pw / 2 < -1 || px + pw / 2 > 3841)) {
                  layoutIssues.push('CENTER_OVERFLOW:' + Math.round(px - pw / 2) + '..' + Math.round(px + pw / 2) + ':' + s.slice(0, 28));
                } else if (g.textAlign === 'right' && (px - pw < -1 || px > 3841)) {
                  layoutIssues.push('RIGHT_OVERFLOW:' + Math.round(px - pw) + ':' + s.slice(0, 28));
                }
                if (py < 0 || py > 2161) {
                  layoutIssues.push('Y_OVERFLOW:' + Math.round(py) + ':' + s.slice(0, 28));
                }
                orig(s, x, y, ...args);
              };
            }""")
            for i, c in enumerate(q):
                # Check early, mid, and late frames of EVERY single cue for overflow!
                for frac in (0.12, 0.55, 0.88):
                    frame = c['first'] + min(c['frames'] - 1, int((c['frames'] - c.get('silentHoldFrames', 0)) * frac))
                    page.evaluate('f => draw(f, timeline)', frame)
                # Save representative late-stage PNG for EVERY single cue so every screen can be visually audited!
                snap_frame = c['first'] + min(c['frames'] - 1, int((c['frames'] - c.get('silentHoldFrames', 0)) * 0.86))
                page.evaluate('f => draw(f, timeline)', snap_frame)
                raw = page.evaluate("() => canvas.toDataURL('image/png').split(',')[1]")
                (preview / f"{i:02d}-{c['id']}.png").write_bytes(base64.b64decode(raw))
                # Also save mid-state for q_read (bilingual Aiden subtitle) and cover (silent lead)
                if c['kind'] in ('cover', 'q_read', 'fullread'):
                    mid_frame = c['first'] + min(c['frames'] - 1, int((c['frames'] - c.get('silentHoldFrames', 0)) * 0.35))
                    page.evaluate('f => draw(f, timeline)', mid_frame)
                    raw_m = page.evaluate("() => canvas.toDataURL('image/png').split(',')[1]")
                    (preview / f"{i:02d}-{c['id']}-mid.png").write_bytes(base64.b64decode(raw_m))
            issues = page.evaluate('() => window.layoutIssues')
            assert not issues, f'Canvas layout overflow detected ({len(issues)}): {issues[:10]}'
            print(f'PREVIEW_LAYOUT_CHECK_OK cues={len(q)} issues=0', flush=True)
            return

        # Build FFMETADATA chapter file
        starts = [c for i, c in enumerate(q) if i == 0 or c['chapter'] != q[i - 1]['chapter']]
        meta = Path(tmp) / 'meta.txt'
        data = f";FFMETADATA1\ntitle={PAPER_META['year']} {PAPER_META['paper']} · {PAPER_META['section']}（{PAPER_META['title']}）\n"
        for c, end in zip(starts, [c['first'] for c in starts[1:]] + [total], strict=True):
            data += f"[CHAPTER]\nTIMEBASE=1/24\nSTART={c['first']}\nEND={end}\ntitle={CHAPTER_TITLES[c['chapter']]}\n"
        meta.write_text(data, encoding='utf-8')

        # Collect exact animation & subtitle keyframes (zero dropped animation steps, ultra-fast encoding)
        keys = set()
        for c in q:
            ct = c['frames'] - c.get('silentHoldFrames', 0)
            start = c['first']
            keys.add(start)
            if c.get('silentHoldFrames'):
                keys.add(start + ct - 1)
            # Subtle blank pulse on q_read/q_solve + smooth progress bar cadence
            step_interval = 4 if c['kind'] in ('q_read', 'q_solve') else 6
            keys.update(start + x for x in range(0, ct, step_interval))
            # Dense 2-frame animation bursts around every reveal timestamp
            reveal_ts = []
            for k_arr in ('cardTimes', 'stepTimes', 'sentTimes'):
                reveal_ts.extend(c.get(k_arr) or [])
            for k_sc in ('hintAt', 'trapTime', 'answerAt', 'fullReadAt', 'mnemonicAt'):
                if c.get(k_sc) is not None:
                    reveal_ts.append(c[k_sc])
            for ts in reveal_ts:
                kb = max(0, math.floor(ts * FPS))
                keys.update(start + x for x in range(kb, min(ct, kb + math.ceil(0.8 * FPS)), 2))
            for cap in c.get('captions', []):
                keys.add(start + min(ct - 1, math.ceil(cap['at'] * FPS)))

        keys = sorted(k for k in keys if 0 <= k < total)
        dur = [b - a for a, b in zip(keys, keys[1:] + [total])]
        audio_codec = ['-c:a', 'copy'] if audio.suffix == '.m4a' else ['-c:a', 'aac', '-b:a', '160k']
        hold = q[-1].get('silentHoldFrames', 0)
        kf_expr = f'expr:gte(n,{total - hold - 1})'
        command = [
            'ffmpeg', '-y', '-loglevel', 'error',
            '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
            '-i', str(audio), '-f', 'ffmetadata', '-i', str(meta),
            '-map', '0:v', '-map', '1:a', '-map_chapters', '2', '-map_metadata', '2',
            '-c:v', 'libx264', '-profile:v', 'high', '-level', '5.1', '-threads', '4', '-preset', 'veryfast',
            '-qp', '20', '-x264-params', 'aq-mode=0', '-force_key_frames', kf_expr,
            '-pix_fmt', 'yuv420p', *audio_codec, '-movflags', '+faststart', str(output),
        ]
        print(f'RENDER_START total_frames={total} unique_keyframes={len(keys)}', flush=True)
        with subprocess.Popen(command, stdin=subprocess.PIPE) as enc:
            for j in range(0, len(keys), 5):
                batch = page.evaluate(
                    """fs => fs.map(f => { draw(f, timeline); return canvas.toDataURL('image/jpeg', 0.92).split(',')[1]; })""",
                    keys[j:j + 5],
                )
                for n, item in enumerate(batch):
                    raw = base64.b64decode(item)
                    for _ in range(dur[j + n]):
                        enc.stdin.write(raw)
                if j % 400 == 0:
                    print(f'  rendered {j} / {len(keys)} keyframes', flush=True)
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError('Video encoding failed')

    st = json.loads(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-of', 'json', str(output)]
    ))
    v = next(x for x in st['streams'] if x['codec_type'] == 'video')
    a = next(x for x in st['streams'] if x['codec_type'] == 'audio')
    assert (v['width'], v['height'], v['avg_frame_rate'], int(v['nb_frames'])) == (3840, 2160, '24/1', total)
    assert abs(float(a['duration']) - total / FPS) < .045 and len(st['chapters']) == len(starts)
    print(f'RENDER_OK {output.name} frames={total} chapters={len(starts)}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('timeline', type=Path)
    parser.add_argument('audio', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--preview', type=Path, default=None)
    args = parser.parse_args()
    render(args.timeline, args.audio, args.output, args.preview)
