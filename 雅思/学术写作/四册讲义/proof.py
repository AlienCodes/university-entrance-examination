"""Bind the publishable teaching content and photo/diagram sources to the four-PDF print run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

from catalog import BOOKS, book_ids

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('WRITING_SOURCE_ROOT', HERE.parents[2])).resolve()
sys.path.insert(0, str(ROOT/'雅思/学术写作/精读视频/定稿精读'))
from edition import HERE as VIDEO, IDS, check_lesson, read, require, sources
from ending import verified_art

RECEIPT = HERE/'出版签名.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compile_proof():
    rows = sources()
    results = {}
    counts = dict(sentences=0, screens=0, clauses=0, components=0)
    for f in ('句式示例','句法数据'):
        require({p.stem for p in (HERE/f).glob('*.json')} == set(IDS), f+' must cover exactly 96 lessons')
    for b in BOOKS:
        steps = read(HERE/'写作教学'/f'{b}.json')
        require(set(book_ids(b))==set(steps), ('writing lesson IDs', b))
        for key in book_ids(b):
            row=rows[key]
            script,proof=check_lesson(key,row)
            signed=row['independent']
            require(signed['sha256']==row['sha256'] and not signed['unresolved'] and
                    signed['bands']==[c['band'] for c in row['primary']], (key,'score evidence not bound to manuscript'))
            patterns=read(HERE/'句式示例'/f'{key}.json')
            syntax=read(HERE/'句法数据'/f'{key}.json')
            original=[[s['en'] for s in gp] for gp in script['paragraphs']]
            for parsed in (patterns,syntax):
                require(parsed['id']==key and [[s['en'] for s in gp] for gp in parsed['paragraphs']]==original,key+' alignment')
            teaching=steps[key]
            require(list(map(len,teaching['sentences']))==list(map(len,original)) and len(teaching['steps'])>=3,key+' teaching alignment')
            for gp in patterns['paragraphs']:
                for s in gp:
                    require(all(s.get(k) for k in ('pattern','use','example','zh')) and
                            s['example'].casefold()!=s['en'].casefold(),(key,s['en'],'missing distinct example'))
            for gp in syntax['paragraphs']:
                for s in gp:
                    cs=s['clauses']; ds=s['details']
                    require(cs and ds and sum(c['role']=='主句' or c['role'].startswith('主句（') for c in cs)==1 and
                            all(c[k].strip() for c in cs for k in ('role','subject','predicate','tense')) and
                            all(role and quote in s['en'] and why for role,quote,why in ds),(key,s['en'],'syntax evidence'))
                    counts['clauses']+=len(cs);counts['components']+=len(ds)
            counts['sentences']+=proof['sentences'];counts['screens']+=proof['parts']
            results[key]=dict(manuscript_sha256=row['sha256'],display_sha256=proof['reviewed_sha256'],
                              score_sha256=hashlib.sha256(json.dumps([row['primary'],row['independent'],row['task_checks']],ensure_ascii=False,sort_keys=True).encode()).hexdigest(),
                              graphic_sha256=row.get('chart_sha256') if row['task']==1 else verified_art(row)['sha256'],
                              teaching_sha256=hashlib.sha256(json.dumps(teaching,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),
                              syntax_sha256=digest(HERE/'句法数据'/f'{key}.json'),examples_sha256=digest(HERE/'句式示例'/f'{key}.json'))
    require(counts['sentences']==1333 and counts['screens']==1377,counts)
    names=('catalog.py','build.py','video_pdf.py','question_chart.py','assemble.py','proof.py','handouts.css')
    return dict(essays=len(results),pdfs=4*len(results),counts=counts,files={n:digest(HERE/n) for n in names},
                slides={n:digest(VIDEO/n) for n in ('film.py','edition.py','chart_page.py','chart_geometry.json','ending.py')},lessons=results)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('check','record'))
    args=parser.parse_args()
    manifest=compile_proof()
    if args.mode=='record':
        RECEIPT.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    else:
        require(read(RECEIPT)==manifest,'Content does not match the reviewed publication manifest')
    print(manifest['essays'],manifest['pdfs'],manifest['counts'])
