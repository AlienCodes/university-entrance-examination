"""Render the station passage from its actual spoken timestamps."""
import json
from pathlib import Path
import subprocess
import sys
from 输出详讲 import FPS,render

def excerpt(work):
    cues=json.loads((work/'timeline.json').read_text())
    start=next(i for i,c in enumerate(cues) if c['kind']=='evidence' and c['num']==5)
    selected=cues[start:start+2]
    first=selected[0]['first']
    for cue in selected:
        cue['first']-=first
    duration=sum(c['frames'] for c in selected)/FPS
    (work/'sample.json').write_text(json.dumps(selected,ensure_ascii=False))
    audio=work/'highlight.wav'
    subprocess.run(['ffmpeg','-y','-v','error','-ss',str(first/FPS),'-i',str(work/'master.wav'),'-t',str(duration),'-c:a','pcm_s16le',str(audio)],check=True)
    render(work/'sample.json',audio,work/'snow-source-highlight.mp4')

if __name__=='__main__':excerpt(Path(sys.argv[1]))
