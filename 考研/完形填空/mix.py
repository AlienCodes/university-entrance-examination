"""Narrate reasoning in Mandarin, read contextual answers in Aiden's voice."""
from course import *
sys.path.insert(0,str(ROOT/'四级/翻译'))
import voice as V
import soxr,sherpa_onnx as s,numpy as np,soundfile as sf
import io,os,subprocess as sp,gc
HZ=V.HZ
G=V.G
def engine(d):
    c=s.OfflineTtsKokoroModelConfig(model=str(d/'model.onnx'),tokens=str(d/'tokens.txt'),voices=str(d/'voices.bin'),data_dir=str(d/'espeak-ng-data'),lexicon=','.join(str(d/('lexicon-'+lang+'.txt')) for lang in ['zh','us-en']))
    return s.OfflineTts(s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(kokoro=c,num_threads=4),max_num_sentences=1))
def zh(tts,sentence):
    line=sentence.translate(str.maketrans('“”‘’','    ')).replace(' ','')
    chunks=[]
    for j,u in enumerate(re.findall(r'[^！？。]+[！？。]?',line)):
        x=tts.generate(u,sid=81,speed=1.13)
        assert x.sample_rate==24000
        a=np.asarray(x.samples,'float32')
        assert np.isfinite(a).all() and np.max(abs(a))>.03
        a=V.signal.sosfilt(V.signal.butter(2,54,fs=24000,btype='highpass',output='sos'),a)
        a,_=V.debreath(a,24000)
        edges=np.flatnonzero(abs(a)>np.max(abs(a))*.002)
        a=a[max(0,edges[0]-720):edges[-1]+1200]
        assert .23<len(a)/24000<1.7+len(u)*.56,(u,len(a))
        if j:chunks.append(np.zeros(7200,'float32'))
        chunks.append(a.astype('float32'))
    b=soxr.resample(np.concatenate(chunks),24000,HZ)
    return b
def matches(script,heard):
    edits=V.diff(script,heard)
    uk={'maximise':'maximize','socialising':'socializing','cancelling':'canceling','personalisation':'personalization'}
    return all(uk.get(a)==b for a,b in edits)
def compose(t,root,n=20):
    k=t['k']; rows=[]; parts=[]; samples=0; changes=[]
    en={r['id']:r for r in json.loads((root/k/'en.json').read_text())}
    tts=engine(Path(os.environ['ZH_MODEL']))
    def add(txt,line,a,pause):
        nonlocal samples
        samples+=int(pause*HZ)
        parts.extend((np.zeros(int(pause*HZ),'float32'),a))
        rows.append(dict(text=txt,line=line,start=samples/HZ,end=(samples+len(a))/HZ))
        samples+=len(a)
    def say(txt,line,pause):
        a=zh(tts,txt)
        print(k,line,txt,round(len(a)/HZ,2),flush=True)
        add(txt,line,a,pause)
    say(t['start'],'start',1.5)
    for q in t['questions'][:n]:
        num=q['i']
        key=f'{k}-{num:02d}'
        r=en[key];p=root/k/(key+'.flac')
        assert r['sha']==sha(p) and r['profile']==V.IDENTITY and r['voice']=='Aiden'
        assert (r['cue'],r['word'])==(q['cue'],q['word']) and matches(r['script'],r['heard']),(key,r)
        say(q['hint'],str(num)+'-hint',.88)
        x,sr=sf.read(p,dtype='float32')
        assert sr==HZ and x.ndim==1
        add(q['cue'],str(num)+'-cue',x,.82)
        rows[-1]['english']=r
        say(q['why'],str(num)+'-why',.41)
    say(t['end'],'end',.72)
    parts.append(np.zeros(round(HZ*1.45),'float32'))
    out=np.concatenate(parts)
    return rows,out
def save_take(p,x):
    # Store only lossless diagnostic or replay material.
    sf.write(p,x,HZ,subtype='PCM_24')
    got,sr=sf.read(p,dtype='float32')
    assert sr==HZ and got.shape==x.shape and np.max(abs(got-x))<.000001
def check(y,rows):
    buf=io.BytesIO()
    sf.write(buf,y,HZ,format='FLAC',subtype='PCM_24')
    blob=buf.getvalue()
    report,errors=G.final_check(blob,rows,-16)
    qa=dict(clause_check=G.CHAIN,certificate=G.certificate(blob,report),loudness=report)
    if not errors:
        assert not G.certificate_problems(qa,mp3_bytes=blob,sidecar=qa['certificate'])
    return qa,errors
def decode(p):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(p),'-vn','-ar','48000','-ac','1','-f','f32le','-']),dtype='<f4')
def mix(t,root,tmp,n=20):
    rows,x=compose(t,root,n)
    gc.collect()
    # Check each actual speech slice at the production level before leveling the whole track.
    for row in rows:
        a,b=(round(row[f]*HZ) for f in ('start','end'))
        sample=V.segment(x[a:b],4)
        assert np.isfinite(sample).all() and np.max(abs(sample))>.01,row
    for strength in [4,5,3,6,2,7,1,0]:
        y=V.master(x,rows,strength)
        qa,errs=check(y,rows)
        print('Master',strength,qa['loudness'],errs,flush=True)
        if errs:continue
        p=tmp/'voice.m4a'
        sp.run(['ffmpeg','-v','error','-y','-f','f32le','-ar','48000','-ac','1','-i','-','-c:a','aac','-b:a','256k',str(p)],check=True,input=y.astype('<f4').tobytes())
        pcm=decode(p)
        aac,errs=check(pcm,rows)
        print('AAC',aac['loudness'],errs,flush=True)
        if not errs:
            for r in rows:
                s,e=[round(r[f]*HZ) for f in ['start','end']]
                r['similarity']=float(np.corrcoef(pcm[s:e],y[s:e])[0,1])
                assert r['similarity']>.988,r
            out=dict(rows=rows,pcm_sha256=hashlib.sha256(pcm).hexdigest(),duration=len(pcm)/HZ,source=signature(t),audio=aac,master=qa)
            (tmp/'timing.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
            return out
    raise ValueError(errs)
if __name__=='__main__':mix(course()[sys.argv[1]],Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]))
