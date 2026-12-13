"""Use only checksum-bound audition files after listening. No default first-take selection."""
import json, hashlib, io, subprocess, zipfile
from lesson5 import B,sha,save
from extract import select

def index():
    info=json.loads((B/'交付'/'末三篇补录复听.json').read_bytes())
    assert info['run']==49132625528
    more=json.loads((B/'空气污染校订.json').read_bytes())
    assert more['run']==49137192987 and set(more['records'])=={'C3T4P1/034-0'}
    assert not set(info['records']) & set(more['records'])
    return {**info['records'],**more['records']}

def fetch(pids):
    paths=[]
    for key,a in index().items():
        pid,number=key.split('/')
        if pid not in pids:continue
        path=B/'已核单句'/('49137192987' if key=='C3T4P1/034-0' else '49132625528')/(key+'.flac')
        if not path.exists():
            blob=subprocess.check_output(['gh','api',f"repos/AlienCodes/university-entrance-examination/actions/artifacts/{a['artifact']}/zip"])
            assert len(blob)==a['bytes'] and hashlib.sha256(blob).hexdigest()==a['digest']
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                assert json.loads(z.read(key+'.json'))==a['meta']
                data=z.read(key+'.flac')
                assert hashlib.sha256(data).hexdigest()==a['meta']['sha']
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
        assert sha(path)==a['meta']['sha']
        paths.append(path)
    return paths

def install(pid,root):
    from read import spell,v
    src=json.loads((B/'备选'/(pid+'.json')).read_bytes())
    rows=select(pid,src)
    applied=set()
    for key,a in index().items():
        if not key.startswith(pid+'/'):continue
        m=a['meta']
        n=m['n']
        assert n not in applied and key.startswith(f'{pid}/{n:03}-')
        path=B/'已核单句'/('49137192987' if key=='C3T4P1/034-0' else '49132625528')/(key+'.flac')
        dst=root/pid/f'{n:03}.flac'
        old=json.loads(dst.with_suffix('.json').read_bytes())
        assert sha(dst)==old['sha']==m['previous'] and sha(path)==m['sha']!=old['sha']
        assert m['k']==old['k']==f'{pid}-{n}' and m['p']==old['p']==rows[n-1]['p']
        assert m['speaker']==old['speaker']==v.SPEAKER=='Aiden' and m['profile']==old['profile']==v.IDENTITY
        assert old['text']==src[n-1]['en'] and old['read']==spell(old['text'])
        assert m['text']==rows[n-1]['en'] and m['read']==spell(m['text'])
        assert m['diff']==v.diff(m['read'],m['asr'])==a['heard_diff']
        dst.write_bytes(path.read_bytes())
        save(m,dst.with_suffix('.json'))
        applied.add(n)
    assert applied=={'C3T4P1':{2,13,34},'C1T3P2':{34},'C1T1P3':{7}}[pid]
