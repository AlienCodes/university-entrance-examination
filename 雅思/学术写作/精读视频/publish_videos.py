"""Verify the complete 96-video edition and stage size-bounded GitHub Release archives."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

from translations import lessons


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def package(source, target, art_dir, archive_stem='IELTS-Academic-Writing-21-10-Aiden'):
    rows=[r for b in range(21,9,-1) for r in lessons(b)]
    target.mkdir(parents=True,exist_ok=True)
    wanted={r['id'] for r in rows}
    if {p.stem for p in source.rglob('*.json')}!=wanted or len(list(source.rglob('*.mp4')))!=96:
        raise ValueError('Expected the verified videos and receipts for all 96 essays')
    groups=[[]]; size=0; checks=[]
    artwork=set()
    briefs=json.loads(Path(__file__).with_name('片尾配图.json').read_text())
    for row in rows:
        receipts=list(source.rglob(row['id']+'.json'))
        if len(receipts)!=1: raise ValueError(row['id'])
        rec=json.loads(receipts[0].read_text())
        closing=rec['closing']; end,show,finish=rec['frames'][-3:]
        art_sha=closing['art_sha256']
        art_file=art_dir/(row['id']+'.webp')
        report=json.loads((art_dir/(row['id']+'.art.json')).read_text())
        review = Path(__file__).with_name('译文复核') / (row['id'] + '.json')
        if (closing['translation_review_sha256'] != sha(review) or report['essay']!=row['id'] or report['sha256']!=art_sha or sha(art_file)!=art_sha
                or len(art_sha)!=64 or art_sha in artwork or (show-end,finish-show)!=(15,60)
                or (closing['blank_frames'],closing['illustration_frames'])!=(15,60)
                or closing['essay_sha256']!=row['sha256'] or closing['scene']!=briefs[row['id']]['scene']):
            raise ValueError(row['id']+': missing or mismatched illustrated ending')
        artwork.add(art_sha)
        name=row['id']+' '+row['title']+'.mp4'
        video=receipts[0].parent/name
        if (rec['essay']!=row['id'] or rec['english_sha256']!=row['sha256'] or rec['file']!=name
                or rec['narrator']['speaker']!='Aiden' or rec['frames'][:3]!=[0,45,105]
                or rec['sentences']!=sum(map(len,row['aligned'])) or rec['verified_phrases']<rec['sentences']
                or rec['bytes']!=video.stat().st_size or rec['sha256']!=sha(video)):
            raise ValueError(f"{name}: release evidence differs from the rendered video")
        if size+rec['bytes']>1_950_000_000 and groups[-1]:
            groups.append([]);size=0
        groups[-1].append(video);size+=rec['bytes'];checks.append(rec)
    for i,files in enumerate(groups,1):
        suffix=f'-{i:02}-of-{len(groups):02}' if len(groups)>1 else ''
        path=target/(archive_stem+suffix+'.zip')
        with ZipFile(path,'w',ZIP_STORED) as z:
            for f in files:z.write(f,f.name)
        with ZipFile(path) as z:
            if z.testzip() or z.namelist()!=[f.name for f in files]:
                raise ValueError(path)
    (target/'video-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=1)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path);parser.add_argument('target',type=Path)
    parser.add_argument('--art',type=Path,required=True)
    a=parser.parse_args();package(a.source,a.target,a.art)
