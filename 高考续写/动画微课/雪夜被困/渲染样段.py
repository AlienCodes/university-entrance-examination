"""Render the chosen A/B audition against its frame-accurate lesson animation."""
import argparse
import base64
import json
import shutil
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

def render(timeline_file, audio, output, full=False):
    cues=json.loads(timeline_file.read_text())
    frames=cues[-1]['first']+cues[-1]['frames']
    with sync_playwright() as pw:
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
    video,sound=verify['streams']
    assert (video['width'],video['height'],video['r_frame_rate'],int(video['nb_frames']))==(1920,1080,'24/1',frames)
    assert sound['codec_name']=='aac' and abs(float(sound['duration'])-frames/24)<.12

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('timeline','audio','output'):p.add_argument(name,type=Path)
    p.add_argument('--full',action='store_true')
    a=p.parse_args();render(a.timeline,a.audio,a.output,a.full)
