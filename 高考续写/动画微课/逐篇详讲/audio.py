"""Produce, clean and check the real recordings before constructing the timeline."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import wave
import numpy as np
import soundfile as sf
from lesson import HERE, ROOT, load, save
sys.path[:0]=[str(ROOT/'tools/tts'),str(ROOT/'高考语法填空/tools'),str(ROOT/'雅思/学术阅读/tools'),str(HERE.parent/'雪夜被困/自然配音')]
from 去呼吸 import clean_teacher_audio, audit_teacher_audio
from aiden_profile import IDENTITY,SPEAKER,DIRECTION
from 字幕切分 import subtitles
from 讲课变调 import teaching_tones, take_text, pronunciation_targets

RATE=24000
FPS=24
TEACHER=ROOT/'高考语法填空/tts/音色/用户本人_2.json'
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def lines(t):
    # Leave punctuation inside each spoken breath group. Never add a recorded inhale at a join.
    groups=[]
    for m in re.finditer(r'.+?(?:[。？！!?]+[”’」』）】]*|$)', t, flags=re.S):
        sentence=m.group()
        # Long, multi-clause explanations can exceed a comfortable continuous take.
        # Keep each printed character and cut only at a natural clause boundary.
        while len(sentence)>80:
            marks=[b.end() for b in re.finditer(r'[，；：,;:][”’」』）】]*',sentence) if 18<=b.end()<len(sentence)]
            if not marks:
                break
            cut=max((n for n in marks if n<=70),default=marks[0])
            groups.append(sentence[:cut])
            sentence=sentence[cut:]
        groups.append(sentence)
    return groups
def storyboard(d):
    pages=[]
    def card(part,topic,label,en,zh,talk,scene,phrase=''):
        pages.append(dict(part=part,topic=topic,label=label,en=en,zh=zh,talk=talk,scene=scene,phrase=phrase))
    card('审题',d['title'],'原题留下的问题','','',[('zh',d['story']['intro'])],0)
    for p in (1,2):
        part=['第一段','第二段'][p-1]; start=d['starts'][p-1]
        card(part,'从题给段首接着写','题给段首',start['en'],start['zh'],[('zh',d['story'][['first','second'][p-1]])],p-1)
        for r in [r for r in d['rows'] if r['paragraph']==p]:
            where=part+' · 第'+str(r['number'])+'句'; ref=d['refs'][r['source']]
            par,num=r['source'].split('.')
            card(where,r['question'],f'原文第{par}段 · 第{num}句',ref['en'],ref['zh'],[('zh',r['why']),('zh',r.get('lead') or '那我们就可以这样写：')],p-1)
            card(where,'把这个动作写进续写','我们写的这句话',r['en'],r['zh'],[('en',r['en'])],p)
            card(where,'这几个词在句子里起什么作用','句子里的表达',r['phrase'],r['phrase_zh'],[('en',r['phrase']),('zh',r['craft'])],p)
            card(where,'写到这里，前后怎样接上了','回看我们写的这句话',r['en'],r['zh'],[('zh',r['credit'])],p,r['phrase'])
    e=d['ending']
    card('收笔','回到开头，看看事情走到了哪一步','回看故事','',e['problem'],[('zh',e['problem']),('zh',e['action'])],2)
    card('收笔','留给下一次续写的问题','写完想一想','',e['question'],[('zh',e['echo']),('zh',e['question'])],2)
    for page in pages:
        turns=[]
        for lang,t in page['talk']:
            values=lines(t) if lang=='zh' else [t]
            if ''.join(values)!=t:raise ValueError('Split discarded text: '+t)
            turns.extend((lang,v) for v in values if v.strip())
        page['talk']=turns
    return pages

def pron(text):
    return teaching_tones(text)
def readings(x, sr, text):
    targets = pronunciation_targets(text)
    if not targets:
        return []
    from 续写读音 import check_teacher_readings
    results = check_teacher_readings(x, sr, text)
    if not results:
        results = [dict(text=t['character'], expected=t['pinyin'], observed=None, start=None, stop=None,
                        matched=False) for t in targets]
    # The user's corrections concern modal 得, 一加 and both grammatical/place readings of 地.
    # A complement (e.g. 看得见) gets a listening note without a forced retake.
    for r in results:
        r['required'] = r['expected'] in ('děi', 'yì', 'jiā') or (r['text']=='地' and r['expected'] in ('de','dì'))
    return results


def needs_reading_pickup(results):
    return any(r['required'] and not r['matched'] for r in results)


def retake_prompt(text, results):
    # Give a stubborn modal verb another synthesis input; only the measured sound can pass.
    for r in sorted(results, key=lambda v:v.get('index',-1), reverse=True):
        i = r.get('index')
        if i is not None and r['expected']=='děi' and not r['matched'] and text[i]=='得':
            text=text[:i]+'děi'+text[i+1:]
    return pron(text)


def clipkey(lang,text):
    return hashlib.sha256(('clean-teacher-aiden-1\n'+lang+'\n'+(take_text(text) if lang=='zh' else text)).encode()).hexdigest()[:24]
def profile(lang): return IDENTITY if lang=='en' else sha(TEACHER)
def shard_texts(d, lang, selected=None):
    unique = dict.fromkeys(selected if selected is not None else
                           (text for page in storyboard(d) for speaker, text in page['talk'] if speaker == lang))
    count = int(os.environ.get('CLIP_SHARDS', '1'))
    part = int(os.environ.get('CLIP_SHARD', '0'))
    if not 0 <= part < count:
        raise ValueError('Invalid voice shard')
    return list(unique)[part::count]


def signed_take(folder, lang, text):
    wav = folder / (clipkey(lang, text) + '.wav')
    meta = wav.with_suffix('.json')
    if not wav.is_file() or not meta.is_file():
        return None
    try:
        m = load(meta)
        if not (m.get('text') == text and m.get('lang') == lang and
                m.get('profile') == profile(lang) and m.get('sha256') == sha(wav)):
            return None
        info = sf.info(wav)
        if info.samplerate != RATE or info.channels != 1 or info.frames <= 0:
            return None
        if lang == 'zh' and m.get('spoken', pron(text)) != pron(text):
            return None
        return m
    except (ValueError, OSError, RuntimeError):
        return None


def restore_voices(d, lang, dest, previous):
    import shutil
    dest.mkdir(parents=True, exist_ok=True)
    texts = shard_texts(d, lang)
    restored = 0
    for t in texts:
        m = signed_take(previous, lang, t)
        if m is None:
            continue
        old = previous / (clipkey(lang,t) + '.wav')
        target = dest / old.name
        if lang == 'zh':
            # Re-check old takes under the current cleanup standard. Direction changes must be re-recorded.
            x, sr = sf.read(old, dtype='float32')
            recognized = readings(x, sr, t)
            if needs_reading_pickup(recognized):
                continue
            if audit_teacher_audio(x, sr):
                x, removed = clean_teacher_audio(x, sr)
                if audit_teacher_audio(x, sr):
                    continue
                sf.write(target, x, sr, subtype='PCM_16')
                m['removed_breaths'] = m.get('removed_breaths', 0) + len(removed)
            else:
                shutil.copyfile(old, target)
            m.update(spoken=pron(t), pronunciation_targets=pronunciation_targets(t), measured_readings=recognized)
        else:
            shutil.copyfile(old, target)
        m['sha256'] = sha(target)
        save(target.with_suffix('.json'), m)
        restored += 1
    print(f'{lang}: restored {restored}/{len(texts)} exact takes')
    return len(texts) - restored


def synth(d,lang,out,selected=None,retry=0):
    import torch
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(min(4,len(os.sched_getaffinity(0))))
    settings=dict(device_map='cpu',dtype=torch.float32,attn_implementation='sdpa')
    out.mkdir(parents=True,exist_ok=True);cache=Path(os.environ.get('RUNNER_TEMP','/tmp'))
    if lang=='zh':
        import 挑参考 as ref
        cfg=load(TEACHER)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/Path(cfg['source']).name
            subprocess.run(['curl','-fsSL','--retry','5','-o',str(file),cfg['source_url']],check=True)
            ref_audio=ref.build_ref(ref.decode(file),cfg['spans'])
        model=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base',**settings)
        prompt=model.create_voice_clone_prompt(ref_audio=(ref_audio,ref.SR),ref_text=cfg['ref_text'])
    else:
        from aiden_model import restore
        model=Qwen3TTSModel.from_pretrained(str(restore(cache/'ielts-aiden-model')),**settings)
    for t in shard_texts(d, lang, selected):
        k=clipkey(lang,t);wav=out/(k+'.wav');meta=wav.with_suffix('.json')
        if not retry and signed_take(out,lang,t):
            continue
        units=len(re.findall('[一-龥]',t)) if lang=='zh' else len(t.split())
        voice_input=pron(t) if lang=='zh' else t
        for attempt in range(3):
            torch.manual_seed(int(k[:6],16)+attempt+retry*41)
            with torch.inference_mode():
                if lang=='zh':
                    audio,sr=model.generate_voice_clone(text=voice_input,language='Chinese',voice_clone_prompt=prompt,max_new_tokens=min(1800,100+12*len(t)))
                else:
                    audio,sr=model.generate_custom_voice(text=t,language='English',speaker=SPEAKER,instruct=DIRECTION,max_new_tokens=min(1500,95+16*units))
            x=np.asarray(audio[0],dtype=np.float32)
            if sr!=RATE or not np.isfinite(x).all() or not x.size or abs(x).max()<.012: continue
            if lang=='zh':x,removed=clean_teacher_audio(x,sr)
            else:removed=[]
            active=np.flatnonzero(abs(x)>.0025)
            if len(active)==0:continue
            x=x[max(0,active[0]-int(.035*sr)):active[-1]+int(.055*sr)].copy()
            if not max(.15,units*(.09 if lang=='zh' else .12)) < len(x)/sr < 2.7+units*(.78 if lang=='zh' else 1.06):continue
            ramp=min(100,len(x)//2)
            x[:ramp]*=np.linspace(0,1,ramp);x[-ramp:]*=np.linspace(1,0,ramp)
            x*=min(.87/max(abs(x)),.098/max(.002,np.sqrt(np.mean(x**2))))
            if lang=='zh' and audit_teacher_audio(x,sr):continue
            # Archive pickups invoked without an episode use the Snow Night master review.
            recognized=readings(x,sr,t) if lang=='zh' and d else []
            repair_source=None
            if needs_reading_pickup(recognized):
                print('Reading pickup', [(r['expected'],r['observed']) for r in recognized if r['required'] and not r['matched']],flush=True)
                if attempt<2:
                    voice_input=retake_prompt(t,recognized)
                    continue
                from 续写读音 import fix_teacher_readings
                repaired=fix_teacher_readings(x,sr,t,recognized,speaker_profile=profile('zh'))
                if repaired is None or repaired.shape!=x.shape or not np.isfinite(repaired).all():
                    continue
                recognized=readings(repaired,sr,t)
                if needs_reading_pickup(recognized) or audit_teacher_audio(repaired,sr):
                    continue
                repair_source=hashlib.sha256(x.astype('<f4').tobytes()).hexdigest()
                x=repaired
            sf.write(wav,x,sr,subtype='PCM_16')
            save(meta,dict(text=t,spoken=pron(t) if lang=='zh' else t,pronunciation_targets=pronunciation_targets(t),lang=lang,profile=profile(lang),sha256=sha(wav),seconds=len(x)/sr,removed_breaths=len(removed),measured_readings=recognized,synthesis_input=voice_input,pre_repair_pcm_sha256=repair_source))
            break
        else:raise ValueError(f'{lang}: recording needs review: {t}')
        print(k,t,flush=True)
def mix(d,clips,out):
    out.mkdir(parents=True,exist_ok=True);pages=storyboard(d);first=0
    with wave.open(str(out/'voice.wav'),'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        for pg in pages:
            pg['first']=first;offset=0;pg['captions']=[];pg['turns']=[]
            for idx,(lang,t) in enumerate(pg['talk']):
                k=clipkey(lang,t);path=clips/(k+'.wav');m=load(path.with_suffix('.json'))
                assert (m['profile'],m['text'],m['lang'],m['sha256'])==(profile(lang),t,lang,sha(path))
                x,sr=sf.read(path,dtype='int16');assert sr==RATE and x.ndim==1
                if lang == 'zh' and (m.get('spoken') != pron(t) or audit_teacher_audio(x.astype(np.float32)/32768, sr)):
                    raise ValueError('中文录音需要补录：' + t)
                pg['turns'].append(dict(lang=lang,text=t,start=offset,stop=offset+len(x)))
                pg['captions'].extend([dict(at=offset/RATE+at,text=line) for at,line in (subtitles(t,x.astype(np.float32)/32768,sr) if lang=='zh' else [(0,pg['zh'])])])
                f.writeframesraw(x.astype('<i2').tobytes());offset+=len(x)
                # Pause for the idea or the question, without replacing it with any noise.
                if idx+1<len(pg['talk']):
                    sec=.20 if t.endswith(('，','；','：',',',';',':')) else .46 if t.endswith(('？','?')) else .31
                    pad=round(sec*RATE);f.writeframesraw(bytes(2*pad));offset+=pad
            last=pg is pages[-1];pause=0 if last else round(RATE*(.53 if pg['label']=='回看我们写的这句话' else .32))
            pg['frames']=math.ceil((offset+pause)/(RATE//FPS))
            f.writeframesraw(bytes(2*(pg['frames']*(RATE//FPS)-offset)));first+=pg['frames']
        f.writeframesraw(bytes(2*RATE*2))
    save(out/'timeline.json',pages)
def master_pickups(work):
    """Listen for residual breath in the same AAC samples and time ranges used by the video."""
    output=subprocess.check_output(['ffmpeg','-v','error','-i',str(work/'master.m4a'),'-vn','-ac','1',
                                    '-ar',str(RATE),'-f','f32le','-'])
    pcm=np.frombuffer(output,np.float32)
    flagged={}
    checked=[]
    for page in load(work/'timeline.json'):
        base=page['first']*(RATE//FPS)
        for turn in page['turns']:
            if turn['lang']!='zh':
                continue
            samples=pcm[base+turn['start']:base+turn['stop']]
            items=readings(samples,RATE,turn['text'])
            if items:
                checked.append(dict(text=turn['text'],at=(base+turn['start'])/RATE,readings=items))
            if needs_reading_pickup(items) or audit_teacher_audio(samples,RATE):
                flagged[turn['text']]=True
    save(work/'pronunciation-checked.json',checked)
    save(work/'retake-zh.json',list(flagged))
    print(f'Chinese turns requiring a different take after AAC mastering: {len(flagged)}',flush=True)
    return len(flagged)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['en','zh','mix','restore','inspect','retake']);p.add_argument('lesson',type=Path);p.add_argument('clips',type=Path);p.add_argument('out',type=Path,nargs='?');a=p.parse_args()
    d=load(a.lesson)
    if a.action=='restore':
        pending = restore_voices(d, os.environ['LANG_ID'], a.clips, a.out)
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            print(f'pending={pending}', file=out)
    elif a.action=='inspect':
        pending=master_pickups(a.out)
        if 'GITHUB_OUTPUT' in os.environ:
            with open(os.environ['GITHUB_OUTPUT'],'a') as f:
                print(f'pending={pending}',file=f)
    elif a.action=='retake':
        selected=load(a.out/'retake-zh.json')
        if selected:
            synth(d,'zh',a.clips,selected=selected,retry=int(os.environ.get('RETAKE_ROUND','1')))
    elif a.action=='mix':mix(d,a.clips,a.out)
    else:synth(d,a.action,a.clips)
