"""Correct the pronoun highlight in one slide while retaining the published source audio."""
from pathlib import Path
import os,sys,hashlib,json,subprocess as sp,tempfile,shutil,math
import fitz,numpy as np
from PIL import Image
from lesson5 import B,sha,save,read
# Reuse exactly the validated renderer and frame check, without importing the speech model.
from projection import pages,encode,finalvideo,decode

OLD="d9553be0383b88bcd078cc57447200be144ceaf4ed08d14ded0489e20ddecd9f"
TIME="7d2416afa63e76e9f4effe1fcfb4c04ad5bfaf18057f355ee6d84501dd986da6"
def remake(old,dest,already_encoded=False):
    pid='C5T1P1';name='5-1-1.mp4';info=pid+'-timing.json'
    assert sha(old/name)==OLD and sha(old/info)==TIME
    meta=json.loads((old/info).read_text())
    assert meta['film_sha256']==OLD and meta['actual']['checks']==34 and meta['final_audio']
    for row,t in zip(read(pid)['rows'],meta['sentences'],strict=True):
        assert row['n']==t['n'] and row['en']==t['text'] and t['final_text'] and t['corr']>.988 and t['speaker']=='Aiden'
    folder=B/'已排版'
    new=next(folder.glob('5-1-1 */01 *.pdf'));d=json.loads((folder/'C5T1P1-check.json').read_text())
    assert sha(new)==d['files'][0]['sha256']
    first=old/'IELTS-5-1-1-Reading-PDF.zip'
    from zipfile import ZipFile
    with ZipFile(first) as z:
        raw=z.read(new.parent.name+'/'+new.name)
    assert hashlib.sha256(raw).hexdigest()==meta['source_pdf_sha256']
    with fitz.open(stream=raw,filetype='pdf') as before,fitz.open(new) as after:
        changed=[j for j,(a,b) in enumerate(zip(before,after,strict=True)) if a.get_pixmap().samples!=b.get_pixmap().samples]
        assert changed==[11] and before[11].get_text().split()==after[11].get_text().split()
    dest.mkdir(parents=True,exist_ok=True)
    video=dest/name
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        sp.run(['ffmpeg','-loglevel','error','-i',str(old/name),'-vn','-c:a','copy',str(tmp/'voice.m4a')],check=True)
        assert hashlib.sha256(decode(tmp/'voice.m4a')).hexdigest()==meta['pcm']
        print('Source audio verified. Checking individual slide and audio digests.',flush=True)
        states,thumbs=pages(new,meta,tmp)
        if not already_encoded:encode(tmp,video,states)
        result=finalvideo(video,states,thumbs)
    assert result['frames']==meta['actual']['frames'] and result['checks']==34
    assert hashlib.sha256(decode(video)).hexdigest()==meta['pcm']
    meta.update(actual=result,source_pdf_sha256=sha(new),film_sha256=sha(video),picture_revision={'base':OLD,'timing':TIME,'changed_pages':[12],'same_decoded_audio':True})
    save(meta,dest/info)
    print(result,meta['film_sha256'],flush=True)
if __name__=='__main__':remake(Path(sys.argv[1]),Path(sys.argv[2]))
def release(ref):
    from publish import release_ready
    assert ref=='01d0a07f47f681d86796899af2391e1c83fded22'
    md=json.loads(Path('C5T1P1-timing.json').read_text())
    assert md['picture_revision']=={'base':OLD,'timing':TIME,'changed_pages':[12],'same_decoded_audio':True}
    assert sha(Path('5-1-1.mp4'))==md['film_sha256']
    assert hashlib.sha256(decode(Path('5-1-1.mp4'))).hexdigest()==md['pcm']
    confirm=dict(version='v2',sha=md['film_sha256'],ref=ref,reviewed=[4,5,13,24,26,27,32],note='校正第 11 句 himself 对应的第二处“自己”。保留此前逐句复核的音轨，解码后摘要一致。第 4、5 句沿用原题姓名拼写，第 13 句金额为 1,575 英镑。原卷年份与史实的区别见逐题解析。')
    release_ready('C5T1P1',confirm)
