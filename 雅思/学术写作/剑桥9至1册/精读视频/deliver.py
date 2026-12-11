"""Package all checked videos and separate original pictures; read back every public attachment."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
from urllib.parse import quote, urlencode
from zipfile import ZipFile, ZipInfo, ZIP_STORED, ZIP_DEFLATED

from course import BOOKS, IDS, check_file, file_sha, lesson, read, require
from ending import render_ending
from upstream import BRANCH, api

TAG='ielts-writing-9-1-aiden-4k-v1'
VIDEO='Cambridge-IELTS-Writing-9-1-72-Aiden-4K.zip'
ART='Cambridge-IELTS-Writing-9-1-36-Closing-Images.zip'
POST_COPY = 'B站投稿文案.txt'
REPO='AlienCodes/university-entrance-examination'
TITLE='剑桥雅思写作 9–1 册｜72 篇逐句精读 · Aiden 4K'
NOTES=('36 篇小作文和 36 篇大作文。下载文件名含 72-Aiden-4K 的 ZIP 即可一次取得全部视频，按册号和 Test 排列。'
       '视频包根目录内的《B站投稿文案.txt》含可直接复制的标题和简介。视频命名示例为「9-1 小作文.mp4」和「9-1 大作文.mp4」。'
       '小作文题目页使用定稿高清题图。大作文的 36 张原创主题图另有一个下载包，内含原图、实际 4K 展示帧与对应范文原句。'
       'video-checks.json 记录每部 MP4 的字幕、PDF、音轨和帧数核验。SHA256SUMS.txt 用于核对下载文件。')


def add_file(archive,name,source):
    info=ZipInfo(name,date_time=(2020,1,1,0,0,0))
    info.external_attr=0o100644<<16
    info.compress_type=ZIP_STORED
    info.file_size=source.stat().st_size
    with source.open('rb') as src,archive.open(info,'w') as dest:
        shutil.copyfileobj(src,dest,length=1024*1024)


def verify_zip(path, expected):
    with ZipFile(path) as archive:
        require(len(archive.infolist())==len(expected) and set(archive.namelist())==set(expected),path.name+' ZIP目录')
        for name,digest in expected.items():
            with archive.open(name) as handle:
                require(hashlib.file_digest(handle,'sha256').hexdigest()==digest,name+' ZIP读回')


def package(source,out):
    out.mkdir(parents=True,exist_ok=True)
    reports=list(source.rglob('*.json'))
    require(len(reports)==len(list(source.rglob('*.mp4')))==len(IDS) and {p.stem for p in reports}==set(IDS),'72个不同题号和视频')
    catalog={p.stem:p.parent for p in reports}
    movie_hashes={}; picture_hashes={}; records=[]; illustrations=[]
    with tempfile.TemporaryDirectory() as scratch, ZipFile(out/VIDEO,'w') as videos, ZipFile(out/ART,'w') as art:
        for key in IDS:
            row,proof=lesson(key)
            movie,receipt=check_file(catalog[key],row,proof)
            book,test,task=key.split('-')
            name=f'剑桥雅思{book}/{book}-{test} {"小作文" if task=="1" else "大作文"}.mp4'
            add_file(videos,name,movie); movie_hashes[name]=receipt['sha256']
            records.append(dict(receipt,archive=VIDEO,member=name))
            if task=='2':
                frame=Path(scratch)/(key+'.png')
                scene=render_ending(row,frame)
                for sub,path in [('原图',scene['file']),('视频4K画面',frame)]:
                    dest=f'{sub}/{book}-{test} 大作文{path.suffix}'
                    add_file(art,dest,path);picture_hashes[dest]=file_sha(path)
                illustrations.append({'id':key,'question':row['question'],'original_sha256':scene['sha256'],
                                      'frame_sha256':file_sha(frame),'native_dimensions':scene['native_dimensions'],'video_dimensions':[3840,2160],
                                      'source_sentence':scene['source_sentence'],'scene':scene['scene']})
                frame.unlink()
        post_source = Path(__file__).with_name(POST_COPY)
        add_file(videos, POST_COPY, post_source)
        movie_hashes[POST_COPY] = file_sha(post_source)
        index=(json.dumps(illustrations,ensure_ascii=False,indent=2)+'\n').encode()
        art.writestr(ZipInfo('按题号的配图索引.json',(2020,1,1,0,0,0)),index,compress_type=ZIP_DEFLATED)
        picture_hashes['按题号的配图索引.json']=hashlib.sha256(index).hexdigest()
    verify_zip(out/VIDEO,movie_hashes);verify_zip(out/ART,picture_hashes)
    require((out/VIDEO).stat().st_size<2_147_483_648,'超过GitHub单附件大小')
    (out/'video-checks.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{file_sha(out/n)}  {n}\n' for n in (VIDEO,ART,'video-checks.json')))


def publish(folder):
    require([r['id'] for r in read(folder/'video-checks.json')]==IDS,'完整72篇已验收视频')
    request = Path(__file__).with_name('制作请求.json')
    path = request.relative_to(BOOKS.parents[2])
    remote = api('contents/' + quote(path.as_posix()) + '?' + urlencode({'ref': BRANCH}))
    if base64.b64decode(remote['content']) != request.read_bytes():
        print('GitHub 已收到下一版制作请求，交由接替运行发布。', flush=True)
        return
    names={VIDEO,ART,'video-checks.json','SHA256SUMS.txt'}
    transport=runpy.run_path(str(BOOKS/'发布附件.py'))
    transport['publish_files'](folder,TAG,names,TITLE,NOTES)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);ap.add_argument('--publish',action='store_true')
    a=ap.parse_args();package(a.source,a.output)
    if a.publish:publish(a.output)
