"""Generate candidates for the single remaining name, retaining true spoken text and review status."""
from read import *
from lesson5 import save
def audition():
    pid='C5T3P3';key=pid+'-43'
    row=json.loads((B/'备选'/f'{pid}.json').read_text())[42]
    assert row['n']==43 and row['en']=='But 2001 has been and gone, and there is still no sign of a HAL-like computer.'
    expected=spell(row['en']);dst=Path('audition');dst.mkdir(exist_ok=True)
    perfect=False
    # Only offer a different spelling of the one proper name to the voice.
    # Never treat phonetic cues as answers. Verify the entire take against the unaltered line.
    # Give Aiden the same name in context as sentence 40. Context is never kept.
    names=('HAL-like','Hal-like','Hal like','HAL like','HAL-like','Hal-like','Hăl-like','Hál-like','Hal... like','Hal like')
    prefix='HAL nine thousand. '
    for i,name in enumerate(names):
        cue=expected.replace('HAL-like',name)
        assert cue.count(name)==1 and cue.replace(name,'HAL-like')==expected
        prompt=(prefix if i<6 else '')+cue
        seed=int(hashlib.sha256(('hal-name-v3/'+prompt+str(i)).encode()).hexdigest()[:7],16)
        x=v.record(prompt,key,seed)
        if i<6:
            step=v.HZ//100
            levels=np.sqrt(np.mean(x[:len(x)//step*step].reshape(-1,step)**2,axis=1))
            candidates=[(b-a,a,b) for a,b in zip(np.where(levels>.004)[0],np.where(levels>.004)[0][1:]) if 72<a<250 and b-a>=10]
            if not candidates:continue
            _,a,b=max(candidates)
            x=x[((a+b)//2)*step:]
        path=dst/f'possible-{i}.flac'
        v.sf.write(path,x,v.HZ,subtype='PCM_24')
        x,hz=v.sf.read(path,dtype='float32')
        text=v.hear(x);diff=v.diff(expected,text)
        wps=len(expected.split())/(len(x)/hz)
        print(i,name,text,diff,wps,flush=True)
        if not text or not 1.5<wps<3.8 or v.breath_check(x,hz) or not np.isfinite(x).all():
            path.unlink();continue
        note=dict(k=key,n=43,p=row['p'],text=row['en'],read=expected,asr=text,diff=diff,
                  clips=[dict(wps=wps,seed=seed,cue=cue,context=prompt[:-len(cue)])],sha=v.sha(path),speaker=v.SPEAKER,profile=v.IDENTITY)
        save(note,path.with_suffix('.json'))
        if not diff:
            out=Path('verified')/pid/'043.flac'
            out.parent.mkdir(exist_ok=True,parents=True)
            out.write_bytes(path.read_bytes());save(note,out.with_suffix('.json'))
            perfect=True;break
    assert perfect,'保留候选片段，需复听 HAL 专名'
if __name__=='__main__':audition()
