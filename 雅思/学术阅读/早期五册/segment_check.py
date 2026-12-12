"""Inspect an upstream audio part in memory. Never accept a whole film here."""
from read import B,select,v,spell,np
from pathlib import Path
import hashlib,sys,json,io,zipfile
def scan(raw,key,digest):
    assert 'sha256:'+hashlib.sha256(raw).hexdigest()==digest
    prefix,pid,index=key.split('-')
    assert prefix=='reading' and index in ('0','1','2')
    rows=select(pid,json.loads((B/'备选'/f'{pid}.json').read_text()))
    if pid=='C5T4P2':rows=rows[:37]
    targets={r['n']:r for r in rows[int(index)::3]}
    problems=[];duration=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None
        filemap={Path(k).name:k for k in z.namelist() if not k.endswith('/')}
        assert len(filemap)==sum(not k.endswith('/') for k in z.namelist())
        assert set(filemap)=={f'{i:03}.{suffix}' for i in targets for suffix in ('flac','json')}
        for i,r in targets.items():
            t=json.loads(z.read(filemap[f'{i:03}.json']))
            f=z.read(filemap[f'{i:03}.flac'])
            assert t['sha']==hashlib.sha256(f).hexdigest()
            assert t['speaker']==v.SPEAKER=='Aiden' and t['profile']==v.IDENTITY
            assert t['k']==f'{pid}-{i}' and t['n']==i
            assert v.diff(t['read'],t['asr'])==t['diff']
            with v.sf.SoundFile(io.BytesIO(f)) as a:
                assert a.samplerate==48000 and a.channels==1 and a.subtype=='PCM_24'
                x=a.read(dtype='float32');seconds=len(x)/48000
            assert np.isfinite(x).all() and np.max(np.abs(x))>0
            duration+=seconds
            reasons={}
            if t['text']!=r['en']:reasons['底本']=[t['text'],r['en']]
            if t['read']!=spell(r['en']):reasons['读法']=[t['read'],spell(r['en'])]
            if t['diff']:reasons['转写']=t['diff']
            if v.breath_check(x,v.HZ):reasons['间隙']='需复听'
            if not .65<len(t['read'].split())/seconds<4.75:reasons['语速']='需复听'
            if reasons:problems.append([i,reasons])
    return dict(附件=key,摘要=digest,句数=len(targets),时长秒=round(duration,3),复核项=problems)
if __name__=='__main__':
    dest=Path(sys.argv[1]);dest.mkdir(exist_ok=True)
    d=scan(sys.stdin.buffer.read(),sys.argv[2],sys.argv[3])
    (dest/(sys.argv[2]+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n')
    print(sys.argv[2],d['句数'],len(d['复核项']))
