"""Rebuild the reading cards while keeping the verified writing films' original audio and timings."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from publish_videos import package, sha
from translations import apply, EDITION, lessons, store
from writing_queue import list_artifacts
from writing_video import encode_stills, load_lesson, pictures, verify_frames
from writing_words import REVIEWS, ROOT, WORDS, load_words, sync_review

ART = ROOT / '片尾插图成品'
SOURCE_TAG = 'ielts-academic-writing-21-10-aiden'
SOURCE_MANIFEST = '8dd79be03f6b84d3b2a7623b84bda8da21ed210b2c85e2e310d7ec7b0d3c8fd5'
SOURCE_ZIP = 'IELTS-Academic-Writing-21-10-Aiden.zip'
SOURCE_ZIP_SHA = '5f17a9b7d509ad7e46d42ef54eb9884aef5bed3d22a004f89e2ee49f6457fd92'
VERSION = 'large-type-sentence-vocabulary-v2'
ACCEPTED_EDITION_RUNS = (47466222581, 47465683155)
PRIOR_WORDS_RUNS = (*ACCEPTED_EDITION_RUNS, 47464388661)


def originals(manifest):
    if sha(manifest) != SOURCE_MANIFEST:
        raise ValueError('Original full-edition verification manifest has changed')
    records = {r['essay']: r for r in json.loads(manifest.read_text())}
    if len(records) != 96 or sum(r['sentences'] for r in records.values()) != 1266:
        raise ValueError('Incorrect original edition')
    return records


def plan(manifest):
    records = originals(manifest)
    sources = {}
    for run in (47459749339, 47444912536):
        for artifact in list_artifacts(run):
            if not artifact['expired'] and artifact['size_in_bytes'] and artifact['name'].startswith('writing-video-'):
                sources.setdefault(artifact['name'].removeprefix('writing-video-'), str(run))
    previous_words, accepted = {}, {}
    for run in PRIOR_WORDS_RUNS:
        names = {item['name'] for item in list_artifacts(run) if not item['expired'] and item['size_in_bytes']}
        for key in records:
            if 'writing-vocabulary-text-'+key in names:
                previous_words.setdefault(key,str(run))
                if run in ACCEPTED_EDITION_RUNS and 'writing-vocabulary-video-'+key in names:
                    accepted.setdefault(key,str(run))
    matrix = [dict(essay=key, source=sources.get(key, ''), words_run=previous_words.get(key, ''))
              for key in records if key not in accepted]
    with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
        for label, value in [('essays',matrix), ('accepted',accepted)]:
            print(label+'='+json.dumps(value,separators=(',',':')),file=stream)


def restore_completed(videos, text):
    accepted = json.loads(os.environ['ACCEPTED'])
    videos.mkdir(parents=True,exist_ok=True)
    text.mkdir(parents=True,exist_ok=True)
    for run in set(accepted.values()):
        keys=[k for k,source in accepted.items() if source==run]
        names=[f'writing-vocabulary-{kind}-{k}' for k in keys for kind in ('video','text')]
        with tempfile.TemporaryDirectory(dir=videos.parent) as temp:
            subprocess.run(['gh','run','download',run,'--repo',os.environ['GITHUB_REPOSITORY'],
                            '--dir',temp,*[arg for name in names for arg in ('--name',name)]],check=True)
            for key in keys:
                folder='writing-vocabulary-video-'+key
                (Path(temp)/folder).rename(videos/folder)
                (Path(temp)/('writing-vocabulary-text-'+key)/(key+'.json')).rename(text/(key+'.json'))


def extract_original(key, manifest, target):
    rec = originals(manifest)[key]
    target.mkdir(parents=True, exist_ok=True)
    subprocess.run(['gh','release','download',SOURCE_TAG,'-p',SOURCE_ZIP,'-D',str(target),'--clobber'],check=True)
    archive = target / SOURCE_ZIP
    if sha(archive) != SOURCE_ZIP_SHA:
        raise ValueError('Published original archive differs')
    with ZipFile(archive) as book:
        if rec['file'] not in book.namelist() or Path(rec['file']).name != rec['file']:
            raise ValueError('Missing original movie')
        with book.open(rec['file']) as source, (target/rec['file']).open('wb') as out:
            shutil.copyfileobj(source, out)
    archive.unlink()


def audio_identity(movie):
    import closing_frames
    digest = closing_frames.aac_hash(movie).decode().split('=')[-1]
    packets = subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries',
                                       'packet=pts,dts,duration,size','-of','csv=p=0',str(movie)])
    return digest, hashlib.sha256(packets).hexdigest()


def render(key, manifest, source, words, work, output):
    import closing_frames
    rec = originals(manifest)[key]
    row = load_lesson(key)
    review = REVIEWS / (key + '.json')
    apply(row, review)
    entries = load_words(row, words)
    bounds = rec['frames']
    if source.is_dir():
        source = source / rec['file']
    if (rec['english_sha256'] != row['sha256'] or rec['narrator']['speaker'] != 'Aiden'
            or rec['file'] != source.name or source.stat().st_size != rec['bytes'] or sha(source) != rec['sha256']
            or len(entries) != rec['sentences'] or len(bounds) != len(entries)+5 or bounds[:3] != [0,45,105]
            or (bounds[-2]-bounds[-3], bounds[-1]-bounds[-2]) != (15,60)
            or any(a >= b for a,b in zip(bounds, bounds[1:]))):
        raise ValueError(key + ': source movie, script or timing is not the verified master')
    work.mkdir(parents=True, exist_ok=True)
    editorial = work / 'updated-review.json'
    shutil.copyfile(review, editorial)
    sync_review(row, entries, editorial)
    pictures(row, work, vocabulary=entries)
    stills = work / 'stills'
    # Decode the master title and question themselves, including the exact Task 1 chart.
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-threads','2','-i',str(source),'-an',
                    '-vf',r'select=eq(n\,0)+eq(n\,45)','-fps_mode','passthrough','-frames:v','2',
                    '-threads','1','-start_number','0',str(stills/'%03d.png')],check=True)
    blank, art = (stills / f'{n:03}.png' for n in (len(bounds)-3, len(bounds)-2))
    closing = closing_frames.slides(ART, row, blank, art)
    if any(rec['closing'][k] != closing[k] for k in ('art_sha256','essay_sha256','scene','blank_frames','illustration_frames')):
        raise ValueError(key + ': original illustration differs')
    closing['translation_review_sha256'] = sha(editorial)
    visual = encode_stills(work, stills, bounds)
    movie = work / 'vocabulary.mp4'
    subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(visual),'-i',str(source),
                    '-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',str(movie)],check=True)
    identity = audio_identity(source)
    if audio_identity(movie) != identity:
        raise ValueError(key + ': AAC content or packet timings changed')
    verify_frames(movie, stills, bounds, vocabulary=True)
    closing_frames.verify(movie,bounds[-3],blank,art)
    output.mkdir(parents=True,exist_ok=True)
    final = output / rec['file']
    shutil.move(movie, final)
    rec.pop('body_source_sha256', None)
    receipt = dict(version=VERSION, sentences=len(entries), entries=sum(len(s['entries']) for s in entries.values()),
                   words_sha256=sha(words), original_video_sha256=rec['sha256'],
                   audio_sha256=identity[0], audio_packets_sha256=identity[1])
    rec.update(sha256=sha(final), bytes=final.stat().st_size, closing=closing, vocabulary=receipt)
    store(output / (key+'.json'), rec)
    print(key, receipt['sentences'], receipt['entries'], rec['bytes'], rec['sha256'], flush=True)


def finish(manifest, videos, text, target):
    records = originals(manifest)
    if {p.stem for p in text.glob('*.json')} != set(records):
        raise ValueError('Missing final vocabulary source')
    for book in range(21,9,-1):
        rows = lessons(book)
        for row in rows:
            key = row['id']
            path, review = text/(key+'.json'), REVIEWS/(key+'.json')
            apply(row, review)
            data = load_words(row, path)
            receipt, = videos.rglob(key+'.json')
            rec = json.loads(receipt.read_text())
            v = rec['vocabulary']
            if (v['version'] != VERSION or v['original_video_sha256'] != records[key]['sha256']
                    or v['words_sha256'] != sha(path) or v['sentences'] != len(data)
                    or v['entries'] != sum(len(s['entries']) for s in data.values()) or
                    len(v['audio_sha256']) != 64 or len(v['audio_packets_sha256']) != 64
                    or rec['frames'] != records[key]['frames'] or rec['narrator'] != records[key]['narrator']):
                raise ValueError(key+': receipt refers to different vocabulary, audio or timing')
            sync_review(row, data, review)
            if rec['closing']['translation_review_sha256'] != sha(review):
                raise ValueError(key+': rendered Chinese and PDF translation sources differ')
            for ref, item in data.items():
                i,j = map(int,ref.split('.'))
                row['aligned'][i-1][j-1][1] = item['zh']
            apply(row, review)
            shutil.copyfile(path, WORDS/(key+'.json'))
        store(EDITION/'审校数据'/f'{book}.json', rows)
    package(videos, target, ART, archive_stem='IELTS-Academic-Writing-21-10-Aiden-Vocabulary')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='mode', required=True)
    q = sub.add_parser('plan')
    q.add_argument('manifest', type=Path)
    q = sub.add_parser('extract')
    q.add_argument('key')
    for name in ('manifest','target'):
        q.add_argument(name, type=Path)
    q = sub.add_parser('render')
    q.add_argument('key')
    for name in ('manifest','source','words','work','output'):
        q.add_argument(name, type=Path)
    q = sub.add_parser('restore')
    q.add_argument('videos', type=Path)
    q.add_argument('text', type=Path)
    q = sub.add_parser('package')
    for name in ('manifest','videos','text','target'):
        q.add_argument(name, type=Path)
    a = p.parse_args()
    if a.mode == 'render':
        render(a.key, a.manifest, a.source, a.words, a.work, a.output)
    elif a.mode == 'restore':
        restore_completed(a.videos,a.text)
    elif a.mode == 'package':
        finish(a.manifest, a.videos, a.text, a.target)
    elif a.mode == 'extract':
        extract_original(a.key, a.manifest, a.target)
    else:
        plan(a.manifest)
