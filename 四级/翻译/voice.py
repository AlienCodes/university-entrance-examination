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
    d=next(Path(os.getenv('AIDEN_ASR_ROOT',ROOT/'tools/tts/models')).glob('sherpa-onnx-nemo-parakeet*'))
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
def record(s,key,seed,*,pad_short=False):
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
    # BS.1770 needs at least one 400 ms window even for a single interjection.
    if pad_short and len(x)<round(.41*HZ):
        x=np.pad(x,(0,round(.41*HZ)-len(x)))
    loud=pyln.Meter(HZ).integrated_loudness(x)
    x=x*10**((-16-loud)/20)
    x=np.tanh(1.15*x/.788)*.788
    x*=10**((-16-pyln.Meter(HZ).integrated_loudness(x))/20)
    return np.clip(x,-.77,.77).astype('float32')
def cache_take(path,x):
    """Store an unmastered, lossless take. The full track is levelled in master()."""
    path=Path(path)
    if path.suffix!='.flac' or x.ndim!=1 or not len(x) or not np.isfinite(x).all() or not 0<np.max(abs(x))<1:
        raise ValueError(('Invalid raw take',path.name))
    sf.write(path,x,HZ,subtype='PCM_24')
    with sf.SoundFile(path) as reader:
        if (reader.samplerate,reader.channels,reader.subtype,len(reader))!=(HZ,1,'PCM_24',len(x)):
            raise ValueError(('Incomplete raw take',path.name))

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
import gaokao_tts as G
import 响度细查 as detail
import io
def pause_ranges(x):
    """Locate acoustic pauses, without altering their duration or splitting a word."""
    n=len(x)//480
    sil=np.max(abs(x[:n*480].reshape(n,480)),axis=1)<.004
    edges=np.flatnonzero(np.diff(np.r_[0,sil.astype('i'),0])).reshape(-1,2)
    start=0
    for a,b in edges:
        if b-a>=17 and a*480-start>=HZ*.65 and len(x)-b*480>=HZ*.65:
            yield start,(a+3)*480
            start=(b-3)*480
    yield start,len(x)
def segment(x,correction=0):
    # The shared leveler is calibrated for the narrator's native sample rate.
    y=G.segment(soxr.resample(x,HZ,G.SR))
    y=soxr.resample(y,G.SR,HZ)[:len(x)]
    if len(y)<len(x):y=np.pad(y,(0,len(x)-len(y)))
    if correction:y=G.even(y,HZ,tol=max(.25,1.5-.45*correction))
    for j in range(4):
        if len(y)<1.6*HZ:break
        d=detail.tail_drop(*detail.vowel_frames(y,HZ),0,len(y)/HZ)
        if d is None or d>=-3.25:break
        # Smooth gain ramp before the last 800 ms. Never amplify silence.
        ramp=np.clip((np.arange(len(y))-len(y)+1.04*HZ)/(.25*HZ),0,1)
        y*=10**((ramp*ramp*(3-2*ramp))*min(4.,-d-2.55)/20)
    y=G.level_clause(y,HZ,-16.)
    return y
