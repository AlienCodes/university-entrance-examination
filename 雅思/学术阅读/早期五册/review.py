"""Produce independent editorial witnesses. Never mark an unreviewed page as publishable."""
import json,re,sys,os,traceback
from pathlib import Path
B=Path(__file__).resolve().parent
sys.path.insert(0,str(B.parent/'tools'))
from draft_lesson import TEXT,request_json,record,array
from translation import translate_sentence
from early_editor import scope_gaps
from seeds import read
def norm(s):return s.replace('‘','’').replace("'",'’').casefold()
def valid(en,z,v):
    gaps=list(scope_gaps(en,z)) if z else ['缺译']
    if not re.search('[一-鿿]',z) or re.search(r'[\r\n\t]|翻译如下|译文[：:]|参考译|原文[：:]|\*\*',z):gaps+=['格式']
    if not v:gaps+=['词条']
    return gaps
def terms(en,v):
    take=[]
    for pair in v:
        if len(pair)!=2 or not all(isinstance(a,str) for a in pair):continue
        a,b=map(str.strip,pair)
        if not 1<len(a)<=54 or len(b)>22 or not re.search('[一-鿿]',b) or re.search(r'[\n|]',b):continue
        if not re.search(r'(?<!\w)'+re.escape(norm(a))+r'(?!\w)',norm(en)):continue
        if all(norm(a)!=norm(k) for k,_ in take):take.append([a,b])
    return take[:8]
PROMPT="""校订雅思阅读英中双语正文。en是唯一依据。prev和next只供判断指代，严禁将上下句内容带进译文。两个候选可能有错，复核否定、语气、指代、比较对象、时间和因果。写出准确通顺的中文，原句数字保留数值，不得补充解释。v为2至6组英语重点词或地道搭配及其中文语境义，每组两个字符串，第一项必须连续照抄en原词形，第二项优先从中文译句逐字取出对应意思，禁止词典罗列和词性。短句可少于两组。"""
def do(pid,dest):
    rr=read(B/'备选'/f'{pid}.json')
    src=read(B.parent/'原稿'/f'{pid}.json')
    assert [r['en'] for r in rr]==sum(src['paragraphs'],[])
    print(pid,len(rr),flush=True)
    out=[]
    for i,r in enumerate(rr):
        e=r['en']
        prev=rr[i-1]['en'] if i else ''
        nxt=rr[i+1]['en'] if i+1<len(rr) else ''
        mt=''
        for attempt in range(2):
            try:
                mt=translate_sentence(e,prev[-450:] if attempt==0 else '',[],[])
                break
            except Exception as ex:print(pid,i+1,'MT',str(ex))
        before=valid(e,r['zh'],r['v'])
        variants=[]
        for attempt in range(2):
            try:
                a=request_json(PROMPT,dict(title=src['title'],prev=prev[-380:],en=e,next=nxt[:255],draft=r['zh'],independent=mt,
                    review=before if not variants else variants[-1][2]),
                    record(zh=TEXT,v=array(dict(type='array',items=TEXT,minItems=2,maxItems=2))),attempt,850)
                z=a['zh'].strip()
                v=terms(e,a['v'])
                errs=valid(e,z,v)
                variants.append((z,v,errs))
                if not errs:break
            except Exception as ex:print(pid,i+1,'edit',str(ex))
        v0=terms(e,r['v'])
        variants.append((r['zh'],v0,valid(e,r['zh'],v0)))
        if mt: variants.append((mt,v0,valid(e,mt,v0)))
        z,v,err=min(variants,key=lambda t:len(t[2])+5*(not t[0]))
        if not mt:err=err+['缺独立译文']
        row=dict(n=i+1,p=r['p'],en=e,zh=z,v=v,mt=mt,issues=err)
        out.append(row)
        (dest/f'{pid}.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
        if err or (i+1)%10==0:print(pid,i+1,err,flush=True)
if __name__=='__main__':
    folder=Path(os.environ['RUNNER_TEMP'])/'cross'
    folder.mkdir(exist_ok=True)
    failures=[]
    for src in sorted((B/'备选').glob(sys.argv[1]+'.json')):
        try:do(src.stem,folder)
        except Exception:
            traceback.print_exc()
            failures.append(src.stem)
    if failures:raise SystemExit(failures)
