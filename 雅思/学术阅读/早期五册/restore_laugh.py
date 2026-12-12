"""Recover the two reviewed takes without synthesising or editing any sound.

Run with the original pair of artifact ZIPs in the given directory. The second
mode independently verifies the reviewed archive against the recorded hashes.
"""
import hashlib, io, json, sys, zipfile
from pathlib import Path

PID = 'C5T2P2'
RUN = 49012851847
PROFILE = '296054ef9e80398b81d00abff6dd2a297c3c34ff45f45f671675a2bb80533b3a'
TAKES = {
    8: (16633865628, 'd599956feb45fc390f2a794d3353f83b26bbbb6f8893b257bd23231badbccc3d',
        '631c2db21c5db457771095027b92e0bf00f41740bac5006f0e11631012b3cefa', 20507),
    14: (16632809488, '3d6e991269812751292693fcd7b9680e4a2951cf9acb9b9086f466e5a295011e',
         'ec6cb63cb6ee9f179f8f4cdcd7eb7effd4d63f864455e2ad5e00c416425f92e9',491255)
}
ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / '已核单句' / f'{RUN}-{PID}.zip'

def sha(x):
    return hashlib.sha256(x).hexdigest()

def restore(cache):
    from read import v, spell
    from boundaries import accepted
    assert v.IDENTITY == PROFILE and v.SPEAKER == 'Aiden'
    rows = json.loads((ROOT / '备选' / f'{PID}.json').read_text())
    files = {}
    for n,(aid,digest,voicehash,frames) in TAKES.items():
        src = (cache / f'{aid}.zip').read_bytes()
        assert sha(src) == digest
        key = f'{PID}/{n:03}'
        with zipfile.ZipFile(io.BytesIO(src)) as z:
            assert z.testzip() is None
            audio = z.read('laugh-00.flac' if n==8 else key+'.flac')
            if n==14:
                meta = z.read(key+'.json')
        x, hz = v.sf.read(io.BytesIO(audio), dtype='float32')
        assert sha(audio) == voicehash and hz==48000 and len(x)==frames and not v.breath_check(x,hz)
        row = rows[n-1]
        raw = row['en']
        read = spell(raw)
        asr = v.hear(x)
        diff = v.diff(read,asr)
        assert accepted(PID,n,diff)
        if n==8:
            assert raw==read=='Hah!' and asr=='Ha.'
            # Same cue as trial 0. No guessed offsets. Audio is already cut.
            seed = int(sha(b'interjection-v2/The outside! Ha!')[:7],16)
            note = dict(n=n,k=f'{PID}-{n}',p=row['p'],text=raw,read=read,asr=asr,diff=diff,gap=0,
                clips=[dict(cue='Ha!',context='The outside! ',seed=seed,wps=hz/frames,asr=asr)],
                profile=v.IDENTITY,speaker=v.SPEAKER,sha=voicehash,
                recovery=dict(run=RUN,job=150756025694,artifact=aid,digest=digest,
                              reason='NumPy cut offset was not serialisable. Rechecked the saved clip, offset unknown.'))
            meta = (json.dumps(note,ensure_ascii=False,indent=1)+'\n').encode()
        note = json.loads(meta)
        assert (note['text'],note['read'],note['asr'],note['diff']) == (raw,read,asr,diff)
        files[key+'.flac'] = audio
        files[key+'.json'] = meta
    ARCHIVE.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(ARCHIVE, 'w') as z:
        for name,data in files.items():
            z.writestr(zipfile.ZipInfo(name), data)
    print(sha(ARCHIVE.read_bytes()))

def verify(dest):
    rows = json.loads((ROOT / '备选' / f'{PID}.json').read_text())
    with zipfile.ZipFile(ARCHIVE) as z:
        assert z.testzip() is None
        assert sorted(z.namelist())==[f'{PID}/{n:03}.{ext}' for n in TAKES for ext in ('flac','json')]
        for n,(_,_,voicehash,frames) in TAKES.items():
            key = f'{PID}/{n:03}'
            audio = z.read(key+'.flac')
            assert sha(audio)==voicehash and audio[:4]==b'fLaC'
            assert (int.from_bytes(audio[18:26],'big')&((1<<36)-1))==frames
            note = json.loads(z.read(key+'.json'))
            assert note['n']==n and note['sha']==voicehash and note['k']==f'{PID}-{n}'
            assert note['speaker']=='Aiden' and note['profile']==PROFILE
            assert note['text']==note['read']==rows[n-1]['en'] and note['p']==rows[n-1]['p']
            if n==8:
                assert note['diff']==[['hah','ha']] and note['asr']=='Ha.' and note['text']=='Hah!'
            else:
                assert note['diff']==[] and note['asr']==note['text'].replace('joke-telling','joke telling')
        z.extractall(dest)

if __name__=='__main__':
    if sys.argv[1]=='restore':restore(Path(sys.argv[2]))
    elif sys.argv[1]=='verify':verify(Path(sys.argv[2]))
    else:raise ValueError('use restore or verify')
