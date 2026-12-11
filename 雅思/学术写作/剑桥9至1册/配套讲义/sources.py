"""Verified inputs for the Cambridge 9–1 five-handout edition."""
from pathlib import Path
import hashlib,json,re
from PIL import Image
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
IDS=[f'{b}-{t}-{k}' for b in range(9,0,-1) for t in range(1,5) for k in (1,2)]
FILES=('01 视频同款精读.pdf','02 分步写作讲义.pdf','03 逐句语法分析.pdf','04 范文评分报告.pdf','05 构思步骤讲义.pdf')
NAMES={'2':'分步写作讲义','3':'逐句语法分析','4':'范文评分报告','5':'构思步骤讲义'}
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(ok,why):
 if not ok:raise ValueError(why)
def clean(s):
 import unicodedata
 return re.sub(r'\s+','',unicodedata.normalize('NFKC',s).replace('\u00ad','').replace('\u200b','').translate(str.maketrans({'‘':"'",'’':"'",'“':'"','”':'"','−':'-'})))
def folder(d):return f"{d['book']}-{d['test']} {'小作文' if d['task']==1 else '大作文'}"
def load(id):
 require(id in IDS,('unknown ID',id));path=BASE/'精读译稿'/(id+'.json');d=read(path)
 en='\n\n'.join(' '.join(s['en'] for s in g) for g in d['paragraphs'])
 require(hashlib.sha256(en.encode()).hexdigest()==d['sha256'],(id,'English identity'))
 require(hashlib.sha256(d['question'].encode()).hexdigest()==d['question_sha256'],(id,'question identity'))
 require(all(s['zh']==''.join(p['zh'] for p in s['parts']) for g in d['paragraphs'] for s in g),(id,'bilingual alignment'))
 model=read(BASE/'范文'/(id+'.json'));peer=read(BASE/'复核'/(id+'.json'))
 require([[s['en'] for s in g] for g in model['paragraphs']]==[[s['en'] for s in g] for g in d['paragraphs']],(id,'published model English'))
 require(not peer['unresolved'] and len(peer['criteria'])==4 and [x['band'] for x in peer['criteria']]==[x['band'] for x in model['primary']] and peer['manuscript_sha256']==d['sha256'],(id,'assessment evidence'))
 for x in peer['criteria']:require(x['quote'] in ' '.join(s['en'] for g in d['paragraphs'] for s in g),(id,'assessment quotation',x['quote']))
 if d['task']==1:
  figure=read(BASE/'高清题图/清单.json')['charts'][id];file=BASE/'高清题图'/figure['png'];require(sha(file)==figure['png_sha256'],(id,'approved 8K chart'));require(max(Image.open(file).size)==7680,(id,'8K chart dimensions'))
  asset={'file':file,'file_sha256':figure['png_sha256'],'kind':'原题图','size':list(Image.open(file).size)}
 else:
  a=read(BASE/'精读视频/片尾图清单.json')[id];audit=read(BASE/'精读视频/片尾逐图复核.json')[id];file=BASE/'精读视频/片尾图'/(id+'.webp')
  require(a['id']==id and a['english_sha256']==d['sha256'] and audit['status'] in ['passed','通过'] and audit['webp_sha256']==a['sha256'] and sha(file)==a['sha256'],(id,'approved topic illustration'))
  require(any(a['source_sentence']==s['en'] for g in d['paragraphs'] for s in g),(id,'illustration sentence'))
  asset={'file':file,'file_sha256':a['sha256'],'kind':'主题情境图','size':list(Image.open(file).size)}
 d['asset']=asset;d['assessment']=peer;d['fact_checks']=peer['fact_checks'];d['source_file_sha256']=sha(path)
 return d

def aligned(id,kind,d):
 data=read(HERE/kind/(id+'.json'));require([[x['en'] for x in g] for g in data['paragraphs']]==[[x['en'] for x in g] for g in d['paragraphs']],(id,kind,'sentence identity/count/order'));return data['paragraphs']

def plan(id,d):
 data=read(HERE/'构思推演'/(id+'.json'));require(data['id']==id and len(data['paragraphs'])==len(d['paragraphs']),(id,'planning structure'))
 for a,b in zip(data['paragraphs'],d['paragraphs']):require(len(a['sentences'])==len(b) and all(len(x)==2 and all(isinstance(s,str) and len(s)>8 for s in x) for x in a['sentences']),(id,'specific sentence planning'))
 parent=HERE/'逐题构思证据.json'
 if parent.exists():
  allnotes=read(parent);rows=allnotes.get('lessons',allnotes.get('essays',allnotes)) if isinstance(allnotes,dict) else {x['id']:x for x in allnotes}
  if isinstance(rows,list):rows={x['id']:x for x in rows}
  note=rows.get(id)
  if note is not None:
   require(note['question_sha256']==d['question_sha256'] and note['english_sha256']==d['sha256'],(id,'editorial question/English identity'))
   require(note.get('read_question') and note.get('choose_and_sequence'),(id,'specific editorial reasoning'))
   data['editorial_evidence']=note
 return data
