"""Listened-to takes, each bound to its original recording and audit report."""
import hashlib,json,zipfile
from lesson5 import B,sha
PACK_SHA='b3df225cf02e1c31ac7aef9ea28209c8058a11730c64acda0938552e50d22bd9'

def install(pid,root):
    from diction import TARGETS,spell,v
    if not any(p==pid for p,n in TARGETS):
        return
    pack=B/'已核单句'/'49015243536-五句.zip'
    assert sha(pack)==PACK_SHA
    changed=[]
    with zipfile.ZipFile(pack) as z:
        for (p,n),(needle,digest) in TARGETS.items():
            if p!=pid:
                continue
            key=f'{p}/{n:03}'
            path=root/(key+'.flac')
            old=json.loads(path.with_suffix('.json').read_bytes())
            data=z.read(key+'.flac')
            meta=z.read(key+'.json')
            m=json.loads(meta)
            assert m['previous']==old['sha']==sha(path)==digest
            assert m['sha']==hashlib.sha256(data).hexdigest()!=digest
            assert m['text']==old['text'] and needle in m['text']
            assert m['n']==old['n']==n and m['k']==old['k']==f'{pid}-{n}'
            assert m['p']==old['p'] and m['read']==spell(m['text'])
            assert m['speaker']==old['speaker']==v.SPEAKER=='Aiden'
            assert m['profile']==old['profile']==v.IDENTITY
            assert len(m['clips'])==1 and v.diff(m['read'],m['asr'])==m['diff']
            changed.append((path,data,meta))
    for path,data,meta in changed:
        path.write_bytes(data)
        path.with_suffix('.json').write_bytes(meta)
        print('Verified diction replacement',path)
def install_reviewed(pid,root):
    """Apply only listened-to files on top of the exact takes they replace."""
    from precision import OLD,spell,v
    used=set()
    for index in sorted((B/'已核单句').glob('精听取用-*.json')):
        config=json.loads(index.read_bytes())
        entries={k:r for k,r in config['rows'].items() if k.split('-')[0]==pid}
        if not entries:continue
        assert not used.intersection(entries)
        pack=index.with_suffix('.zip')
        assert sha(pack)==config['sha256']
        staged=[]
        with zipfile.ZipFile(pack) as z:
            for k,r in entries.items():
                n=int(k.split('-')[1])
                key=f'{pid}/{n:03}'
                path=root/(key+'.flac')
                m0=json.loads(path.with_suffix('.json').read_bytes())
                data=z.read(key+'.flac')
                meta=z.read(key+'.json')
                m=json.loads(meta)
                assert sha(path)==m0['sha']==m['previous']==OLD[k]
                assert m['sha']==r['sha']==hashlib.sha256(data).hexdigest()!=OLD[k]
                assert m['k']==m0['k']==k and m0['n']==m['n']==n
                if k=='C1T1P2-20':
                    # The paragraph break in the federation name has been removed.
                    from extract import select
                    raw=json.loads((B/'备选'/f'{pid}.json').read_bytes())
                    assert m0['p']==raw[n-1]['p']==6
                    assert m['p']==select(pid,raw)[n-1]['p']==5
                else:
                    assert m['p']==m0['p']
                if k in ('C1T3P1-23','C1T1P2-20','C4T4P2-2','C2T4P1-7','C2T4P1-20'):
                    from extract import select
                    src=json.loads((B/'备选'/f'{pid}.json').read_bytes())
                    assert m0['text']==src[n-1]['en'] and m0['read']==spell(m0['text'])
                    assert m['text']==select(pid,src)[n-1]['en'] and m['read']==spell(m['text'])
                else:
                    assert m['text']==m0['text'] and spell(m['text'])==m0['read']==m['read']
                assert m['speaker']==m0['speaker']==v.SPEAKER=='Aiden'
                assert m['profile']==m0['profile']==v.IDENTITY
                assert len(m['clips'])==1 and v.diff(m['read'],m['asr'])==m['diff']
                assert r['note'] and r['chosen'].startswith(f'{key}-')
                staged.append((path,data,meta))
                used.add(k)
        for path,data,meta in staged:
            path.write_bytes(data)
            path.with_suffix('.json').write_bytes(meta)
            print('Reviewed replacement',path,sha(path))

def clean_whale_pauses(root):
    _clean_gaps(root,'C4T1P2',{
        8:('0b24dfeedd83dba1953031567595353271836114975e2ce356b425ce1940e33d',7100,7275),
        15:('759431dca9bc02291ec36915f250e0c861fd1bb5e0f7e4932d999e17c55e5efe',6100,6230),
    })

def clean_picture_pauses(root):
    # After "experiences" and between "then" and "I think", respectively.
    _clean_gaps(root,'C2T4P2',{
        22:('e13f5582500b5b17c02272401d4ca23de2b7265a8d0ea064a8c071824a9974d7',7310,7595),
        29:('0a7bd677c48ac08eb5b7969aa81c60e6dd39da436327e82f9042d42684b850a5',5734,6205),
    })

def clean_spoken_restart(root):
    # This take starts /st/ twice. Keep the end of "been" and all of the full "studied".
    _clean_gaps(root,'C1T3P1',{
        5:('33048cefa04a5927b8e043d44b900a4f2129801354e2319747b8d3bdb0b4422d',8655,9150),
    })

