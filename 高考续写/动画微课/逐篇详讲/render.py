"""Render synchronized lesson cards and verify the encoded two-second silent freeze."""
import argparse
import base64
from pathlib import Path
import math
import os
import subprocess as sp
import tempfile
import json
from lesson import HERE, load, save
from audio import FPS, RATE, sha, audit_teacher_audio
from media_resume import EDITION, production_stamp
import shutil
import numpy as np
from playwright.sync_api import sync_playwright
def run(*args):
    return sp.run(args,check=True,stdout=sp.PIPE).stdout
def screens(d,pages,art,work):
    frames=work/'frames';frames.mkdir(exist_ok=True)
    plates=['data:image/png;base64,'+base64.b64encode((art/f'scene-{i}.png').read_bytes()).decode() for i in range(3)]
    last=pages[-1]['first']+pages[-1]['frames'];entries=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or pw.chromium.executable_path,args=['--no-sandbox','--disable-dev-shm-usage'])
        view=browser.new_page(viewport={'width':1920,'height':1080});view.set_content((HERE/'cards.html').read_text());view.evaluate('document.fonts.ready')
        for c in pages:
            changes={0:''}
            for cap in c['captions']:changes[min(c['frames']-1,math.floor(cap['at']*FPS))]=cap['text']
            caption=''
            transition=min(c['frames'],22)
            ticks=set(changes) | set(range(0,transition,3)) | {transition-1}
            for f in sorted(ticks):
                caption=changes.get(f,caption)
                ease=1-(1-min(1,f/max(1,transition-1)))**2
                now=c['first']+f;fn=frames/f'{now:07}.jpg'
                body={k:c[k] for k in ('part','topic','label','en','zh','scene','phrase')}
                if not body['en'] and not body['zh']:body['zh']=d['story']['intro']
                view.evaluate('a=>card(a)',dict(card=body,paper=d['paper'],image=plates[c['scene']],caption=caption,zoom=1.018-.018*ease,highlight=ease,progress=1 if c is pages[-1] else now/last))
                view.screenshot(path=str(fn),type='jpeg',quality=94);entries.append((now,fn))
        browser.close()
    return entries,last
def encode(entries,last,audio,mp4,work,pages):
    # The frames are measured in integer ticks; the last image is held for exactly 48 extra ticks.
    meta=work/'chapters.txt'; chapters=[(p['first'],p['part']) for i,p in enumerate(pages) if i==0 or pages[i-1]['part']!=p['part']]
    meta.write_text(';FFMETADATA1\n'+''.join(f'[CHAPTER]\nTIMEBASE=1/24\nSTART={s}\nEND={e}\ntitle={title}\n' for (s,title),e in zip(chapters,[v[0] for v in chapters[1:]]+[last+48])))
    cmd=['ffmpeg','-v','error','-y','-f','image2pipe','-framerate','24','-c:v','mjpeg','-i','-','-i',str(audio),'-f','ffmetadata','-i',str(meta),'-map','0:v','-map','1:a','-map_chapters','2','-c:v','libx264','-threads','3','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','copy','-movie_timescale','48000','-movflags','+faststart',str(mp4)]
    with sp.Popen(cmd,stdin=sp.PIPE) as enc:
        for (s,image),end in zip(entries,[i[0] for i in entries[1:]]+[last+48]):
            buf=image.read_bytes()
            for _ in range(end-s):enc.stdin.write(buf)
        enc.stdin.close()
        if enc.wait():raise ValueError('Video encoder failed')
