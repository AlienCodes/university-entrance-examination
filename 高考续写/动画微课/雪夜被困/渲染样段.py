"""Render the chosen A/B audition against its frame-accurate lesson animation."""
import argparse
import base64
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

def render(timeline_file, audio, output, full=False):
    cues=json.loads(timeline_file.read_text())
    frames=cues[-1]['first']+cues[-1]['frames']
    with TemporaryDirectory() as temp, sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome'),
                                   args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
        tab=browser.new_page()
        tab.set_content(Path(__file__).with_name('样段画面.html').read_text(),wait_until='load')
        if full:
            tab.add_script_tag(content=Path(__file__).with_name('正课画面.js').read_text())
        tab.evaluate('q=>window.timeline=q',cues)
        tab.evaluate("()=>{draw(0,window.timeline);return document.fonts.ready}")
        command=['ffmpeg','-nostdin','-y','-v','error','-f','image2pipe','-framerate','24','-c:v','mjpeg','-i','-',
                 '-i',str(audio),'-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-threads','3',
                 '-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',str(output)]
        if full:
            chapter_starts = [(c['first'], c['chapter']) for i,c in enumerate(cues)
                              if i == 0 or c['chapter'] != cues[i-1]['chapter']]
            titles = {'落笔之前':'先用段首倒推情节','第一段':'第一段 · 安排车，再上火车',
                      '第二段':'第二段 · 取车、道谢与回扣','收笔自查':'收笔自查','迁移练习':'迁移练习 · 还书'}
            metadata = Path(temp) / 'chapters.ffmeta'
            with metadata.open('w') as out:
                out.write(';FFMETADATA1\ntitle=雪夜被困 · 读后续写跟写课\n')
                for (start, chapter), end in zip(chapter_starts, [v[0] for v in chapter_starts[1:]]+[frames]):
                    out.write(f'[CHAPTER]\nTIMEBASE=1/24\nSTART={start}\nEND={end}\ntitle={titles[chapter]}\n')
            start = command.index('-map')
            command[start:start] = ['-f','ffmetadata','-i',str(metadata),'-map_metadata','2','-map_chapters','2']
        with subprocess.Popen(command,stdin=subprocess.PIPE) as enc:
            for start in range(0,frames,10):
                batch=tab.evaluate("""([first,last]) => {
                    let result=[];
                    for(let frame=first;frame<last;frame++){
                        draw(frame,window.timeline);
                        result.push(canvas.toDataURL('image/jpeg',.94).split(',')[1]);
                    }
                    return result
                }""",[start,min(frames,start+10)])
                for encoded in batch:
                    enc.stdin.write(base64.b64decode(encoded))
            enc.stdin.close()
            if enc.wait(): raise RuntimeError('Video encoding failed')
        browser.close()
    verify=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(output)]))
    video=next(s for s in verify['streams'] if s['codec_type']=='video')
    sound=next(s for s in verify['streams'] if s['codec_type']=='audio')
    assert (video['width'],video['height'],video['r_frame_rate'],int(video['nb_frames']))==(1920,1080,'24/1',frames)
    assert sound['codec_name']=='aac' and abs(float(sound['duration'])-frames/24)<.12

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('timeline','audio','output'):p.add_argument(name,type=Path)
    p.add_argument('--full',action='store_true')
    a=p.parse_args();render(a.timeline,a.audio,a.output,a.full)
