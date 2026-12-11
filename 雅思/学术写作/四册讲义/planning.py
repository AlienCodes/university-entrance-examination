"""Align the prompt-specific Chinese decision trail to the locked paragraph and sentence sequence."""
from pathlib import Path
import json


HERE = Path(__file__).resolve().parent


def load_plan(key, script):
    path = HERE/'构思推演'/(key+'.json')
    plan = json.loads(path.read_text(encoding='utf-8'))
    assert plan['id'] == key and all(isinstance(plan[s],str) and plan[s].strip() for s in ('read','choose')), key
    original = script['paragraphs']
    groups = plan['paragraphs']
    if [len(g['sentences']) for g in groups] != [len(g) for g in original]:
        raise ValueError((key,'planning paragraph and sentence sequence differs'))
    seen = set()
    for i, g in enumerate(groups,1):
        if not g['aim'].strip() or not g['turn'].strip():
            raise ValueError((key,i,'paragraph reasoning is missing'))
        for j, pair in enumerate(g['sentences'],1):
            if (not isinstance(pair,list) or len(pair)!=2 or any(not isinstance(v,str) or not v.strip() for v in pair)
                    or len(pair[1].strip())<20 or tuple(pair) in seen):
                raise ValueError((key,i,j,'incomplete or repeated writing decision'))
            seen.add(tuple(pair))
    return plan
