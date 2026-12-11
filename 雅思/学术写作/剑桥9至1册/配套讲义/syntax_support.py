"""Human corrections of parser errors, tied to unchanged source sentences."""
from pathlib import Path
import json
H=Path(__file__).resolve().parent
corpus={p.stem:json.loads(p.read_text()) for p in (H.parent/'精读译稿').glob('[1-9]-[1-4]-[12].json')}

def fix(id,n,clauses,details):
 en=[s['en'] for g in corpus[id]['paragraphs'] for s in g][n-1]
 out={'en':en,'clauses':[dict(zip(['role','subject','predicate','tense'],c)) for c in clauses],'details':details}
 assert all(q in en and lab and why for lab,q,why in details),(id,n,details)
 p=H/'句法校订'/(id+'.json');d=json.loads(p.read_text()) if p.exists() else {};d[str(n)]=out;p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
P='主句';J='主句的并列谓语';N='一般现在时';D='一般过去时'
