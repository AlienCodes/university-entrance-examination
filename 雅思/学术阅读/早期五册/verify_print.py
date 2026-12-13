"""Inspect small printed regions and obtain audition copies. Never admit or release a manuscript."""
from pathlib import Path
from extract import select
from hashlib import sha256
from zipfile import ZipFile
from scipy.signal import resample_poly
import json, os, io, subprocess as sp, fitz, soundfile as sf, numpy as np
B=Path(__file__).resolve().parent
cfg=json.loads((B/'卷面印证.json').read_bytes())
assert os.environ['GITHUB_REF_NAME']=='codex/ielts-reading-5-1'
assert os.environ['GITHUB_REPOSITORY']=='AlienCodes/university-entrance-examination'
out=B/'交付'/'底本与补录回读'
out.mkdir(parents=True,exist_ok=True)
report={'印本':{},'试听':{},'阶段':'保留未经选用的原始候选，待逐项复核'}
targets={
 'C1T1P3':[(34,7,'strengthened')],
 'C1T3P2':[(71,34,'Vallecchi')],
 'C3T4P1':[(88,2,'Mailed'),(88,13,'stationary')],
 'C3T2P2':[(48,48,'undoubtedly'),(48,51,'grown'),(48,52,'wilt')],
 'C2T4P3':[(43,10,'varied'),(43,19,'characteristic'),(44,33,'Yet many')]}
with ZipFile('default.zip') as z:
    sources={sha256(z.read(f)).hexdigest():f for f in z.namelist() if f.lower().endswith('.pdf')}
    for pid,items in targets.items():
        sha=json.loads((B/'题本'/(pid+'.json')).read_bytes())['source_sha256']
        with fitz.open(stream=z.read(sources[sha]),filetype='pdf') as doc:
            for pg,n,word in items:
                page=doc[pg-1]
                hits=page.search_for(word)
                if not hits and word=='Yet many':hits=page.search_for('Yet')
                assert hits,(pid,pg,word)
                for idx,hit in enumerate(hits):
                    if pid[1]=='2' and (pg==43 and hit.x0<400 or pg==44 and hit.x0>458):continue
                    width=184 if pid[1]=='1' else 190
                    clip=fitz.Rect(hit.x0-width,hit.y0-32,hit.x1+width,hit.y1+38)&page.rect
                    name=f'{pid}-{n}-{idx}'
                    pix=page.get_pixmap(matrix=fitz.Matrix(3.2,3.2),clip=clip)
                    file=out/(name+'.png')
                    pix.save(file)
                    pics=[(im['width'],im['height']) for im in page.get_image_info() if fitz.Rect(im['bbox']).intersects(clip)]
                    report['印本'][name]=dict(pdf=sha,page=pg,query=word,rect=list(clip),image=pics,sha256=sha256(file.read_bytes()).hexdigest())
                    print(name,pics)
pid='C2T4P3'
raw=json.loads((B/'备选'/f'{pid}.json').read_bytes())
rows=select(pid,raw)
for a in cfg['artifacts']:
    assert a['id'] in (16675085283,16675250198)
    data=sp.check_output(['gh','api','repos/AlienCodes/university-entrance-examination/actions/artifacts/'+str(a['id'])+'/zip'])
    assert len(data)==a['bytes'] and sha256(data).hexdigest()==a['sha']
    n=int(a['name'].split('-')[-1])
    with ZipFile(io.BytesIO(data)) as z:
        for info in z.namelist():
            if not info.endswith('.json'):continue
            key=info[:-5]
            m=json.loads(z.read(info))
            assert key.startswith(f'{pid}/{n:03}-') and key[-1] in '012' and key.count('/')==1
            assert m['n']==n and m['text']==rows[n-1]['en'] and m['speaker']=='Aiden'
            assert m['previous']==cfg['old'][str(n)]
            f=z.read(key+'.flac')
            assert sha256(f).hexdigest()==m['sha']
            x,hz=sf.read(io.BytesIO(f))
            assert hz==48000 and x.ndim==1 and np.isfinite(x).all()
            path=out/(Path(key).name+'.wav')
            sf.write(path,resample_poly(x,1,2),24000,subtype='PCM_16')
            report['试听'][key]=dict(audio=sha256(path.read_bytes()).hexdigest(),meta=m,artifact=a['id'])
            print(key,m['sha'],m['diff'])
assert len(report['试听'])==4
(out/'逐处核对.json').write_text(json.dumps(report,ensure_ascii=False,indent=1)+'\n')
def cmd(*a):sp.run(['git',*a],check=True)
cmd('add','--sparse','-f','--',str(out))
cmd('config','user.name','github-actions[bot]')
cmd('config','user.email','41898282+github-actions[bot]@users.noreply.github.com')
cmd('commit','-qm','保存原卷十处局部及两句无损补录的四个试听样本，供回读')
cmd('push','origin','HEAD:refs/heads/codex/ielts-reading-5-1')
