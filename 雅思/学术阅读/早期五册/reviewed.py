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
