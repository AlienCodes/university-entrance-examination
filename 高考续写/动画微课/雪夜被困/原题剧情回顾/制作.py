"""Insert the illustrated original-story recap between two verified keyframes of the released film."""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from docx import Document
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / '自然配音'))
sys.path.insert(0, str(ROOT / 'tools/tts'))
from 字幕切分 import subtitles
from 去呼吸 import audit_teacher_audio

FPS, RATE = 24, 24000
HEAD, TAIL, BASE_FRAMES = 416, 1255, 21373
BASE_SHA = '85aa1c122a4c9569070d762d5abafb833330815694c0d57d31ffca196885a4e6'
WORD_SHA = '85af4db4f8ecc34e45cdcbfa72f2ff286ff3b82f4b29534a8917f5f6314236c3'
FONTS = Path('/usr/share/fonts/opentype/noto')
PAPER, INK, MUTED = '#f6f1e6', '#142f34', '#4d6764'
GOLD, RUST = '#e3b06d', '#ad492d'
SERIF, SANS, BOLD = 'NotoSerifCJK-Bold.ttc', 'NotoSansCJK-Regular.ttc', 'NotoSansCJK-Bold.ttc'
CHUN = '，。！？：；、'
ROW_TOP = (141, 537)
ART_X, ART_W, ART_H = 1050, 725, 369
FOOTER = 926
VOICE_LEAD = 3
# Fractions of vertical excess kept above the crop, chosen from each actual painting.
CROP_Y = [.38,.54,.53,.66,.54,.56,.48,.54,.45,.53,.40,.39,.57,.40]
SEG_NAMES = ('01-snow-night-full.mp4', '02-original-story-recap.mp4', '03-snow-night-transcript.docx')


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def ff(*args):
    subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', *map(str,args)], check=True)


def probe(path, *args):
    raw = subprocess.check_output(['ffprobe', '-v', 'error', *args, '-of', 'json', str(path)])
    return json.loads(raw)


def media(path):
    return probe(path, '-show_streams', '-show_format', '-show_chapters')


def video_frames(path):
    return int(probe(path, '-select_streams', 'v:0', '-show_entries', 'stream=nb_frames')['streams'][0]['nb_frames'])


def fmt_time(frames):
    sec = int(frames / FPS)
    return f'{sec//60:02}:{sec%60:02}'


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size, index=2)


def wrap(text, face, width):
    rows, line = [], ''
    for ch in text:
        if line and face.getlength(line + ch) > width and ch not in CHUN+'）”》':
            rows.append(line)
            line = ''
        line += ch
    if line:
        rows.append(line)
    return rows


def paper_screen(reference, pair_number):
    image = Image.new('RGB',(1920,1080),PAPER)
    tile = reference.crop((400,125,656,157))
    for y in range(124,FOOTER,tile.height):
        for x in range(0,1920,tile.width):
            image.paste(tile,(x,y))
    image.paste(reference.crop((0,0,1920,125)),(0,0))
    painter=ImageDraw.Draw(image)
    painter.text((1035,77),f'原题剧情回顾　{pair_number} / 7',anchor='mm',font=font(SANS,26),fill=MUTED)
    painter.rectangle((0,FOOTER,1920,1080),fill=INK)
    return image


def add_row(image, page, row, show_art=True):
    top=ROW_TOP[row]
    painter=ImageDraw.Draw(image)
    if row:
        painter.line((91,top-16,1829,top-16),fill='#bcc6bc',width=2)
    label = f'原文第{"一二三四"[page["paragraph"]-1]}段'
    small=font(BOLD,24)
    painter.rounded_rectangle((92,top+28,126+round(small.getlength(label)),top+71),radius=6,fill='#e0e8de')
    painter.text((109,top+49),label,anchor='lm',font=small,fill='#31574e')
    title=font(SERIF,57)
    title_lines=wrap(page['title'],title,872)
    if len(title_lines)!=1:
        raise ValueError(('Title must fit beside its illustration',page['id']))
    painter.text((90,top+98),page['title'],anchor='lt',font=title,fill=INK)
    painter.rectangle((94,top+184,156,top+188),fill=RUST)
    detail=font(SANS,34)
    lines=wrap(page['detail'],detail,795)
    if len(lines)>3:
        raise ValueError(('Story text overlaps the next row',page['id']))
    for j,line in enumerate(lines):
        painter.text((92,top+221+j*48),line,anchor='lt',font=detail,fill=MUTED)
    if show_art:
        with Image.open(HERE/'插图'/(page['id']+'.webp')) as source:
            art=ImageOps.fit(source.convert('RGB'),(ART_W,ART_H),method=Image.Resampling.LANCZOS,
                             centering=(.5,CROP_Y[int(page['id'])-1]))
        mask=Image.new('L',art.size)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,ART_W-1,ART_H-1),radius=10,fill=255)
        image.paste(art,(ART_X,top),mask)
    return image


