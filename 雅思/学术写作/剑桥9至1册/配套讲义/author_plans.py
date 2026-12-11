"""Assemble independently authored, sentence-specific planning decisions."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
edit=json.loads((HERE/'逐题构思证据.json').read_text())
count=0
for file in (HERE/'构思撰稿').glob('*.txt'):
 id=None;aims=[];notes=[]
 def save():
  global count
  if id is None:return
  d=json.loads((HERE.parent/'精读译稿'/(id+'.json')).read_text());require_n=sum(map(len,d['paragraphs']));assert len(notes)==require_n,(id,len(notes),require_n);assert len(aims)==len(d['paragraphs']),(id,aims)
  n=0;gs=[]
  for i,g in enumerate(d['paragraphs']):
   unit=notes[n:n+len(g)];n+=len(g);gs.append({'aim':aims[i],'turn':aims[i],'sentences':unit})
  proof=edit[id];p={'id':id,'read':proof['read_question'],'choose':proof['choose_and_sequence'],'paragraphs':gs}
  (HERE/'构思推演'/(id+'.json')).write_text(json.dumps(p,ensure_ascii=False,indent=2)+'\n');count+=1
 for line in file.read_text().splitlines():
  if not line.strip():continue
  if line.startswith('!'):
   save();fields=line[1:].split('|');id=fields[0];aims=fields[1:];notes=[]
  else:
   x=line.split('§');assert len(x)==2,(id,line);notes.append(x)
 save()
print('assembled authored lesson plans',count)
