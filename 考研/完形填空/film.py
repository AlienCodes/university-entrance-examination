"""One job per paper. Verify every visual state and the decoded final AAC."""
from mix import *
from screen import render
from PIL import Image
import zipfile,tempfile,time
def fetch(item,root):
    p=root/'voice.zip'
    url=f'repos/{os.environ["GITHUB_REPOSITORY"]}/actions/artifacts/{int(item["id"])}/zip'
    for i in range(4):
        with p.open('wb') as f:r=sp.run(['gh','api',url],stdout=f)
        if not r.returncode and 'sha256:'+sha(p)==item['digest']:break
        time.sleep(5)
    assert 'sha256:'+sha(p)==item['digest']
    with zipfile.ZipFile(p) as z:
        assert all(not v.startswith('/') and '..' not in v for v in z.namelist())
        z.extractall(root)
    return root/item['name'].split('-')[-1]
def pull(k,tmp):
    pack=json.loads((HERE/'制作.json').read_text())['sources'][k]
    dest=fetch(pack[0],tmp)
    raw=json.loads((dest/'en.json').read_text())
    for j,a in enumerate(pack[1:]):
        fix=tmp/str(j);fix.mkdir()
        source=fetch(a,fix)
        for r in json.loads((source/'en.json').read_text()):
            n=int(r['id'][-2:])-1
            assert raw[n]['id']==r['id']
            raw[n]=r
            nm=r['id']+'.flac'
            (dest/nm).write_bytes((source/nm).read_bytes())
    assert len(raw)==20
    (dest/'en.json').write_text(json.dumps(raw,ensure_ascii=False)+'\n')
def timing(meta):
    states=[]
    for r in meta['rows']:
        s=r['line']
        if s=='start':states.append((0,0,'cover'))
        elif s=='end':states.append((round((r['start']-.36)*30),-1,'review'))
        else:
            num,op=s.split('-')
            if op=='hint':
                states.append((round((r['start']-.57)*30),int(num),'ask'))
                states.append((round((r['start']+.20)*30),int(num),'hint'))
            elif op=='cue':
                states.append((round((r['start']-.19)*30),int(num),'answer'))
    states.append((math.ceil(meta['duration']*30),0,'finish'))
    return states
import math
def typeset(t,tmp,states):
    seq=['ffconcat version 1.0'];thumbs=[]
    for ix,((frame,n,stage),(until,_,_)) in enumerate(zip(states,states[1:])):
        ticks=until-frame;assert ticks>=12
        im=render(t,n,stage);assert im.size==(3840,2160)
        name=f'p{ix:02}.png'
        im.save(tmp/name,compress_level=1)
        thumbs.append(np.asarray(im.resize((480,270),Image.Resampling.BOX).convert('L')).astype(np.float32))
        seq.extend(["file '"+name+"'",'option framerate 30','duration %.8f'%(ticks/30)])
    seq+=["file '"+name+"'",'option framerate 30']
    (tmp/'pages').write_text('\n'.join(seq)+'\n')
    return thumbs
def encode(tmp,p,states):
    sp.run(['ffmpeg','-loglevel','error','-nostdin','-y','-f','concat','-safe','0','-i',str(tmp/'pages'),'-i',str(tmp/'voice.m4a'),'-map','0:v','-map','1:a','-c:v','libx264','-pix_fmt','yuv420p','-preset','ultrafast','-tune','stillimage','-crf','14','-g','270','-vf','fps=30','-r','30','-fps_mode','cfr','-t',str(states[-1][0]/30),'-threads','4','-c:a','copy','-movflags','+faststart',str(p)],check=True)
def finalvideo(p,states,thumbs):
    streams=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams']
    v,a=streams
    assert (v['width'],v['height'],v['r_frame_rate'],a['codec_name'],a['sample_rate'])==(3840,2160,'30/1','aac','48000')
    assert abs(float(v['duration'])-float(a['duration']))<.08
    assert abs(int(v['nb_frames'])-states[-1][0])<=1
    pick='+'.join('eq(n\\,%d)'%((s[0]+e[0])//2) for s,e in zip(states,states[1:]))
    cmd=['ffmpeg','-loglevel','error','-xerror','-threads','4','-i',str(p),'-an','-vf','select='+pick+',scale=480:270:flags=area,format=gray','-fps_mode','passthrough','-f','rawvideo','-']
    actual=np.frombuffer(sp.check_output(cmd),np.uint8).reshape((-1,270,480))
    assert len(thumbs)==len(actual)
    diffs=[]
    for j,(w,u) in enumerate(zip(thumbs,actual)):
        # Assess body and subtitle independently, to catch stale answer slides.
        for roi in [np.s_[30:205,15:465],np.s_[207:259,19:465]]:
            err=float(abs(w[roi]-u[roi]).mean())
            assert err<3,(j,err)
            diffs.append(round(err,3))
    return {'frames':int(v['nb_frames']),'width':v['width'],'height':v['height'],'fps':30,'checks':len(thumbs),'max_error':max(diffs),'duration':v['duration']}
def certify(p,meta):
    pcm=decode(p)
    assert hashlib.sha256(pcm).hexdigest()==meta['pcm_sha256']
    qa,errors=check(pcm,meta['rows'])
    assert not errors,errors
    results=[]
    for r in meta['rows']:
        if not r.get('english'):continue
        start,end=(round(r[key]*HZ) for key in ('start','end'))
        a=r['english']
        heard=V.hear(pcm[start:end]);ok=matches(a['script'],heard)
        print('MP4 ASR',a['id'],a['script'],heard,ok,flush=True)
        if not ok:
            # Preserve suspected readings for listening. No automatic approval.
            d=Path('flagged');d.mkdir(exist_ok=True)
            save_take(d/(a['id']+'.flac'),pcm[start:end])
        results.append(dict(id=a['id'],heard=heard,ok=ok))
    return qa,results
def film(k):
    tmp=Path('draft');tmp.mkdir(exist_ok=True)
    out=Path('verified');out.mkdir(exist_ok=True)
    t=course()[k]
    pull(k,tmp)
    meta=mix(t,tmp,tmp)
    p=tmp/(k+'.mp4')
    states=timing(meta);assert len(states)==63
    thumbs=typeset(t,tmp,states)
    print('Rendering',k,len(thumbs),meta['duration'],flush=True)
    assert not G.certificate_problems(meta['audio'],sidecar=meta['audio']['certificate'])
    assert hashlib.sha256(decode(tmp/'voice.m4a')).hexdigest()==meta['pcm_sha256']
    encode(tmp,p,states)
    print('Checking decoded frames and audio',flush=True)
    meta['video']=finalvideo(p,states,thumbs)
    meta['final'],meta['english']=certify(p,meta)
    meta.update(key=t['key'],id=k,sha=sha(p),bytes=p.stat().st_size,name=t['name'],states=states)
    (out/(k+'.json')).write_text(json.dumps(meta,ensure_ascii=False,indent=1)+'\n')
    p.rename(out/p.name)
    assert len(meta['english'])==20 and all(r['ok'] for r in meta['english'])
    print('Verified',meta['name'],meta['sha'],meta['video'],meta['final']['loudness'])
if __name__=='__main__':film(sys.argv[1])
