"""Assemble exactly 72 folders × five true PDFs. No video-frame facsimiles."""
import argparse,hashlib,json,shutil,zipfile
from pathlib import Path
import fitz
from sources import HERE,IDS,FILES,load,folder,sha,require
from lossless import compact_companion
STEM='Cambridge-IELTS-9-1-Five-Handouts'
def video_check(pdf,evidence,d):
 p=json.loads(evidence.read_text());require(p['id']==d['id'] and p['pdf_sha256']==sha(pdf) and p['question_sha256']==d['question_sha256'],(d['id'],'video-frame PDF identity'))
 labels=['视频封面','完整中英原题','完整高清原题图' if d['task']==1 else '全文主题图']+[part['en'] for g in d['paragraphs'] for s in g for part in s['parts']]+(['视频片尾情境图'] if d['task']==2 else [])
 require([x['label'] for x in p['pages']]==labels,(d['id'],'real sentence-screen order'))
 with fitz.open(pdf) as doc:
  require(len(doc)==len(labels),(d['id'],'video-page count'))
  for page,row in zip(doc,p['pages']):
   imgs=page.get_images(full=True);require(len(imgs)==1,(d['id'],row['page'],'video image layer'));pix=fitz.Pixmap(doc,imgs[0][0]);require([pix.width,pix.height]==row['dimensions'] and pix.n==3 and hashlib.sha256(pix.samples_mv).hexdigest()==row['rgb_sha256'],(d['id'],row['page'],'true screen pixels'))
 return {'pages':len(labels),'bytes':pdf.stat().st_size,'sha256':sha(pdf),'pages_evidence_sha256':sha(evidence),'source':'正式画页同源PDF'}
def main():
 p=argparse.ArgumentParser();p.add_argument('--four',type=Path,required=True);p.add_argument('--video',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--ids',default=','.join(IDS));a=p.parse_args();ids=a.ids.split(',');a.out.mkdir(parents=True,exist_ok=True);manifest=[];files=[]
 receipts={}
 for q in a.four.rglob('*receipt*.json'):
  try:r=json.loads(q.read_text())
  except Exception:continue
  if isinstance(r,list):
   for row in r:
    if isinstance(row,dict) and row.get('id') in ids:
     require(row['id'] not in receipts,('duplicate receipt',row['id']));receipts[row['id']]=row
 for id in ids:
  d=load(id);dest=folder(d);r=receipts[id];require(r['english_sha256']==d['sha256'] and r['question_sha256']==d['question_sha256'],(id,'text handout source identity'));records={}
  vp=a.video/(id+'.pdf');ve=a.video/(id+'-pages.json');records[FILES[0]]=video_check(vp,ve,d)
  if d['task']==2:
   compact_dir=a.out.parent/'compacted-video-pages';compact_dir.mkdir(parents=True,exist_ok=True);delivered=compact_dir/(id+'.pdf');compression=compact_companion(vp,delivered);records[FILES[0]].update(compression,sha256=sha(delivered),bytes=delivered.stat().st_size);vp=delivered
  else:records[FILES[0]].update(official_frame_pdf_sha256=sha(vp),delivered_pdf_sha256=sha(vp))
  files.append((dest+'/'+FILES[0],vp))
  for name in FILES[1:]:
   paths=[x for x in a.four.rglob(name) if x.parent.name==dest];require(len(paths)==1,(id,name,'one verified final text PDF'));f=paths[0];require(sha(f)==r['files'][name]['sha256'],(id,name,'printed receipt SHA'));records[name]=r['files'][name];files.append((dest+'/'+name,f))
  manifest.append({'id':id,'folder':dest,'english_sha256':d['sha256'],'question_sha256':d['question_sha256'],'asset_sha256':d['asset']['file_sha256'],'files':records})
 zpath=a.out/(STEM+'.zip')
 with zipfile.ZipFile(zpath,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
  for name,file in files:z.write(file,name)
 with zipfile.ZipFile(zpath) as z:
  require(len(z.infolist())==len(ids)*5 and z.testzip() is None,'five PDF archive');require(all(i.flag_bits&0x800 for i in z.infolist()),'UTF-8 filenames')
 (a.out/(STEM+'-Checks.json')).write_text(json.dumps({'lessons':manifest,'lessons_count':len(ids),'pdf_count':len(files),'video_run':48848716255,'video_override':{'4-1-2':48852913155},'archive':{'name':zpath.name,'bytes':zpath.stat().st_size,'sha256':sha(zpath)}},ensure_ascii=False,indent=2)+'\n');print(zpath,len(files),'true PDFs')
if __name__=='__main__':main()