def master(x,rows,correction=0):
    y=np.zeros_like(x)
    for item in rows:
        i,j=[round(item[k]*HZ) for k in ('start','end')]
        item['parts']=[]
        for u,v in pause_ranges(x[i:j]):
            a,b=i+u,i+v
            y[a:b]=segment(x[a:b],correction)
            item['parts'].append([a/HZ,b/HZ])
    if correction>=4:
        # Correct remaining three-second drift with a broad, slow gain curve, not a gate.
        # Include all actual pauses, even on the shortest sentences.
        n=len(y)
        hop=HZ//2;w=3*HZ
        f=detail.kweight(y,HZ)
        c=np.r_[0,np.cumsum(f*f)]
        start=round((rows[0]['start']-1.5)*HZ)
        u=np.arange(start,n-w,hop)
        z=-.691+10*np.log10((c[u+w]-c[u])/w+1e-12)
        valid=z>-26.
        if valid.sum()>2:
            center=(u+w//2)[valid]
            strength=(.34,.54,.75,1.0)[min(correction-4,3)]
            offset=np.clip((z[valid].mean()-z[valid])*strength,-1.25,1.25)
            smoothed=np.interp(np.arange(n),center,offset)
            y*=10**(smoothed/20)
    # Only smooth peak excursions above the knee. Keep normal speech linear.
    for _ in range(2):
        y*=10**((-16-pyln.Meter(HZ).integrated_loudness(y))/20)
        mask=abs(y)>.61
        y[mask]=np.sign(y[mask])*(.61+.13*np.tanh((abs(y[mask])-.61)/.13))
    return y
def proof(y,items):
    f=io.BytesIO()
    sf.write(f,y,HZ,format='FLAC',subtype='PCM_24')
    blob=f.getvalue()
    report,errors=G.final_check(blob,items,-16)
    c=G.certificate(blob,report)
    tm=dict(clause_check=G.CHAIN,certificate=c,loudness=report)
    if not errors:
        errors=G.certificate_problems(tm,mp3_bytes=blob,sidecar=c)
    return tm,blob,errors
def master_aac(x,items,correction,path,decode):
    """Apply clause levelling, then audit the source and decoded AAC independently."""
    import subprocess
    y=master(x,items,correction)
    qa,_,errors=proof(y,items)
    if errors:return None,errors
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(HZ),'-ac','1','-i','-',
                    '-c:a','aac','-b:a','256k',str(path)],check=True,input=y.astype('<f4').tobytes())
    z=decode(path)
    encoded,_,errors=proof(z,items)
    if errors:return None,errors
    for row in items:
        a,b=[round(row[t]*HZ) for t in ('start','end')]
        row['corr']=float(np.corrcoef(z[a:b],y[a:b])[0,1])
        if not row['corr']>.988:return None,[('AAC waveform mismatch',row['n'],row['corr'])]
    return dict(sentences=items,duration=len(z)/HZ,pcm=hashlib.sha256(z).hexdigest(),
                master=qa,encoded=encoded),[]

def approved(x,items,offset=0):
    for correction in range(offset,8):
        y=master(x,items,correction)
        qa,blob,errors=proof(y,items)
        if not errors:
            return qa,blob
        print('Level review',correction,errors,flush=True)
    raise ValueError(errors)

def voice(t,work):
    a=np.zeros(round(7.8*HZ),'float32');rows=[]
    for i in range(len(t['lines'])):
        x,row=sentence(t,i)
        # Only shorten hand-audited silences in a specific lossless recording.
        fix=json.loads((HERE/'停顿.json').read_text()).get(row['k'])
        if fix:
            assert fix['sha']==row['sha'],row['k']
            prior=len(x)
            for u,v in reversed(fix['silences']):
                l,h=round(u*HZ),round(v*HZ)
                assert 0<l<h<prior and np.max(np.abs(x[l:h]))<.0035
                x=np.concatenate([x[:l],x[h:]])
                prior=l
            row['silences_removed']=fix['silences']
        start=len(a)/HZ
        a=np.concatenate([a,x,np.zeros(round((.8 if i+1<len(t['lines']) else 2)*HZ),'float32')])
        rows.append(dict(row,start=start,end=start+len(x)/HZ))
    a*=10**((-16-pyln.Meter(HZ).integrated_loudness(a))/20)
    mp=work/(t['id']+'.flac')
    qa,blob=approved(a,rows)
    mp.write_bytes(blob)
    return dict(duration=len(a)/HZ,sentences=rows,master=qa,certificate=dict(speaker=SPEAKER,profile=IDENTITY,sha=sha(mp),model=MODEL,revision=REVISION)),mp
if __name__=='__main__':
    if len(sys.argv)>1:
        t=next(t for t in lessons() if t['id']==sys.argv[1])
        for i in range(len(t['lines'])):sentence(t,i)
        sys.exit(0)
    out=Path('sample');out.mkdir(exist_ok=True)
    ts=lessons(False)
    for k,i in [('202606-1',4),('202512-1',2),('202506-1',1)]:
        x,m=sentence(next(t for t in ts if t['id']==k),i-1)
        sf.write(out/f'{k}-{i}.wav',x,HZ)
        print(m,flush=True)
