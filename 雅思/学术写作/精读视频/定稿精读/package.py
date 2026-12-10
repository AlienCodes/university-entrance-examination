"""Assemble and read back every delivered film and its translation review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

from edition import HERE, IDS, require, verify


def file_hash(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def package(source, target):
    rows, approved = verify()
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
                receipt['voice']['speaker'] == 'Aiden' and receipt['verified_phrases'] >= proof['sentences'] and
                receipt['look'] == ('手账笔记本' if row['task'] == 1 else '晴空校园') and receipt['chart_sha256'] == row.get('chart_sha256')
                and receipt['frames'][:3] == [0,45,105] and len(receipt['frames']) == receipt['parts']+3
                and (receipt['width'],receipt['height'],receipt['fps']) == (3840,2160,30), key + ' picture or audio proof')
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
                entry = f"剑桥雅思{row['book']}/Test {row['test']}/{video.name}"
                archive.write(video, entry)
                checks.append({**rec, 'archive':bundle.name,'member':entry})
        with ZipFile(bundle) as archive:
            for row, _, rec in group:
                member = f"剑桥雅思{row['book']}/Test {row['test']}/{rec['file']}"
                with archive.open(member) as handle:
                    require(hashlib.file_digest(handle, 'sha256').hexdigest() == rec['sha256'], member + ' archive content differs')
        require(bundle.stat().st_size < 2_000_000_000, bundle.name + ' size exceeds target')
    (target/'video-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with ZipFile(target/'IELTS-Writing-sentence-translations-and-reviews.zip','w') as z:
        for key in IDS:
            for folder in ['逐句稿','译词复核']:
                z.write(HERE/folder/f'{key}.json',f'{folder}/{key}.json')
    with ZipFile(target/'IELTS-Writing-sentence-translations-and-reviews.zip') as z:
        require(len(z.namelist())==192 and z.testzip() is None, 'Missing bilingual scripts or reviews')
    (target/'SHA256SUMS.txt').write_text(''.join(f'{file_hash(p)}  {p.name}\n' for p in sorted(target.iterdir()) if p.name!='SHA256SUMS.txt'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    package(args.source, args.target)
