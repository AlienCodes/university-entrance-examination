"""Pin each artifact to its approved video and verify all contents before packaging."""
from course import *
import tempfile,os,subprocess as sp,zipfile,shutil,time
sys.path.insert(0,str(ROOT/'tools/tts'))
import 合格证 as C
def pull(artifact,at):
    with tempfile.TemporaryDirectory(dir=at) as folder:
        z=Path(folder)/'file.zip'
        for attempt in range(4):
            with z.open('wb') as f:
                rc=sp.run(['gh','api',f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/artifacts/{int(artifact["id"])}/zip'],stdout=f).returncode
            if not rc and 'sha256:'+sha(z)==artifact['digest']:break
            time.sleep(4)
        assert 'sha256:'+sha(z)==artifact['digest']
        with zipfile.ZipFile(z) as f:
            for item in f.infolist():
                if item.is_dir():continue
                name=Path(item.filename).name
                assert name.endswith(('.mp4','.json','.flac')) and not (at/name).exists()
                with f.open(item) as src,(at/name).open('wb') as dst:shutil.copyfileobj(src,dst)
def details(t,m):
    k=t['k']
    assert (m['source'],m['key'],m['id'],m['name'])==(signature(t),t['key'],k,t['name'])
    assert len(m['rows'])==62 and len(m['english'])==20 and len(m['states'])==63
    assert m['rows'][0]['text']==t['start'] and m['rows'][-1]['text']==t['end']
    assert all(r['parts'] and r['end']>r['start'] and r['similarity']>.988 for r in m['rows'])
    assert all(b['start']>a['end'] for a,b in zip(m['rows'],m['rows'][1:]))
    for field in ('audio','master','final'):
        q=m[field]
        assert q['clause_check']==C.CHAIN and not C.cert_problems(q['certificate'],q['loudness'])
    assert m['audio']['certificate']==m['final']['certificate'] or m['audio']['certificate']['mp3_sha256']==m['final']['certificate']['mp3_sha256']
    assert m['video']['checks']==62 and m['video']['max_error']<3
    audit=json.loads((HERE/'复听.json').read_text()) if (HERE/'复听.json').exists() else {}
    for i,(q,r) in enumerate(zip(t['questions'],m['english'],strict=True),1):
        hint,en,why=m['rows'][3*i-2:3*i+1]
        assert [hint['text'],en['text'],why['text']]==[q['hint'],q['cue'],q['why']]
        assert en['english']['word']==q['word'] and r['id']==en['english']['id']==f'{k}-{i:02d}'
        assert en['english']['voice']=='Aiden' and en['english']['profile']=='296054ef9e80398b81d00abff6dd2a297c3c34ff45f45f671675a2bb80533b3a'
        if not r['ok']:
            decision=audit[r['id']]
            assert decision['sha']==m['sha'] and decision['heard']==r['heard'] and decision['note']
        for st,op in zip(m['states'][3*i-2:3*i+1],['ask','hint','answer']):
            assert st[1:]==[i,op]
def checkvideo(p,m):
    assert m['sha']==sha(p) and p.stat().st_size==m['bytes']
    v,a=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams']
    assert (v['width'],v['height'],v['r_frame_rate'],a['sample_rate'],v['codec_name'],a['codec_name'])==(3840,2160,'30/1','48000','h264','aac')
    assert int(v['nb_frames'])==m['video']['frames'] and abs(float(a['duration'])-float(v['duration']))<.08
    pcm=sp.check_output(['ffmpeg','-loglevel','error','-xerror','-i',str(p),'-vn','-ac','1','-ar','48000','-f','f32le','-'])
    assert hashlib.sha256(pcm).hexdigest()==m['pcm_sha256']
def package():
    pack=json.loads((HERE/'交付.json').read_text())
    out=Path('deliver');out.mkdir()
    base=os.environ['PRODUCT']
    hashes=[]
    assert list(pack)==list(course())
    with zipfile.ZipFile(out/(base+'.zip'),'w',compression=zipfile.ZIP_STORED) as videos,zipfile.ZipFile(out/(base+'-checks.zip'),'w',compression=zipfile.ZIP_DEFLATED) as reports:
        for k,t in course().items():
            with tempfile.TemporaryDirectory() as folder:
                here=Path(folder)
                for entry in pack[k]:pull(entry,here)
                p=here/(k+'.mp4');mp=here/(k+'.json')
                m=json.loads(mp.read_text());details(t,m);checkvideo(p,m)
                name=t['name']+'.mp4'
                hashes.append(m['sha']+'  '+name)
                videos.write(p,name);reports.write(mp,mp.name)
                print(k,t['title'],m['video'],m['final']['loudness'],flush=True)
    assert (out/(base+'.zip')).stat().st_size<2**31
    (out/(base+'.files.sha256')).write_text('\n'.join(hashes)+'\n')
    (out/(base+'.sha256')).write_text(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(out.glob('*.zip'))))
if __name__=='__main__':package()
