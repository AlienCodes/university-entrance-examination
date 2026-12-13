"""Commit exactly two checksum-bound, auditioned takes. Do not publish a film here."""
from read import B, v, spell, np
from precision import OLD
from extract import select
import subprocess as sp, os, io, json, zipfile
from hashlib import sha256
from scipy.signal import resample_poly
pid='C2T4P3'
cfg=json.loads((B/'卷面印证.json').read_bytes())
picks=json.loads((B/'印证选句.json').read_bytes())
report=json.loads((B/'交付/底本与补录回读/逐处核对.json').read_bytes())['试听']
assert os.environ['GITHUB_REF_NAME']=='codex/ielts-reading-5-1'
assert os.environ['GITHUB_REPOSITORY']=='AlienCodes/university-entrance-examination'
assert cfg['run']==49110007456
dest=B/'已核单句'/'精听取用-剑2原卷两句.zip'
dest.parent.mkdir(exist_ok=True)
index=dest.with_suffix('.json')
assert not index.exists() and not dest.exists()
rows=select(pid,json.loads((B/'备选'/f'{pid}.json').read_bytes()))
def dump(obj):return json.dumps(obj,ensure_ascii=False,indent=1)+'\n'
info={}
def chosen(z,key,expected):
    meta=json.loads(z.read(key+'.json'))
    assert meta==report[key]['meta'] and report[key]['artifact']==a['id']
    assert meta['n']==n and meta['k']==k and meta['text']==rows[n-1]['en']
    assert meta['read']==spell(meta['text']) and meta['profile']==v.IDENTITY
    assert meta['previous']==cfg['old'][str(n)]==OLD[k]
    assert meta['speaker']==v.SPEAKER=='Aiden'
    data=z.read(key+'.flac')
    assert sha256(data).hexdigest()==meta['sha']==expected
    x,h=v.sf.read(io.BytesIO(data))
    assert h==48000 and x.ndim==1 and np.isfinite(x).all()
    return meta,data,x
with zipfile.ZipFile(dest,'x') as pkg:
    for a in cfg['artifacts']:
        assert a['id'] in (16675085283,16675250198)
        data=sp.check_output(['gh','api','repos/AlienCodes/university-entrance-examination/actions/artifacts/'+str(a['id'])+'/zip'])
        assert len(data)==a['bytes'] and sha256(data).hexdigest()==a['sha']
        n=int(a['name'].split('-')[-1])
        pick=picks[str(n)]
        k=f'{pid}-{n}'
        key=f'{pid}/{n:03}'
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            m,flac,x=chosen(z,pick['chosen'],pick['sha'])
            if n==19:
                head,_,prefix=chosen(z,pick['prefix'],pick['prefix_sha'])
                i,j=[t*48 for t in pick['cut_ms']]
                assert np.max(abs(prefix[i-480:i+480]))<.001 and np.max(abs(x[j-480:j+480]))<.001
                joined=np.concatenate((prefix[:i],x[j:]))
                buf=io.BytesIO()
                v.sf.write(buf,joined,48000,format='FLAC',subtype='PCM_24')
                flac=buf.getvalue()
                x,h=v.sf.read(io.BytesIO(flac))
                assert h==48000 and np.array_equal(x,joined)
                m['pause_edit']=dict(parts=[head,m.copy()],samples=[i,j],method='join after haemoglobin in silence')
                m['clips']=[dict(parts=[head['clips'][0],m['clips'][0]],wps=len(m['read'].split())*48000/len(x),cue=m['read'])]
                m['sha']=sha256(flac).hexdigest()
            assert not v.breath_check(x,48000)
            heard=v.hear(x.astype('float32'))
            diff=v.diff(m['read'],heard)
            print(k,heard,diff)
            assert not diff or (n==19 and all(pair in [['colour','color'],['haemoglobin','hemoglobin'],['thalassaemia','thalassemia']] for pair in diff))
            m.update(asr=heard,diff=diff)
            m['clips'][0]['asr']=heard
            pkg.writestr(key+'.flac',flac)
            pkg.writestr(key+'.json',dump(m))
            info[k]=dict(run=cfg['run'],artifact=a['id'],digest='sha256:'+a['sha'],chosen=pick['chosen'],sha=m['sha'],note=pick['note'],selection=pick)
            print(k,m['sha'])
            if n==19:
                wav=B/'交付/底本与补录回读/019-合并试听.wav'
                v.sf.write(wav,resample_poly(x,1,2),24000,subtype='PCM_16')
assert set(info)=={'C2T4P3-10','C2T4P3-19'}
with zipfile.ZipFile(dest) as z:assert z.testzip() is None and len(z.namelist())==4
index.write_text(dump({'sha256':v.sha(dest),'rows':info}))
def cmd(*a):sp.run(['git',*a],check=True)
cmd('add','--sparse','-f','--',str(dest),str(index),str(wav))
cmd('config','user.name','github-actions[bot]')
cmd('config','user.email','41898282+github-actions[bot]@users.noreply.github.com')
cmd('commit','-qm','保存剑2第4套第3篇第10、19句原卷补录和整句复听记录')
cmd('push','origin','HEAD:refs/heads/codex/ielts-reading-5-1')
