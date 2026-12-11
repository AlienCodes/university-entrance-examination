"""Download only the source-frame PDFs, with the one approved 4-1-2 repair."""
import argparse,json,re,subprocess,zipfile
from pathlib import Path
from sources import IDS,require
REPO='AlienCodes/university-entrance-examination'
RUN=48848716255
OVERRIDES={'4-1-2':48852913155}
def api(path):return json.loads(subprocess.check_output(['gh','api',path],text=True))
def main():
 p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--ids',default=','.join(IDS));a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);want=a.ids.split(',');records={}
 for run in sorted({OVERRIDES.get(x,RUN) for x in want}):
  page=1;items=[]
  while True:
   r=api(f'repos/{REPO}/actions/runs/{run}/artifacts?per_page=100&page={page}');items+=r['artifacts']
   if len(r['artifacts'])<100:break
   page+=1
  for item in items:
   m=re.fullmatch(r'ielts91-pages-(\d+-\d+-[12])-([a-f0-9]+)',item['name'])
   if not m or m[1] not in want or OVERRIDES.get(m[1],RUN)!=run or item['expired']:continue
   id=m[1];require(id not in records,(id,'duplicate source artifact'));path=a.out/(id+'-artifact.zip')
   with path.open('wb') as f:subprocess.run(['gh','api',f'repos/{REPO}/actions/artifacts/{item["id"]}/zip'],stdout=f,check=True)
   with zipfile.ZipFile(path) as z:
    for name in [id+'.pdf',id+'-pages.json']:
     matches=[x for x in z.namelist() if x.rsplit('/',1)[-1]==name];require(len(matches)==1,(id,name));(a.out/name).write_bytes(z.read(matches[0]))
   path.unlink();records[id]={'run':run,'artifact':item['name'],'artifact_id':item['id'],'content_signature':m[2]}
 require(set(records)==set(want),('missing final page artifacts',set(want)-set(records)));(a.out/'来源.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n');print('downloaded formal source-frame PDFs',len(records))
if __name__=='__main__':main()