def write_caption(still, text, path, progress):
    image=still.copy()
    paint=ImageDraw.Draw(image)
    f=font(SANS,37)
    lines=wrap(text,f,1695)
    if len(lines)>2:
        raise ValueError(('Subtitle exceeds two lines',text))
    for i,line in enumerate(lines):
        center=981+(i-(len(lines)-1)/2)*46
        paint.text((960,round(center)),line,font=f,anchor='mm',fill='#fff7e9')
    paint.rectangle((87,1039,1829,1042),fill='#5b7674')
    paint.rectangle((87,1038,87+round(1742*progress),1042),fill=GOLD)
    image.save(path,compress_level=2)


def read_wav(path):
    with wave.open(str(path),'rb') as f:
        if f.getsampwidth()!=2 or f.getnchannels()!=1 or f.getframerate()!=RATE:
            raise ValueError(('Unexpected WAV format',path))
        return np.frombuffer(f.readframes(f.getnframes()),'<i2').copy()


def write_wav(path,samples):
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        f.writeframes(samples.astype('<i2').tobytes())


def fit_short_page(turns, work, index):
    # Give a short event enough reading time with a slight pitch-preserving slowdown.
    speech = sum(map(len,turns))/RATE
    gap = .19 * max(0,len(turns)-1)
    speed = min(1.,max(.87, speech/max(.001,4.65-gap)))
    if speed>.994:
        return turns
    adjusted=[]
    for i,x in enumerate(turns):
        raw,slow=work/f'tempo-{index}-{i}.wav',work/f'slow-{index}-{i}.wav'
        write_wav(raw,x)
        ff('-i',raw,'-af',f'atempo={speed:.5f}',slow)
        adjusted.append(read_wav(slow))
    return adjusted


