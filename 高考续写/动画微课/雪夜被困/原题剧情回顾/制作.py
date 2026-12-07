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
COORDS = (887, 160, 1829, 784)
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


def drawing(page, reference, count):
    # The published title strip preserves the typography on either side of the splice.
    image = Image.new('RGB', (1920, 1080), PAPER)
    tile = reference.crop((400, 125, 656, 157))
    for y in range(124,881,tile.height):
        for x in range(0,1920,tile.width):
            image.paste(tile,(x,y))
    image.paste(reference.crop((0,0,1920,125)),(0,0))
    painter = ImageDraw.Draw(image)
    locator = f'原文第{"一二三四"[page["paragraph"]-1]}段'
    badge = font(BOLD,26)
    bw = round(badge.getlength(locator)) + 34
    painter.rounded_rectangle((87,169,87+bw,220),radius=8,fill='#e0e8de')
    painter.text((104,195),locator,anchor='lm',font=badge,fill='#31574e')
    face = font(SERIF,65)
    lines = wrap(page['title'],face,746)
    if len(lines)>1 and '，' in page['title']:
        before,after=page['title'].split('，',1)
        if max(face.getlength(before+'，'),face.getlength(after))<=746:
            lines=[before+'，',after]
    for i,line in enumerate(lines):
        painter.text((87,286+i*89),line,anchor='lt',font=face,fill=INK)
    line_y = 286 + len(lines)*89 + 14
    painter.rectangle((89,line_y,158,line_y+5),fill=RUST)
    detail = font(SANS,34)
    lines = wrap(page['detail'],detail,720)
    for i,line in enumerate(lines):
        painter.text((89,line_y+49+i*57),line,anchor='lt',font=detail,fill=MUTED)
    art = Image.open(HERE/'插图'/(page['id']+'.webp')).convert('RGB')
    x,y,r,b=COORDS
    art=ImageOps.fit(art,(r-x,b-y),method=Image.Resampling.LANCZOS,centering=(.5,.5))
    mask=Image.new('L',art.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,art.width-1,art.height-1),radius=12,fill=255)
    image.paste(art,(x,y),mask)
    painter.text((r,825),f'剧情回顾　{int(page["id"])} / {count}',anchor='rm',font=font(SANS,25),fill=MUTED)
    painter.rectangle((0,881,1920,1080),fill=INK)
    return image


