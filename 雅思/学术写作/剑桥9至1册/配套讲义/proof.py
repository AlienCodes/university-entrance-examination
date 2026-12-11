"""Fail before printing if a lesson lacks source-aligned, complete teaching content."""
import argparse,hashlib,json
from pathlib import Path
from sources import HERE,IDS,load,aligned,plan,sha,require

def check(id):
 d=load(id);p=plan(id,d);require('editorial_evidence' in p,(id,'missing editor-authored question reasoning'))
 require(len(p['paragraphs'])==len(d['paragraphs']),(id,'planning paragraphs'))
 for field in ['句式示例','句法数据']:
  data=aligned(id,field,d)
  for g in data:
   for s in g:
    if field=='句式示例':require(all(s.get(k,'').strip() for k in ['pattern','use','example','zh']) and s['example']!=s['en'],(id,'incomplete worked example'))
    else:
     require(s['clauses'] and s['details'],(id,'grammar empty'))
     require(all(all(c.get(k,'').strip() and '待核' not in c[k] for k in ['role','subject','predicate','tense']) for c in s['clauses']),(id,'unresolved clause'))
     require(any('主句' in c['role'] for c in s['clauses']),(id,'missing main finite clause',s['en']))
     require(all(role and q in s['en'] and why for role,q,why in s['details']),(id,'unanchored grammar detail'))
 return {'id':id,'english_sha256':d['sha256'],'question_sha256':d['question_sha256'],'sentences':sum(map(len,d['paragraphs'])),'asset_sha256':d['asset']['file_sha256'],'teaching':{x:sha(HERE/x/(id+'.json')) for x in ['句式示例','句法数据','构思推演']}}
def main():
 p=argparse.ArgumentParser();p.add_argument('--ids',default=','.join(IDS));p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=[check(x) for x in a.ids.split(',')];a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps({'lessons':r,'count':len(r),'sentences':sum(x['sentences'] for x in r)},ensure_ascii=False,indent=2)+'\n');print('content checks passed',len(r))
if __name__=='__main__':main()
