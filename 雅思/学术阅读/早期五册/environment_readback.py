"""Retrieve only the three independently checked corrections for Section F, for listening."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import json,subprocess as sp,soundfile as sf,numpy as np
from extract import select
from read import B,spell,v
from precision import OLD
from lesson5 import sha,save
def readback():
    pid='C3T2P2'
    output=B/'交付'/'环境管理补录回读'
    doc=select(pid,json.loads((B/'备选'/'C3T2P2.json').read_bytes()))
    records={}
    sources=[{"name":"listen-C3T2P2-48","id":16678525515,"sha":"a33a715df361b3e45b50c5bc27e605dbd0015f2261af578a27edf1d9d52dfe5e","bytes":326902},{"name":"listen-C3T2P2-51","id":16678521024,"sha":"4b324b24d9ec9b60b72de86a14099b856c3de13cf321ceb124aece7ef98d8554","bytes":365032},{"name":"listen-C3T2P2-52","id":16678007393,"sha":"20c9d4be5e6247c2f1ab60641fb9c2374e6574fb3fc40a9670abec0f736ef195","bytes":601160}]
    output.mkdir(exist_ok=True)
    files=[]
    for a in sources:
        n=int(a['name'].split('-')[-1])
        key=pid+'/%03d-0'%n
        k=pid+'-'+str(n)
        raw=sp.check_output(['gh','api','repos/AlienCodes/university-entrance-examination/actions/artifacts/'+str(a['id'])+'/zip'])
        assert len(raw)==a['bytes'] and sha256(raw).hexdigest()==a['sha']
        with ZipFile(BytesIO(raw)) as z:
            m=json.loads(z.read(key+'.json'))
            f=z.read(key+'.flac')
        assert m['text']==doc[n-1]['en'] and m['n']==n and m['k']==k
        assert m['sha']==sha256(f).hexdigest() and m['previous']==OLD[k]
        assert m['speaker']==v.SPEAKER=='Aiden' and m['profile']==v.IDENTITY and m['read']==spell(m['text'])
        x,h=sf.read(BytesIO(f),dtype='float32')
        assert h==48000 and x.ndim==1 and np.isfinite(x).all() and not v.breath_check(x,h)
        y=v.hear(x)
        assert y and not v.diff(m['read'],y) and not m['diff']
        dest=output/('%03d.wav'%n)
        file=output/('%03d.flac'%n)
        if file.exists():assert sha(file)==m['sha']
        file.write_bytes(f)
        sp.run(['ffmpeg','-y','-loglevel','error','-i',str(file),'-ar','24000','-ac','1','-c:a','pcm_s16le',str(dest)],check=True)
        records[key]=dict(artifact=a,meta=m,heard=y,sample=sha(dest))
        files.extend([dest,file])
        print('AUDITION',n,m['sha'],y)
    assert len(records)==3
    index=output/'待听.json'
    save(dict(run=49118580436,records=records),index)
    return [*files,index]