def _clean_gaps(root,pid,edits):
    'Gate only auditioned pauses, preserving all speech outside their edges.'
    import numpy as np
    import soundfile as sf
    from read import v,spell
    for n,(old,lo,hi) in edits.items():
        f=root/pid/f'{n:03}.flac'
        j=f.with_suffix('.json')
        m=json.loads(j.read_bytes())
        assert m['sha']==old==sha(f) and m['k']==f'{pid}-{n}'
        assert m['read']==spell(m['text']) and m['speaker']==v.SPEAKER=='Aiden'
        x,h=sf.read(f)
        assert h==48000 and x.ndim==1
        a,b,r=lo*48,hi*48,240
        if (pid,n)==('C1T3P1',5):
            # Guard the two brief consonants and the following silent interval.
            assert (lo,hi)==(8655,9150)
            assert np.max(abs(x[a-r:8700*48]))<.18
            assert np.max(abs(x[8700*48:8800*48]))<.085
            assert np.max(abs(x[8800*48:b+r]))<.002
        else:
            assert np.max(abs(x[a-r:b+r]))<.055
        y=x.copy()
        ramp=np.sin(np.linspace(0,np.pi/2,r))**2
        y[a-r:a]*=ramp[::-1]
        y[a:b]=0
        y[b:b+r]*=ramp
        sf.write(f,y,h,subtype='PCM_24')
        z,fs=sf.read(f)
        assert fs==h and len(z)==len(x) and not np.any(z[a:b])
        assert np.array_equal(z[:a-r],x[:a-r]) and np.array_equal(z[b+r:],x[b+r:])
        assert not v.breath_check(z,fs)
        heard=v.hear(z)
        diff=v.diff(m['read'],heard)
        assert not diff, (n,heard,diff)
        m.update(sha=sha(f),asr=heard,diff=diff,pause_edit=dict(source=old,samples=[a,b],edge_samples=r))
        j.write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n')
        print('Checked pause',n,m['sha'],heard,flush=True)

def space_substitution_frame(root):
    """Give the printed blank in “I ___ see a car” its own beat, then close the example."""
    from read import spell, v
    import numpy as np
    import soundfile as sf
    f=root/'C4T3P3'/'030.flac'
    j=f.with_suffix('.json')
    m=json.loads(j.read_bytes())
    old=sha(f)
    assert old==m['sha']=='7f8a5aa4a01b44cbb0b8682a5caf40c420119f6752f1a33c16b134acab69dfde'
    assert m['k']=='C4T3P3-30' and 'I ___ see a car' in m['text'] and m['read']==spell(m['text'])
    assert m['speaker']==v.SPEAKER=='Aiden' and m['profile']==v.IDENTITY
    x,h=sf.read(f)
    assert h==48000 and x.ndim==1
    edits=[(10691,240,3),(9504,515,16)]
    y=x
    for t,dt,r in edits:
        a,b=t*48,r*48
        parts=y.copy()
        fade=np.sin(np.linspace(0,np.pi/2,b))**2
        parts[a-b:a]*=fade[::-1]
        parts[a:a+b]*=fade
        y=np.concatenate((parts[:a],np.zeros(dt*48),parts[a:]))
    sf.write(f,y,h,subtype='PCM_24')
    z,fs=sf.read(f)
    assert fs==h and len(z)==len(x)+755*48 and not v.breath_check(z,fs)
    last=offset=0
    for t,dt,r in reversed(edits):
        a,b=t*48,r*48
        assert np.array_equal(z[last+offset:a-b+offset],x[last:a-b])
        assert not np.any(z[a+offset:a+offset+dt*48])
        last=a+b
        offset+=dt*48
    assert np.array_equal(z[last+offset:],x[last:])
    heard=v.hear(z)
    diff=v.diff(m['read'],heard)
    assert diff in ([],[['no','know']]),(heard,diff)
    m.update(sha=sha(f),asr=heard,diff=diff,pause_edit=dict(source=old,insert_ms=edits))
    j.write_text(json.dumps(m,ensure_ascii=False,indent=1)+chr(10))
    print('Audited example pauses',m['sha'],heard,flush=True)

def remove_observer_tail(root):
    """C4T3P3-25 has a detached burst after a quarter-second of digital silence."""
    from read import spell,v
    import numpy as np
    import soundfile as sf
    f=root/'C4T3P3'/'025.flac'
    j=f.with_suffix('.json')
    m=json.loads(j.read_bytes())
    old=sha(f)
    assert old==m['sha']=='72385698cd9206c13df09ecf6671672364c4d6bdf6237ebe3247b40413d51f2a'
    assert m['k']=='C4T3P3-25' and m['text'].endswith('by an observer.') and m['read']==spell(m['text'])
    assert m['speaker']==v.SPEAKER=='Aiden' and m['profile']==v.IDENTITY
    x,h=sf.read(f)
    assert h==48000 and x.shape==(671613,)
    cut=13550*48
    assert not np.any(x[13430*48:13670*48]) and np.max(abs(x[13740*48:]))>.3
    y=x.copy()
    y[cut:]=0
    sf.write(f,y,h,subtype='PCM_24')
    z,fs=sf.read(f)
    assert fs==h and len(z)==len(x) and not np.any(z[cut:]) and np.array_equal(z[:cut],x[:cut])
    assert not v.breath_check(z,fs)
    heard=v.hear(z)
    diff=v.diff(m['read'],heard)
    assert not diff,(heard,diff)
    m.update(sha=sha(f),asr=heard,diff=diff,pause_edit=dict(source=old,samples=[cut,len(z)],edge_samples=0))
    j.write_text(json.dumps(m,ensure_ascii=False,indent=1)+chr(10))
    print('Verified observer ending',m['sha'],heard,flush=True)
