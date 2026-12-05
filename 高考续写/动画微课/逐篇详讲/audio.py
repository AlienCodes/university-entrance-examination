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
from lesson_storyboard import lines, storyboard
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
def pron(text):
    return teaching_tones(text)
def readings(x, sr, text, episode=None):
    targets = pronunciation_targets(text)
    check_name = episode == 'x20' and '彼得' in text
    if not targets and not check_name:
        return []
    results = []
    if targets:
        from 续写读音 import check_teacher_readings
        results = check_teacher_readings(x, sr, text)
    if targets and not results:
        results = [dict(text=t['character'], expected=t['pinyin'], observed=None, start=None, stop=None,
                        matched=False) for t in targets]
    if check_name:
        if sr != RATE:
            raise ValueError('姓名核音要求制片原始24kHz采样')
        from 续写彼得核音 import audit_turn
        for name in audit_turn(x, text, 0):
            results.append(dict(text='彼得', index=name['character_index']+1, expected='bǐ dé',
                                observed=' '.join(name.get('decoded', [])) or None, matched=name['matched'],
                                start=name['start'], stop=name['stop'], name_evidence=name))
    # The user's corrections concern modal 得, 一加 and both grammatical/place readings of 地.
    # A complement (e.g. 看得见) gets a listening note without a forced retake.
    for r in results:
        r['required'] = r['expected'] in ('děi', 'yì', 'jiā', 'bǐ dé') or (r['text']=='地' and r['expected'] in ('de','dì'))
    return results


def needs_reading_pickup(results):
    return any(r['required'] and not r['matched'] for r in results)


def retake_prompt(text, results, name_variant=1):
    # Give a stubborn modal verb another synthesis input; only the measured sound can pass.
    for r in sorted(results, key=lambda v:v.get('index',-1), reverse=True):
        i = r.get('index')
        if i is not None and r['text']=='彼得' and not r['matched'] and text[i-1:i+1]=='彼得':
            rendering = ('彼得', '彼德', '比德')[name_variant % 3]
            text = text[:i-1] + rendering + text[i+1:]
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
            recognized = readings(x, sr, t, d['id'])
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
    run_attempt = int(os.environ.get('GITHUB_RUN_ATTEMPT', '1'))
    for t in shard_texts(d, lang, selected):
        k=clipkey(lang,t);wav=out/(k+'.wav');meta=wav.with_suffix('.json')
        name_turn = lang=='zh' and d and d.get('id')=='x20' and '彼得' in t
        saved = signed_take(out,lang,t) if not retry else None
        if saved and (not name_turn or
                      sum(r['text']=='彼得' and r['matched'] for r in saved.get('measured_readings', [])) == t.count('彼得')):
            continue
        units=len(re.findall('[一-龥]',t)) if lang=='zh' else len(t.split())
        voice_input=pron(t) if lang=='zh' else t
        for attempt in range(5 if name_turn else 3):
            torch.manual_seed(int(k[:6],16) + attempt + retry*41 + (run_attempt-1)*1009)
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
            recognized=readings(x,sr,t,d['id']) if lang=='zh' and d else []
            repair_source=None
            if needs_reading_pickup(recognized):
                print('Reading pickup', [(r['expected'],r['observed']) for r in recognized if r['required'] and not r['matched']],flush=True)
                if any(r['text']=='彼得' and not r['matched'] for r in recognized):
                    voice_input=retake_prompt(t,recognized,name_variant=attempt+1)
                    continue
                if attempt<2:
                    voice_input=retake_prompt(t,recognized)
                    continue
                from 续写读音 import fix_teacher_readings
                repaired=fix_teacher_readings(x,sr,t,recognized,speaker_profile=profile('zh'))
                if repaired is None or repaired.shape!=x.shape or not np.isfinite(repaired).all():
                    continue
                recognized=readings(repaired,sr,t,d['id'])
                if needs_reading_pickup(recognized) or audit_teacher_audio(repaired,sr):
                    continue
                repair_source=hashlib.sha256(x.astype('<f4').tobytes()).hexdigest()
                x=repaired
            sf.write(wav,x,sr,subtype='PCM_16')
            save(meta,dict(text=t,spoken=pron(t) if lang=='zh' else t,pronunciation_targets=pronunciation_targets(t),lang=lang,profile=profile(lang),sha256=sha(wav),seconds=len(x)/sr,removed_breaths=len(removed),measured_readings=recognized,synthesis_input=voice_input,pre_repair_pcm_sha256=repair_source))
            break
        else:raise ValueError(f'{lang}: recording needs review: {t}')
        print(k,t,flush=True)
