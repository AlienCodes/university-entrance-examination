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
                if k in ('C4T1P1-17','C4T1P1-39','C4T1P1-40','C1T3P1-23','C1T1P2-20','C4T4P2-2','C2T4P1-7','C2T4P1-20','C2T4P3-10','C2T4P3-19'):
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

def clean_work_pauses(root):
    """Keep all word onsets and timing. The two breaks in #7 need separate cuts."""
    import numpy as np
    import soundfile as sf
    from read import v,spell
    edits={
        7:('66819e8b7e9e5d56855de7d3e2f75660b1b5f939c525762f5c0a8c190a7f06ab',[(478,730),(4312,4600)]),
        10:('deafe283dd081e15fc102119b3d23b896c13b0b7c20f9389608c07e4f31e5943',[(1525,1790)]),
        18:('087ce385da62541b47be1f93a2d864e09cc5d451acc399eb16747aa1fac88051',[(2833,3110)]),
        25:('b950e0b8ae3291dba1159b581d061d3462794685067907e86b598698408295a5',[(9470,10342)])}
    for n,(old,breaks) in edits.items():
        f=root/'C1T3P3'/f'{n:03}.flac'
        j=f.with_suffix('.json')
        m=json.loads(j.read_bytes())
        assert old==m['sha']==sha(f) and m['k']==f'C1T3P3-{n}'
        assert m['read']==spell(m['text']) and m['speaker']==v.SPEAKER=='Aiden' and m['profile']==v.IDENTITY
        x,h=sf.read(f)
        assert h==48000 and x.ndim==1
        y=x.copy()
        r=240
        ramp=np.sin(np.linspace(0,np.pi/2,r))**2
        for lo,hi in breaks:
            a,b=lo*48,hi*48
            assert np.max(abs(x[a-r:b+r]))<.032
            y[a-r:a]*=ramp[::-1]
            y[a:b]=0
            y[b:b+r]*=ramp
        sf.write(f,y,h,subtype='PCM_24')
        z,fs=sf.read(f)
        assert fs==h and len(z)==len(x) and not v.breath_check(z,fs)
        last=0
        for lo,hi in breaks:
            assert np.array_equal(z[last:lo*48-r],x[last:lo*48-r]) and not np.any(z[lo*48:hi*48])
            last=hi*48+r
        assert np.array_equal(z[last:],x[last:])
        heard=v.hear(z)
        diff=v.diff(m['read'],heard)
        print('Checked audio',n,sha(f),heard,diff,flush=True)
        if n in (7,18):assert not diff
        if n==10:assert diff in ([],[['schor','shore']])
        if n==25:assert diff in ([],[['lotte bailyn','lata balin']],[['lotte bailyn','latte balin']])
        m.update(sha=sha(f),asr=heard,diff=diff,pause_edit=dict(source=old,intervals_ms=breaks,edge_samples=r))
        j.write_text(json.dumps(m,ensure_ascii=False,indent=1)+chr(10))

