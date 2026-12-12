"""The English portion is read with the fixed Aiden profile used in the CET4 series."""
from lesson import *
sys.path.insert(0,str(ROOT/'四级/翻译'))
import voice as V
import os,io
def speak(t):
    work=Path('echo')/t['k'];work.mkdir(parents=True,exist_ok=True)
    subset=json.loads((HERE/"录制.json").read_text()).get("subset",{}).get(t["k"],list(range(1,21)))
    lines=[]
    for i,v in enumerate(t['read'],1):
        if i not in subset:continue
        plain=v.replace('AI','A I').replace('“','').replace('”','').replace('’',"'")
        if plain[0].islower():plain=plain[0].upper()+plain[1:]
        plain+='?' if v.startswith('Have you noticed') else '.'
        if v=='Additionally':plain='Additionally.'
        best=None
        for z in range(5):
            key=f"{t['k']}-{i:02d}"
            seed=int(hashlib.sha256(('ky-aiden-'+key+plain).encode()).hexdigest()[:7],16)+z
            x=V.record(plain,key,seed)
            if len(x)<.42*V.HZ or len(x)>V.HZ*(len(v.split())*1.1+2.3):continue
            heard=V.hear(x); edits=V.diff(plain,heard)
            print('ASR',key,z,plain,heard,edits,flush=True)
            if not heard or V.breath_check(x,V.HZ):continue
            cost=sum(max(len(a.replace(' ','')),len(b.replace(' ',''))) for a,b in edits)
            if best is None or cost<best[0]:best=(cost,x,seed,heard,edits)
            if not edits:break
        assert best is not None,(key,v)
        _,x,seed,heard,edits=best
        dest=work/(key+'.flac')
        # A take is raw material. Verify clause tails at program level, retaining the lossless original.
        probe=V.segment(x,4)
        _,faults=V.detail.fine_check(probe,V.HZ,[dict(start=0,end=len(probe)/V.HZ)])
        assert not faults,(key,faults)
        V.sf.write(dest,x,V.HZ,subtype='PCM_24')
        lines.append(dict(id=key,word=t['answers'][i-1],cue=v,script=plain,profile=V.IDENTITY,voice=V.SPEAKER,seed=seed,sha=sha(dest),heard=heard,edits=edits))
        (work/'en.json').write_text(json.dumps(lines,ensure_ascii=False,indent=1)+'\n')
    assert len(lines)==len(subset)
if __name__=='__main__':speak(data()[sys.argv[1]])