def write_caption(still, text, path, progress):
    image=still.copy()
    paint=ImageDraw.Draw(image)
    f=font(SANS,37)
    lines=wrap(text,f,1695)
    if len(lines)>2:
        raise ValueError(('Subtitle exceeds two lines',text))
    for i,line in enumerate(lines):
        center=964+(i-(len(lines)-1)/2)*50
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
        cuts=[]; samples=[]; position=0
        original=[read_wav(by_text[v]) for v in page['voice']]
        for x in original:
            if audit_teacher_audio(x.astype('float32')/32768.,RATE):
                raise ValueError(('Isolated intake noise in approved recording',page['id']))
        for turn,(text,pcm) in enumerate(zip(page['voice'],fit_short_page(original,work,page['id']),strict=True)):
            if turn:
                silence=round(.19*RATE);samples.append(np.zeros(silence,'<i2'));position+=silence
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
        timeline.append({**page,'first':first,'frames':frames,'captions':cuts})
        first+=frames
    write_wav(work/'recap.wav',np.concatenate(audio))
    (work/'timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2)+'\n')
    return timeline


def render_recap(timeline, reference, work):
    total=sum(row['frames'] for row in timeline)
    lines=['ffconcat version 1.0']
    for row in timeline:
        still=drawing(row,reference,len(timeline))
        captions=row['captions']
        if not captions or captions[0]['frame']!=0:
            raise ValueError(('Missing scene-start subtitle',row['id']))
        for n,cap in enumerate(captions):
            frame=cap['frame']
            stop=captions[n+1]['frame'] if n+1<len(captions) else row['frames']
            if not frame<stop<=row['frames']:
                raise ValueError(('Subtitle outside scene',row['id']))
            path=work/f'card-{row["id"]}-{n:02}.png'
            prog=(HEAD+(TAIL-HEAD)*(row['first']+frame)/total)/BASE_FRAMES
            write_caption(still,cap['text'],path,prog)
            lines.extend([f"file '{path.name}'",'option framerate 24',f'duration {(stop-frame)/FPS:.9f}'])
    lines.extend([f"file '{path.name}'",'option framerate 24'])
    playlists=work/'drawings.ffconcat'
    playlists.write_text('\n'.join(lines)+'\n')
    pic=work/'recap-picture.mp4'
    ff('-f','concat','-safe','0','-i',playlists,'-an','-r',FPS,'-fps_mode','cfr','-frames:v',total,
       '-vf','scale=out_color_matrix=bt601,format=yuv420p,setsar=1','-c:v','libx264','-profile:v','high',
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
    return [p['data_hash'] for p in probe(path,'-select_streams','v:0','-show_packets','-show_data_hash','sha256',
            '-show_entries','packet=data_hash')['packets']]


def compose(base,pic,work,output,timeline):
    total=sum(r['frames'] for r in timeline)
    excerpt=output/SEG_NAMES[1]
    # Establish the playback level from the real teacher in the lead-in.
    def mean_volume(path, pre):
        p=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(path),*pre,'-vn','-af','volumedetect','-f','null','-'],capture_output=True,text=True,check=True)
        return float(re.search(r'mean_volume:\s*(-?[\d.]+) dB',p.stderr)[1])
    gain=float(np.clip(mean_volume(base,['-t',f'{HEAD/FPS:.8f}'])-mean_volume(work/'recap.wav',[]),-4.,4.))
    newaudio=work/'recap-master.wav'
    ff('-i',work/'recap.wav','-af',f'volume={gain:.2f}dB,alimiter=limit=0.94:level=0:latency=1','-ar','48000','-c:a','pcm_s24le',newaudio)
    ff('-i',pic,'-i',newaudio,'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart',excerpt)
    ff('-i',base,'-map','0:v:0','-an','-map_metadata','-1','-map_chapters','-1','-c:v','copy','-f','segment',
       '-segment_frames',f'{HEAD},{TAIL}','-reset_timestamps','1','-segment_format','mp4',work/'basepart-%d.mp4')
    parts=[(work/'basepart-0.mp4',HEAD),(pic,total),(work/'basepart-2.mp4',BASE_FRAMES-TAIL)]
    joined=work/'join.ffconcat'
    rows=['ffconcat version 1.0']
    for path,n in parts:
        if video_frames(path)!=n:raise ValueError(('Unexpected keyframe split',path,n))
        rows.extend([f"file '{path.name}'",f'duration {n/FPS:.9f}'])
    joined.write_text('\n'.join(rows)+'\n')
    graph=(f'[1:a]asplit=2[p][t];[p]atrim=end_sample={HEAD*2000},asetpts=PTS-STARTPTS[h];'
           f'[t]atrim=start_sample={TAIL*2000}:end_sample={BASE_FRAMES*2000},asetpts=PTS-STARTPTS[s];'
           f'[2:a]apad,atrim=end_sample={total*2000},asetpts=PTS-STARTPTS[r];[h][r][s]concat=n=3:v=0:a=1[a]')
    full=output/SEG_NAMES[0]
    ff('-f','concat','-safe','0','-i',joined,'-i',base,'-i',newaudio,'-f','ffmetadata','-i',chapters(base,timeline,work),
       '-filter_complex',graph,'-map','0:v:0','-map','[a]','-map_chapters','3','-c:v','copy',
       '-video_track_timescale','12288','-ar','48000','-ac','1','-c:a','aac','-b:a','160k','-movflags','+faststart',full)
    original,done=video_packets(base),video_packets(full)
    if len(done)!=BASE_FRAMES-TAIL+HEAD+total or done[:HEAD]!=original[:HEAD] or done[HEAD+total:]!=original[TAIL:]:
        raise ValueError('A frame outside the replacement has changed')
    for path,frames in ((full,len(done)),(excerpt,total)):
        details=media(path)
        video=next(s for s in details['streams'] if s['codec_type']=='video')
        sound=next(s for s in details['streams'] if s['codec_type']=='audio')
        if abs(float(sound['duration'])-frames/FPS)>.055 or abs(float(video['duration'])-frames/FPS)>.012:
            raise ValueError(('Muxed duration mismatch',path,frames,video['duration'],sound['duration']))
        times=probe(path,'-select_streams','v:0','-show_packets','-show_entries','packet=pts_time')['packets']
        pts=sorted(float(p['pts_time']) for p in times)
        if abs(pts[0])>.001 or max(abs(np.diff(pts)-1/FPS))>.0002:raise ValueError(('Gapped picture',path))
        ff('-xerror','-i',path,'-map','0:v','-map','0:a','-f','null','-')
    return gain


def word_companion(path,target,timeline):
    doc=Document(str(path)); ps=doc.paragraphs
    begin=next(i+1 for i,p in enumerate(ps) if p.text=='好，我们现在开始。')
    end=next(i for i,p in enumerate(ps[begin:],begin) if p.style.name=='Heading 1')
    anchor=ps[end]
    for p in ps[begin:end]:p._element.getparent().remove(p._element)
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
    gain=compose(v.base,picture,v.work,v.output,timeline)
    word_companion(v.docx,v.output/SEG_NAMES[2],timeline)
    result={'source_sha256':BASE_SHA,'fps':FPS,'source_edit_frames':[HEAD,TAIL],
        'recap_frames':sum(s['frames'] for s in timeline),'full_frames':video_frames(v.output/SEG_NAMES[0]),
        'narration_gain_db':gain,'scenes':[{'id':s['id'],'title':s['title'],'first':s['first'],'frames':s['frames']} for s in timeline],
        'documents':{f:sha(v.output/f) for f in SEG_NAMES}}
    (v.output/'media-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
