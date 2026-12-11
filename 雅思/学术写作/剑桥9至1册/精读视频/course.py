"""Render and check the Cambridge 9–1 films with the previously published IELTS video engine."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import runpy
import subprocess
import sys

from narrate import BOOKS, HERE, IDS, SHARED, manuscript, read

ENGINE = SHARED / '定稿精读'
REPO_ROOT = BOOKS.parents[2]
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(REPO_ROOT / '雅思/学术阅读/tools'))
from edition import require
from aiden_profile import PROFILE
from aiden_word_review import WRITING_NAMES
from ending import END_FRAMES, verified_art
import film
import package

BASELINE = 'cc837fdfa0d2dfa14e9e46a538af833ae328784c'
SOURCE_RELEASE = 'ielts-writing-9-1-close-reading-kit-v1'
SOURCE_SUMS = 'a52fc6d08d9dd229afa331b027a678fc56c5f55bf9a7f2124ba9c79788a291af'


def file_sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def lesson(key, art=True):
    row, proof = manuscript(key)
    if row['task'] == 1:
        folder = BOOKS / '高清题图'
        require(file_sha(folder / '清单.json') == SOURCE_SUMS, '题图清单与公开定稿不同')
        figure = read(folder / '清单.json')['charts'][key]
        require(figure['question_sha256'] == proof['question_sha256'] and
                figure['svg_sha256'] == row['chart_sha256'], key + ' 题图归属')
        row['chart'] = folder / figure['svg']
        require(file_sha(row['chart']) == figure['svg_sha256'], key + ' 高清题图')
    elif art:
        selected = read(HERE / '片尾构图.json')[key]
        asset = read(HERE / '片尾图清单.json')[key]
        audit = read(HERE / '片尾逐图复核.json')[key]
        require(selected['id'] == asset['id'] == key and selected['question'] == row['question']
                and selected['english_sha256'] == asset['english_sha256'] == row['sha256'], key + ' 题图与论点')
        require(selected['source_sentence'] == asset['source_sentence'] and
                any(selected['source_sentence'] == sentence for group in row['aligned'] for sentence, _ in group), key + ' 片尾场景原句')
        require(audit['webp_sha256'] == asset['sha256'] and audit['id'] == key and audit['english_sha256'] == row['sha256'] and
                audit['source_sentence'] == selected['source_sentence'] and audit['observed'] and audit['status'] == '通过', key + ' 片尾实际图片与审阅记录')
        row['generated_ending'] = dict(asset, file=HERE / '片尾图' / (key + '.webp'))
        verified_art(row)
    return row, proof


def delivery_id(row, proof):
    # Content identity allows verified earlier films to be restored across targeted retries.
    lock = read(HERE / '制作规格.json')
    components = [proof, row.get('chart_sha256'), row.get('generated_ending', {}).get('sha256'),
                  lock['format_revision'], lock['voice'], lock['layout'], lock.get('lesson_revisions',{}).get(row['id'],1)]
    return hashlib.sha256(json.dumps(components, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def record_proof(row, proof):
    return {'id':row['id'], 'edition':'cambridge-9-1-close-reading-v1', 'sentences':proof['sentences'],
            'parts':proof['screens'], 'entries':proof['terms'], 'reviewed_sha256':proof['json_sha256'],
            'english_sha256':proof['english_sha256'],'question_sha256':proof['question_sha256'],
            'content_sha256':delivery_id(row,proof)}


def configured(row, work):
    import writing_video
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.environ.update(IELTS_NARRATOR='Aiden', IELTS_LESSON=writing_video.voice_id(row), IELTS_WORK=str(work))
    return work


def check_file(folder, row, proof):
    key = row['id']
    receipt = read(folder / (key + '.json'))
    require(all(receipt.get(k) == v for k,v in record_proof(row,proof).items()), key + ' 逐篇定稿签名')
    require(len(receipt.get('companion_pdf_sha256','')) == 64, key+' 同款PDF的签名')
    movie = folder / receipt['file']
    require(movie.name == f"剑桥雅思{row['book']} Test {row['test']} Writing Task {row['task']} {row['title']}.mp4" and movie.parent == folder, key + ' 成片文件名')
    require(movie.stat().st_size == receipt['bytes'] and file_sha(movie) == receipt['sha256'], key + ' 视频回读')
    require(receipt['recorded_lesson'] == f"W{row['book']}T{row['test']}A{row['task']}" and receipt['voice'] == PROFILE and
            receipt['look'] == row['template'] and receipt['chart_sha256'] == row.get('chart_sha256') and
            (receipt['width'],receipt['height'],receipt['fps']) == (3840,2160,30),key + ' 成片与模板或声音不一致')
    require(len(receipt['word_aligned_cuts']) == proof['screens'] - proof['sentences'], key + ' 分屏换页')
    package.check_ending(row,receipt,proof['screens'])
    package.check_stream(movie,receipt['frames'][-1])
    sound = receipt['encoded_audio_review']
    require(sound['passed'] and sound['sha256'] == receipt['sha256'] and
            sound['reference_mp3_sha256'] == receipt['audio_sha256'] and
            len(sound['checks']) == sound['phrases'] == receipt['verified_phrases'] and
            {a['sentence'] for a in sound['checks']} == set(range(1,proof['sentences']+1)), key + ' 最终 MP4 音轨逐句意群回读')
    if key == '1-4-1':
        names = [a for a in sound['checks'] if 'chorleywood' in a['text'].casefold()]
        target_count = sum(en.casefold().count('chorleywood') for group in row['aligned'] for en, _ in group)
        forms = {'chorleywood', *WRITING_NAMES['W1T4A1']['chorleywood']}
        forms = [re.escape(form).replace(r'\ ', '[ -]+') for form in sorted(forms)]
        name = re.compile(r'\b(?:' + '|'.join(forms) + r')\b', re.I)
        require(len(names) == target_count and all(name.search(a.get(field, '')) for a in names
                for field in ('heard', 'second_heard')), key + ' 成片中三处 Chorleywood 的首音和词尾')
    return movie,receipt


def full_preflight():
    verifier = runpy.run_path(str(BOOKS / '精读译稿/核验与排印.py'))
    _, approved = verifier['verify']()
    require(verifier['manifest'](approved)==read(BOOKS / '精读译稿/精读清单.json'),'逐句字幕和词义定稿')
    lock=read(HERE/'制作规格.json')
    require(lock['reference_commit']==BASELINE and lock['source_release']==SOURCE_RELEASE and lock['voice']==PROFILE,'原批模型身份')
    import writing_video
    require((writing_video.FPS,writing_video.TITLE,writing_video.PROMPT)==(30,45,60) and END_FRAMES=={1:(45,0),2:(15,60)},'相同片头与片尾帧数')
    require(all(file_sha(REPO_ROOT/name)==sha for name,sha in lock['baseline_files'].items()),'同款声音、字体与版面版本')
    require(set(read(HERE/'片尾图清单.json'))==set(IDS[1::2])==set(read(HERE/'片尾逐图复核.json')),'36张大作文片尾')
    images=[]
    for key in IDS:
        row,proof=lesson(key)
        require((row['id'],row['template'])==(key,'手账笔记本' if row['task']==1 else '晴空校园'),key)
        if row['task']==2:images.append(row['generated_ending']['sha256'])
    require(len(set(images))==36,'各题独立生成的情境图')
    print('已核对72篇、36张原题图、36张片尾图、上版语音模型及两套版式。',flush=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode', choices=['preflight','identity','layout','film','check','sample'])
    p.add_argument('key', nargs='?');p.add_argument('work', type=Path, nargs='?');p.add_argument('--out',type=Path)
    args=p.parse_args()
    if args.mode=='preflight':
        full_preflight()
        return
    row,proof=lesson(args.key,art=args.mode not in ('layout','sample'))
    if args.mode=='identity':
        print(delivery_id(row,proof))
        return
    if args.mode=='check':
        check_file(args.work,row,proof)
        return
    work=configured(row,args.work)
    if args.mode=='layout':film.paint(row,row,work,save=False)
    elif args.mode=='sample':film.paint(row,row,work,save=True,sample='prompt')
    elif args.mode=='film':
        film.make(row,row,record_proof(row,proof),work,args.out)
        check_file(args.out,row,proof)


if __name__=='__main__':
    main()
