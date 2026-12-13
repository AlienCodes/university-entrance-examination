from press import *
import traceback,sys
def run(k):
 d=docs[k];out=Path('build');result=Path('status');result.mkdir(exist_ok=True)
 for x in methods:
  dest=result/(k+'-'+str(x)+'.json')
  if dest.is_file() and 'redo'not in sys.argv:continue
  try:
   v=methods[x](d,out)
   dest.write_text(json.dumps(v,ensure_ascii=False))
   print(k,x,v['pages'],flush=True)
  except Exception as e:
   print('FAIL',k,x,repr(e)[:175],traceback.format_exc()[-300:],flush=True)
if __name__=='__main__':
 methods={}
 for i in sys.argv[1]:
  if i=='1':methods[1]=print01
  elif i=='3':
   from compose import print03
   methods[3]=print03
  else:
   from teaching import print02,print04,print05
   methods[int(i)]={2:print02,4:print04,5:print05}[int(i)]
 keys=sorted(docs,key=lambda k:(-int(k[:-2]),k[-2:]))
 if sys.argv[2]!='all':keys=[k for k in keys if k[:-2] in sys.argv[2].split(',') or k in sys.argv[2].split(',')]
 import multiprocessing
 with multiprocessing.get_context('fork').Pool(int(os.environ.get('N','3')))as pool:pool.map(run,keys,chunksize=1)
