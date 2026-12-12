"""Render the reading slides and check the final video independently of synthesis."""
import json,fitz,math,subprocess as sp,numpy as np
from PIL import Image
def decode(p):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(p),'-vn','-ar','48000','-ac','1','-f','f32le','-']),dtype='<f4')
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
