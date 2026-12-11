"""Assemble 96 four-PDF folders, verify their contents and attach them to the video Release."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import ZipFile, ZIP_STORED, ZipInfo
from catalog import BOOKS, FILES, book_ids


REPO = 'AlienCodes/university-entrance-examination'
TAG = 'ielts-writing-21-10-intensive-video-v6'
ARCHIVE = 'IELTS-Writing-96-Four-PDFs'
PROOF = 'handout-checks.json'
DIGESTS = 'handout-SHA256SUMS.txt'
MAX_ASSET = 1_930_000_000


def require(flag, why):
    if not flag:
        raise ValueError(why)


def sha(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def folder_zip(book, root, receipt, dest):
    expected = book_ids(book)
    rows = read_json(receipt)
    require([r['id'] for r in rows] == list(expected), (book,'receipt IDs'))
    require({p.name for p in root.iterdir()} == set(expected.values()), (book,'student folders'))
    dest.mkdir(parents=True,exist_ok=True)
    with ZipFile(dest/f'book-{book}.zip','w',ZIP_STORED) as archive:
        for row in rows:
            name = expected[row['id']]
            require(name == row['folder'] and set(row['files']) == set(FILES)
                    and {p.name for p in (root/name).iterdir()} == set(FILES), (name,'need exactly four PDFs'))
            for filename in FILES:
                pdf = root/name/filename
                r = row['files'][filename]
                require(r['bytes'] == pdf.stat().st_size and sha(pdf) == r['sha256'] and r['pages'] > 0, (name,filename))
                archive.write(pdf, name+'/'+filename)
    shutil.copyfile(receipt, dest/f'book-{book}.json')


def gather(archives, dest):
    dest.mkdir(parents=True,exist_ok=True)
    index = []
    packs = [[]]
    size = 0
    for b in BOOKS:
        rows = read_json(archives/f'book-{b}.json')
        names = book_ids(b)
        require([r['id'] for r in rows] == list(names), (b,'lesson identities'))
        book = archives/f'book-{b}.zip'
        with ZipFile(book) as z:
            expected = {name+'/'+filename for name in names.values() for filename in FILES}
            require(len(z.namelist()) == len(expected) and set(z.namelist()) == expected, (b,'book inventory'))
        if packs[-1] and size + book.stat().st_size > MAX_ASSET:
            packs.append([])
            size = 0
        packs[-1].append((book,rows))
        size += book.stat().st_size
    for i, group in enumerate(packs,1):
        suffix = f'-{i:02d}-of-{len(packs):02d}' if len(packs)>1 else ''
        file = dest/(ARCHIVE + suffix + '.zip')
        expected = {}
        with ZipFile(file,'w',ZIP_STORED) as target:
            for book,rows in group:
                with ZipFile(book) as part:
                    for r in rows:
                        require(set(r['files']) == set(FILES), r['id'])
                        for filename in FILES:
                            member = r['folder']+'/'+filename
                            require(member not in expected, 'duplicate: '+member)
                            info = r['files'][filename]
                            out = ZipInfo(member, (2026,1,1,0,0,0))
                            out.compress_type = ZIP_STORED
                            out.file_size = info['bytes']
                            with part.open(member) as fr,target.open(out,'w') as to:
                                shutil.copyfileobj(fr,to,1024*1024)
                            expected[member] = info
                        index.append(dict(r, archive=file.name))
        require(file.stat().st_size<2_000_000_000,file.name)
        with ZipFile(file) as z:
            require(len(z.namelist()) == len(expected) and set(z.namelist()) == set(expected),file.name)
            for member,info in expected.items():
                require(z.getinfo(member).file_size == info['bytes'],member)
                with z.open(member) as f:require(hashlib.file_digest(f,'sha256').hexdigest()==info['sha256'],member)
    require(len(index)==96 and len({r['folder'] for r in index})==96 and
            sum(len(r['files']) for r in index)==384 and sum(r['sentences'] for r in index)==1333 and
            sum(r['parts'] for r in index)==1377, 'incomplete collection')
    (dest/PROOF).write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n')
    peers = sorted([*dest.glob(ARCHIVE+'*.zip'), dest/PROOF])
    (dest/DIGESTS).write_text(''.join(sha(f)+'  '+f.name+'\n' for f in peers))
    print(f'{len(index)} verified folders, 384 PDFs, '+', '.join(f'{f.name} ({f.stat().st_size} bytes)' for f in peers), flush=True)


def gh(*args):
    return subprocess.check_output(['gh',*args],text=True).strip()


def publish(folder):
    repo = os.environ.get('GITHUB_REPOSITORY',REPO)
    require(repo == REPO,'unexpected repository')
    files = sorted(folder.iterdir())
    sums = dict((name,hash_) for hash_,name in (s.split('  ',1) for s in (folder/DIGESTS).read_text().splitlines()))
    require(set(sums) == {f.name for f in files}-{DIGESTS} and
            all(k in (PROOF,DIGESTS) or (k.startswith(ARCHIVE) and k.endswith('.zip')) for k in [f.name for f in files]),
            'unexpected contents of publication folder')
    for path in files:
        if path.name != DIGESTS:require(sha(path) == sums[path.name], path.name)
    endpoint = 'repos/'+repo+'/releases/tags/'+TAG
    # The video job is the only owner of the public tag. It can finish before or after the PDFs.
    deadline = time.monotonic() + 3*3600
    while True:
        probe = subprocess.run(['gh','api',endpoint],capture_output=True,text=True)
        if probe.returncode==0:
            release = json.loads(probe.stdout)
            if not release['draft']:break
        elif '404' not in probe.stderr+probe.stdout:
            raise RuntimeError(probe.stderr)
        if time.monotonic()>=deadline:
            raise RuntimeError('The signed video Release is not public yet; retain and publish the existing handout artifact.')
        time.sleep(60)
    def remote():
        return {a['name']:a for pg in json.loads(gh('api','--paginate','--slurp',f"repos/{repo}/releases/{release['id']}/assets?per_page=100")) for a in pg}
    attached = remote()
    require('video-checks.json' in attached and 'SHA256SUMS.txt' in attached and
            any(n.startswith('IELTS-Writing-21-10-Aiden-4K') for n in attached), 'not the finished 96-film release')
    with urlopen(Request(attached['video-checks.json']['browser_download_url'],
                         headers={'User-Agent':'IELTS-lesson-pairing'}),timeout=50) as response:
        video_bytes=response.read()
    require('sha256:'+hashlib.sha256(video_bytes).hexdigest()==attached['video-checks.json']['digest'],
            'The public video index changed during download')
    movies={r['id']:r for r in json.loads(video_bytes)}
    guides=read_json(folder/PROOF)
    require(len(movies)==len(guides)==96 and set(movies)=={x['id'] for x in guides},'video and handout IDs differ')
    for guide in guides:
        movie=movies[guide['id']]
        require(movie['file']==guide['folder']+'.mp4' and Path(movie['member']).name==movie['file']
                and movie['english_sha256']==guide['manuscript_sha256'] and
                movie['reviewed_sha256']==guide['display_sha256'],(guide['id'],'movie / PDF pairing'))
    for file in files:
        digest = 'sha256:' + sha(file)
        if file.name in attached:
            require(attached[file.name]['digest'] == digest, file.name+' already published, differs')
        else:
            gh('release','upload',TAG,str(file),'--repo',repo)
    attached = remote()
    for file in files:
        a = attached[file.name]
        require(a['size'] == file.stat().st_size and a['digest'] == 'sha256:'+sha(file),file.name)
        with file.open('rb') as f: expected=f.read(64)
        req = Request(a['browser_download_url'], headers={'Range':'bytes=0-63','User-Agent':'IELTS-study-download'})
        for attempt in range(5):
            try:
                with urlopen(req,timeout=35) as h:require(h.read(64)==expected,a['name'])
                break
            except (HTTPError,URLError,TimeoutError):
                if attempt==4: raise
                time.sleep(2**attempt)
    print(release['html_url'], flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command',required=True)
    b=sub.add_parser('book')
    b.add_argument('book',type=int);b.add_argument('root',type=Path);b.add_argument('receipt',type=Path);b.add_argument('dest',type=Path)
    c=sub.add_parser('gather');c.add_argument('archives',type=Path);c.add_argument('dest',type=Path)
    d=sub.add_parser('publish');d.add_argument('folder',type=Path)
    a=parser.parse_args()
    if a.command=='book':folder_zip(a.book,a.root,a.receipt,a.dest)
    elif a.command=='gather':gather(a.archives,a.dest)
    else:publish(a.folder)
