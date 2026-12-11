"""Certify the five-file edition without modifying the four-file edition's publication record."""
import argparse
import json
from pathlib import Path

from catalog import EDITION_FILES
from proof import HERE, IDS, compile_proof, digest, read, sources, check_lesson
from planning import load_plan

SIGNATURE = HERE/'五份讲义出版签名.json'


def generate():
    proof = compile_proof()
    rows=sources()
    if {f.stem for f in (HERE/'构思推演').glob('*.json')} != set(IDS):
        raise ValueError('Need one unique planning manuscript for each of the 96 lessons')
    decisions=set()
    n_groups=0
    for key in IDS:
        script,_=check_lesson(key,rows[key])
        plan=load_plan(key,script)
        proof['lessons'][key]['planning_sha256']=digest(HERE/'构思推演'/(key+'.json'))
        proof['lessons'][key]['planning_paragraphs']=len(plan['paragraphs'])
        n_groups+=len(plan['paragraphs'])
        for g in plan['paragraphs']:
            for pair in g['sentences']:
                if tuple(pair) in decisions:
                    raise ValueError((key,'repeated planning decision'))
                decisions.add(tuple(pair))
    if len(decisions)!=proof['counts']['sentences'] or n_groups!=338:
        raise ValueError('Incomplete planning manuscript set')
    proof['counts'].update(planning_paragraphs=n_groups,planning_decisions=len(decisions),approved_question_charts=48)
    proof['pdfs']=len(EDITION_FILES)*len(IDS)
    proof['files'].update({n:digest(HERE/n) for n in ('planning.py','five_proof.py','five_release.py')})
    return proof


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('record','check'))
    a=parser.parse_args()
    p=generate()
    if a.mode=='record':
        SIGNATURE.write_text(json.dumps(p,ensure_ascii=False,indent=2)+'\n')
    elif p!=read(SIGNATURE):
        raise ValueError('Five guide edition differs from its signature')
    print(p['essays'],p['pdfs'],p['counts'],flush=True)
