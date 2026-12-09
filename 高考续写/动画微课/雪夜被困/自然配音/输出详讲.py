"""Render the detailed master with native chapter markers and bilingual illustrations."""
import argparse
import base64
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
FPS=24
CHAPTERS={'落笔之前':'读题与倒推情节','第一段':'第一段 · 安排车，再上火车','第二段':'第二段 · 取车、道谢与照应','收笔自查':'回到全篇核对','迁移练习':'换一道题独立试写'}
MIME={'.webp':'image/webp','.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png'}

def render(timeline,audio,output,preview=None):
    q=json.loads(timeline.read_text())
    for c in q:
        c['detail']=c['detail'].replace('her car','“她的车”').replace('用 but','用“但是”')
    total=q[-1]['first']+q[-1]['frames']
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome') or pw.chromium.executable_path,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
        page=browser.new_page();page.set_content((HERE.parent/'样段画面.html').read_text())
        for path in [HERE.parent/'正课画面.js',HERE/'详讲画面.js']:page.add_script_tag(content=path.read_text())
        plates={}
        for p in sorted((HERE/'场景').iterdir()):
            if p.suffix.lower() in MIME:
                plates[p.stem]=f"data:{MIME[p.suffix.lower()]};base64,"+base64.b64encode(p.read_bytes()).decode()
        page.evaluate('files=>loadLessonPlates(files)',plates)
        page.evaluate('q=>window.timeline=q',q);page.evaluate('()=>{draw(0,timeline);return document.fonts.ready}')
        if preview:
            preview.mkdir(parents=True,exist_ok=True)
            page.evaluate("""()=>{window.layoutIssues=[];const original=g.fillText.bind(g);g.fillText=function(s,x,y,...args){const m=g.getTransform(),w=g.measureText(s).width;if(g.textAlign==='left'&&m.a*x+m.e+m.a*w>1921)layoutIssues.push(s);original(s,x,y,...args)}}""")
            for i,c in enumerate(q):
                for frac in (.2,.85):
                    frame=c['first']+min(c['frames']-1,int(c['frames']*frac))
                    page.evaluate('f=>draw(f,timeline)',frame)
                if (c['kind']=='build' and c['num']==11 and c['active']==2) or (c['kind'],c['num']) in [('intro',0),('given',0),('evidence',1),('evidence',3),('evidence',7),('example',3),('example',4),('example',6),('example',7),('check',1),('check',7)]:
                    raw=page.evaluate("()=>canvas.toDataURL('image/png').split(',')[1]")
                    (preview/f"{i:02}-{c['kind']}.png").write_bytes(base64.b64decode(raw))
            assert not (issues:=page.evaluate('()=>layoutIssues')),issues
            return
        starts=[c for i,c in enumerate(q) if i==0 or c['chapter']!=q[i-1]['chapter']]
        meta=Path(tmp)/'meta.txt';data=';FFMETADATA1\ntitle=雪夜被困 · 从审题到收笔\n'
        for c,end in zip(starts,[c['first'] for c in starts[1:]]+[total],strict=True):
            data+=f"[CHAPTER]\nTIMEBASE=1/24\nSTART={c['first']}\nEND={end}\ntitle={CHAPTERS[c['chapter']]}\n"
        meta.write_text(data)
        # Sample dense frames during reveals, flashes, wipes, and crossfades for smooth motion.
        keys=set()
        for c in q:
            ct=c['frames']-c.get('silentHoldFrames',0);start=c['first']
            if c.get('silentHoldFrames'):
                keys.add(start+ct-1)
            if c['kind'] in ('example','intro','story','review','preface'):
                times=range(0,ct,2)
            elif c['kind'] in ('evidence','given','check','sourceOverview'):
                times=range(0,ct,4)
            elif c['kind']=='build':
                times=[*range(0,int(ct*.28),2),*range(int(ct*.28),ct,8)]
            else:
                times=range(0,ct,2)
            keys.update(start+x for x in times)
            for mark in c.get('marks',[]):
                begin=max(0,math.floor(mark['at']*FPS))
                keys.update(start+x for x in range(begin,min(ct,begin+math.ceil(3.6*FPS)),2))
            for turn in c.get('turns',[]):
                tb=max(0,math.floor(turn['at']*FPS))
                keys.update(start+x for x in range(tb,min(ct,tb+math.ceil(1.2*FPS)),2))
            keys.update(start+min(ct-1,math.ceil(e['at']*FPS)) for e in c['captions'])
            keys.add(start)
        keys=sorted(keys);dur=[b-a for a,b in zip(keys,keys[1:]+[total])]
        audio_codec = ['-c:a', 'copy'] if audio.suffix == '.m4a' else ['-c:a', 'aac', '-b:a', '160k']
        command=['ffmpeg','-y','-loglevel','error','-f','image2pipe','-framerate',str(FPS),'-c:v','mjpeg','-i','-','-i',str(audio),'-f','ffmetadata','-i',str(meta),'-map','0:v','-map','1:a','-map_chapters','2','-map_metadata','2','-c:v','libx264','-threads','3','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',*audio_codec,'-movflags','+faststart',str(output)]
        hold=q[-1].get('silentHoldFrames',0)
        if hold:
            crf=command.index('-crf')
            command[crf:crf+2]=['-qp','19','-x264-params','aq-mode=0','-force_key_frames',f'expr:gte(n,{total-hold-1})']
        with subprocess.Popen(command,stdin=subprocess.PIPE) as enc:
            for j in range(0,len(keys),10):
                b=page.evaluate("""fs=>fs.map(f=>{draw(f,timeline);return canvas.toDataURL('image/jpeg',.93).split(',')[1]})""",keys[j:j+10])
                for n,item in enumerate(b):
                    raw=base64.b64decode(item)
                    for _ in range(dur[j+n]):enc.stdin.write(raw)
                if j%500==0:print(j,'/',len(keys),flush=True)
            enc.stdin.close()
            if enc.wait():raise RuntimeError('Video encoding failed')
    st=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_chapters','-of','json',str(output)]))
    v=next(x for x in st['streams'] if x['codec_type']=='video');a=next(x for x in st['streams'] if x['codec_type']=='audio')
    assert (v['width'],v['height'],v['avg_frame_rate'],int(v['nb_frames']))==(1920,1080,'24/1',total)
    assert abs(float(a['duration'])-total/FPS)<.045 and len(st['chapters'])==len(starts)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('timeline','audio','output'):parser.add_argument(name,type=Path)
    parser.add_argument('--preview',type=Path);a=parser.parse_args();render(a.timeline,a.audio,a.output,a.preview)
