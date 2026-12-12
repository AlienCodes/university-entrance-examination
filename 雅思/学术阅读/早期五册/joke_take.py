"""One intact interjection, isolated only at a measured pause from its cue."""
from pathlib import Path
import hashlib,json
from boundaries import accepted

def last_beat(x,hz):
    import numpy as np
    step=hz//100
    level=np.max(abs(x[:len(x)//step*step].reshape(-1,step)),axis=1)
    pauses=np.flatnonzero(np.diff(np.r_[0,(level<.004).astype(int),0])).reshape(-1,2)
    stops=[(a,b) for a,b in pauses if b-a>=12 and a>=45 and 17<=len(level)-b<=81]
    if not stops:return None
    a,b=stops[-1]
    return int(min(b-6,(a+b)//2)*step)

def retake():
    from read import v,B,spell,np
    from extract import select
    pid='C5T2P2'
    rows=select(pid,json.loads((B/'备选'/f'{pid}.json').read_text()))
    row=rows[7]
    assert row['n']==8 and row['en']=='Hah!' and 'The outside.' in rows[6]['en']
    source=json.loads((B.parent/'原稿'/f'{pid}.json').read_text())
    assert sum(source['paragraphs'],[])[7]==row['en']
    expected=spell(row['en'])
    dst=Path('audition')
    dst.mkdir(exist_ok=True)
    trials=[(prefix,word) for prefix in ('The outside! ','Ha! Ha! ','The outside. ','What a joke! ','Ha ha! ','He laughed. ') for word in ('Ha!','Hah!','HAA!')]
    for trial,(prefix,word) in enumerate(trials):
        cue=prefix+word
        seed=int(hashlib.sha256(('interjection-v2/'+cue).encode()).hexdigest()[:7],16)
        raw=v.record(cue,pid+'-8',seed)
        start=last_beat(raw,v.HZ)
        if start is None:continue
        x=raw[start:]
        if len(x)<int(v.HZ*.41):x=np.pad(x,(0,int(v.HZ*.41)-len(x)))
        if not np.isfinite(x).all() or not .2<max(abs(x))<1 or v.breath_check(x,v.HZ):continue
        f=dst/f'laugh-{trial:02}.flac'
        v.cache_take(f,x)
        audio,hz=v.sf.read(f,dtype='float32')
        asr=v.hear(audio)
        diff=v.diff(expected,asr)
        wps=hz/len(audio)
        ok=asr.strip().casefold().rstrip('!.') in ('ha','hah') and accepted(pid,8,diff)
        print('C5T2P2',8,trial,asr,round(wps,2),diff,flush=True)
        data=dict(n=8,k=pid+'-8',p=row['p'],text=row['en'],read=expected,asr=asr,diff=diff,gap=0,
                  clips=[dict(cue=word,context=prefix,cut=start,seed=seed,wps=wps,asr=asr)],
                  profile=v.IDENTITY,speaker=v.SPEAKER,sha=v.sha(f))
        info=json.dumps(data,ensure_ascii=False,indent=1)+'\n'
        f.with_suffix('.json').write_text(info)
        if ok and 1.1<wps<3.9 and not v.breath_check(audio,hz):
            out=Path('boundaries')/pid/'008.flac'
            out.parent.mkdir(exist_ok=True,parents=True)
            out.write_bytes(f.read_bytes())
            out.with_suffix('.json').write_text(info)
            return
    raise ValueError('All interjections held for listening. No automatic substitution.')