def verify(mp4,last,pages,*,pacing_dir=None):
    streams=json.loads(run('ffprobe','-v','error','-show_streams','-of','json',str(mp4)))['streams']
    v=next(x for x in streams if x['codec_type']=='video');a=next(x for x in streams if x['codec_type']=='audio')
    assert (v['width'],v['height'],int(v['nb_frames']),v['avg_frame_rate'])==(1920,1080,last+48,'24/1')
    assert abs(float(a['duration'])-(last+48)/24)<.045
    # x264 can spend different bits on a stationary picture. Compare every decoded image to the last spoken frame.
    raw=run('ffmpeg','-v','error','-ss',str((last-1)/24),'-i',str(mp4),'-an','-vf','scale=240:135,format=gray','-frames:v','49','-f','rawvideo','-')
    imgs=np.frombuffer(raw,np.uint8).reshape(-1,135,240).astype(np.int16)
    assert len(imgs)==49 and np.abs(imgs[1:]-imgs[0]).mean(axis=(1,2)).max()<.7 and np.std(imgs[-1])>10
    pcm=np.frombuffer(run('ffmpeg','-v','error','-i',str(mp4),'-vn','-ac','1','-ar',str(RATE),'-f','f32le','-'),np.float32)
    start=last*(RATE//FPS)
    silent=pcm[start:start+RATE*2]
    if len(silent) != RATE*2 or abs(silent).max() >= .001:
        raise ValueError(f'Encoded tail: {len(silent)}/{RATE*2} samples, peak {abs(silent).max(initial=0)}')
    turns = [(pg['first'] * (RATE // FPS) + t['start'], pg['first'] * (RATE // FPS) + t['stop'], t)
             for pg in pages for t in pg['turns']]
    loudest_gap = 0.0
    zh_turns = 0
    for i, (begin, stop, turn) in enumerate(turns):
        if turn['lang'] == 'zh':
            zh_turns += 1
            if audit_teacher_audio(pcm[begin:stop], RATE):
                raise ValueError('Final AAC breath requires correction: ' + turn['text'])
        if i + 1 < len(turns):
            next_begin = turns[i + 1][0]
            # The encoder's impulse response can extend past the end of a word.
            gap = pcm[stop + RATE//50 : next_begin - RATE//50]
            if gap.size:
                loudest_gap = max(loudest_gap, float(np.abs(gap).max()))
    if loudest_gap > .001:
        raise ValueError(f'Non-silent narration pause: {loudest_gap}')
    pacing_digest = {}
    if pacing_dir is not None:
        from pacing import measure
        pacing, failed = measure(pcm,RATE,pages,FPS)
        if failed or any(min(p['turns'],p['observations']) <= 0 for p in pacing['parts'].values()):
            raise ValueError('成片实际AAC前后半段停顿需要复核: ' + str(failed))
        pacing.update(video_sha256=sha(mp4), timeline_sha256=sha(pacing_dir/'timeline.json'))
        path = pacing_dir/'pacing-checked.json'
        save(path,pacing)
        pacing_digest['pacing_sha256'] = sha(path)
    return {**pacing_digest, 'frames':last+48,'held_frames':48,'hold_seconds':2,'silent_tail_peak':float(abs(silent).max()),
            'checked_chinese_turns':zh_turns,'pause_peak':loudest_gap,'bytes':mp4.stat().st_size,'sha256':sha(mp4)}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lesson',type=Path);p.add_argument('art',type=Path);p.add_argument('work',type=Path);a=p.parse_args()
    d=load(a.lesson);pages=load(a.work/'timeline.json')
    if load(a.work/'retake-zh.json'):
        raise ValueError('成片中仍有需要重录的中文意群')
    reviewed=load(a.work/'pronunciation-checked.json')
    entries,last=screens(d,pages,a.art,a.work);video=a.work/(d['id']+'.mp4')
    encode(entries,last,a.work/'master.m4a',video,a.work,pages)
    proof=verify(video,last,pages,pacing_dir=a.work)
    proof.update(id=d['id'], title=d['title'], paper=d['paper'], series_edition=EDITION,
                 manuscript_sha256=sha(a.lesson), timeline_sha256=sha(a.work/'timeline.json'),
                 production_sha256=production_stamp(), checked_pronunciations=sum(len(t['readings']) for t in reviewed),
                 required_pronunciations=sum(r['required'] for t in reviewed for r in t['readings']),
                 pronunciation_sha256=sha(a.work/'pronunciation-checked.json'),
                 context_review_sha256=sha(a.work/'de-context-review/manifest.json'))
    shutil.copyfile(a.lesson,a.work/'lesson.json')
    save(a.work/'video-checked.json',proof)
