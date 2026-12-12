"""Compile the 4K reading from the delivered PDF and checksum-bound spoken sentences."""
from lesson5 import *
from read import spell
import voice as V
from voice import np,sf,HZ
from PIL import Image
import fitz,math,subprocess as sp,os,tempfile,io,gc
def decode(p):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(p),'-vn','-ar','48000','-ac','1','-f','f32le','-']),dtype='<f4')
def mix(d,root,tmp):
    pid=d['pid'];items=[];parts=[]
    def blank(t):return np.zeros(round(t*HZ),'float32')
    start=2.45
    parts.append(blank(start))
    cursor=len(parts[0])
    for i,r in enumerate(d['rows']):
        f=root/pid/f"{r['n']:03}.flac"
        m=json.loads(f.with_suffix('.json').read_text())
        if pid=='C5T2P1' and r['n']==7 and m['text']!=r['en']:
            # The supplied PDF has a left quote before thermosetting. It is silent.
            assert m['text'].replace('Others are thermosetting','Others are ‘thermosetting')==r['en']
            assert spell(m['text'])==spell(r['en'])==m['read']
            m.update(recorded_text=m['text'],text=r['en'])
        assert (m['n'],m['text'],m['sha'],m['read'],m['profile'])==(i+1,r['en'],sha(f),spell(r['en']),V.IDENTITY)
        x,hz=sf.read(f,dtype='float32')
        assert hz==HZ and np.isfinite(x).all() and x.ndim==1 and np.max(abs(x))>.02
        if i:
            pad=blank(.98 if r['p']!=items[-1]['p'] else .75)
            parts.append(pad)
            cursor+=len(pad)
        m.update(start=cursor/HZ,end=(cursor+len(x))/HZ)
        items.append(m);parts.append(x);cursor+=len(x)
    parts.append(blank(2))
    x=np.concatenate(parts)
    del parts
    for k in [4,5,3,6,2,7,1,0]:
        y=V.master(x,items,k)
        qa,blob,errors=V.proof(y,items)
        print('LEVEL',k,errors,flush=True)
        if errors:continue
        p=tmp/'voice.m4a'
        sp.run(['ffmpeg','-v','error','-y','-f','f32le','-ar','48000','-ac','1','-i','-','-c:a','aac','-b:a','256k',str(p)],check=True,input=y.astype('<f4').tobytes())
        z=decode(p)
        aac,_,errors=V.proof(z,items)
        print('AAC',errors,flush=True)
        if errors:continue
        for m in items:
            a,b=[round(m[t]*HZ) for t in ['start','end']]
            m['corr']=float(np.corrcoef(z[a:b],y[a:b])[0,1])
            assert m['corr']>.988
        return dict(sentences=items,duration=len(z)/HZ,pcm=hashlib.sha256(z).hexdigest(),master=qa,encoded=aac)
    raise ValueError(errors)
def pages(src,meta,tmp):
    pdf=fitz.open(src)
    states=[(0,0)]+[(round((m['start']-.35)*30),m['n']) for m in meta['sentences']]
    assert len(pdf)==len(states)
    states.append((math.ceil(meta['duration']*30),-1))
    thumbs=[];seq=['ffconcat version 1.0']
    for (i,p),(j,_) in zip(states,states[1:]):
        page=pdf[p];frame=page.get_pixmap(matrix=fitz.Matrix(3.2,3.2),clip=fitz.Rect(0,0,1200,675),alpha=False)
        assert (frame.width,frame.height)==(3840,2160)
        name=f'slide-{p:03}.png'
        frame.save(tmp/name)
        im=Image.frombytes('RGB',(frame.width,frame.height),frame.samples)
        thumbs.append(np.asarray(im.resize((480,270),Image.Resampling.BOX).convert('L')).astype(np.float32))
        seq.extend(["file '"+name+"'",'option framerate 30','duration %.8f'%((j-i)/30)])
    seq.extend(["file '"+name+"'",'option framerate 30'])
    (tmp/'pages').write_text('\n'.join(seq)+'\n')
    return states,thumbs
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
        # Check the text and its vocabulary as independent regions.
        for roi in [np.s_[30:241,15:300],np.s_[30:241,315:465]]:
            err=float(abs(w[roi]-u[roi]).mean())
            assert err<3,(j,err)
            diffs.append(round(err,3))
    return {'frames':int(v['nb_frames']),'width':v['width'],'height':v['height'],'fps':30,'checks':len(thumbs),'max_error':max(diffs),'duration':v['duration']}
def assemble(pid,root,tmp,dest):
    d=read(pid)
    code=f"{d['book']}-{d['test']}-{d['passage']}"
    src=next((B/'已排版').glob(f'{code} */01 *.pdf'))
    doc=json.loads((src.parent.parent/f'{pid}-check.json').read_text())
    assert doc['files'][0]['sha256']==sha(src)
    dest.mkdir(exist_ok=True,parents=True)
    p=dest/(code+'.mp4')
    meta=mix(d,root,tmp)
    save(meta,dest/(pid+'-timing.json'))
    states,thumbs=pages(src,meta,tmp)
    encode(tmp,p,states)
    actual=finalvideo(p,states,thumbs)
    pcm=decode(p)
    assert hashlib.sha256(pcm).hexdigest()==meta['pcm']
    qa,_,errors=V.proof(pcm,meta['sentences'])
    assert not errors,errors
    findings=[]
    for m in meta['sentences']:
        a,b=[round(m[t]*HZ) for t in ['start','end']]
        text=V.hear(pcm[a:b])
        edits=V.diff(m['read'],text)
        print('MP4',m['n'],text,edits,flush=True)
        assert text
        m.update(final_text=text,final_diff=edits)
        if edits:findings.append(m['n'])
    meta.update(final_audio=qa,actual=actual,film_sha256=sha(p),source_pdf_sha256=sha(src),review=findings)
    save(meta,dest/(pid+'-timing.json'))
    print(actual,findings)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        assemble(sys.argv[1],Path(sys.argv[2]),Path(tmp),Path(sys.argv[3]))
