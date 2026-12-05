"""Assemble the locked classroom cut from authenticated recordings and verify the encoded movie."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import numpy as np
import soundfile as sf
from 重配 import HERE, ROOT, clip_id, edition, sentences
sys.path.insert(0, str(HERE.parent.parent / '逐篇详讲'))
sys.path.insert(0, str(ROOT / 'tools/tts'))
from audio import clipkey, profile
from 去呼吸 import clean_teacher_audio, audit_teacher_audio
from 讲课变调 import pronunciation_targets

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(path.read_text())

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')

def download_archived(target):
    repo = os.environ['GITHUB_REPOSITORY']
    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', f'repos/{repo}/actions/{path}']))
    pinned = {47474419768: 'snow-voice-', 47474810232:'snow-evidence-voice-',
              47475594638:'snow-reviewed-english', 47477417061:'snow-polished-zh-',
              47540980303:'snow-final-new-'}
    runs = api('workflows/gaokao-continuation-pickups.yml/runs?branch=codex%2Fgaokao-continuation-lessons&per_page=100')
    for item in sorted(runs['workflow_runs'], key=lambda row: row['id']):
        if 47535626156 <= item['id'] <= 47539362280 and item['conclusion']=='success':
            pinned[item['id']] = 'snow-male-pronunciation-pickups'
    def get_run(entry):
        run, prefix = entry
        artifacts = api(f'runs/{run}/artifacts?per_page=100')['artifacts']
        count=0
        for item in artifacts:
            if item['expired'] or not item['name'].startswith(prefix) or item['size_in_bytes'] < 1000:
                continue
            folder=target / f'{run:012d}' / item['name']
            folder.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryFile() as tmp:
                subprocess.run(['gh','api',f"repos/{repo}/actions/artifacts/{item['id']}/zip"],stdout=tmp,check=True)
                with ZipFile(tmp) as z:
                    for name in z.namelist():
                        if re.fullmatch('[a-f0-9]{20,24}\\.(wav|json)',Path(name).name):
                            (folder / Path(name).name).write_bytes(z.read(name))
            count+=1
        return run,count
    with ThreadPoolExecutor(4) as pool:
        for run,count in pool.map(get_run,pinned.items()):
            print('recording archive',run,count,flush=True)

def manuscript():
    text=(HERE/'中文讲解逐字稿.md').read_text()
    cues,parts=edition(); pos=0
    for c,ss in zip(cues,parts,strict=True):
        for line in ([c['en']] if ss=='整句' else ss):
            if isinstance(line,str):
                index=text.find(line,pos)
                if index<0:
                    raise ValueError(f'Manuscript and storyboard differ: {line}')
                pos=index+len(line)
    return cues

def prepare(archive, clips):
    manuscript()
    clips.mkdir(parents=True,exist_ok=True)
    desired=sentences();identities={lang:profile(lang) for lang in ['zh','en']}
    chosen={}
    paths = sorted(archive.rglob('*.json')) + sorted((HERE/'定稿录音').glob('*.json'))
    for path in paths:
        wav=path.with_suffix('.wav')
        if not wav.is_file(): continue
        m=read(path);text=m.get('text');lang=desired.get(text)
        if not lang or identities[lang]!=m.get('profile') or m.get('lang')!=lang:continue
        if sha(wav)!=m['sha256']:raise ValueError('Voice file checksum mismatch: '+str(wav))
        # A directed take with a different pronunciation target must be re-recorded.
        if path.stem not in (clip_id(text),clipkey(lang,text)):continue
        chosen[text]=(wav,m)
    absent=[]
    for text,lang in desired.items():
        if text not in chosen:
            if lang=='en': raise ValueError('Missing approved Aiden recording: '+text)
            absent.append(text);continue
        original, metadata=chosen[text];dest=clips/(clip_id(text)+'.wav')
        if lang=='zh':
            x,rate=sf.read(original,dtype='float32')
            assert rate==24000 and x.ndim==1
            if metadata.get('cleaning')=='locked-mandarin-1':
                y=x
            else:
                y,_=clean_teacher_audio(x,rate)
            if audit_teacher_audio(y,rate):
                raise ValueError('Unresolved studio breath: '+text)
            sf.write(dest,y,rate,subtype='PCM_16')
        else:
            shutil.copyfile(original,dest)
        save(dest.with_suffix('.json'),dict(lang=lang,text=text,profile=identities[lang],
             speaker='原讲解男声' if lang=='zh' else 'Aiden',sha256=sha(dest),
             source_sha256=metadata.get('source_sha256',metadata['sha256']),
             cleaning='locked-mandarin-1' if lang=='zh' else None,
             pronunciation_targets=pronunciation_targets(text) if lang=='zh' else []))
    save(clips/'待补录.json',absent)
    if not absent:
        save(clips/'定稿复用.json',{'utterances':len(desired)})
    print('Matched',len(chosen),'Remaining',len(absent),flush=True)
    for t in absent:print(t,flush=True)

def record(missing_file, output):
    missing=read(missing_file)
    count=int(os.environ.get('CLIP_SHARDS','1')); part=int(os.environ.get('CLIP_SHARD','0'))
    output.mkdir(parents=True,exist_ok=True)
    if missing[part::count]:
        from audio import synth
        synth({},'zh',output,selected=missing)
    save(output/'recording-shard.json',{'part':part,'count':len(missing[part::count])})

def encoded_pronunciations(cues, pcm, clips, video_hash):
    from scipy.signal import correlate

    approved=read(HERE/'定稿发音复核.json')
    turns={t['text']:(c,t) for c in cues for t in c['turns'] if t['lang']=='zh'}
    directed={'我们得从这儿':'děi','得先有人':'děi',
              '这几个词一加':'yì','焦急地问':'de','目的地':'dì'}
    if len(approved['takes'])!=len(directed) or {v['phrase']:v['expected_pinyin'] for v in approved['takes']}!=directed:
        raise ValueError('Incomplete directed pronunciation set')
    replacements={'我们必须把车的去处交代清楚':2,'接下来就需要我们把这段情节写出来':8}
    if len(approved['wording'])!=len(replacements) or {v['phrase'] for v in approved['wording']}!=set(replacements):
        raise ValueError('Missing recorded replacement')
    targets=[]; wording=[]
    for take in approved['takes']+approved['wording']:
        text=take['text'];c,t=turns[text];wav=clips/(clip_id(text)+'.wav')
        m=read(wav.with_suffix('.json'))
        if m['source_sha256'] != take['source_sha256'] or sha(wav)!=m['sha256']:
            raise ValueError('Final recording differs from the reviewed pronunciation: '+text)
        if take['phrase'] not in text:
            raise ValueError('Review points to a different utterance')
        orig,sr=sf.read(wav,dtype='float32')
        assert sr==24000 and take['matched'] is True
        i,j=[round(take[k]*sr) for k in ('start','stop')]
        assert 0<=i<j<=len(orig)
        front=max(0,np.flatnonzero(np.abs(orig)>.0025)[0]-1100)
        anchor=round((c['first']/24+t['at'])*sr)+i-front
        trim=round(.025*sr)
        a,b=max(0,anchor-trim),min(len(pcm),anchor+j-i+trim)
        ref=orig[i:j].astype('float64');ref-=ref.mean()
        segment=pcm[a:b].astype('float64')
        weight=np.ones(j-i)
        energy=correlate(segment**2,weight,'valid',method='fft')-correlate(segment,weight,'valid',method='fft')**2/(j-i)
        scores=correlate(segment,ref,'valid',method='fft')/np.maximum(np.sqrt(np.maximum(0,energy))*np.linalg.norm(ref),1e-12)
        offset=int(np.argmax(scores)); score=float(scores[offset])
        if score<.82:
            raise ValueError(f'Encoded sound no longer matches reviewed studio take ({score:.3f}): '+text)
        start=(a+offset)/sr
        result=dict(take,required=True,at=round(start,4),end=round(start+(j-i)/sr,4),
                    encoded_correlation=round(score,4))
        if take['phrase'] in replacements:
            following=cues[cues.index(c)+1]
            if (c['kind'],c['num'],following['kind'],following['num'])!=('evidence',replacements[take['phrase']],'example',c['num']):
                raise ValueError('The Mandarin lead must cut straight to its English example')
            if text!=''.join(cap['text'] for cap in c['captions']):
                raise ValueError('Projected captions differ from the complete corrected turn')
            result.update(turn_at=round(c['first']/24+t['at'],4), turn_end=round(c['first']/24+t['end'],4))
            wording.append(result)
        else:
            targets.append(result)
    return dict(id='x01',video_sha256=video_hash,method=approved['method'],targets=targets,wording=wording)

def export_transcript(work,cues):
    from docx import Document

    document=Document(HERE/'雪夜被困-考生视角修订逐字稿.docx')
    paragraphs=[p.text for p in document.paragraphs]
    pos=0
    for c in cues:
        for turn in c['turns']:
            pos=paragraphs.index(turn['text'],pos)+1
    headings=[p for p in document.paragraphs if p.style.name=='Heading 1']
    sections=[c for c in cues if c['kind'] in ('preface','given','evidence','review')]
    for p,c in zip(headings,sections,strict=True):
        label=c['chapter']
        if c['kind']=='evidence':
            local=c['num'] if c['chapter']=='第一段' else c['num']-6
            label+=f' · 第{local}句'
        if not p.text.startswith(label):
            raise ValueError('Word section differs from projected chapter: '+p.text)
        sec=c['first']//24
        p.runs[0].text=f'{sec//60:02}:{sec%60:02}　'+p.runs[0].text
    file=work/'x01-transcript.docx'
    document.save(file)
    return file

def verify(work, clips=None):
    clips=clips or work.parent/'clips'
    manuscript()
    mp4=work/'x01.mp4'; cues=read(work/'timeline.json')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_chapters','-of','json',str(mp4)]))
    video=next(x for x in info['streams'] if x['codec_type']=='video')
    audio=next(x for x in info['streams'] if x['codec_type']=='audio')
    frames=int(video['nb_frames'])
    assert frames==sum(c['frames'] for c in cues) and cues[-1]['silentHoldFrames']==48
    assert (video['width'],video['height'],video['avg_frame_rate'])==(1920,1080,'24/1')
    assert int(audio['sample_rate'])==48000 and abs(float(audio['duration'])-frames/24)<.045
    hashes=subprocess.check_output(['ffmpeg','-v','error','-xerror','-ss',str((frames-60)/24),'-i',str(mp4),'-an','-f','framemd5','-'],text=True)
    tail=[v.rsplit(',',1)[-1].strip() for v in hashes.splitlines() if not v.startswith('#')]
    if len(tail)<49 or len(set(tail[-49:]))!=1:
        raise ValueError(f'Last 48 frames differ from last content frame: {len(set(tail[-49:]))}')
    decoded=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(mp4),'-vn','-ar','24000','-ac','1','-f','s16le','-'])
    y=np.frombuffer(decoded,dtype='<i2').astype(np.float32)/32768
    ending=round(frames/24*24000);silent=y[ending-48000:ending]
    assert silent.size==48000 and not silent.any()
    checks=0
    for c in cues:
        for tr in c['turns']:
            if tr['lang']!='zh':continue
            begin,end=[round((c['first']/24+tr[key])*24000) for key in ('at','end')]
            flags=audit_teacher_audio(y[begin:end],24000)
            if flags:
                raise ValueError(f"Breath in final AAC at {begin/24000:.2f}: {flags} {tr['text']}")
            checks+=1
    assert checks and [c['num'] for c in cues if c['kind']=='example']==list(range(1,12))
    video_hash=sha(mp4)
    preport=encoded_pronunciations(cues,y,clips,video_hash)
    pronunciations=work/'pronunciation-checked.json'
    save(pronunciations,preport)
    shutil.copyfile(HERE/'中文讲解逐字稿.md',work/'manuscript.md')
    word=export_transcript(work,cues)
    save(work/'video-checked.json',dict(id='x01',title='雪夜被困',paper='2026年 新课标Ⅰ卷',bytes=mp4.stat().st_size,
         sha256=video_hash,pronunciation_sha256=sha(pronunciations),
         word_sha256=sha(word),checked_wording=len(preport['wording']),
         checked_pronunciations=len(preport['targets']),required_pronunciations=len(preport['targets']),frames=frames,held_frames=48,hold_seconds=2,silent_tail_peak=0,
         manuscript_sha256=sha(work/'manuscript.md'),series_edition='snow-final-954a2851',zh_turns_checked=checks))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['download','prepare','record','verify'])
    parser.add_argument('files',type=Path,nargs='+')
    args=parser.parse_args()
    {'download':download_archived,'prepare':prepare,'record':record,'verify':verify}[args.action](*args.files)
