"""Publish the complete five-guide edition and an overlay for existing four-guide downloads."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import fitz
from catalog import BOOKS, EDITION_FILES, FILES, PLANNING_FILE, book_ids, revised_files

HERE=Path(__file__).resolve().parent
REPO='AlienCodes/university-entrance-examination'
PREVIOUS_TAG='ielts-writing-21-10-intensive-video-v6'
TAG='ielts-writing-21-10-five-handouts-v2'
COMPLETE='IELTS-Writing-96-Five-Handouts.zip'
UPDATE='IELTS-Writing-Handout-Update.zip'
OLD_ARCHIVE='IELTS-Writing-96-Four-PDFs.zip'
OLD_INDEX='handout-checks.json'
OLD_SHA={OLD_ARCHIVE:'d0dc3097f34d7935a97053c55cd8239a6115b66b15b004017e3c9f425156b618',
         OLD_INDEX:'f7952166cf46a5d2bbbd111a25bc5ff142b04ef9746f913d5d33358ed8ce9723'}
INDEX='handout-checks.json'
SUMS='SHA256SUMS.txt'
SAMPLES={'21-2-1':'21-2-Task1','21-1-2':'21-1-Task2'}
ORDER={key:folder for book in BOOKS for key,folder in book_ids(book).items()}


def check(ok,why):
    if not ok:
        raise ValueError(why)


def read(p):
    return json.loads(p.read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def write_member(archive,member,blob):
    entry=ZipInfo(member,date_time=(2026,1,1,0,0,0))
    entry.compress_type=ZIP_STORED
    entry.external_attr=0o100644<<16
    archive.writestr(entry,blob)


def book(bundle,root,receipt,out):
    expected=book_ids(bundle)
    rows=read(receipt)
    check([r['id'] for r in rows]==list(expected),bundle)
    out.mkdir(parents=True,exist_ok=True)
    with ZipFile(out/f'book-{bundle}.zip','w') as z:
        for row in rows:
            key=row['id'];folder=expected[key]
            check(row['folder']==folder and set(row['files'])==set(revised_files(key)),key)
            for name, info in row['files'].items():
                data=(root/folder/name).read_bytes()
                check(digest(data)==info['sha256'] and len(data)==info['bytes'],(key,name))
                write_member(z,folder+'/'+name,data)
    shutil.copyfile(receipt,out/f'book-{bundle}.json')


def download_original(name,work):
    file=work/name
    base='https://github.com/'+REPO+'/releases/download/'+PREVIOUS_TAG+'/'
    if not file.is_file() or hash_file(file)!=OLD_SHA[name]:
        with urlopen(Request(base+name,headers={'User-Agent':'IELTS-five-handouts'}),timeout=180) as src,file.open('wb') as dst:
            shutil.copyfileobj(src,dst,2**20)
    check(hash_file(file)==OLD_SHA[name],name+' source release checksum')
    return file


def verify_pdf(data,key,name,info,signature,row):
    check(len(data)==info['bytes'] and digest(data)==info['sha256'],(key,name,'changed bytes'))
    with fitz.open(stream=data,filetype='pdf') as d:
        check(len(d)==info['pages'] and len(d)>0,(key,name,'page count'))
        if name==PLANNING_FILE:
            text=''.join(p.get_text() for p in d)
            check(text.count('这样落笔')==row['sentences'] and '范文与中文对照' in text,(key,'sentence coverage'))
        if key.endswith('-1') and name in (FILES[1],PLANNING_FILE):
            fig=info['chart']
            check(fig['page']==1 and fig['approved_svg_sha256']==signature['graphic_sha256']
                  and digest(d.embfile_get('approved-source.svg'))==signature['graphic_sha256'],(key,name,'source SVG'))
            first=d[0];rect=fitz.Rect(fig['box'])
            check(first.rect.contains(rect) and min(rect.width,rect.height)>169 and
                  '原题图' in first.get_text() and first.get_xobjects(),(key,name,'figure is not visible on page one'))
            result=first.get_pixmap(matrix=fitz.Matrix(1.6,1.6),clip=rect,alpha=False)
            check(digest(result.samples_mv)==fig['pdf_region_sha256'],(key,name,'first page pixels'))


def verify_zip(filename,entries):
    with ZipFile(filename) as z:
        check(z.namelist()==list(entries),(filename.name,'folder names or file order'))
        for member,info in entries.items():
            check(z.getinfo(member).file_size==info['bytes'],member)
            with z.open(member) as f:
                check(hashlib.file_digest(f,'sha256').hexdigest()==info['sha256'],member)


def assemble(books,work,out):
    work.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    old=read(download_original(OLD_INDEX,work));source=download_original(OLD_ARCHIVE,work)
    check([r['id'] for r in old]==list(ORDER),'source IDs')
    rows={r['id']:r for r in old}
    signed=read(HERE/'五份讲义出版签名.json')
    allfiles={};patchfiles={};index=[]
    pages=Counter();figures=0
    with ZipFile(source) as prev,ZipFile(out/COMPLETE,'w') as full,ZipFile(out/UPDATE,'w') as overlay:
        orig={folder+'/'+n for folder in ORDER.values() for n in FILES}
        check(len(prev.namelist())==384 and set(prev.namelist())==orig,'source inventory')
        for b in BOOKS:
            new=read(books/f'book-{b}.json')
            check([r['id'] for r in new]==list(book_ids(b)),b)
            with ZipFile(books/f'book-{b}.zip') as changed:
                for updated in new:
                    key=updated['id'];folder=ORDER[key];row=rows[key];proof=signed['lessons'][key]
                    check(row['folder']==updated['folder']==folder and set(updated['files'])==set(revised_files(key)),key)
                    check(row['manuscript_sha256']==updated['manuscript_sha256']==proof['manuscript_sha256'] and
                          row['display_sha256']==updated['display_sha256']==proof['display_sha256'],(key,'locked lesson'))
                    merged=dict(row,files={},archive=COMPLETE,planning_sha256=proof['planning_sha256'])
                    for n in EDITION_FILES:
                        member=folder+'/'+n
                        if n in updated['files']:
                            info=updated['files'][n];data=changed.read(member)
                            verify_pdf(data,key,n,info,proof,row)
                            write_member(overlay,member,data);patchfiles[member]=info
                            figures+=int('chart' in info)
                            if key in SAMPLES and n in (PLANNING_FILE,FILES[1]):
                                suffix='Planning' if n==PLANNING_FILE else 'Writing-with-HD-Chart'
                                (out/f'{SAMPLES[key]}-{suffix}.pdf').write_bytes(data)
                        else:
                            info=row['files'][n];data=prev.read(member)
                            check(digest(data)==info['sha256'] and len(data)==info['bytes'],(key,n,'prior edition'))
                        write_member(full,member,data);allfiles[member]=info;merged['files'][n]=info;pages[n]+=info['pages']
                    index.append(merged)
    check(len(allfiles)==480 and len(patchfiles)==sum(len(revised_files(k)) for k in ORDER) and figures==96,
          ('incomplete publication',len(allfiles),len(patchfiles),figures))
    check((out/COMPLETE).stat().st_size<2**31,'single-asset size limit')
    verify_zip(out/COMPLETE,allfiles);verify_zip(out/UPDATE,patchfiles)
    (out/INDEX).write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n')
    peers=sorted(p for p in out.iterdir() if p.name!=SUMS)
    (out/SUMS).write_text(''.join(hash_file(p)+'  '+p.name+'\n' for p in peers))
    print('96 lesson folders, 480 PDFs, 96 exact chart placements, 1333 decisions',dict(pages),flush=True)


def gh(*args):
    return subprocess.check_output(['gh',*args],text=True).strip()


def publish(out):
    check(os.environ['GITHUB_REPOSITORY']==REPO,REPO)
    revision=os.environ['GITHUB_SHA']
    local={p.name:(p.stat().st_size,'sha256:'+hash_file(p)) for p in out.iterdir()}
    check({COMPLETE,UPDATE,SUMS,INDEX}.issubset(local),'missing archives')
    release_endpoint=f'repos/{REPO}/releases/tags/{TAG}'
    current=subprocess.run(['gh','api',release_endpoint],capture_output=True,text=True)
    body=('每篇一个文件夹，依次收录视频同款精读、分步写作、逐句语法、范文评分及独立的构思步骤讲义。'
          '48道小作文的第02、05份PDF均在第一页嵌入原先核准的高清题图和中英文原题。\n\n'
          '完整下载请选择 IELTS-Writing-96-Five-Handouts.zip。已有四件套可下载 IELTS-Writing-Handout-Update.zip 并按同名文件夹更新。'
          '更新包含96份新构思、48份带原题图的分步讲义及1份修订了句子成分标注的语法讲义。'
          '两类大小作文的构思PDF样例可单独下载。评分为基于公开雅思标准的教学估分。')
    releases=f'repos/{REPO}/releases'
    if current.returncode:
        check('404' in current.stderr+current.stdout,'release lookup failed')
        latest=json.loads(gh('api',releases+'?per_page=100'))
        meta=next((r for r in latest if r['tag_name']==TAG and r['draft']),None)
        if meta is None:
            request=out.parent/'release-create.json'
            request.write_text(json.dumps(dict(tag_name=TAG,target_commitish=revision,draft=True,
                name='剑桥雅思写作 21–10 册｜96篇 · 480份PDF（含独立构思步骤与高清原题图）',body=body,make_latest='false'),ensure_ascii=False))
            meta=json.loads(gh('api','--method','POST',releases,'--input',str(request)))
        elif meta['target_commitish']!=revision:
            check(all(a['name'] in local and (a['state']=='starter' or (a['size'],a['digest'])==local[a['name']]) for a in meta['assets']),'unfinished draft contains different assets')
            meta=json.loads(gh('api','--method','PATCH',releases+'/'+str(meta['id']),'-f','target_commitish='+revision))
    else:
        meta=json.loads(current.stdout)
    if meta['draft']:
        check(meta['target_commitish']==revision,'different draft release revision')
    def assets():
        return {a['name']:a for page in json.loads(gh('api','--paginate','--slurp',
                f"repos/{REPO}/releases/{meta['id']}/assets?per_page=100")) for a in page}
    remote=assets()
    if not meta['draft']:
        check(local=={n:(a['size'],a['digest']) for n,a in remote.items()},
              'immutable public release differs from verified assets')
    for n,stamp in local.items():
        a=remote.get(n)
        if a and (a['size'],a['digest'])==stamp:
            continue
        check(meta['draft'],n+' already publicly published with other contents')
        # A draft from an earlier Actions run can be listed by numeric ID while
        # tag-based CLI lookup still returns 404. Use its documented upload URL.
        upload_url=meta['upload_url'].split('{',1)[0]+'?name='+quote(n,safe='')
        for attempt in range(4):
            seen=assets().get(n)
            if seen and (seen['size'],seen['digest'])==stamp:
                break
            if seen:
                check(seen['state']=='starter',n+' already exists with different contents')
                gh('api','--method','DELETE',releases+'/assets/'+str(seen['id']))
            headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'User-Agent':'IELTS-handouts-publication',
                     'Accept':'application/vnd.github+json','Content-Type':'application/octet-stream',
                     'Content-Length':str(stamp[0]),'X-GitHub-Api-Version':'2022-11-28'}
            try:
                with (out/n).open('rb') as binary:
                    request=Request(upload_url,data=binary,method='POST',headers=headers)
                    with urlopen(request,timeout=900) as answer:
                        asset=json.loads(answer.read())
                check((asset['size'],asset['digest'])==stamp,n+' uploaded data do not match')
                break
            except OSError:
                if attempt==3:raise
                time.sleep(2**attempt)
    remote=assets()
    check(local=={n:(a['size'],a['digest']) for n,a in remote.items()},'remote assets differ')
    if meta['draft']:
        gh('api','--method','PATCH',releases+'/'+str(meta['id']),'-F','draft=false','-f','make_latest=false')
        # Draft assets initially expose temporary untagged browser URLs.
        remote=assets()
    for n,a in remote.items():
        with (out/n).open('rb') as f:prefix=f.read(64)
        for attempt in range(5):
            try:
                with urlopen(Request(a['browser_download_url'],headers={'Range':'bytes=0-63','User-Agent':'IELTS-shop-delivery'}),timeout=50) as f:
                    check(f.read(64)==prefix,n)
                break
            except OSError:
                if attempt==4: raise
                time.sleep(2**attempt)
    link=f'https://github.com/{REPO}/releases/tag/{TAG}'
    previous=json.loads(gh('api',f'repos/{REPO}/releases/tags/{PREVIOUS_TAG}'))
    if link not in previous['body']:
        old_notes=out.parent/'previous-release-notes.txt'
        old_notes.write_text(f'新版讲义已增至每篇5份，并在小作文分步写作和构思讲义首页加入高清原题图。[下载新版480份讲义]({link})\n\n'+previous['body'])
        gh('release','edit',PREVIOUS_TAG,'--repo',REPO,'--notes-file',str(old_notes))
    print(link,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='mode',required=True)
    b=sub.add_parser('book');b.add_argument('number',type=int);b.add_argument('root',type=Path);b.add_argument('receipt',type=Path);b.add_argument('out',type=Path)
    a=sub.add_parser('assemble');a.add_argument('books',type=Path);a.add_argument('work',type=Path);a.add_argument('out',type=Path)
    p=sub.add_parser('publish');p.add_argument('out',type=Path)
    args=parser.parse_args()
    if args.mode=='book':book(args.number,args.root,args.receipt,args.out)
    elif args.mode=='assemble':assemble(args.books,args.work,args.out)
    else:publish(args.out)
