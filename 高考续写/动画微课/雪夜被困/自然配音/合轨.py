"""Bind every caption and picture to the approved male recordings and export the chapter timing."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import wave

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
from 重配 import REFERENCE, IDENTITY, clip_id, language, sentences, edition
from 字幕切分 import subtitles

HZ = 48000
FPS = 24


def recording_path(directory, text):
    name = clip_id(text) + '.wav'
    edited = Path(__file__).resolve().parent / '定稿录音' / name
    if (directory / '定稿复用.json').exists():
        return directory / name
    return edited if edited.is_file() else directory / name


def load_clips(directory):
    speakers = {'en': ('Aiden',IDENTITY), 'zh': ('原讲解男声',hashlib.sha256(REFERENCE.read_bytes()).hexdigest())}
    clips = {}
    for text, lang in sentences().items():
        path = recording_path(directory, text)
        meta = json.loads(path.with_suffix('.json').read_text())
        assert (meta['speaker'],meta['profile']) == speakers[lang] and meta['text'] == text and meta['lang'] == lang
        assert meta['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
        samples, rate = sf.read(path,dtype='float32')
        assert rate == 24000 and samples.ndim == 1
        active = np.flatnonzero(abs(samples) > .0025)
        samples = samples[max(0,active[0]-1100):min(len(samples),active[-1]+3200)].copy()
        n=len(samples)//480
        levels=np.sqrt(np.mean(samples[:n*480].reshape(n,480)**2, axis=1))
        levels=levels[levels>max(.006,levels.max()*.10)]
        samples *= min(.95/max(abs(samples)), .12/np.sqrt(np.mean(levels**2)))
        ramp=min(120,len(samples)//2)
        samples[:ramp]*=np.linspace(0,1,ramp);samples[-ramp:]*=np.linspace(1,0,ramp)
        clips[text] = np.clip(np.rint(resample_poly(samples,2,1)*32767),-32768,32767).astype('<i2')
    return clips


def mix(directory,out):
    out.mkdir(parents=True,exist_ok=True)
    clips=load_clips(directory)
    cues,scripts=edition(); first=0
    with wave.open(str(out/'voice.wav'),'wb') as wav:
        wav.setparams((1,2,HZ,0,'NONE','not compressed'))
        for idx,(cue,script) in enumerate(zip(cues,scripts,strict=True)):
            elapsed=0; caps=[]; turns=[]
            parts=[cue['en']] if script=='整句' else script
            def silence(seconds):
                nonlocal elapsed
                length=round(seconds*HZ)
                wav.writeframesraw(bytes(length*2));elapsed+=length
            if idx==0:silence(.52)
            for i,text in enumerate(parts):
                if isinstance(text,(int,float)):
                    silence(text);continue
                y=clips[text]
                en=language(text)=='en'
                turns.append(dict(lang=language(text), text=text, at=elapsed/HZ, end=(elapsed+len(y))/HZ))
                if en:
                    meaning=cue['zh'] if script=='整句' else cue['phraseZh'][text]
                    cap={'at':round(elapsed/HZ,4),'text':meaning if script=='整句' else text}
                    if script!='整句':cap['meaning']=meaning
                    caps.append(cap)
                else:
                    for offset,line in subtitles(text,y.astype(np.float32)/32768,HZ):
                        caps.append({'at':round(elapsed/HZ+offset,4),'text':line})
                wav.writeframesraw(y.tobytes());elapsed+=len(y)
                if i+1<len(parts) and isinstance(parts[i+1],str):
                    silence(.25 if en or language(parts[i+1])=='en' else .31)
            silence(.33 if script=='整句' else .23)
            frames=(elapsed+1999)//2000
            wav.writeframesraw(bytes(2*(frames*2000-elapsed)))
            if idx == len(cues)-1 and (directory / '定稿复用.json').exists():
                cue['silentHoldFrames'] = FPS * 2
                wav.writeframesraw(bytes(2 * HZ * 2))
                frames += cue['silentHoldFrames']
            cue.update(first=first,frames=frames,captions=caps,turns=turns); first+=frames
    (out/'timeline.json').write_text(json.dumps(cues,ensure_ascii=False,indent=1))
    start=next(c for c in cues if c['num']==1 and c['kind']=='build' and any(x['text']=='they explained' for x in c['captions']))
    (out/'sample-seconds.txt').write_text(f"{start['first']/FPS} {start['frames']/FPS}")
    print(len(cues),first,round(first/FPS,2),'seconds')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('clips',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();mix(args.clips,args.out)
