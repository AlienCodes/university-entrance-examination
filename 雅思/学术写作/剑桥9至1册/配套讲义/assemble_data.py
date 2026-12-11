from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_text())
chosen=read(HERE/'验收/例句自动选择.json')
patch=HERE/'例句校订.json'
if patch.exists():chosen.update(read(patch))
syntax={(d['id'],d['n']):{k:v for k,v in d.items() if k not in ['id','n']} for d in read(HERE/'验收/语法全句审读.json')}
for f in (HERE/'句法校订').glob('*.json'):
 for n,d in read(f).items():syntax[f.stem,int(n)]=d
counts={};missing={'examples':[],'grammar':[]}
for folder,kind in [('句式示例','examples'),('句法数据','grammar')]:
 count=0
 for file in sorted((HERE.parent/'精读译稿').glob('[1-9]-[1-4]-[12].json')):
  d=read(file);n=0;paras=[];complete=True
  for gp in d['paragraphs']:
   g=[]
   for s in gp:
    n+=1;r=chosen.get(f'{d["id"]}:{n}') if kind=='examples' else syntax.get((d['id'],n))
    if r is None:complete=False;missing[kind].append([d['id'],n,s['en']]);continue
    assert r['en']==s['en'],(d['id'],n,kind);g.append(r)
   paras.append(g)
  if complete:(HERE/folder/file.name).write_text(json.dumps({'id':d['id'],'paragraphs':paras},ensure_ascii=False,indent=2)+'\n');count+=1
 counts[kind]=count
(HERE/'验收/内容缺项.json').write_text(json.dumps(missing,ensure_ascii=False,indent=2)+'\n');print(counts,{k:len(v) for k,v in missing.items()})
