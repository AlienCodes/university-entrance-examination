"""Produce and independently re-transcribe Aiden readings. Cache only checksum-bound audio."""
from corpus import *
import os, difflib, functools, time
import numpy as np
import soundfile as sf
import soxr, pyloudnorm as pyln
from scipy import signal
sys.path[:0]=[str(ROOT/'雅思/学术阅读/tools'),str(ROOT/'tools/tts'),str(ROOT/'四级/tools')]
from aiden_profile import IDENTITY, DIRECTION, MODEL, SPEAKER, REVISION
from aiden_model import restore
from 去呼吸 import debreath,breath_check
from textnorm import normalize
import debuzz
assert SPEAKER=='Aiden' and REVISION=='0c0e3051f131929182e2c023b9537f8b1c68adfe'
HZ=48000
POLICY='cet4-aiden-1'
def script(s):
    for k,v in [('September 10','September tenth'),('15-minute','fifteen-minute'),('92.3','ninety-two point three'),('1985','nineteen eighty-five'),('2025','twenty twenty-five'),('2014','twenty fourteen'),('1986','nineteen eighty-six'),('2008','two thousand eight'),(' BC',' B C'),(' AD',' A D')]:
        s=s.replace(k,v)
    s=normalize(s).replace('’',"'")
    assert not re.search(r'\d',s),s
    return s
def diff(ref,hyp):
    def norm(s):
        s=normalize(s).lower().replace('’',"'")
        return re.findall("[a-z0-9]+",s)
    a,b=norm(ref),norm(hyp);e=[]
    for op,l,r,m,n in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op!='equal' and ''.join(a[l:r])!=''.join(b[m:n]):
            e.append([' '.join(a[l:r]),' '.join(b[m:n])])
    return e
@functools.lru_cache(maxsize=1)
def recognizer():
    import sherpa_onnx
    d=next((ROOT/'tools/tts/models').glob('sherpa-onnx-nemo-parakeet*'))
    return sherpa_onnx.OfflineRecognizer.from_transducer(encoder=str(d/'encoder.int8.onnx'),decoder=str(d/'decoder.int8.onnx'),joiner=str(d/'joiner.int8.onnx'),tokens=str(d/'tokens.txt'),model_type='nemo_transducer',num_threads=3)
def hear(x):
    a=recognizer()
    stream=a.create_stream()
    stream.accept_waveform(16000,soxr.resample(x,HZ,16000).astype('float32'))
    a.decode_stream(stream)
    return stream.result.text.strip()
@functools.lru_cache(maxsize=1)
def getmodel():
    import torch
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(min(4,len(os.sched_getaffinity(0))))
    path=restore(Path(os.environ['IELTS_AIDEN_MODEL_PATH']),verify_only=True)
    return Qwen3TTSModel.from_pretrained(str(path),dtype=torch.float32,device_map='cpu',attn_implementation='sdpa')
def record(s,key,seed):
    import torch
    model=getmodel()
    torch.manual_seed(seed)
    with torch.inference_mode():
        z,sr=model.generate_custom_voice(text=s,speaker=SPEAKER,language='English',instruct=DIRECTION,max_new_tokens=min(600,90+len(s.split())*11))
    y=np.asarray(z[0],dtype='float32')
    assert sr==24000 and np.isfinite(y).all()
    x=soxr.resample(y,sr,HZ)
    x=signal.sosfilt(signal.butter(2,55,fs=HZ,btype='highpass',output='sos'),x)
    x,_=debreath(x,HZ)
    x=debuzz.debuzz(x,HZ)
    i=np.flatnonzero(abs(x)>abs(x).max()*.0025)
    if i.size==0:raise ValueError(key)
    x=x[max(0,i[0]-480):i[-1]+480]
    loud=pyln.Meter(HZ).integrated_loudness(x)
    x=x*10**((-16-loud)/20)
    x=np.tanh(1.15*x/.788)*.788
    x*=10**((-16-pyln.Meter(HZ).integrated_loudness(x))/20)
    return np.clip(x,-.77,.77).astype('float32')
def sentence(t,i):
    en=t['lines'][i]['en'];s=script(en);k=t['id']+':'+str(i+1)
    fixes=json.loads((HERE/'读音.json').read_text()).get(k,{})
    if fixes:
        assert fixes['en']==en,k
        s=fixes.get('say',s)
    assert s
    tag=hashlib.sha256(json.dumps([en,s,k,fixes,IDENTITY,POLICY]).encode()).hexdigest()
    cache=ROOT/'takes';cache.mkdir(exist_ok=True)
    note=cache/(tag+'.json');wave=cache/(tag+'.flac')
    if note.exists() and wave.exists():
        meta=json.loads(note.read_text())
        if sha(wave)==meta['sha']:
            x,sr=sf.read(wave,dtype='float32')
            assert sr==HZ and meta['read']==s and meta['text']==en
            return x,meta
    options=[]
    for j in range(3):
        seed=int(tag[:7],16)+j
        print('READ',k,j,s,flush=True)
        x=record(s,k,seed)
        hyp=hear(x);edits=diff(s,hyp)
        breaths=breath_check(x,HZ)
        wps=len(s.split())/(len(x)/HZ)
        print('HEARD',k,hyp,edits,round(wps,2),breaths,flush=True)
        if breaths or not hyp or not 1.1<wps<4.7:continue
        options.append((x,dict(k=k,text=en,read=s,seed=seed,raw_asr=hyp,raw_edits=edits)))
        if not edits or j and options[0][1]['raw_edits']==edits:break
    if not options:raise ValueError((k,s,'no usable take'))
    x,meta=min(options,key=lambda m:sum(max(len(a.split()),len(b.split())) for a,b in m[1]['raw_edits']))
    sf.write(wave,x,HZ,subtype='PCM_24')
    meta['sha']=sha(wave);note.write_text(json.dumps(meta,ensure_ascii=False))
    return x,meta
def voice(t,work):
    a=np.zeros(round(7.8*HZ),'float32');rows=[]
    for i in range(len(t['lines'])):
        x,row=sentence(t,i)
        start=len(a)/HZ
        a=np.concatenate([a,x,np.zeros(round((.8 if i+1<len(t['lines']) else 2)*HZ),'float32')])
        rows.append(dict(row,start=start,end=start+len(x)/HZ))
    a*=10**((-16-pyln.Meter(HZ).integrated_loudness(a))/20)
    mp=work/(t['id']+'.flac')
    sf.write(mp,np.clip(a,-.77,.77),HZ,subtype='PCM_24')
    return dict(duration=len(a)/HZ,sentences=rows,certificate=dict(speaker=SPEAKER,profile=IDENTITY,sha=sha(mp),model=MODEL,revision=REVISION)),mp
if __name__=='__main__':
    out=Path('sample');out.mkdir(exist_ok=True)
    ts=lessons(False)
    for k,i in [('202606-1',4),('202512-1',2),('202506-1',1)]:
        x,m=sentence(next(t for t in ts if t['id']==k),i-1)
        sf.write(out/f'{k}-{i}.wav',x,HZ)
        print(m,flush=True)