def mix(d, clips, out):
    from pacing import pace_take, edge_silence, transition_ms, acoustic_subtitles
    out.mkdir(parents=True, exist_ok=True)
    pages = storyboard(d)
    retimed = out/'pacing-transitions.json'
    margins = load(retimed) if retimed.is_file() else {}
    talks = [turn for page in pages for turn in page['talk']]
    first = number = 0
    with wave.open(str(out/'voice.wav'), 'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        for pg in pages:
            pg.update(first=first, captions=[], turns=[])
            offset = 0
            for idx, (lang,t) in enumerate(pg['talk']):
                path = clips/(clipkey(lang,t)+'.wav')
                m = load(path.with_suffix('.json'))
                assert (m['profile'],m['text'],m['lang'],m['sha256'])==(profile(lang),t,lang,sha(path))
                x,sr = sf.read(path,dtype='int16')
                assert sr == RATE and x.ndim == 1
                events, risks = [], []
                if lang == 'zh':
                    if m.get('spoken') != pron(t) or audit_teacher_audio(x.astype(np.float32)/32768, sr):
                        raise ValueError('中文录音需要补录：' + t)
                    x, events, risks = pace_take(x,sr,t)
                turn = dict(lang=lang,text=t,start=offset,stop=offset+len(x),pacing=events,pacing_risks=risks)
                pg['turns'].append(turn)
                caps = subtitles(t,x.astype(np.float32)/32768,sr) if lang=='zh' else [(0,pg['zh'])]
                if lang == 'zh':
                    caps = acoustic_subtitles(caps,events,sr)
                pg['captions'].extend(dict(at=offset/RATE+at,text=line) for at,line in caps)
                f.writeframesraw(x.astype('<i2').tobytes())
                offset += len(x)
                number += 1
                if number < len(talks):
                    next_lang,next_text = talks[number]
                    next_path = clips/(clipkey(next_lang,next_text)+'.wav')
                    head, _ = sf.read(next_path, frames=sr//2, dtype='int16')
                    trailing = edge_silence(x,sr,head=False)
                    leading = edge_silence(head,sr,head=True)
                    changed_page = idx+1 == len(pg['talk'])
                    goal = transition_ms(lang,t,next_lang,changed_page)
                    pad = max(0,round(sr*goal/1000)-trailing-leading)
                    if str(number) in margins:
                        # The decoded master rejected native edge silence here. Give the
                        # two words a complete digital gap plus one AAC frame of guard.
                        pad = round(sr * (goal/1000 + 1024/48000))
                    if changed_page:
                        pad += -(offset+pad) % (RATE//FPS)
                    center = len(x)+pad//2 if pad else len(x)-trailing+(trailing+leading)//2
                    events.append(dict(kind='transition',center=center,
                                       target_ms=goal,added_ms=round(pad*1000/sr,2)))
                    f.writeframesraw(bytes(2*pad))
                    offset += pad
            # Keep the last word and the encoder's filter response on the spoken
            # page. The following 48 frames are a separate, silent picture hold.
            guard = 3 * (RATE//FPS) if pg is pages[-1] else 0
            pg['frames'] = math.ceil((offset+guard)/(RATE//FPS))
            f.writeframesraw(bytes(2*(pg['frames']*(RATE//FPS)-offset)))
            first += pg['frames']
        f.writeframesraw(bytes(2*RATE*2))
    save(out/'timeline.json',pages)


def master_pickups(work, d=None, clips=None, *, remix_count=0):
    """Listen for residual breath in the same AAC samples and time ranges used by the video."""
    episode = d["id"] if d is not None else None
    output=subprocess.check_output(['ffmpeg','-v','error','-i',str(work/'master.m4a'),'-vn','-ac','1',
                                    '-ar',str(RATE),'-f','f32le','-'])
    pcm=np.frombuffer(output,np.float32)
    flagged={}
    checked=[]
    from 续写得字语流 import write_turn, write_manifest
    de_directory = work / 'de-context-review'
    de_turns = []
    from pacing import measure
    pages = load(work/'timeline.json')
    pacing_report, pacing_pickups = measure(pcm,RATE,pages,FPS)
    transitions = [e for e in pacing_report['events'] if e['kind']=='transition']
    margins = {str(i):round(e['target_ms']-e['quiet_ms']+24) for i,e in enumerate(transitions,1)
               if e['quiet_ms']+12 < e['target_ms']}
    if margins:
        path = work/'pacing-transitions.json'
        existing = load(path) if path.is_file() else {}
        if d is None or clips is None or remix_count >= 4 or set(existing).intersection(margins):
            raise ValueError(f'需要调整转场静音以适配最终响度：{margins}')
        # A change in gain can uncover an additional near-threshold boundary.
        # Reuse the source takes, and remeasure every encoded transition again.
        save(path,{**existing, **margins})
        mix(d,clips,work)
        from 成片响度 import master
        master(work, exact_hold=True)
        return master_pickups(work,d,clips,remix_count=remix_count+1)
    hold_start = (pages[-1]['first']+pages[-1]['frames'])*(RATE//FPS)
    hold = pcm[hold_start:hold_start+2*RATE]
    if len(hold) != 2*RATE or abs(hold).max() >= .001:
        raise ValueError(f'最终AAC片尾有 {len(hold)} 个样本，峰值 {abs(hold).max(initial=0)}')
    flagged.update(dict.fromkeys(pacing_pickups,True))
    for page in pages:
        base=page['first']*(RATE//FPS)
        for turn in page['turns']:
            if turn['lang']!='zh':
                continue
            samples=pcm[base+turn['start']:base+turn['stop']]
            items=readings(samples,RATE,turn['text'],episode)
            if '得' in turn['text']:
                de_turns.append(write_turn(de_directory, len(de_turns)+1, samples, RATE,
                                           turn['text'], (base+turn['start'])/RATE, items))
            if items:
                checked.append(dict(text=turn['text'],at=(base+turn['start'])/RATE,readings=items))
            if needs_reading_pickup(items) or audit_teacher_audio(samples,RATE):
                flagged[turn['text']]=True
    write_manifest(de_directory, work/'master.m4a', de_turns)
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
        pending=master_pickups(a.out,d,a.clips)
        if 'GITHUB_OUTPUT' in os.environ:
            with open(os.environ['GITHUB_OUTPUT'],'a') as f:
                print(f'pending={pending}',file=f)
    elif a.action=='retake':
        selected=load(a.out/'retake-zh.json')
        if selected:
            synth(d,'zh',a.clips,selected=selected,retry=int(os.environ.get('RETAKE_ROUND','1')))
    elif a.action=='mix':mix(d,a.clips,a.out)
    else:synth(d,a.action,a.clips)
