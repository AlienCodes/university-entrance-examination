"""One specific Latin name in the selected history excerpt needs a clearer reading."""
from pickup import check, v, read, spell, save, sha, Path, np
from pull import get, BASE
import subprocess, json, zipfile, hashlib, time, re
def restore(cfg,root):
    pid=cfg['pid'];run=cfg['run']
    assert pid=='C3T1P1' and run==48975850426 and cfg['missing']==[10]
    info=get(f'runs/{run}')
    assert info['head_branch']=='codex/ielts-reading-5-1' and info['path']=='.github/workflows/ielts-5-1-retake.yml'
    [art]=[a for a in get(f'runs/{run}/artifacts?per_page=100')['artifacts'] if a['name']=='recording-'+pid and not a['expired']]
    assert art['digest']=='sha256:'+cfg['audio_zip_sha']
    src=Path('previous.zip')
    for _ in range(4):
        with src.open('wb') as f:
            ret=subprocess.run(['gh','api',BASE+f"artifacts/{art['id']}/zip"],stdout=f)
        if ret.returncode==0 and sha(src)==cfg['audio_zip_sha']:break
        time.sleep(4)
    assert sha(src)==cfg['audio_zip_sha']
    with zipfile.ZipFile(src) as z:
        assert not z.testzip()
        for file in z.namelist():
            if file==pid+'/':continue
            assert re.fullmatch(r'C3T1P1/0\d\d\.(?:flac|json)',file),file
            z.extract(file,root)
    return digest(root,cfg)
def digest(root,cfg):
    doc=read(cfg['pid'])
    known=check(root,doc,[])
    assert known[10]=='b2150f826b893a2f46490a0a886cc0e972f16a257745333e25a3d81d046bca99'
    assert known[23]=='d869a54b91d4b27eac9ee6731c3aedaa5c7605b3fe4f2042ab13fb0770875d1c'
    return doc,known

def attempt(cfg):
    root=Path('source')
    doc,known=restore(cfg,root)
    row=doc['rows'][9]
    en=row['en'];expected=spell(en)
    assert expected.startswith('In his Noctes Atticae or Greek Nights, Aulus Gellius describes the pigeon of Archytas,')
    key='C3T1P1-10'
    clips=Path('audition');clips.mkdir(exist_ok=True)
    # All text outside the three names must survive transcription (Nights/Knights homophone).
    choices=[('Nock-tays Atticae','Archytas'),('Nock tess Atticae','Arky tas'),
             ('Noctes Atticae','Arky-tas'),('Nock-tess Atticae','Archytas'),
             ('Nock tes Atticae','Arky-tas'),('Nock-tays Atticae','Arky-tas')]
    best=None
    for i,(title,name) in enumerate(choices):
        cue=expected.replace('Noctes Atticae',title+',').replace('Archytas',name)
        seed=int(hashlib.sha256(('name-v1/'+key+str(i)).encode()).hexdigest()[:7],16)
        x=v.record(cue,key,seed)
        text=v.hear(x)
        wps=len(expected.split())/(len(x)/v.HZ)
        f=clips/f'take{i}.flac'
        v.sf.write(f,x,v.HZ,subtype='PCM_24')
        diffs=v.diff(expected,text)
        print('NAME',i,round(wps,2),text,diffs,flush=True)
        if not text or not 1.6<wps<3.8 or v.breath_check(x,v.HZ) or not np.isfinite(x).all():continue
        clean=' '.join(re.findall('[a-z0-9]+',v.normalize(text.lower())))
        if re.search('noctid|nocktid|nock did|nocted|noctad',clean):continue
        if not re.fullmatch(r'in his .{4,54} or greek k?nights .{3,26} describes the pigeon of .{3,25} an invention dating back to about three hundred (?:and )?sixty b ?c',clean):continue
        penalty=sum(1 for a,b in diffs if a not in ('nights','and'))+.1*abs(wps-2.8)
        if best is None or penalty<best[0]:
            best=(penalty,f,dict(k=key,n=10,p=row['p'],text=en,read=expected,spoken_cue=cue,
                 wps=wps,seed=seed,asr=text,diff=diffs,profile=v.IDENTITY,speaker=v.SPEAKER,sha=sha(f),pickup_from=cfg['run'],take=i))
        if i>=2 and penalty<.2:break
    assert best,'No clear name reading. Review audition clips.'
    _,chosen,m=best
    path=root/cfg['pid']/'010.flac'
    path.write_bytes(chosen.read_bytes())
    save(m,path.with_suffix('.json'))
    y,sr=v.sf.read(path,dtype='float32')
    assert sr==v.HZ and not v.breath_check(y,sr)
    after=check(root,doc,[])
    assert [n for n in after if after[n]!=known[n]]==[10]
    print('Only 010 replaced',m)