def make_timeline(pages,clips,work):
    by_text={}
    profile=sha(ROOT/'高考语法填空/tts/音色/用户本人_2.json')
    for meta in sorted(clips.rglob('*.json')):
        record=read(meta)
        if 'text' not in record:
            continue
        wav=meta.with_suffix('.wav')
        if record['lang']!='zh' or record['profile']!=profile or sha(wav)!=record['sha256']:
            raise ValueError(('Recording identity or file changed',meta))
        by_text[record['text']]=wav
    required=[v for p in pages for v in p['voice']]
    if set(required)!=set(by_text) or len(required)!=len(set(required)):
        raise ValueError(('Missing or unrelated voice take',set(required)^set(by_text)))
    timeline=[]; audio=[]; first=0
    for page in pages:
        is_upper=int(page['id'])%2==1
        lead=VOICE_LEAD*(RATE//FPS) if is_upper else 0
        cuts=[]; turns=[]; samples=[np.zeros(lead,'<i2')]; position=lead
        original=[read_wav(by_text[v]) for v in page['voice']]
        for x in original:
            if audit_teacher_audio(x.astype('float32')/32768.,RATE):
                raise ValueError(('Isolated intake noise in approved recording',page['id']))
        for turn,(text,pcm) in enumerate(zip(page['voice'],fit_short_page(original,work,page['id']),strict=True)):
            if turn:
                silence=round(.19*RATE);samples.append(np.zeros(silence,'<i2'));position+=silence
            turns.append({'text':text,'start_sample':position,'end_sample':position+len(pcm)})
            for delay,line in subtitles(text,pcm.astype('float32')/32768.,RATE):
                at=round((position/RATE+delay)*FPS)
                cuts.append({'frame':at,'text':line})
            samples.append(pcm);position+=len(pcm)
        body=np.concatenate(samples)
        # Natural turn break; no long silent hold at the end of a shot.
        frames=max(math.ceil((len(body)/RATE+.24)*FPS),min(120,math.floor((len(body)/RATE+.44)*FPS)))
        if frames < round(4.2*FPS):
            raise ValueError(('Artwork held too briefly',page['id'],frames/FPS))
        pad=frames*(RATE//FPS)-len(body)
        audio.append(np.pad(body,(0,pad)))
        timeline.append({**page,'first':first,'frames':frames,'captions':cuts,'turns':turns})
        first+=frames
    write_wav(work/'recap.wav',np.concatenate(audio))
    (work/'timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2)+'\n')
    return timeline


def render_recap(timeline, reference, work):
    total=sum(row['frames'] for row in timeline)
    lines=['ffconcat version 1.0']
    for i,row in enumerate(timeline):
        upper=(i%2==0)
        blank=paper_screen(reference,i//2+1)
        if upper:
            upper_text=add_row(blank.copy(),row,0,show_art=False)
            still=add_row(blank.copy(),row,0)
        else:
            still=add_row(blank,timeline[i-1],0)
            still=add_row(still,row,1)
        captions=row['captions']
        if not captions or captions[0]['frame']!=(VOICE_LEAD if upper else 0):
            raise ValueError(('Missing subtitle at narration onset',row['id']))
        # Three frames introduce each fresh sheet. The lower row appears as a unit
        # at its first word. Its appearance never removes or changes the upper row.
        events=([(0,blank,''),(1,upper_text,'')] if upper else [])
        events+= [(cap['frame'],still,cap['text']) for cap in captions]
        for n,(frame,plate,text) in enumerate(events):
            stop=events[n+1][0] if n+1<len(events) else row['frames']
            if not frame<stop<=row['frames']:
                raise ValueError(('Subtitle outside scene',row['id']))
            path=work/f'card-{row["id"]}-{n:02}.png'
            prog=(HEAD+(TAIL-HEAD)*(row['first']+frame)/total)/BASE_FRAMES
            write_caption(plate,text,path,prog)
            lines.extend([f"file '{path.name}'",'option framerate 24',f'duration {(stop-frame)/FPS:.9f}'])
    lines.extend([f"file '{path.name}'",'option framerate 24'])
    playlists=work/'drawings.ffconcat'
    playlists.write_text('\n'.join(lines)+'\n')
    pic=work/'recap-picture.mp4'
    ff('-f','concat','-safe','0','-i',playlists,'-an','-fps_mode','passthrough','-frames:v',total,
       '-vf',f'fps={FPS}:start_time=0,scale=out_color_matrix=bt601,format=yuv420p,setsar=1','-c:v','libx264','-profile:v','high',
       '-level','4.0','-colorspace','bt470bg','-color_range','tv','-g','120','-threads','3','-preset','veryfast',
       '-crf','16','-video_track_timescale','12288',pic)
    if video_frames(pic)!=total:
        raise ValueError('Rendered recap duration differs from the narration')
    return pic


def chapters(base,timeline,work):
    shift=sum(p['frames'] for p in timeline)-(TAIL-HEAD)
    full_secs=(BASE_FRAMES+shift)/FPS
    original=media(base)['chapters']
    rows=[('开场',0.),('原题剧情回顾',HEAD/FPS)]+[(c['tags']['title'],float(c['start_time'])+shift/FPS) for c in original[1:]]
    result=[';FFMETADATA1']
    for i,(name,at) in enumerate(rows):
        end=rows[i+1][1] if i+1<len(rows) else full_secs
        result.extend(['[CHAPTER]','TIMEBASE=1/1000',f'START={round(at*1000)}',f'END={round(end*1000)}','title='+name])
    path=work/'chapters.txt';path.write_text('\n'.join(result)+'\n');return path


def video_packets(path):
    # Concatenating independently encoded GOPs repeats the sequence headers at IDRs.
    # Compare the coded picture slices per packet, then verify the decoded join separately.
    raw = subprocess.check_output([
        'ffmpeg','-v','error','-i',str(path),'-map','0:v:0','-c:v','copy','-bsf:v',
        'h264_mp4toannexb,filter_units=pass_types=1|5','-hash','sha256','-f','framehash','-',
    ],text=True)
    return [line.rsplit(',',1)[-1].strip() for line in raw.splitlines() if line and not line.startswith('#')]


def decoded_frame(path,frame):
    return subprocess.check_output(['ffmpeg','-v','error','-ss',f'{frame/FPS:.8f}','-i',str(path),
                                    '-an','-frames:v','1','-c:v','rawvideo','-pix_fmt','yuv420p','-f','md5','-'])


def verify_reveals(excerpt, timeline):
    # Decode the finished MP4 at the reveals and on both sides of each lower-row cue.
    pairs = list(zip(timeline[::2], timeline[1::2], strict=True))
    samples = []
    for upper, lower in pairs:
        first, second = upper['first'], lower['first']
        samples.extend([first, first+1, first+VOICE_LEAD, second-1, second, second+lower['frames']-1])
    select = '+'.join(f'eq(n\\,{frame})' for frame in samples)
    raw = subprocess.check_output([
        'ffmpeg','-v','error','-threads','2','-i',str(excerpt),'-an',
        '-vf',f'select={select},scale=480:270','-fps_mode','vfr','-pix_fmt','rgb24',
        '-c:v','rawvideo','-threads','1','-f','rawvideo','-',
    ])
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(len(samples),270,480,3)

    def regions(frame, row):
        y = ROW_TOP[row]//4
        return (frame[y+4:y+86,22:225], frame[y+3:y+89,ART_X//4+3:(ART_X+ART_W)//4-3])

    def change(a, b):
        return float(np.abs(a.astype(np.int16)-b).mean())

    def dark(patch):
        return float((patch.mean(axis=2)<165).mean())

    checks = []
    for i,(upper,lower) in enumerate(pairs):
        empty, letters, top, before, both, end = frames[6*i:6*i+6]
        for f in (empty, letters, top, before):
            if any(dark(r)>.007 for r in regions(f,1)):
                raise ValueError(('Lower row appeared too early',lower['id']))
        empty_text, empty_art = regions(empty,0)
        letters_text, letters_art = regions(letters,0)
        top_text, top_art = regions(top,0)
        if max(dark(empty_art),dark(empty_text),dark(letters_art))>.007 or dark(letters_text)<.013:
            raise ValueError(('New screen does not open on the upper text',upper['id']))
        if dark(top_text)<.013 or change(top_art,empty_art)<27:
            raise ValueError(('Upper text or illustration absent at its cue',upper['id']))
        for f in (before,both,end):
            for a,b in zip(regions(f,0),regions(top,0),strict=True):
                if change(a,b)>3:
                    raise ValueError(('Upper row moved during lower-row reveal',lower['id']))
        for f in (both,end):
            text_region,art_region = regions(f,1)
            if dark(text_region)<.013 or change(art_region,regions(empty,1)[1])<27:
                raise ValueError(('Lower text or illustration absent',lower['id']))
        checks.append({'screen':i+1,'upper':upper['id'],'lower':lower['id'],
                       'upper_art_frame':upper['first']+VOICE_LEAD,'lower_text_and_art_frame':lower['first']})
    return checks


def verify_narration(full, excerpt, reference, timeline):
    final = {}
    for path,offset in ((full,HEAD),(excerpt,0)):
        start = offset*48000//FPS
        stop = start+len(reference)*2
        raw = subprocess.check_output([
            'ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-af',
            f'atrim=start_sample={start}:end_sample={stop},asetpts=PTS-STARTPTS',
            '-ac','1','-ar',str(RATE),'-f','f32le','-',
        ])
        final[path.name]=np.frombuffer(raw,dtype='<f4')
        if abs(len(final[path.name])-len(reference))>1:
            raise ValueError(('Damaged audio at splice',path))
    checks = []
    for row in timeline:
        first = row['first']*(RATE//FPS)
        for turn in row['turns']:
            begin,end = first+turn['start_sample'],first+turn['end_sample']
            original=reference[begin:end].astype(np.float32)/32768.
            scores=[]
            for name,track in final.items():
                heard=track[begin:end]
                score=float(np.dot(original,heard)/(np.linalg.norm(original)*np.linalg.norm(heard)))
                if not np.isfinite(score) or score<.98 or audit_teacher_audio(heard,RATE):
                    raise ValueError(('Check final timing, sound and breath',row['id'],name,score))
                scores.append(score)
            checks.append({'scene':row['id'],'text':turn['text'],'audio_match':round(min(scores),4)})
    return checks


def compose(base,pic,work,output,timeline):
    total=sum(r['frames'] for r in timeline)
    excerpt=output/SEG_NAMES[1]
    # Establish the playback level from the real teacher in the lead-in.
    def mean_volume(path, pre):
        p=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-i',str(path),*pre,'-vn','-af','volumedetect','-f','null','-'],capture_output=True,text=True,check=True)
        return float(re.search(r'mean_volume:\s*(-?[\d.]+) dB',p.stderr)[1])
    def ebur128_loudness(path):
        p=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-i',str(path),'-vn','-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True,check=True)
        summary=p.stderr.split('Summary:')[-1]
        i_lufs=float(re.search(r'I:\s*(-?[\d.]+)\s*LUFS',summary)[1])
        pk_dbtp=float(re.search(r'Peak:\s*(-?[\d.]+)\s*dB',summary)[1])
        return i_lufs, pk_dbtp
    gain=round(float(np.clip(mean_volume(base,['-t',f'{HEAD/FPS:.8f}'])-mean_volume(work/'recap.wav',[]),-4.,4.)),2)
    lim=0.82
    recap_samples_48k=len(read_wav(work/'recap.wav'))*2
    newaudio=work/'recap-master.wav'
    ex_i,ex_pk=0.0,0.0
    for _ in range(6):
        ff('-i',work/'recap.wav','-af',f'volume={gain:.2f}dB,aresample=192000,alimiter=limit={lim:.4f}:level=0:latency=1,aresample=48000,atrim=end_sample={recap_samples_48k},asetpts=PTS-STARTPTS','-ar','48000','-c:a','pcm_s24le',newaudio)
        ff('-i',pic,'-i',newaudio,'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',excerpt)
        ex_i,ex_pk=ebur128_loudness(excerpt)
        if -16.7<=ex_i<=-15.3 and ex_pk<=-1.0:
            break
        if ex_pk>-1.0:
            lim=max(0.50,round(lim*(10**((-1.25-ex_pk)/20.0)),4))
        if not (-16.7<=ex_i<=-15.3):
            gain=round(float(np.clip(gain+(-16.0-ex_i),-6.0,6.0)),2)
    if not (-16.7<=ex_i<=-15.3 and ex_pk<=-1.0):
        raise ValueError(('Excerpt loudness/peak out of spec',ex_i,ex_pk))
    ff('-i',base,'-map','0:v:0','-an','-map_metadata','-1','-map_chapters','-1','-c:v','copy','-f','segment',
       '-segment_frames',f'{HEAD},{TAIL}','-reset_timestamps','1','-segment_format','mp4',work/'basepart-%d.mp4')
    parts=[(work/'basepart-0.mp4',HEAD),(pic,total),(work/'basepart-2.mp4',BASE_FRAMES-TAIL)]
    joined=work/'join.ffconcat'
    rows=['ffconcat version 1.0']
    for path,n in parts:
        if video_frames(path)!=n:raise ValueError(('Unexpected keyframe split',path,n))
        rows.extend([f"file '{path.name}'",f'duration {n/FPS:.9f}'])
    joined.write_text('\n'.join(rows)+'\n')
    full_frames_expected=HEAD+total+(BASE_FRAMES-TAIL)
    full_gain,full_lim=0.0,0.82
    chap=chapters(base,timeline,work)
    full=output/SEG_NAMES[0]
    fu_i,fu_pk=0.0,0.0
    for _ in range(6):
        graph=(f'[1:a]asplit=2[p][t];[p]atrim=end_sample={HEAD*2000},asetpts=PTS-STARTPTS[h];'
               f'[t]atrim=start_sample={TAIL*2000}:end_sample={BASE_FRAMES*2000},asetpts=PTS-STARTPTS[s];'
               f'[2:a]apad,atrim=end_sample={total*2000},asetpts=PTS-STARTPTS[r];'
               f'[h][r][s]concat=n=3:v=0:a=1,volume={full_gain:.2f}dB,aresample=192000,alimiter=limit={full_lim:.4f}:level=0:latency=1,aresample=48000,atrim=end_sample={full_frames_expected*2000},asetpts=PTS-STARTPTS[a]')
        ff('-f','concat','-safe','0','-i',joined,'-i',base,'-i',newaudio,'-f','ffmetadata','-i',chap,
           '-filter_complex',graph,'-map','0:v:0','-map','[a]','-map_chapters','3','-c:v','copy',
           '-video_track_timescale','12288','-ar','48000','-ac','1','-c:a','aac','-b:a','160k','-movflags','+faststart',full)
        fu_i,fu_pk=ebur128_loudness(full)
        if -16.7<=fu_i<=-15.3 and fu_pk<=-1.0:
            break
        if fu_pk>-1.0:
            full_lim=max(0.50,round(full_lim*(10**((-1.25-fu_pk)/20.0)),4))
        if not (-16.7<=fu_i<=-15.3):
            full_gain=round(float(np.clip(full_gain+(-16.0-fu_i),-6.0,6.0)),2)
    if not (-16.7<=fu_i<=-15.3 and fu_pk<=-1.0):
        raise ValueError(('Full loudness/peak out of spec',fu_i,fu_pk))
    original,done=video_packets(base),video_packets(full)
    if done!=original[:HEAD]+video_packets(pic)+original[TAIL:]:
        raise ValueError('Delivered frames differ from the specified source and recap')
    for old,new in ((HEAD-1,HEAD-1),(TAIL,HEAD+total),(BASE_FRAMES-1,len(done)-1)):
        if decoded_frame(base,old)!=decoded_frame(full,new):
            raise ValueError(('Decoded source frame at a join differs',old,new))
    for path,frames in ((full,len(done)),(excerpt,total)):
        details=media(path)
        video=next(s for s in details['streams'] if s['codec_type']=='video')
        sound=next(s for s in details['streams'] if s['codec_type']=='audio')
        if abs(float(sound['duration'])-frames/FPS)>.055 or abs(float(video['duration'])-frames/FPS)>.012:
            raise ValueError(('Muxed duration mismatch',path,frames,video['duration'],sound['duration']))
        times=probe(path,'-select_streams','v:0','-show_packets','-show_entries','packet=pts_time')['packets']
        pts=sorted(float(p['pts_time']) for p in times)
        if abs(pts[0])>.001 or max(abs(np.diff(pts)-1/FPS))>.0002:raise ValueError(('Gapped picture',path))
        chk=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-xerror','-i',str(path),'-map','0:v','-map','0:a','-vf','blackdetect=d=0.08:pic_th=0.98','-f','null','-'],capture_output=True,text=True,check=True)
        if 'black_start:' in chk.stderr:
            raise ValueError(('Black frames detected',path))
    tail_md5_out=subprocess.check_output(['ffmpeg','-v','error','-ss',f'{max(0,(len(done)-72)/FPS):.3f}','-i',str(full),'-an','-c:v','rawvideo','-pix_fmt','yuv420p','-f','framemd5','-'],text=True)
    tail_hashes=[line.rsplit(',',1)[-1].strip() for line in tail_md5_out.splitlines() if line.strip() and not line.startswith('#')]
    if len(tail_hashes)<48 or len(set(tail_hashes[-48:]))!=1:
        raise ValueError(('Final 48 video frames are not frozen',len(tail_hashes),len(set(tail_hashes[-48:]))))
    tail_audio_raw=subprocess.check_output(['ffmpeg','-v','error','-ss',f'{(len(done)-48)/FPS+0.2:.3f}','-i',str(full),'-vn','-ac','1','-ar',str(RATE),'-f','f32le','-'])
    tail_audio=np.frombuffer(tail_audio_raw,dtype='<f4')
    if len(tail_audio)<int(1.6*RATE) or float(np.max(np.abs(tail_audio)))>=1e-4:
        raise ValueError(('Silent tail check failed',len(tail_audio),float(np.max(np.abs(tail_audio))) if len(tail_audio) else None))
    return {'gain_db':round(gain,2),'full_trim_db':round(full_gain,2),'excerpt_lufs':ex_i,'excerpt_peak_dbtp':ex_pk,'full_lufs':fu_i,'full_peak_dbtp':fu_pk}


def word_companion(path,target,timeline):
    doc=Document(str(path)); ps=doc.paragraphs
    begin=next(i+1 for i,p in enumerate(ps) if p.text=='好，我们现在开始。')
    end=next(i for i,p in enumerate(ps[begin:],begin) if p.style.name=='Heading 1')
    anchor=ps[end]
    for p in ps[begin:end]:p._element.getparent().remove(p._element)
    anchor.insert_paragraph_before(fmt_time(HEAD)+'　原题剧情回顾',style='Heading 1')
    for row in timeline:
        at=fmt_time(HEAD+row['first'])
        anchor.insert_paragraph_before(at+'　'+row['title'],style='Heading 2')
        for s in row['voice']:anchor.insert_paragraph_before(s)
    shift=sum(p['frames'] for p in timeline)-(TAIL-HEAD)
    for idx,p in enumerate(ps[end:],end):
        if m:=re.match(r'^(\d{2}):(\d{2})(　.+)$',p.text):
            sec=int(m[1])*60+int(m[2])
            frame=(TAIL if idx==end else sec*FPS)+shift
            p.text=fmt_time(frame)+m[3]
    doc.save(str(target))
    updated=Document(str(target))
    for row in timeline:
        for s in row['voice']:
            if not any(p.text==s for p in updated.paragraphs):raise ValueError('Missing narration in transcript')


def main():
    a=argparse.ArgumentParser()
    for arg in ('base','docx','clips','work','output'):a.add_argument(arg,type=Path)
    v=a.parse_args()
    if sha(v.base)!=BASE_SHA or sha(v.docx)!=WORD_SHA:
        raise ValueError('The source film or its accompanying transcript differs from the approved release')
    v.work.mkdir(parents=True,exist_ok=True);v.output.mkdir(parents=True,exist_ok=True)
    pages=read(HERE/'分镜与旁白.json')
    if [p['id'] for p in pages]!=[f'{i:02}' for i in range(1,15)]:raise ValueError('Incomplete original-story sequence')
    ff('-ss','18.5','-i',v.base,'-frames:v','1',v.work/'reference.png')
    timeline=make_timeline(pages,v.clips,v.work)
    picture=render_recap(timeline,Image.open(v.work/'reference.png').convert('RGB'),v.work)
    mastering=compose(v.base,picture,v.work,v.output,timeline)
    screens=verify_reveals(v.output/SEG_NAMES[1],timeline)
    voice=verify_narration(v.output/SEG_NAMES[0],v.output/SEG_NAMES[1],read_wav(v.work/'recap.wav'),timeline)
    word_companion(v.docx,v.output/SEG_NAMES[2],timeline)
    result={'source_sha256':BASE_SHA,'fps':FPS,'source_edit_frames':[HEAD,TAIL],
        'recap_frames':sum(s['frames'] for s in timeline),'full_frames':video_frames(v.output/SEG_NAMES[0]),
        'narration_gain_db':mastering['gain_db'],'audio_mastering':mastering,'narration':voice,'screens':screens,'scenes':[{'id':s['id'],'title':s['title'],'first':s['first'],'frames':s['frames']} for s in timeline],
        'documents':{f:sha(v.output/f) for f in SEG_NAMES}}
    (v.output/'media-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
