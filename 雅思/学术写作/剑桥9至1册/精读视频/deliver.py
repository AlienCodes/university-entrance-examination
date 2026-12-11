"""Package all checked videos and separate original pictures; read back every public attachment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_STORED, ZIP_DEFLATED

from course import BOOKS, IDS, check_file, file_sha, lesson, read, require
from ending import render_ending

TAG='ielts-writing-9-1-aiden-4k-v1'
VIDEO='Cambridge-IELTS-Writing-9-1-72-Aiden-4K.zip'
ART='Cambridge-IELTS-Writing-9-1-36-Closing-Images.zip'
REPO='AlienCodes/university-entrance-examination'
TITLE='剑桥雅思写作 9–1 册｜72 篇逐句精读 · Aiden 4K'
NOTES=('36 篇小作文和 36 篇大作文。下载文件名含 72-Aiden-4K 的 ZIP 即可一次取得全部视频，按册号和 Test 排列。'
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
        index=(json.dumps(illustrations,ensure_ascii=False,indent=2)+'\n').encode()
        art.writestr(ZipInfo('按题号的配图索引.json',(2020,1,1,0,0,0)),index,compress_type=ZIP_DEFLATED)
        picture_hashes['按题号的配图索引.json']=hashlib.sha256(index).hexdigest()
    verify_zip(out/VIDEO,movie_hashes);verify_zip(out/ART,picture_hashes)
    require((out/VIDEO).stat().st_size<2_147_483_648,'超过GitHub单附件大小')
    (out/'video-checks.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{file_sha(out/n)}  {n}\n' for n in (VIDEO,ART,'video-checks.json')))


def publish(folder):
    shared=runpy.run_path(str(BOOKS/'发布精读资料.py'))
    gh,assets,readback=shared['gh'],shared['assets'],shared['readback']
    require(os.environ['GITHUB_REPOSITORY']==REPO,'错误仓库')
    names={VIDEO,ART,'video-checks.json','SHA256SUMS.txt'}
    require({p.name for p in folder.iterdir()}==names and [r['id'] for r in read(folder/'video-checks.json')]==IDS,'完整72篇及四个附件')
    expected={name:(folder.joinpath(name).stat().st_size,'sha256:'+file_sha(folder/name)) for name in names}
    hashes=dict(line.split('  ',1)[::-1] for line in (folder/'SHA256SUMS.txt').read_text().splitlines())
    require(hashes=={n:v[1][7:] for n,v in expected.items() if n!='SHA256SUMS.txt'},'本地SHA清单')
    endpoint=f'repos/{REPO}/releases'
    base=subprocess.run(['gh','api',endpoint+'/tags/'+TAG],capture_output=True,text=True)
    if base.returncode:
        require('404' in base.stderr+base.stdout,base.stderr)
        records=[r for r in json.loads(gh('api',endpoint+'?per_page=100')) if r['tag_name']==TAG]
        if not records:
            with tempfile.TemporaryDirectory() as tmp:
                data=Path(tmp)/'release.json'
                data.write_text(json.dumps(dict(tag_name=TAG,target_commitish=os.environ['GITHUB_SHA'],name=TITLE,body=NOTES,draft=True,make_latest='false'),ensure_ascii=False))
                records=[json.loads(gh('api','--method','POST',endpoint,'--input',str(data)))]
        release=records[0]
    else:
        release=json.loads(base.stdout)
    require(release['tag_name']==TAG,'release identity')
    known=assets(release)
    require(set(known)<=names,'额外附件')
    for name in sorted(names):
        old=known.get(name,{})
        if (old.get('size'),old.get('digest'))!=expected[name]:
            require(release['draft'],name+' 已公开版本与本次字节不同')
            gh('release','upload',TAG,str(folder/name),'--repo',REPO,'--clobber')
    require({n:(v['size'],v['digest']) for n,v in assets(release).items()}==expected,'远程附件SHA')
    if release['draft']:
        gh('api','--method','PATCH',f'{endpoint}/{release["id"]}','-F','draft=false','-f','make_latest=false')
    live=json.loads(gh('api',endpoint+'/tags/'+TAG))
    require(not live['draft'] and live['id']==release['id'],'Release 发布状态')
    for name,asset in assets(live).items():
        readback(asset,expected[name][1][7:])
        print('公开链接完整回读通过',name,flush=True)
    print(live['html_url'],flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);ap.add_argument('--publish',action='store_true')
    a=ap.parse_args();package(a.source,a.output)
    if a.publish:publish(a.output)
