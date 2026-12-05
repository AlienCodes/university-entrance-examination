"""Find each spoken source cue in the actual recording and time the bilingual highlight."""
import os, sys, re, json
from pathlib import Path
from difflib import SequenceMatcher
import numpy as np
from faster_whisper import WhisperModel
from opencc import OpenCC
from scipy.signal import resample_poly
import soundfile as sf
from 详讲编排 import edition
from 合轨 import recording_path

def apply(directory,timeline):
    cues=json.loads(timeline.read_text())
    scripts=edition()[1]
    model=WhisperModel(os.getenv('SNOW_ZH_RECOGNIZER','base'),device='cpu',compute_type='int8',cpu_threads=3)
    cc=OpenCC('t2s')
    def strip(s):return ''.join(re.findall('[\u3400-\u9fff0-9]',cc.convert(s)))
    for c,ss in zip(cues,scripts,strict=True):
        if not c.get('marks'):continue
        original=ss[0]; target=strip(original)
        wav,sr=sf.read(recording_path(directory, original),dtype='float32')
        active=np.flatnonzero(abs(wav)>.0025)
        wav=wav[max(0,active[0]-1100):active[-1]+1700]
        results,_=model.transcribe(resample_poly(wav,2,3),language='zh',condition_on_previous_text=False,beam_size=3,word_timestamps=True,initial_prompt='艾米丽、丹尼尔、瑞秋。')
        heard=[];times=[]
        for seg in results:
            for w in seg.words:
                chars=strip(w.word)
                for k,ch in enumerate(chars):
                    heard.append(ch);times.append(w.start+(w.end-w.start)*k/max(len(chars),1))
        assert times
        lookup={}
        for i,j,n in SequenceMatcher(None,target,''.join(heard),autojunk=False).get_matching_blocks():
            for k in range(n):lookup[i+k]=times[j+k]
        for mark in c['marks']:
            begin=target.index(strip(mark['anchor']))
            closest=min(lookup,key=lambda ix:abs(ix-begin)) if lookup else 100000
            if abs(closest-begin)<=5:
                at=float(np.interp(begin,sorted(lookup),[lookup[k] for k in sorted(lookup)]))
            else:
                # Use local, acoustically split subtitle boundaries if a recognizer omitted the cue.
                caps=c['captions'];offset=0;at=None
                for i,cap in enumerate(caps):
                    part=strip(cap['text']); count=len(part)
                    if offset<=begin<offset+count:
                        end=caps[i+1]['at'] if i+1<len(caps) else len(wav)/sr
                        at=cap['at']+(end-cap['at'])*(begin-offset)/count;break
                    offset+=count
                if at is None: raise ValueError((mark,c['heading']))
            mark['at']=round(max(.08,at-.10),3)
            assert mark['at']+1.05<c['frames']/24
            print(c['heading'],mark['anchor'],mark['at'],flush=True)
    timeline.write_text(json.dumps(cues,ensure_ascii=False,indent=1))
if __name__=='__main__':apply(Path(sys.argv[1]),Path(sys.argv[2]))
