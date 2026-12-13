"""Recheck C1T3P3-25 with the original on-screen name and a separate pronunciation cue."""
from boundaries import accepted
from read import B, v, spell
from pathlib import Path
import hashlib, json
import numpy as np

pid, n = 'C1T3P3', 25
key = f'{pid}-{n}'
row = json.loads((B/'备选'/f'{pid}.json').read_bytes())[n-1]
expected = spell(row['en'])
assert expected.startswith('[Lotte] Bailyn [of Massachusetts Institute of Technology] adds')
assert row['n']==25 and v.SPEAKER=='Aiden'
folder = Path('boundaries')/pid
folder.mkdir(parents=True,exist_ok=True)
f = folder/'025.flac'
for trial,pronunciation in enumerate(['Lotta Bailyn','Lot-ta Baylin','Lotta Baylin','Lotta Bailin','Lotta Baylin']):
    cue=pronunciation+' of Massachusetts Institute of Technology'+expected.split(']')[-1]
    seed = int(hashlib.sha256(('work/'+key+cue).encode()).hexdigest()[:7],16) + trial
    x = v.record(cue,key,seed,pad_short=False)
    if not np.isfinite(x).all() or v.breath_check(x,v.HZ):
        continue
    wps = len(expected.split())/(len(x)/v.HZ)
    if not 1.4 < wps < 3.7:
        continue
    v.cache_take(f,x)
    y,hz = v.sf.read(f,dtype='float32')
    assert hz == v.HZ
    text = v.hear(y)
    diff = v.diff(expected,text)
    print(key,trial,seed,text,diff,flush=True)
    if not accepted(pid,n,diff,text) or v.breath_check(y,hz):
        f.unlink()
        continue
    m = dict(n=n,k=key,p=row['p'],text=row['en'],read=expected,asr=text,diff=diff,gap=0,
             clips=[dict(cue=cue,seed=seed,wps=wps,asr=text)],profile=v.IDENTITY,
             speaker=v.SPEAKER,sha=v.sha(f))
    f.with_suffix('.json').write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n')
    break
else:
    raise ValueError('Check the name and all remaining words')
