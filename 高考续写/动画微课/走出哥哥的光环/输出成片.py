"""Render Episode 22 (x11 · 走出哥哥的光环) unified 4K UHD (3840x2160) master video + standalone recap excerpt."""
import argparse
import base64
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
FPS = 24
CHAPTERS = {
    '原题剧情回顾': '原题剧情回顾（12 幕）',
    '第一段': '第一段 · 温柔安抚吐露重压，坦白送出暖心金句',
    '第二段': '第二段 · 释然致歉复盘考卷，走出阴影重拾热爱',
    '收笔自查': '回到全篇核对',
}
MIME = {'.webp': 'image/webp', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png'}


def render(timeline, audio, output, recap_output=None, preview=None):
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
        plates = {}
        for p in sorted((HERE / '场景').iterdir()):
            if p.suffix.lower() in MIME:
                plates[p.stem] = f"data:{MIME[p.suffix.lower()]};base64," + base64.b64encode(p.read_bytes()).decode()
        page.evaluate('files=>loadLessonPlates(files)', plates)
        page.evaluate('q=>window.timeline=q', q)
        page.evaluate('()=>{draw(0,timeline);return document.fonts.ready}')

        if preview:
            preview.mkdir(parents=True, exist_ok=True)
            page.evaluate("""()=>{window.layoutIssues=[];const original=g.fillText.bind(g);g.fillText=function(s,x,y,...args){const m=g.getTransform(),w=g.measureText(s).width;if(g.textAlign==='left'&&m.a*x+m.e+m.a*w>3841)layoutIssues.push(s);original(s,x,y,...args)}}""")
            for i, c in enumerate(q):
                if c.get('para2Preview') and c.get('para2At') is not None:
                    if c.get('para2End') is not None:
                        p2_t = min(c['para2End'] - 0.35, max(c.get('para2MarkAt', c['para2At'] + 0.35) + 1.8, c.get('para2HintAt', c['para2At'] + 2.0) + 1.5))
                    else:
                        p2_t = c['para2At'] + 1.2
                    p2_frame = c['first'] + min(c['frames'] - 1, int(p2_t * FPS))
                    page.evaluate('f=>draw(f,timeline)', p2_frame)
                    raw_p2 = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                    (preview / f"{i:02}-{c['kind']}-{c.get('num', 0)}-para2.png").write_bytes(base64.b64decode(raw_p2))
                if c.get('grammarBoard') and c.get('grammarBoardAt') is not None:
                    pre_frame = c['first'] + max(0, min(c['frames'] - 1, int((c['grammarBoardAt'] - 0.35) * FPS)))
                    page.evaluate('f=>draw(f,timeline)', pre_frame)
                    raw_pre = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                    (preview / f"{i:02}-{c['kind']}-{c.get('num', 0)}-preboard.png").write_bytes(base64.b64decode(raw_pre))
                    gb_last = max(
                        t for t in (
                            c.get('gbStep4At'), c.get('gbStep3At'),
                            c.get('gbStep2At'), c.get('grammarBoardAt'),
                        ) if t is not None
                    )
                    gb_frame = c['first'] + min(c['frames'] - 1, int((gb_last + 1.2) * FPS))
                    page.evaluate('f=>draw(f,timeline)', gb_frame)
                    raw_gb = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                    (preview / f"{i:02}-{c['kind']}-{c.get('num', 0)}-grammar.png").write_bytes(base64.b64decode(raw_gb))
                    if c.get('gbDeleteAt') is not None:
                        del_frame = c['first'] + min(c['frames'] - 1, int((c['gbDeleteAt'] + 0.75) * FPS))
                        page.evaluate('f=>draw(f,timeline)', del_frame)
                        raw_del = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                        (preview / f"{i:02}-{c['kind']}-{c.get('num', 0)}-delete.png").write_bytes(base64.b64decode(raw_del))
                    if c.get('gbRemainAt') is not None:
                        rem_frame = c['first'] + min(c['frames'] - 1, int((c['gbRemainAt'] + 0.75) * FPS))
                        page.evaluate('f=>draw(f,timeline)', rem_frame)
                        raw_rem = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                        (preview / f"{i:02}-{c['kind']}-{c.get('num', 0)}-remain.png").write_bytes(base64.b64decode(raw_rem))
                if c.get('chronology') and c['kind'] == 'check':
                    s1_frame = c['first'] + min(c['frames'] - 1, int(c['frames'] * 0.12))
                    page.evaluate('f=>draw(f,timeline)', s1_frame)
                    raw_s1 = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                    (preview / f"{i:02}-{c['kind']}-{c.get('num', 0)}-stage1.png").write_bytes(base64.b64decode(raw_s1))
                for frac in (.18, .96):
                    frame = c['first'] + min(c['frames'] - 1, int(c['frames'] * frac))
                    page.evaluate('f=>draw(f,timeline)', frame)
                if c['kind'] in ('recap', 'given', 'review', 'evidence', 'example') or (c['kind'], c['num']) in [
                    ('build', 1), ('build', 3), ('build', 6), ('build', 9), ('build', 10),
                    ('check', 1), ('check', 3), ('check', 6), ('check', 9), ('check', 10),
                ]:
                    raw = page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                    (preview / f"{i:02}-{c['kind']}-{c.get('num', c.get('recapId', 0))}.png").write_bytes(base64.b64decode(raw))
            issues = page.evaluate('()=>layoutIssues')
            assert not issues, issues
            return

        starts = [c for i, c in enumerate(q) if i == 0 or c['chapter'] != q[i - 1]['chapter']]
        meta = Path(tmp) / 'meta.txt'
        data = ';FFMETADATA1\ntitle=走出哥哥的光环 · 2024年12月 T8联考\n'
        for c, end in zip(starts, [c['first'] for c in starts[1:]] + [total], strict=True):
            data += f"[CHAPTER]\nTIMEBASE=1/24\nSTART={c['first']}\nEND={end}\ntitle={CHAPTERS[c['chapter']]}\n"
        meta.write_text(data, encoding='utf-8')

        keys = set()
        for c in q:
            ct = c['frames'] - c.get('silentHoldFrames', 0)
            start = c['first']
            if c.get('silentHoldFrames'):
                keys.add(start + ct - 1)
            if c['kind'] == 'recap':
                times = [0, 1, 2, 3, *range(4, ct, 4)]
            elif c['kind'] in ('example', 'review'):
                times = range(0, ct, 2)
            elif c['kind'] in ('evidence', 'given', 'check'):
                times = range(0, ct, 4)
            elif c['kind'] == 'build':
                times = [*range(0, int(ct * .28), 2), *range(int(ct * .28), ct, 8)]
            else:
                times = range(0, ct, 4)
            keys.update(start + x for x in times if x < ct)
            for mark in c.get('marks', []):
                begin = max(0, math.floor(mark['at'] * FPS))
                keys.update(start + x for x in range(begin, min(ct, begin + math.ceil(3.6 * FPS)), 2))
            for key_ts, span in (
                ('para2At', 1.6), ('para2MarkAt', 3.6), ('para2HintAt', 1.4), ('para2End', 1.6),
                ('grammarBoardAt', 1.8),
                ('gbStep1At', 2.4), ('gbDeleteAt', 2.8), ('gbRemainAt', 2.8),
                ('gbStep2At', 2.4), ('gbStep3At', 2.4), ('gbStep4At', 2.4),
            ):
                if c.get(key_ts) is not None:
                    kb = max(0, math.floor(c[key_ts] * FPS))
                    keys.update(start + x for x in range(kb, min(ct, kb + math.ceil(span * FPS)), 2))
            for turn in c.get('turns', []):
                tb = max(0, math.floor(turn['at'] * FPS))
                keys.update(start + x for x in range(tb, min(ct, tb + math.ceil(1.2 * FPS)), 2))
            keys.update(start + min(ct - 1, math.ceil(e['at'] * FPS)) for e in c['captions'])
            keys.add(start)

        keys = sorted(keys)
        dur = [b - a for a, b in zip(keys, keys[1:] + [total])]
        audio_codec = ['-c:a', 'copy'] if audio.suffix == '.m4a' else ['-c:a', 'aac', '-b:a', '160k']
        hold = q[-1].get('silentHoldFrames', 0)
        recap_end = sum(c['frames'] for c in q if c['kind'] == 'recap')
        kf_expr = f'expr:gte(n,{total - hold - 1})+eq(n,{recap_end})'
        command = [
            'ffmpeg', '-y', '-loglevel', 'error',
            '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
            '-i', str(audio), '-f', 'ffmetadata', '-i', str(meta),
            '-map', '0:v', '-map', '1:a', '-map_chapters', '2', '-map_metadata', '2',
            '-c:v', 'libx264', '-profile:v', 'high', '-level', '5.1', '-threads', '4', '-preset', 'veryfast',
            '-qp', '20', '-x264-params', 'aq-mode=0', '-force_key_frames', kf_expr,
            '-pix_fmt', 'yuv420p', *audio_codec, '-movflags', '+faststart', str(output),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as enc:
            for j in range(0, len(keys), 5):
                b = page.evaluate(
                    """fs=>fs.map(f=>{draw(f,timeline);return canvas.toDataURL('image/jpeg',.92).split(',')[1]})""",
                    keys[j:j + 5],
                )
                for n, item in enumerate(b):
                    raw = base64.b64decode(item)
                    for _ in range(dur[j + n]):
                        enc.stdin.write(raw)
                if j % 500 == 0:
                    print(j, '/', len(keys), flush=True)
            enc.stdin.close()
            if enc.wait():
                raise RuntimeError('Video encoding failed')

    st = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters', '-of', 'json', str(output)]))
    v = next(x for x in st['streams'] if x['codec_type'] == 'video')
    a = next(x for x in st['streams'] if x['codec_type'] == 'audio')
    assert (v['width'], v['height'], v['avg_frame_rate'], int(v['nb_frames'])) == (3840, 2160, '24/1', total)
    assert abs(float(a['duration']) - total / FPS) < .045 and len(st['chapters']) == len(starts)

    if recap_output:
        recap_secs = recap_end / FPS
        subprocess.run([
            'ffmpeg', '-y', '-loglevel', 'error', '-i', str(output),
            '-t', f'{recap_secs:.6f}', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k',
            '-movflags', '+faststart', str(recap_output),
        ], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('timeline', type=Path)
    parser.add_argument('audio', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--recap-output', type=Path, default=None)
    parser.add_argument('--preview', type=Path, default=None)
    args = parser.parse_args()
    render(args.timeline, args.audio, args.output, args.recap_output, args.preview)
