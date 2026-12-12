"""Generate only the five flagged alternatives, retaining every original.

No candidate is used by film.py until its actual sound has been checked and its
digest has been linked to the old take in the lesson plan.
"""
from pathlib import Path
import json,hashlib
from read import B,v,spell,np
from extract import select

TARGETS = {
    ('C2T1P2',32): ('WHO, 1986', '14a73b81aa3c84b6a883b3700788c94e706a131cdf561b2ba60125d7e7092a38'),
    ('C2T3P2',2): ('25 km a day', '8b43ffbd35adec3ce24273a3cb01b0eb8cc094f067eea48264698bf61ba395ce'),
    ('C4T3P2',50): ('at 7.49 a.m.', '6f0828d62837042df6a5e6de0a20cc8c1141f75e5c72797f6f8114b788c203da'),
    ('C3T4P1',20): ('Los Angelenos', 'f5a878dcab654cfbac22cd66ffaf67ef0e7ad1cf1c3e8db4278f6935fec3b04c'),
    ('C4T3P2',29): ('Great Whin Sill', '4ff5cd5e6202bec76d8427e3620f3710ad1729f7960b9d78d66be7c15c8cbf7c'),
}

def cues(pid,n,line):
    if (pid,n)==('C2T1P2',32):
        return [line.replace('WHO',a) for a in ('W H O','W. H. O.','W H O')]
    if (pid,n)==('C2T3P2',2):
        return [line,line.replace('kilometres','kilometers')]
    if (pid,n)==('C4T3P2',50):
        assert 'seven forty-nine' in line and 'point' not in line
        return [line,line.replace('a.m.','A M')]
    if (pid,n)==('C3T4P1',20):
        return [line.replace('Los Angelenos',a) for a in ('Los Angelenos','Los An-juh-lee-nos','Los Angelinos')]
    assert (pid,n)==('C4T3P2',29)
    return [line.replace('Whin Sill',a) for a in ('Win Sill','Whin Sill')]

def trial(pid,n):
    key=f'{pid}-{n}'
    needle,old=TARGETS[pid,n]
    src=json.loads((B.parent/'原稿'/f'{pid}.json').read_text())
    rows=json.loads((B/'备选'/f'{pid}.json').read_text())
    assert sum(src['paragraphs'],[])==[r['en'] for r in rows]
    r=select(pid,rows)[n-1]
    assert r['n']==n and needle in r['en']
    expected=spell(r['en'])
    saved=0
    for i,cue in enumerate(cues(pid,n,expected)):
        seed=int(hashlib.sha256(f'diction-1/{key}/{i}/{cue}'.encode()).hexdigest()[:7],16)
        x=v.record(cue,key,seed,pad_short=False)
        rate=len(expected.split())*v.HZ/len(x)
        if not 1.1<rate<3.9 or not np.isfinite(x).all() or v.breath_check(x,v.HZ):continue
        f=Path('auditions')/pid/f'{n:03}-{i}.flac'
        f.parent.mkdir(parents=True,exist_ok=True)
        v.cache_take(f,x)
        take,hz=v.sf.read(f,dtype='float32')
        assert hz==v.HZ and not v.breath_check(take,hz)
        asr=v.hear(take)
        edits=v.diff(expected,asr)
        print(key,i,asr,edits,flush=True)
        data=dict(k=key,n=n,p=r['p'],text=r['en'],read=expected,asr=asr,diff=edits,
                  clips=[dict(cue=cue,seed=seed,wps=rate,asr=asr)],gap=0,
                  speaker=v.SPEAKER,profile=v.IDENTITY,sha=v.sha(f),previous=old)
        f.with_suffix('.json').write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
        saved+=1
        if not edits or (pid=='C2T1P2' and sorted(edits)==[['behavioural','behavioral'],['favour','favor']]):break
    assert saved,key

if __name__=='__main__':
    import traceback
    bad=[]
    for pair in TARGETS:
        try:trial(*pair)
        except Exception:
            traceback.print_exc()
            bad.append(pair)
    if bad:raise SystemExit(bad)
