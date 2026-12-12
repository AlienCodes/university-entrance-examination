"""Only the five listened-to takes from artifact 16634344074, run 49015243536."""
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