def clean_education_and_tourism(pid,root):
    """Only attenuate auditioned noises outside the spoken words. Never change timing or word boundaries."""
    from read import spell,v
    import numpy as np
    import soundfile as sf
    # Intervals in milliseconds, measured in the separate 48 kHz lossless takes.
    targets={
        # Auditioned in the decoded 4K file after Project and medicine. Keep /t/ and /n/.
        'C2T4P3':{
            8:('1e918b6d38b83a6ae44cd923c85d08350e850720d524e5b32a15f8cfddc58209',[(2135,2360),(5835,6014)])},
        # Two isolated inhalations before "that this one" and "says Dapena".
        # At 6.640 s and 11.336 s the next consonant starts. Preserve both.
        'C4T4P1':{
            31:('d522c3a44b1868711c6629568ceefdbb50239178f3aed3904b902cda11f8c664',[(6415,6633),(11083,11328)])},
        'C3T4P3':{
            1:('ae28b449619d9c387c17e966e7f237cc79c8bbcde0966521ba73ef43237334ae',[(0,280)]),
            3:('028228928413535ec631c56166bcbd004f09cd50b9f71d0b1a93cba14bdebca0',[(11266,11478)])},
        'C5T3P1':{
            2:('a2e6cd726c7c28fd008731408a83107d978e65689fd318108f673a3f2f10ba5b',[(2420,2700)]),
            5:('9e02741e80ec0563b28b18d85493fb12cad472b20acdf491ff6f85d4b6afd4bd',[(5095,5250)])},
        'C5T4P1':{
            15:('c70190f92476a11fa3998f2c9b10b3b5969aa38a2ca29ebede43a6ccb3bef48e',[(4570,4845)]),
            28:('4db5f813f02dd5596244bc56d8336cf48d87877fb0e485d4bb34d8fe0a3930a0',[(512,737)]),
            40:('c38b86144e2348dc96aa4f1486c37aca9037de2a83cb01cb58cb6ba3f0d23ab9',[(638,900),(7050,7348)])}}
    edge=240
    for n,(digest,ranges) in targets[pid].items():
        f=root/pid/f'{n:03}.flac'
        j=f.with_suffix('.json')
        m=json.loads(j.read_bytes())
        assert m['k']==f'{pid}-{n}' and sha(f)==m['sha']==digest
        assert m['read']==spell(m['text']) and m['speaker']==v.SPEAKER=='Aiden'
        x,h=sf.read(f)
        assert h==48000 and x.ndim==1
        y=x.copy()
        ramp=np.sin(np.linspace(0,np.pi/2,edge))**2
        keep=np.ones(len(x),dtype=bool)
        for a,b in ranges:
            a,b=a*48,b*48
            if a==0:
                # An isolated false start, separated from There by 145 ms of silence.
                assert (pid,n,b)==('C3T4P3',1,280*48)
                assert np.max(np.abs(x[180*48:310*48]))<.001 and np.max(np.abs(x[380*48:410*48]))>.1
            elif (pid,n)==('C2T4P3',8):
                assert edge<a<b<len(x)-edge and (a//48,b//48) in ((2135,2360),(5835,6014))
                # Both isolated noises are louder than a typical breath detector's threshold.
                assert max(abs(x[a:b])) < .85*max(abs(x[a-180*48:a]))
                assert max(abs(x[a:b])) < .85*max(abs(x[b:b+180*48]))
                assert np.sqrt(np.mean(x[a:b]**2)) < .4*max(abs(x))
                y[a-edge:a]*=ramp[::-1]
            else:
                assert edge<a<b<len(x)-edge and np.max(np.abs(x[a-edge:b+edge]))<.04
                y[a-edge:a]*=ramp[::-1]
            y[a:b]=0
            y[b:b+edge]*=ramp
            keep[max(0,a-edge):b+edge]=False
        sf.write(f,y,h,subtype='PCM_24')
        z,fs=sf.read(f)
        assert fs==h and len(z)==len(x) and np.array_equal(z[keep],x[keep])
        assert all(not np.any(z[a*48:b*48]) for a,b in ranges)
        assert not v.breath_check(z,fs)
        heard=v.hear(z)
        diff=v.diff(m['read'],heard)
        assert not diff or diff==m['diff'],(n,heard,diff)
        m.update(sha=sha(f),asr=heard,diff=diff,pause_edit=dict(source=digest,ranges_ms=ranges,edge_samples=edge))
        j.write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n')
        print('Verified quiet pauses',m['k'],m['sha'],heard,flush=True)

def shorten_genome_pauses(root):
    """Cut only silent interiors heard in the long question and the old dash after many."""
    import soundfile as sf
    import numpy as np
    from read import v,spell
    for n,old,lo,hi in [
        (29,'181850cb36d25071dad1941f8215d995ae45baea1fa3238481adb9f553071f02',12240,12700),
        (33,'dd5f1aab3d9127dbae5ab429bb564e3e4a72e2cccf9e09434070ac88d3706f31',835,1155)]:
        f=root/'C2T4P3'/f'{n:03}.flac'
        j=f.with_suffix('.json')
        m=json.loads(j.read_bytes())
        assert m['sha']==old==sha(f) and m['k']==f'C2T4P3-{n}'
        assert m['read']==spell(m['text']) and m['profile']==v.IDENTITY
        x,h=sf.read(f)
        a,b=lo*48,hi*48
        assert h==48000 and x.ndim==1 and np.max(abs(x[a-240:b+240]))<.001
        y=np.concatenate((x[:a],x[b:]))
        sf.write(f,y,h,subtype='PCM_24')
        z,fs=sf.read(f)
        assert fs==h and np.array_equal(y,z) and not v.breath_check(z,fs)
        heard=v.hear(z.astype('float32'))
        assert not v.diff(m['read'],heard),(n,heard)
        m.update(sha=sha(f),asr=heard,diff=[],pause_edit=dict(source=old,removed_samples=[a,b]))
        j.write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n')
        print('Shortened silence',n,m['sha'],heard,flush=True)

def join_language_understanding(root):
    """C5T2P2 sentence 16 has a spurious gap inside the noun phrase."""
    from read import spell,v
    import soundfile as sf
    import numpy as np
    path=root/'C5T2P2'/'016.flac'
    meta=path.with_suffix('.json')
    m=json.loads(meta.read_bytes())
    digest='69d4d3458cc338f584b7685d7262d90de0905d40e065a5b69b567f326050a0e4'
    assert sha(path)==m['sha']==digest and m['k']=='C5T2P2-16'
    assert m['speaker']==v.SPEAKER=='Aiden' and m['profile']==v.IDENTITY
    assert 'language understanding and reasoning' in m['text'] and m['read']==spell(m['text'])
    x,h=sf.read(path)
    a,b=10200*48,10520*48
    assert x.ndim==1 and h==48000 and not np.any(x[a-240:b+240])
    y=np.concatenate((x[:a],x[b:]))
    sf.write(path,y,h,subtype='PCM_24')
    z,fs=sf.read(path)
    assert fs==h and np.array_equal(z,y) and not v.breath_check(z,fs)
    heard=v.hear(z.astype('float32'))
    diff=v.diff(m['read'],heard)
    import re
    # ASR punctuation is inferred. Check the adjacent words and independently verify the gap in PCM.
    assert re.search(r'\blanguage,?\s+understanding\b',heard.lower()) and all(e in [['graeme','graham'],['humour','humor']] for e in diff), (heard,diff)
    m.update(sha=sha(path),asr=heard,diff=diff,pause_edit=dict(source=digest,removed_samples=[a,b]))
    meta.write_text(json.dumps(m,ensure_ascii=False,indent=1)+chr(10))
    print('Verified continuous phrase',m['sha'],heard,flush=True)

def align_dog_gesture(root):
    """Keep speech intact and move a phrase boundary from tail-wagging to before the example."""
    import soundfile as sf
    import numpy as np
    from read import v,spell
    path=root/'C4T2P3'/'017.flac'
    meta=path.with_suffix('.json')
    m=json.loads(meta.read_bytes())
    before='efc5b8cf0901e8de15e7799deefbe69f71c8772a2a7f269c062fa80970cf9682'
    assert m['sha']==sha(path)==before and m['k']=='C4T2P3-17'
    assert 'signs-tail-wagging' in m['text'] and spell(m['text'])==m['read']
    x,h=sf.read(path)
    assert h==48000 and x.ndim==1
    # Choose a zero crossing after the final s, before the t release.
    a,b=2870*48,2877*48
    insert=a+int(np.argmin(abs(x[a:b])+abs(x[a-1:b-1])))
    assert max(abs(x[insert-1:insert+1]))<.002
    start,stop=3270*48,3600*48
    assert not np.any(x[start:stop])
    pad=180*48
    y=np.concatenate((x[:insert],np.zeros(pad),x[insert:start],x[stop:]))
    sf.write(path,y,h,subtype='PCM_24')
    z,fs=sf.read(path)
    assert fs==h and np.array_equal(z,y) and np.array_equal(x[x!=0],z[z!=0])
    assert not v.breath_check(z,h)
    heard=v.hear(z.astype('float32'))
    diff=v.diff(m['read'],heard)
    assert all(pair==['behaviour','behavior'] for pair in diff),(heard,diff)
    m.update(sha=sha(path),asr=heard,diff=diff,pause_edit=dict(source=before,removed_samples=[start,stop],inserted=[insert,pad]))
    meta.write_text(json.dumps(m,ensure_ascii=False,indent=1)+chr(10))
    print('Verified continuous phrase',m['sha'],heard,flush=True)

def install_environment(root):
    """Approved Sections C, D and F takes, stored as individual FLAC files with the source hashes."""
    from read import v,spell
    from precision import OLD
    from extract import select
    pid='C3T2P2'
    folder=B/'交付'/'环境管理补录回读'
    index=json.loads((folder/'待听.json').read_bytes())
    assert index['run']==49118580436
    text=select(pid,json.loads((B/'备选'/(pid+'.json')).read_bytes()))
    takes={"C3T2P2-48":"2ccd7f234260b21082a49788eebf9ff8598d0831ddf72174c3ef2e40ff18cfb9","C3T2P2-51":"0d7564cf0d65059cac32e7c864627ccfc558f305592dac15bbd5013a15e25dc7","C3T2P2-52":"aed914996315d3fd409b66c1aa53c6ae8d5af322ff94d8678593688ff2a7496a"}
    extra=json.loads((folder/'CD复听.json').read_bytes())
    assert extra['run']==49122633423
    takes.update({"C3T2P2-15":"d0356c03a14366c5be5aed213b27bd56d6f93d1ae53d0b41e1a1ee1312dadf58","C3T2P2-36":"7bad503ee25d2fafbb39e7656b77ee72bab6681fab5da97e024a6f2e1f1fc6e4"})
    index['records'].update(extra['records'])
    for n in (15,36,48,51,52):
        k=pid+'-'+str(n)
        stem=f'{n:03}'
        dst=root/pid/(stem+'.flac')
        j=dst.with_suffix('.json')
        prev=json.loads(j.read_bytes())
        original=folder/dst.name
        m=index['records'][pid+'/'+stem+'-0']['meta']
        assert m['previous']==prev['sha']==sha(dst)==OLD[k]
        assert m['k']==prev['k']==k and m['n']==prev['n']==n and m['p']==prev['p']==text[n-1]['p']
        assert m['text']==text[n-1]['en'] and m['read']==spell(m['text'])
        assert m['speaker']==prev['speaker']==v.SPEAKER=='Aiden' and m['profile']==prev['profile']==v.IDENTITY
        expected=[['subsidised','subsidized']] if n==36 else []
        assert m['diff']==v.diff(m['read'],m['asr'])==expected
        assert m['sha']==sha(original)==takes[k]
        dst.write_bytes(original.read_bytes())
        j.write_text(json.dumps(m,ensure_ascii=False,indent=1)+chr(10))
    # Short intake after "land". The signed original stays available for comparison.
    _clean_gaps(root,pid,{52:(takes['C3T2P2-52'],5255,5496)})
