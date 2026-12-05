"""Build matched A/B auditions from the archived Chinese lesson and two English readings."""
import argparse
import json
import math
import re
import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

FPS = 24
RATE = 48000
HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.check_output(['git','-C',str(HERE),'rev-parse','--show-toplevel'],text=True).strip())
CN = '高考续写/audio/2026 新课标Ⅰ卷 读后续写 讲解（用户本人声音）'
EN = '高考续写/精读/audio/female/x01_2026年高考_新课标Ⅰ卷_ContinuationWriting'
LESSON = '高考续写/讲解/2026_新课标Ⅰ卷/题目.json'
CLIPS = [('开篇', 'o01',0), ('第一段开头','u01',None), ('人的去向','o01',1),
         ('车的去向','o01',2), ('第二段开头','u08',None), ('倒推第一段','o02',1)]


def blob(name):
    return subprocess.check_output(['git','-C',str(REPO),'show','HEAD:'+name])


def second(stamp):
    h,m,s=stamp.replace(',','.').split(':')
    return int(h)*3600+int(m)*60+float(s)


def sample(track, start, end):
    raw=subprocess.check_output(['ffmpeg','-v','error','-ss',f'{max(0,start-.075):.6f}','-i',str(track),
        '-t',f'{end-start+.18:.6f}','-vn','-ac','1','-ar',str(RATE),'-f','f32le','-'])
    vals=np.frombuffer(raw,'<f4').copy()
    edge=round(.008*RATE)
    vals[:edge]*=np.linspace(0,1,edge)
    vals[-edge:]*=np.linspace(1,0,edge)
    return vals


def run(out, specs, track='A'):
    out.mkdir(parents=True,exist_ok=True)
    cues={r['id']:r for r in json.loads(blob(CN+'.timings.json'))['items']}
    prompts=json.loads(blob(LESSON))['开头语']
    srt={}
    for block in re.split(r'\r?\n\s*\r?\n',blob(EN+'.srt').decode('utf-8-sig').strip()):
        lines=block.splitlines()
        a,b=lines[1].split(' --> ')
        srt[' '.join(lines[2:]).strip()]=[second(a),second(b)]
    with TemporaryDirectory() as directory:
        work=Path(directory)
        cn,en=work/'讲课.mp3',work/'英文.mp3'
        cn.write_bytes(blob(CN+'.mp3'));en.write_bytes(blob(EN+'.mp3'))
        for option,label in [('A','中文老师与美式女声'),('B','同一老师中英连讲')]:
            chunks=[]; timeline=[];frames=0
            for name,key,unit in CLIPS:
                item=cues[key]
                row=item if unit is None else item['units'][unit]
                text=row['text'];start,end=row['start'],row['end'];source=cn
                if unit is None:
                    assert text==prompts[0 if key=='u01' else 1]
                    if option=='A':
                        start,end=srt[text];source=en
                vals=sample(source,start,end)
                n=math.ceil((len(vals)/RATE+.28)*FPS)
                chunks.append(np.pad(vals,(0,n*(RATE//FPS)-len(vals))))
                timeline.append(dict(cue=name,text=text,first=frames,frames=n,english=unit is None))
                frames+=n
            data=np.concatenate(chunks)
            wavepath=work/(option+'.wav')
            with wave.open(str(wavepath),'wb') as stream:
                stream.setparams((1,2,RATE,0,'NONE','not compressed'))
                stream.writeframes(np.clip(np.rint(data*32767),-32768,32767).astype('<i2').tobytes())
            dest=out/f'试听{option}-{label}.mp3'
            subprocess.run(['ffmpeg','-y','-v','error','-i',str(wavepath),'-af','loudnorm=I=-16:TP=-1.7:LRA=7',
                '-ar','48000','-c:a','libmp3lame','-b:a','160k',str(dest)],check=True)
            if option==track:
                specs.write_text(json.dumps(timeline,ensure_ascii=False,indent=2))
            print(option,frames/FPS,dest)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path);parser.add_argument('timeline',type=Path)
    parser.add_argument('--track',choices=('A','B'),default='A')
    args=parser.parse_args();run(args.out,args.timeline,args.track)
