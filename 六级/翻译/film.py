"""Use the existing CET narrator and verify BOTH intermediate MP3 and decoded final AAC."""
from corpus import *
import os,subprocess as sp,math,fitz,shutil,difflib
import numpy as np
SYS=Path.cwd()
sys.path.insert(0,str(ROOT/'六级作文'/'tools'))
import make_audio as A
from make_audio import G
from 去呼吸 import breath_check
from qa import diff
import soundfile as sf
import pyloudnorm as pyln
def run(*cmd):
    return sp.check_output([str(c) for c in cmd])
def ff(*args):
    return run('ffmpeg','-nostdin','-loglevel','error','-y',*args)
def write(p,obj):
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=1,default=float)+'\n')
DICT={
'Tiangong':'tjɛnɡˈʊŋ','Guangdong':'ɡwɑŋdˈʊŋ','BeiDou':'bˈAdˌO','Yangshan':'jˈɑŋʃˌɑn','Shenzhou':'ʃˈɛnʤˌO','Liwei':'lˈiwˌA','Zhai':'ʤˈI','Zhigang':'ʤˈiɡˌɑŋ',
"Chang'e":'ʧˈɑŋə','Zhou':'ʤˈO','Qinghai':'ʧˈɪŋhˌI','Qinghai-Tibet':'ʧˈɪŋhˌI tɪbˈɛt','Loess':'lˈOəs','loess':'lˈOəs','Qin':'ʧˈɪn','Yunnan-Guizhou':'junˈɑn ɡwˈAʤˌO','Guizhou':'ɡwˈAʤˌO','Yunnan':'junˈɑn','Lugou':'lˈuɡˌO','Yongding':'jˈʊŋdˌɪŋ','Nanjing':'nˌɑnʤˈɪŋ','Tianjin':'tjˈɛnʤˌɪn','Pukou':'pˈukˌO','Xingye':'ʃˈɪŋjˌɛ',"Yan'an":'jˌɛnˈɑn','Shaanxi':'ʃˈɑnʃˌi','Jinggangshan':'ʤˌɪŋɡɑŋʃˈɑn','Jiangxi':'ʤjˈɑŋʃˌi','Hainan':'hˈInˌɑn','Lancang':'lˈɑntsˌɑŋ','Zedong':'zəˈdʊŋ','Zhu':'ʤˈu','De':'dˈə'}
class Reader(G.Pronouncer):
    def read_text(self,s,key=None):
        for old,new in (('5G','five G'),('AI-assisted','AI assisted'),('July 23, 1921','July twenty-third, nineteen twenty-one'),('1192','eleven ninety-two'),('Tianjin-Pukou','Tianjin to Pukou'),('Shanghai-Nanjing','Shanghai to Nanjing'),('Guangdong-Hong Kong-Macao','Guangdong Hong Kong Macao')):
            s=s.replace(old,new)
        # Keep the short introductory phrase attached to the wedding sentence.
        if key=='tr202406-1:4': s=s.replace('At the wedding, the','At the wedding the')
        t=super().read_text(s,key)
        assert not re.search(r'[0-9]',t),t
        return t
def voice(t,work):
    v=json.loads((G.HERE/'voices.json').read_text())[A.VOICE]
    v.update(lead_in=7.8,gapless_mp3=True)
    p=dict(id='tr'+t['id'],paper='CET6',passage='Translation',sents=[[l['en'] for l in t['lines']]])
    G.ANN=work
    (work/(p['id']+'.txt')).write_text(''.join(f"{n} {clean(l['zh'])}\n" for n,l in enumerate(t['lines'],1)))
    pron=Reader();pron.lexicon.update(DICT)
    pron.lexicon['AI']='ˌAˈI'
    pron.sentence.update({
        'tr202406-1:4': {'wedding':'wˈɛdɪŋ','bow':'bˈW'},
        'tr202506-1:2': {'and':'ænd'},
        'tr202606-3:3': {'assistants':'əsˈɪstənts'},
        'tr202512-2:3': {'aerospace':'ˈɛɹOspˌAs','engineering':'ˌɛnʤənˈɪɹɪŋ'},
    })
    for n,s in enumerate(p['sents'][0],1):print(t['id'],n,pron.read_text(s,p['id']+':'+str(n)),flush=True)
    out=work/'audio'
    engine=G.Engine()
    # Retry the unchanged words at a near-identical speaking rate only on a rejected encode.
    # Run the same breath, loudness, buzz and clipping checks on every attempt.
    for rate in (.95,.94,.965,.93,.96,.92):
        try:
            r=A.render_with_fallback(p,dict(v,speed=rate),engine,pron,out)
            print('accepted voice speed',rate)
            break
        except G.AudioVerificationError as err:
            print('audio rejected',rate,err)
            if rate==.92: raise
    mp=work/r['file']
    assert not G.certificate_problems(r,mp),G.certificate_problems(r,mp)
    return r,mp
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
    peak=20*np.log10(abs(y).max())
    vol=pyln.Meter(48000).integrated_loudness(y.copy())
    assert abs(vol+16)<.7 and peak<=-1,(vol,peak)
    errors=breath_check(y,48000);count=len(errors)
    assert count==0 and not errors,(count,errors)
    buzz,db,errors=A.D.check(y,48000,r['sentences'])
    assert not errors,errors
    z=np.frombuffer(ff('-i',dest,'-vn','-ac',1,'-ar',16000,'-f','f32le','-'),np.float32)
    d=next((G.HERE/'models').glob('sherpa-onnx-nemo-parakeet*'))
    asr=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=str(d/'encoder.int8.onnx'),decoder=str(d/'decoder.int8.onnx'),joiner=str(d/'joiner.int8.onnx'),tokens=str(d/'tokens.txt'),model_type='nemo_transducer',num_threads=3)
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
        edits=diff(s['read'],h)[2]
        print('ASR',s['k'],rho,h,edits,flush=True)
        checked.append({**s,'asr':h,'edits':edits,'correlation':round(rho,6)})
    return dict(final_lufs=round(vol,2),peak_db=round(float(peak),2),breaths=int(count),buzz_db=round(float(db),2),segments=checked)
def main(k):
    t=next(t for t in lessons() if t['id']==k)
    work=SYS/'scratch';work.mkdir(exist_ok=True)
    out=SYS/'films'/k;out.mkdir(parents=True,exist_ok=True)
    r,mp=voice(t,work);dest=out/(t['name']+'.mp4')
    write(work/'times.json',r)
    info=video(t,r,mp,work,dest)
    stats=audit(mp,dest,r)
    write(out/(k+'.json'),dict(id=k,sig=t['sig'],name=dest.name,sha=sha(dest),board=sha(HERE/'board.pdf'),cert=r['certificate'],**info,**stats))
    shutil.copy(mp,out/(k+'.mp3'))
    print('CHECKED',k,sha(dest))
if __name__=='__main__':main(sys.argv[1])
