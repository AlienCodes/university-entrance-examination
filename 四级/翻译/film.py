"""Render against the exact PDF master and re-check final AAC against Aiden's lossless master."""
from voice import *
import subprocess as sp,math,fitz,shutil
SYS=Path.cwd()
def run(*cmd):
    return sp.check_output([str(c) for c in cmd])
def ff(*args):
    return run('ffmpeg','-nostdin','-loglevel','error','-y',*args)
def write(p,obj):
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=1,default=float)+'\n')
def video(t,r,mp,work,dest):
    pages=json.loads((HERE/'board.json').read_text())
    deck=HERE/'board.pdf'
    assert pages['sha']==sha(deck)
    span=next(z for z in pages['list'] if z['id']==t['id'])
    assert span['sig']==t['sig']
    pages=fitz.open(deck)
    items=r['sentences']
    assert [s['text'] for s in items]==[l['en'] for l in t['lines']]
    fps=30
    cuts=[0,45]+[round((s['start']-.3)*fps) for s in items]+[math.ceil(r['duration']*fps)]
    assert len(cuts)-1==span['pages']
    plan=[];thumbs=[]
    for i,(x,y) in enumerate(zip(cuts,cuts[1:])):
        page=pages[span['first']+i]
        pix=page.get_pixmap(matrix=fitz.Matrix(3.2,3.2),alpha=False)
        assert (pix.width,pix.height)==(3840,2160)
        f=work/f'v{i}.png';pix.save(f)
        thumbs.append(np.frombuffer(ff('-i',f,'-vf','scale=480:270:flags=area','-pix_fmt','rgb24','-f','rawvideo','-'),dtype=np.uint8))
        plan.extend([f"file v{i}.png","option framerate 30",f"duration {(y-x)/fps:.8f}"])
    plan.extend([f'file v{i}.png','option framerate 30'])
    (work/'list').write_text('\n'.join(plan)+'\n')
    silent=work/'silent.mp4'
    ff('-f','concat','-safe','0','-i',work/'list','-vf','fps=30,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-frames:v',cuts[-1],'-c:v','libx264','-preset','veryfast','-tune','stillimage','-crf',15,'-g',120,'-threads',3,'-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',silent)
    ff('-i',silent,'-i',mp,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart','-metadata','title='+t['name'],dest)
    probe=json.loads(run('ffprobe','-v','error','-show_streams','-of','json',dest))['streams']
    v,a=probe
    assert (v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']),a['sample_rate'])==(3840,2160,'30/1',cuts[-1],'48000')
    assert abs(float(v['duration'])-float(a['duration']))<.06
    assert abs(float(a['duration'])-items[-1]['end']-2)<.04
    want=[u for x,y in zip(cuts,cuts[1:]) for u in (x+2,y-2)]
    sel='+'.join('eq(n\\,'+str(k)+')' for k in want)
    b=ff('-threads',3,'-i',dest,'-vf',f'select={sel},scale=480:270:flags=area','-fps_mode','vfr','-pix_fmt','rgb24','-f','rawvideo','-')
    obs=np.frombuffer(b,dtype=np.uint8).reshape(len(want),-1)
    scores=[]
    for k,im in enumerate(obs):
        costs=[float(np.mean(np.abs(ref.astype('f')-im))) for ref in thumbs]
        assert np.argmin(costs)==k//2 and min(costs)<7,(k,costs)
        scores.append(round(min(costs),3))
    return dict(resolution=[v['width'],v['height']],fps=fps,frames=cuts[-1],cuts=cuts,picture_mae=scores,seconds=float(a['duration']))
def audit(mp,dest,r):
    import sherpa_onnx
    y=np.frombuffer(ff('-i',dest,'-vn','-ac',1,'-ar',48000,'-f','f32le','-'),np.float32)
    x,rate=sf.read(mp,dtype='float32')
    assert rate==48000 and abs(len(x)-len(y))<2048
    final_proof,_,fail=proof(y,r['sentences'])
    assert not fail,fail
    peak=20*np.log10(abs(y).max())
    vol=pyln.Meter(48000).integrated_loudness(y.copy())
    assert abs(vol+16)<.7 and peak<=-1,(vol,peak)
    errors=breath_check(y,48000);count=len(errors)
    assert count==0 and not errors,(count,errors)
    buzz,db,errors=debuzz.check(y,48000,r['sentences'])
    assert not errors,errors
    z=np.frombuffer(ff('-i',dest,'-vn','-ac',1,'-ar',16000,'-f','f32le','-'),np.float32)
    asr=recognizer()
    checked=[]
    for s in r['sentences']:
        a,b=s['start'],s['end'];sl=slice(round(a*48000),round(b*48000))
        rho=float(np.corrcoef(x[sl],y[sl])[0,1])
        assert rho>.987,rho
        st=asr.create_stream()
        st.accept_waveform(16000,z[round((a-.16)*16000):round((b+.25)*16000)])
        asr.decode_stream(st)
        h=st.result.text
        assert h.strip(),s['text']
        edits=diff(s['read'],h)
        print('ASR',s['k'],rho,h,edits,flush=True)
        checked.append({**s,'asr':h,'edits':edits,'correlation':round(rho,6)})
    return dict(aac_proof=final_proof,final_lufs=round(vol,2),peak_db=round(float(peak),2),breaths=int(count),buzz_db=round(float(db),2),segments=checked)
def bind_master(r,mp):
    assert r['certificate']['speaker']=='Aiden' and r['certificate']['profile']==IDENTITY
    assert sha(mp)==r['certificate']['sha']
    qa=r['master']
    errors=G.certificate_problems(qa,mp3_bytes=mp.read_bytes(),sidecar=qa['certificate'])
    assert not errors,errors
def finish(source,output):
    """Upgrade an already checked Aiden render by changing the level envelope only.
    Keep the exact picture stream, the pauses and the position of every word."""
    k=source.name
    t=next(t for t in lessons() if t['id']==k)
    q=json.loads((source/(k+'.json')).read_text())
    assert q['id']==k and q['sig']==t['sig'] and q['board']==sha(HERE/'board.pdf')
    assert q['cert']['speaker']==SPEAKER and q['cert']['profile']==IDENTITY
    assert q['name']==t['name']+'.mp4' and q['resolution']==[3840,2160] and q['fps']==30
    assert [s['text'] for s in q['segments']]==[s['en'] for s in t['lines']]
    assert [s['k'] for s in q['segments']]==[f'{k}:{i+1}' for i in range(len(t['lines']))]
    src=source/q['name']; old=source/(k+'.flac')
    assert sha(src)==q['sha'] and sha(old)==q['cert']['sha']
    x,sr=sf.read(old,dtype='float32');assert sr==HZ
    work=output/'checks';work.mkdir(exist_ok=True,parents=True)
    final=output/'videos';final.mkdir(exist_ok=True,parents=True)
    dest=final/src.name; mp=work/old.name
    if (work/(k+'.json')).is_file() and dest.is_file():
        note=json.loads((work/(k+'.json')).read_text())
        if note['input']==q['sha'] and note['sha']==sha(dest):return
    rows=q['segments']
    for i in range(4):
        qa,blob=approved(x,rows,i)
        mp.write_bytes(blob)
        r=dict(sentences=rows,certificate={**q['cert'],'sha':sha(mp)},master=qa)
        bind_master(r,mp)
        ff('-i',src,'-i',mp,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart',dest)
        try:stats=audit(mp,dest,r);break
        except AssertionError as e:
            print('AAC review',k,i,e,flush=True)
            if i==3:raise
    def picture_hash(f):
        return ff('-i',f,'-map','0:v:0','-c:v','copy','-f','hash','-hash','sha256','-').decode().strip()
    h=picture_hash(src)
    assert picture_hash(dest)==h
    write(work/(k+'.json'),{**q,**stats,'sha':sha(dest),'input':q['sha'],'picture':h,'cert':r['certificate'],'master':qa})
    mp.unlink()
    print('FINAL',k,sha(dest),flush=True)

def main(k):
    t=next(t for t in lessons() if t['id']==k)
    work=SYS/'scratch';work.mkdir(exist_ok=True)
    out=SYS/'films'/k;out.mkdir(parents=True,exist_ok=True)
    r,mp=voice(t,work);dest=out/(t['name']+'.mp4')
    assert r['certificate']['speaker']=='Aiden' and sha(mp)==r['certificate']['sha']
    write(work/'times.json',r)
    bind_master(r,mp)
    info=video(t,r,mp,work,dest)
    stats=audit(mp,dest,r)
    write(out/(k+'.json'),dict(id=k,sig=t['sig'],name=dest.name,sha=sha(dest),board=sha(HERE/'board.pdf'),cert=r['certificate'],master=r['master'],**info,**stats))
    shutil.copy(mp,out/(k+'.flac'))
    print('CHECKED',k,sha(dest))
if __name__=='__main__':
    if sys.argv[1]=='--finish':
        for f in sys.argv[3:]:finish(Path(f),Path(sys.argv[2]))
    else:main(sys.argv[1])
