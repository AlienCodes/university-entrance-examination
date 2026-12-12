"""Recover approved source audio, fill only explicitly declared holes, and verify all rows."""
from read import *
from lesson5 import read, save, sha
from pull import pull

def check(root,doc,missing):
    pid=doc['pid'];folder=root/pid
    want=set(range(1,len(doc['rows'])+1))-set(missing)
    for ext in ('flac','json'):
        assert {int(p.stem) for p in folder.glob('*.'+ext)}==want
    digests={}
    for n in sorted(want):
        p=folder/f'{n:03}.flac'
        m=json.loads(p.with_suffix('.json').read_text())
        row=doc['rows'][n-1]
        assert (m['n'],m['text'],m['read'],m['sha'],m['profile'],m['speaker'])==(n,row['en'],spell(row['en']),sha(p),v.IDENTITY,v.SPEAKER)
        digests[n]=m['sha']
    return digests

def repair(pid,run,only):
    doc=read(pid)
    root=Path('source')
    pull(pid,run,only)
    keep=check(root,doc,only)
    for n in only:
        row=doc['rows'][n-1];key=f'{pid}-{n}'
        expected=spell(row['en'])
        cues=[expected]
        if expected=='Who knows what it will be like in the future?':
            cues=['Who knows what it will be like, in the future?',
                  'Who knows, what it will be like in the future?',expected]
        assert row['n']==n and all(not v.diff(expected,t) for t in cues)
        best=None
        for a in range(10):
            cue=cues[a%len(cues)]
            seed=int(hashlib.sha256(('pickups-v1/'+key).encode()).hexdigest()[:7],16)+a
            x=v.record(cue,key,seed)
            wps=len(expected.split())/(len(x)/v.HZ)
            text=v.hear(x);diff=v.diff(expected,text)
            noise=v.breath_check(x,v.HZ)
            print('PICKUP',key,a,round(wps,2),text,diff,noise,flush=True)
            if not text or diff or noise or not 1.6<wps<3.8:continue
            cost=abs(2.72-wps)
            if best is None or cost<best[0]:
                best=(cost,x,dict(k=key,n=n,p=row['p'],text=row['en'],read=expected,spoken_cue=cue,seed=seed,asr=text,diff=diff,profile=v.IDENTITY,speaker=v.SPEAKER))
            if cost<.45:break
        if best is None:raise ValueError((key,'没有清楚且自然的合格录音'))
        _,x,m=best
        f=root/pid/f'{n:03}.flac'
        assert not f.exists()
        v.sf.write(f,x,v.HZ,subtype='PCM_24')
        y,hz=v.sf.read(f,dtype='float32')
        assert hz==v.HZ and not v.diff(expected,v.hear(y)) and not v.breath_check(y,hz)
        m.update(sha=sha(f),pickup_from=run)
        save(m,f.with_suffix('.json'))
    allrows=check(root,doc,[])
    assert all(allrows[n]==k for n,k in keep.items())
    print(len(keep),'original hashes retained,',len(only),'recordings added')
if __name__=='__main__':
    cfg=json.loads((B/'补录.json').read_text())
    assert cfg['pid']==os.environ['LESSON'] and cfg['missing']
    repair(cfg['pid'],cfg['run'],cfg['missing'])
