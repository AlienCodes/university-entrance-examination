from pathlib import Path
import json
H=Path(__file__).resolve().parent
p=H/'例句校订.json';edits=json.loads(p.read_text()) if p.exists() else {}
corpus={p.stem:json.loads(p.read_text()) for p in (H.parent/'精读译稿').glob('[1-9]-[1-4]-[12].json')}
for line in (H/'例句补写.txt').read_text().splitlines():
 if not line.strip():continue
 key,pat,use,en,zh=line.split('§');id,n=key.split(':');original=[s['en'] for g in corpus[id]['paragraphs'] for s in g][int(n)-1];assert en!=original and len(en.split())>=8,(key,en)
 edits[key]={'en':original,'pattern':pat,'use':use,'example':en,'zh':zh,'from':'自拟例句'}
p.write_text(json.dumps(edits,ensure_ascii=False,indent=2)+'\n');print('human example cards',len(edits))
