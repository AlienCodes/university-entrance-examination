"""Drop parser-only attachment claims; retain source-anchored clause explanations.

The phrase labels were not reliable where date phrases or partitives were attached
by the small parser to the preceding numeral. Do not print those claims as facts.
"""
from pathlib import Path
import json
H=Path(__file__).resolve().parent
count=0
for book in (9,8,7,6,5,4):
 for path in sorted((H/'句法数据').glob(f'{book}-*.json')):
  data=json.loads(path.read_text());target=H/'句法校订'/path.name
  fixes=json.loads(target.read_text()) if target.exists() else {}
  changed=False
  for n,s in enumerate([s for g in data['paragraphs'] for s in g],1):
   notes=[x for x in s['details'] if '补充该名词的范围、所属或相关对象' not in x[2]]
   if len(notes)!=len(s['details']):
    assert notes,(path,n)
    count+=len(s['details'])-len(notes)
    fixes[str(n)]={**s,'details':notes};changed=True
  if changed:target.write_text(json.dumps(fixes,ensure_ascii=False,indent=2)+'\n')
print('removed unsupported parser attachment notes',count)
