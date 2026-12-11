"""Select ready books, identify the exact print inputs, and verify the hosted print receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlencode

from proof import check
from sources import BASE, FILES, HERE, IDS, folder, load, read, require, sha


def report(key, value):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as target:
        print(f'{key}={value}', file=target)


def selection():
    request = read(HERE/'正式排印.json')
    books = request['books']
    require(books and len(books) == len(set(books)) and
            all(type(b) is int and 1 <= b <= 9 for b in books), '目标册号')
    final = request['publish']
    require(type(final) is bool and (not final or set(books) == set(range(1,10))), '整套九册才可发布')
    report('books', json.dumps(books))
    report('publish', str(final).lower())


def signature(book):
    code = ['build.py', 'handouts.css', 'proof.py', 'lossless.py', 'sources.py']
    common = {name:sha(HERE/name) for name in code}
    common['评分依据.json'] = sha(BASE/'评分依据.json')
    outlines = read(HERE/'逐题构思证据.json')
    rows = []
    for key in IDS:
        if not key.startswith(f'{book}-'):
            continue
        row = check(key)
        row['source_files'] = {name: sha(BASE/name/(key+'.json'))
                               for name in ['精读译稿','范文','复核']}
        row['editorial'] = outlines[key]
        rows.append(row)
    require(len(rows)==8, '每册须有8道题')
    blob=json.dumps([common,rows],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(blob).hexdigest(),rows


def identify(book, output):
    sig, rows = signature(book)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps({'signature':sig,'lessons':rows},ensure_ascii=False,indent=2)+'\n')
    name = f'ielts91-four-handouts-{book}-{sig}'
    params = urlencode({'name':name,'per_page':100})
    repo = os.environ['GITHUB_REPOSITORY']
    artifacts=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/artifacts?{params}']))['artifacts']
    eligible=[a for a in artifacts if a['name']==name and not a['expired'] and a.get('size_in_bytes',0)>0
              and a.get('workflow_run',{}).get('head_branch')==os.environ['GITHUB_REF_NAME']]
    previous=eligible[0]['workflow_run']['id'] if eligible else ''
    report('name',name)
    report('run',previous)


def verify(book, path, proof):
    report_data=read(proof)
    receipt=read(path/f'receipt-{book}.json')
    require(len(receipt)==8 and {r['id'] for r in receipt}=={r['id'] for r in report_data['lessons']}, '本册八题')
    for r in receipt:
        d=load(r['id'])
        directory=path/'handouts'/folder(d)
        require(r['english_sha256']==d['sha256'] and r['question_sha256']==d['question_sha256'],r['id']+' 文本依据')
        require(set(r['files'])=={p.name for p in directory.iterdir()}==set(FILES[1:]),r['id']+' 四份讲义')
        for name, item in r['files'].items():
            require(sha(directory/name)==item['sha256'] and item['figure']['source_file_sha256']==d['asset']['file_sha256'],
                    r['id']+' '+name+' 文件或图片变化')
    included=path/'proof.json'
    if included.exists():
        require(read(included)==report_data, '保存的排印依据与现版不符')
    else:
        included.write_bytes(proof.read_bytes())


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cmds=cli.add_subparsers(dest='action',required=True)
    cmds.add_parser('select')
    p=cmds.add_parser('identify');p.add_argument('book',type=int);p.add_argument('proof',type=Path)
    p=cmds.add_parser('verify');p.add_argument('book',type=int);p.add_argument('path',type=Path);p.add_argument('proof',type=Path)
    a=cli.parse_args()
    if a.action=='select':
        selection()
    elif a.action=='identify':
        identify(a.book,a.proof)
    else:
        verify(a.book,a.path,a.proof)
