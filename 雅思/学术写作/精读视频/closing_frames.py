"""Attach the illustrated ending without changing the certified English narration."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops, ImageStat
from closing_art import verified

FPS = 30
BLANK = 15
ART = 60
SIZE = (3840, 2160)
SMALL = (192, 108)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def slides(art_dir, row, blank, illustration):
    key = row['id']
    file = art_dir / (key + '.webp')
    report = verified(key,art_dir)
    if report['essay_sha256'] != row['sha256'] or report['title'] != row['title']:
        raise ValueError(key + ': art does not match the essay and topic receipt')
    Image.new('RGB', SIZE, '#f8f6f0').save(blank)
    with Image.open(file) as image:
        if image.width*9 != image.height*16:
            raise ValueError('Expected a full-width landscape illustration')
        image.convert('RGB').resize(SIZE,Image.Resampling.LANCZOS).save(illustration)
    review_hash = sha(Path(__file__).with_name('译文复核') / (key + '.json'))
    return dict(translation_review_sha256=review_hash, art_sha256=report['sha256'], essay_sha256=row['sha256'], scene=report['scene'],
                blank_frames=BLANK, illustration_frames=ART)


def verify(movie,start,blank,illustration):
    # Decode from the first frame beyond the certified body, through end-of-file.
    # This simultaneously catches off-by-one transitions and extra closing frames.
    # Decode the 4K chroma planes before shrinking, matching the RGB reference.
    # Resizing subsampled YUV first displaces fine coloured lines in some illustrations.
    cmd=['ffmpeg','-v','error','-threads','2','-ss',f'{start/FPS:.8f}','-i',str(movie),
         '-map','0:v:0','-an','-vf','format=rgb24,scale=192:108:flags=area,format=rgb24',
         '-fps_mode','passthrough','-threads','1','-f','rawvideo','-']
    data=subprocess.check_output(cmd)
    stride=SMALL[0]*SMALL[1]*3
    if len(data)!=stride*(BLANK+ART):
        raise ValueError('The film must end on the sixtieth illustrated frame')
    for first,last,reference in ((0,BLANK,blank),(BLANK,BLANK+ART,illustration)):
        with Image.open(reference) as img:
            ref=img.convert('RGB').resize(SMALL,Image.Resampling.BOX)
        for n in range(first,last):
            seen=Image.frombytes('RGB',SMALL,data[n*stride:(n+1)*stride])
            if sum(ImageStat.Stat(ImageChops.difference(ref,seen)).mean)/3 > 4:
                raise ValueError(f'Incorrect closing frame {n}')
    pcm=subprocess.check_output(['ffmpeg','-v','error','-ss',f'{start/FPS:.8f}','-i',str(movie),
                                 '-map','0:a:0','-vn','-ac','1','-ar','16000','-f','s16le','-'])
    import array
    samples=array.array('h');samples.frombytes(pcm)
    if max(map(abs,samples),default=0)>100:
        raise ValueError('Audible sound after the end of the final sentence')


def aac_hash(path):
    return subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-c','copy',
                                    '-f','hash','-hash','sha256','-']).strip()


def retrofit(key, directory, art_dir):
    from translations import lessons,store
    row=next(r for r in lessons(int(key.split('-')[0])) if r['id']==key)
    receipt_path=directory/(key+'.json')
    receipt=json.loads(receipt_path.read_text()); source=directory/(key+' '+row['title']+'.mp4')
    if (receipt['sha256']!=sha(source) or receipt['file']!=source.name or receipt['bytes']!=source.stat().st_size
            or receipt['english_sha256']!=row['sha256'] or receipt['narrator']['speaker']!='Aiden'):
        raise ValueError('Old movie does not match its verified receipt')
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        work=Path(temp)
        blank,art=work/'blank.png',work/'art.png'
        proof=slides(art_dir,row,blank,art)
        if receipt.get('closing'):
            if any(receipt['closing'].get(k)!=v for k,v in proof.items()):
                raise ValueError('Different illustration in the existing final movie')
            verify(source,receipt['frames'][-3],blank,art)
            return
        # The released source format holds its final reading card for two silent seconds.
        start=receipt['frames'][-1]-2*FPS
        timing=directory.parent/'essay'/'audio.json'
        if timing.is_file():
            audio=json.loads(timing.read_text())
            if audio['lesson']==f"W{row['book']}T{row['test']}A{row['task']}" and len(audio['sentences'])==receipt['sentences']:
                # A retrofit can have the certified master alongside the released film.
                # Validate that master before using its measurements to choose a frame.
                sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'tools/tts'))
                from 合格证 import problems as certificate_problems
                master=timing.parent/audio['file']
                findings=certificate_problems(audio,master if master.exists() else None)
                if findings:
                    raise ValueError(key + ': ' + ' / '.join(findings))
                end=math.ceil(audio['sentences'][-1]['end']*FPS)
                if abs(end-start)>2:raise ValueError('Last reading and silent tail disagree')
                start=end
        output=work/'illustrated.mp4'
        chain=(f'[0:v]trim=end_frame={start},setpts=PTS-STARTPTS,setsar=1[v];'
               f'[1:v]trim=end_frame={BLANK},setpts=PTS-STARTPTS,setsar=1[b];'
               f'[2:v]trim=end_frame={ART},setpts=PTS-STARTPTS,setsar=1[i];'
               '[v][b][i]concat=n=3:v=1:a=0[vout]')
        subprocess.run(['ffmpeg','-v','error','-y','-threads','2','-i',str(source),
                        '-loop','1','-framerate','30','-i',str(blank),'-loop','1','-framerate','30','-i',str(art),
                        '-filter_complex_threads','2','-filter_complex',chain,'-map','[vout]','-map','0:a:0',
                        '-c:a','copy','-c:v','libx264','-threads','3','-preset','veryfast','-tune','stillimage',
                        '-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(output)],check=True)
        if aac_hash(output)!=aac_hash(source):raise ValueError('Previously accepted audio has changed')
        verify(output,start,blank,art)
        receipt['frames']=receipt['frames'][:-1]+[start,start+BLANK,start+BLANK+ART]
        receipt.update(closing=proof,body_source_sha256=receipt['sha256'],sha256=sha(output),bytes=output.stat().st_size)
        output.replace(source);store(receipt_path,receipt)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('essay');p.add_argument('directory',type=Path);p.add_argument('art',type=Path)
    a=p.parse_args();retrofit(a.essay,a.directory,a.art)
