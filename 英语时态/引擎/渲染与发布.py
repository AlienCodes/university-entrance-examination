"""4K UHD (3840x2160 @ 24fps) Playwright renderer + automatic layout overflow check + preview exporter
for the English 16-Tenses 4K Animated Timeline Series."""
import argparse
import base64
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

ENGINE_DIR = Path(__file__).resolve().parent
FPS = 24
MIME = {'.webp': 'image/webp', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png'}


def render(timeline_path: Path, audio_path: Path, output_path: Path, plates_dir: Path, preview_dir: Path = None):
    bundle = json.loads(timeline_path.read_text(encoding='utf-8'))
    meta = bundle['meta']
    q = bundle['cues']
    total = q[-1]['first'] + q[-1]['frames']

    with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
        browser = pw.chromium.launch(
            executable_path=shutil.which('chromium') or shutil.which('google-chrome') or pw.chromium.executable_path,
            args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
        )
        page = browser.new_page()
        page.set_content((ENGINE_DIR / '时间轴画面.html').read_text(encoding='utf-8'))
        page.add_script_tag(content=(ENGINE_DIR / '时间轴画面.js').read_text(encoding='utf-8'))
        plates = {}
        if plates_dir.is_dir():
            for p in sorted(plates_dir.iterdir()):
                if p.suffix.lower() in MIME:
                    plates[p.stem] = f"data:{MIME[p.suffix.lower()]};base64," + base64.b64encode(p.read_bytes()).decode()
        page.evaluate('files=>loadLessonPlates(files)', plates)
        page.evaluate('m=>window.courseMeta=m', meta)
        page.evaluate('q=>window.timeline=q', q)
        page.evaluate('()=>{draw(0,timeline);return document.fonts.ready}')

        if preview_dir:
            preview_dir.mkdir(parents=True, exist_ok=True)
            page.evaluate("""()=>{
              window.layoutIssues=[];
              const original=g.fillText.bind(g);
              g.fillText=function(s,x,y,...args){
                const m=g.getTransform(), w=g.measureText(s).width;
                if(g.textAlign==='left' && m.a*x+m.e+m.a*w>3842) layoutIssues.push('R_OVER:'+s);
                original(s,x,y,...args);
              };
            }""")
            for i, c in enumerate(q):
                # Capture key moments per scene (mid + near-end, plus every active matrix cell!)
                sample_fracs = [0.25, 0.90]
                for fi, frac in enumerate(sample_fracs):
                    f_idx = c['first'] + min(c['frames'] - 1, int((c['frames'] - c.get('silentHoldFrames', 0)) * frac))
                    page.evaluate('f=>draw(f,timeline)', f_idx)
                    if fi == 1:
                        raw = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                        (preview_dir / f"{i:02d}-{c['kind']}.png").write_bytes(base64.b64decode(raw))
                if c['kind'] == 'matrix_4x4' and c.get('cellTimes'):
                    for ci, ct in enumerate(c['cellTimes']):
                        f_idx = c['first'] + min(c['frames'] - 1, int((ct + 1.4) * FPS))
                        page.evaluate('f=>draw(f,timeline)', f_idx)
                        raw = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                        (preview_dir / f"{i:02d}-matrix-c{ci}.png").write_bytes(base64.b64decode(raw))
            issues = page.evaluate('()=>layoutIssues')
            assert not issues, f'Layout overflow detected: {issues[:10]}'
            print(f'Preview audit OK: {len(list(preview_dir.glob("*.png")))} 4K frames, 0 layout issues', flush=True)
            return

        # Chapter metadata for Bilibili / players
        starts = [c for i, c in enumerate(q) if i == 0 or c.get('chapter') != q[i - 1].get('chapter')]
        meta_file = Path(tmp) / 'meta.txt'
        mdata = f";FFMETADATA1\ntitle={meta.get('episodeTitle', '英语十六大时态')}\n"
        for c, end in zip(starts, [s['first'] for s in starts[1:]] + [total], strict=True):
            mdata += f"[CHAPTER]\nTIMEBASE=1/24\nSTART={c['first']}\nEND={end}\ntitle={c.get('chapter', '')}\n"
        meta_file.write_text(mdata, encoding='utf-8')

        # Render silky 12fps/24fps keyframes across all animated timelines!
        keys = set()
        for c in q:
            ct = c['frames'] - c.get('silentHoldFrames', 0)
            start = c['first']
            if c.get('silentHoldFrames'):
                keys.add(start + ct - 1)
            # Smooth 12fps (every 2 frames) for live animated waves, ripples, arches, and cameras!
            step = 2 if c['kind'] in ('timeline_deep', 'compare_tracks', 'matrix_4x4', 'usage_scenario', 'practice_drill') else 3
            keys.update(start + x for x in range(0, ct, step))
            keys.update(start + min(ct - 1, math.ceil(e['at'] * FPS)) for e in c.get('captions', []))
            keys.add(start)

        keys = sorted(keys)
        dur = [b - a for a, b in zip(keys, keys[1:] + [total])]
        audio_codec = ['-c:a', 'copy'] if audio_path.suffix == '.m4a' else ['-c:a', 'aac', '-b:a', '160k']
        hold = q[-1].get('silentHoldFrames', 0)
        kf_expr = f'expr:gte(n,{total - hold - 1})'
        cmd = [
            'ffmpeg', '-y', '-loglevel', 'error',
            '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
            '-i', str(audio_path), '-f', 'ffmetadata', '-i', str(meta_file),
            '-map', '0:v', '-map', '1:a', '-map_chapters', '2', '-map_metadata', '2',
            '-c:v', 'libx264', '-profile:v', 'high', '-level', '5.1', '-threads', '4', '-preset', 'veryfast',
            '-qp', '20', '-x264-params', 'aq-mode=0', '-force_key_frames', kf_expr,
            '-pix_fmt', 'yuv420p', *audio_codec, '-movflags', '+faststart', str(output_path),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
            for j in range(0, len(keys), 6):
                batch = page.evaluate(
                    "fs=>fs.map(f=>{draw(f,timeline);return canvas.toDataURL('image/jpeg',.92).split(',')[1]})",
                    keys[j:j + 6],
                )
                for n, item in enumerate(batch):
                    raw = base64.b64decode(item)
                    for _ in range(dur[j + n]):
                        enc.stdin.write(raw)
                if j % 480 == 0:
                    print(f'Rendered {j} / {len(keys)} keyframes', flush=True)
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError('Video encoding failed')
        print(f'4K UHD video written: {output_path} ({output_path.stat().st_size:,} B)', flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('timeline', type=Path)
    ap.add_argument('audio', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--plates', type=Path, required=True)
    ap.add_argument('--preview', type=Path)
    args = ap.parse_args()
    render(args.timeline, args.audio, args.output, args.plates, args.preview)
