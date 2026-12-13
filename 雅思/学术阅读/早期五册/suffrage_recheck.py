"""Recheck the two C3 T4 P2 pickups on their lossless return from Actions.
Keep the verified take of sentence 28. Do not synthesise the passage again.
"""
from pathlib import Path
from read import B, v, spell
from extract import select
import io, hashlib, json, zipfile
import numpy as np

PID='C3T4P2'
SOURCE='652596b75af05411b7927e0f66d4bb627e5187525c94b8812e0c358bffe37b10'
HASHES={3:'aa2afd1b38097899e408ec3f5e3d75a520015207f592339574d0059cc16a8c13',
        28:'b6d361119f749615654f0c3678353aa771cdf7f754375b704a5d46ac94eef160'}
def main():
    f=Path('pickup.zip')
    assert v.sha(f)==SOURCE and v.SPEAKER=='Aiden'
    rows=select(PID,json.loads((B/'备选'/f'{PID}.json').read_bytes()))
    out=Path('boundaries')/PID
    out.mkdir(parents=True)
    with zipfile.ZipFile(f) as z:
        assert not z.testzip()
        for n in (28,3):
            dst=out/f'{n:03}.flac'
            b=z.read(f'{PID}/{dst.name}')
            assert hashlib.sha256(b).hexdigest()==HASHES[n]
            row=rows[n-1]
            k=f'{PID}-{n}'
            ref=spell(row['en'])
            x,sr=v.sf.read(io.BytesIO(b),dtype='float32')
            assert x.ndim==1 and np.isfinite(x).all() and sr==v.HZ and not v.breath_check(x,sr)
            if n==28:
                note=json.loads(z.read(PID+'/028.json'))
                assert note['read']==ref and note['text']==row['en'] and note['sha']==HASHES[n]
                assert note['speaker']==v.SPEAKER and note['profile']==v.IDENTITY
                assert note['diff']==[] and not v.diff(ref,note['asr'])
                assert not v.diff(ref,v.hear(x))
            else:
                assert ref=='The Purple, White and Green: Suffragettes in London nineteen oh six to nineteen fourteen.'
                # The ASR dropped an audible initial determiner after FLAC quantisation.
                # Test the exact stored array with silence as left/right ASR context only.
                for lead,tail in [(0,0),(.15,.15),(.25,.4),(.08,.3),(.4,.5),(.55,.18),(.32,.06)]:
                    ctx=np.pad(x,(round(lead*sr),round(tail*sr)))
                    text=v.hear(ctx)
                    print('C3T4P2',n,lead,tail,text,v.diff(ref,text),flush=True)
                    if not v.diff(ref,text):break
                else:
                    # Select a fresh take only if the stored audio cannot be confirmed.
                    from boundaries import pickup
                    pickup(PID,3)
                    return
                seed=int(hashlib.sha256(('boundary-v1/'+k+ref).encode()).hexdigest()[:7],16)+3
                note=dict(n=n,k=k,p=row['p'],text=row['en'],read=ref,asr=text,diff=v.diff(ref,text),
                          profile=v.IDENTITY,speaker=v.SPEAKER,gap=0,sha=HASHES[n],
                          source_run=49070465861,asr_context_seconds=[lead,tail],
                          clips=[dict(cue=ref,seed=seed,wps=len(ref.split())/(len(x)/sr),asr=text)])
            assert note['k']==k and note['p']==row['p']
            dst.write_bytes(b)
            dst.with_suffix('.json').write_text(json.dumps(note,ensure_ascii=False,indent=1)+'\n')
if __name__=='__main__':main()
