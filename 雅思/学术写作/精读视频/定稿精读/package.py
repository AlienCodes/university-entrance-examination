"""Assemble and read back every delivered film and its translation review."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from edition import ART, HERE, IDS, LOCK, ROOT, RULES, check_lesson, publication_manifest, read, require, sha, verify
from recovery import expected_revision


def file_hash(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def zip_member(name, compression):
    # A retry downloads fresh files with different mtimes; the approved archive must keep its digest.
    entry = ZipInfo(name, date_time=(1980,1,1,0,0,0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    entry.compress_type = compression
    return entry


def student_name(row):
    kind = {1: '小作文', 2: '大作文'}[row['task']]
    return f"{row['book']}-{row['test']} {kind}"


def video_member(row):
    return f"剑桥雅思{row['book']}/{student_name(row)}.mp4"


def study_materials(target, rows):
    from ending import verified_art
    target.parent.mkdir(exist_ok=True, parents=True)
    expected = {}
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp)/target.name
        with ZipFile(staged, 'w', ZIP_DEFLATED, compresslevel=7) as bundle:
            def add(name, data, compression=ZIP_DEFLATED):
                require(name not in expected, 'Duplicate study material: ' + name)
                expected[name] = sha(data)
                bundle.writestr(zip_member(name, compression), data, compress_type=compression, compresslevel=7)
            for key in IDS:
                row = rows[key]
                source = HERE/'逐句稿'/f'{key}.json'
                audit = HERE/'译词复核'/f'{key}.json'
                data, proof = check_lesson(key, row)
                source_bytes, review_bytes = source.read_bytes(), audit.read_bytes()
                require(sha(source_bytes) == proof['reviewed_sha256'] == json.loads(review_bytes)['reviewed_sha256'],
                        key + ' script changed during packaging')
                paper = f"剑桥雅思{row['book']} · Test {row['test']} · Writing Task {row['task']}"
                directory = f"剑桥雅思{row['book']}/{student_name(row)}"
                rule, zh_rule, minutes, minimum = RULES[row['task']]
                lines = [f"# {paper}　{row['title']}", '', '## 原题', '', row['question'], '', data['question_zh'],
                         '', rule, '', zh_rule, '', f'建议用时约{minutes}分钟，至少写{minimum}词。', '']
                if row['task'] == 1:
                    add(directory+'/题图.svg', row['chart'].read_bytes())
                    lines.extend(['![题图](题图.svg)', ''])
                else:
                    art = verified_art(row)
                    photo = (ART/f'{key}.webp').read_bytes()
                    require(sha(photo) == art['sha256'], key + ' ending photograph changed during packaging')
                    credit = dict(art, creator=art['artist'])
                    require(all(credit.get(f) for f in ('source', 'license', 'license_url', 'creator', 'crop', 'credit')),
                            key + ' photograph attribution is incomplete')
                    add(directory+'/片尾照片.webp', photo, ZIP_STORED)
                    add(directory+'/片尾照片署名.json', (json.dumps(credit, ensure_ascii=False, indent=2)+'\n').encode())
                number = 0
                for j, group in enumerate(data['paragraphs'], 1):
                    lines.extend([f'## 第{j}段', ''])
                    for sentence in group:
                        number += 1
                        lines.extend([f'### 第{number}句', ''])
                        for part in sentence['parts']:
                            lines.extend([part['en'], '', part['zh'], ''])
                            lines.extend(f'- **{word}**　{pos}　{meaning}' for word,pos,meaning in part['words'])
                            lines.append('')
                if row['task'] == 2:
                    lines.extend(['## 片尾照片', '', f"{art['title']}　{art['credit']}", ''])
                    if art.get('attribution_statement'):
                        lines.extend([art['attribution_statement'], ''])
                    lines.extend(['[照片](片尾照片.webp)　[来源、许可及裁切说明](片尾照片署名.json)', ''])
                add(directory+'/逐句精读.md', '\n'.join(lines).encode())
                add(directory+'/逐句稿.json', source_bytes)
                add(directory+'/独立复核.json', review_bytes)
        with ZipFile(staged) as bundle:
            names = bundle.namelist()
            require(len(names) == len(expected) == 96*3+48+48*2 and set(names) == set(expected) and
                    bundle.testzip() is None, 'Incomplete or corrupt study materials')
            for name, digest in expected.items():
                require(sha(bundle.read(name)) == digest, name + ' differs from its approved source')
        staged.replace(target)


def check_chart_layout(row, layout):
    from chart_page import geometry_options
    key = row['id']
    viewbox = [float(v) for v in ElementTree.parse(row['chart']).getroot().attrib['viewBox'].split()]
    require(layout and layout['chart_sha256'] == row['chart_sha256'] and layout['source_viewbox'] == viewbox and
            layout['complete'] is True and layout['canvas'] == [3840,2160] and layout['layout'] in ('beside','below'),
            key + ' missing proof of the complete original chart')
    views = layout['views']
    options = {option['name']: option['regions'] for option in geometry_options(row)}
    expected = options.get(layout['composition'])
    require(expected and len(views) == len(expected), key + ' unapproved chart composition')
    scale = layout['scale']
    require(math.isfinite(scale) and scale > 0, key + ' invalid chart scale')
    x, y, w, h = viewbox
    boundary = y
    displayed = {}
    for pane, region in zip(views, expected):
        require(all(pane[k] == region[k] for k in ('role', 'source', 'visible')),
                key + ' displayed region differs from the signed chart composition')
        sx, sy, sw, sh = pane['source']
        vx, vy, vw, vh = pane['visible']
        require((sx,sw) == (x,w) and math.isclose(sy, boundary, abs_tol=1e-6) and sh > 0 and
                sx <= vx < vx+vw <= sx+sw+1e-6 and sy <= vy < vy+vh <= sy+sh+1e-6,
                key + ' chart sections do not reconstruct the source viewBox')
        boundary = sy+sh
        left, top, width, height = pane['pixels']
        right, bottom = left+width, top+height
        require(all(type(v) is int for v in pane['pixels']) and 0 <= left < right <= 3840 and
                0 <= top < bottom <= 2160 and abs(width-vw*scale) <= 1 and abs(height-vh*scale) <= 1,
                key + ' chart is cropped, stretched or outside the delivered frame')
        require(all(min(right,r) <= max(left,l)+1 or min(bottom,b) <= max(top,t)+1 for l,t,r,b in displayed.values()),
                key + ' visible chart regions overlap')
        displayed[pane['role']] = (left,top,right,bottom)
    require(math.isclose(boundary, y+h, abs_tol=1e-6), key + ' incomplete chart height')
    if 'left' in displayed:
        left, right = displayed['left'], displayed['right']
        require(left[2] <= right[0]+1, key + ' data panels are out of reading order')
        if 'shared_header' in displayed:
            require(displayed['shared_header'][3] <= min(left[1],right[1])+1, key + ' chart header is misplaced')
        if 'shared_footnote' in displayed:
            require(displayed['shared_footnote'][1] >= max(left[3],right[3])-1, key + ' chart footnote is misplaced')


def check_ending(row, receipt, parts):
    from ending import verified_art
    key = row['id']
    frames = receipt['frames']
    speech = receipt['speech_end_frame']
    hold, art = (45, 0) if row['task'] == 1 else (15, 60)
    require(type(speech) is int and all(type(n) is int for n in frames) and
            frames[:3] == [0,45,105] and len(frames) == parts+3+bool(art) and
            all(a < b for a,b in zip(frames, frames[1:])) and frames[parts+1] < speech and
            receipt['end_hold_frames'] == hold and receipt['art_frames'] == art and frames[-1] == speech+hold+art,
            key + ' incorrect reading or closing frames')
    if art:
        require(frames[-2] == speech+hold and receipt['ending_image_sha256'] == verified_art(row)['sha256'] and
                receipt.get('prompt_layout') is None, key + ' wrong closing photograph or chart')
    else:
        require(receipt['ending_image_sha256'] is None, key + ' unexpected Task 1 closing photograph')
        check_chart_layout(row, receipt['prompt_layout'])
    audio = receipt['ending_audio_check']
    current = os.environ.get('GITHUB_SHA')
    if 'measured_end_sample' in audio or (current and receipt['source_revision'] == current):
        measured, nominal = audio['measured_end_sample'], audio['certified_end_sample']
        require(type(measured) is int and type(nominal) is int and 0 <= measured-nominal <= 2176
                and speech == (measured+1599)//1600
                and all(audio[t]['silent_samples'] == frames[-1]*1600-measured for t in ('aac','mp4')),
                key + ' measured ending and decoded silent samples disagree')
    for track in ('aac', 'mp4'):
        proof = audio[track]
        require(proof['rate'] == 48000 and proof['duration_frames'] == frames[-1] and
                (hold+art)*1600 <= proof['silent_samples'] < (hold+art+1)*1600 and
                0 <= proof['peak_pcm16'] <= 100, key + ' missing final silence in ' + track)


def check_stream(path, frames):
    stream, = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=width,height,nb_frames,avg_frame_rate', '-of', 'json', str(path)]))['streams']
    require((stream['width'],stream['height'],stream['avg_frame_rate'],int(stream['nb_frames'])) ==
            (3840,2160,'30/1',frames), str(path) + ' encoded geometry or frame count differs from the receipt')


def package(source, target):
    sys.path.insert(0, str(ROOT/'雅思/学术阅读/tools'))
    from aiden_profile import PROFILE
    rows, approved = verify()
    require(read(LOCK) == publication_manifest(approved), 'Packaged edition differs from the production request')
    target.mkdir(exist_ok=True, parents=True)
    receipts = list(source.rglob('*.json'))
    movies = list(source.rglob('*.mp4'))
    require(len(receipts) == len(movies) == len(IDS) and {p.stem for p in receipts} == set(IDS), 'Need 96 distinct films and receipts')
    files = {p.stem:p for p in receipts}
    groups = [[]]
    size = 0
    for key, proof in zip(IDS, approved):
        row = rows[key]
        receipt = json.loads(files[key].read_text())
        require(all(receipt[k] == v for k,v in proof.items()), key + ' manuscript audit mismatch')
        video = files[key].parent / receipt['file']
        require(video in movies and receipt['file'] == f"剑桥雅思{row['book']} Test {row['test']} Writing Task {row['task']} {row['title']}.mp4", key + ' identity')
        require(receipt['recorded_lesson'] == f"W{row['book']}T{row['test']}A{row['task']}" and
                receipt['voice'] == PROFILE and receipt['verified_phrases'] >= proof['sentences'] and
                receipt['look'] == ('手账笔记本' if row['task'] == 1 else '晴空校园') and receipt['chart_sha256'] == row.get('chart_sha256')
                and len(receipt['word_aligned_cuts']) == proof['parts']-proof['sentences']
                and (receipt['width'],receipt['height'],receipt['fps']) == (3840,2160,30), key + ' picture or audio proof')
        if revision := os.environ.get('GITHUB_SHA'):
            require(receipt['source_revision'] == expected_revision(key, revision), key + ' unexpected source commit')
        check_ending(row, receipt, proof['parts'])
        check_stream(video, receipt['frames'][-1])
        require(file_hash(video) == receipt['sha256'] and video.stat().st_size == receipt['bytes'], key + ' changed after encoding')
        if size + receipt['bytes'] > 1_940_000_000 and groups[-1]:
            groups.append([])
            size = 0
        groups[-1].append((row, video, receipt))
        size += receipt['bytes']
    checks = []
    for n, group in enumerate(groups, 1):
        suffix = f'-{n:02d}-of-{len(groups):02d}' if len(groups)>1 else ''
        bundle = target/f'IELTS-Writing-21-10-Aiden-4K{suffix}.zip'
        with ZipFile(bundle,'w',ZIP_STORED) as archive:
            for row, video, rec in group:
                entry = video_member(row)
                member = zip_member(entry, ZIP_STORED)
                member.file_size = video.stat().st_size
                with video.open('rb') as src, archive.open(member, 'w') as dst:
                    shutil.copyfileobj(src, dst, length=1024*1024)
                checks.append({**rec, 'source_file':rec['file'], 'file':Path(entry).name, 'title':row['title'],
                               'archive':bundle.name, 'member':entry})
        with ZipFile(bundle) as archive:
            expected = {video_member(r) for r,_,_ in group}
            require(len(archive.namelist()) == len(expected) and set(archive.namelist()) == expected,
                    bundle.name + ' archive entries differ')
            for row, _, rec in group:
                member = video_member(row)
                with archive.open(member) as handle:
                    require(hashlib.file_digest(handle, 'sha256').hexdigest() == rec['sha256'], member + ' archive content differs')
        require(bundle.stat().st_size < 2_000_000_000, bundle.name + ' size exceeds target')
    (target/'video-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    study_materials(target/'IELTS-Writing-sentence-translations-and-reviews.zip',rows)
    (target/'SHA256SUMS.txt').write_text(''.join(f'{file_hash(p)}  {p.name}\n' for p in sorted(target.iterdir()) if p.name!='SHA256SUMS.txt'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    package(args.source, args.target)
