"""Make a first pass at evidence and syntax. The print job separately checks IDs and citations."""
import json,os,sys,re,traceback
from pathlib import Path
from paper import B,paper
sys.path.insert(0,str(B.parent/'tools'))
from draft_lesson import request_json,record,TEXT,array
OUT=Path(os.environ.get('RUNNER_TEMP','/tmp'))/'notes'
Q=record(stem=TEXT,kind=TEXT,n={'type':'integer'},quote=TEXT,cue=TEXT,meaning=TEXT,infer=TEXT,trap=TEXT,task=TEXT,check=TEXT)
S=record(core=TEXT,subject=TEXT,verb=TEXT,object=TEXT,branches=array(record(en=TEXT,role=TEXT,link=TEXT)),logic=TEXT,trap=TEXT,rebuild=TEXT)
P="""为中国学生讲解一道雅思阅读题。原书答案key已锁定，*表示整组可交换次序，+表示同一题需写两项。仅处理请求的题号。题面为OCR，忽略页码。stem为这道题的英文题干或需要补全的分句，缺项作___，选择题写对应选项，不要编造原文。kind为中文题型。n为最直接的证据句整数编号，quote从该句连续复制核心证据5至22词。cue从题干复制关键英文表达，meaning用中文概括需检验的命题及限定条件。infer用80至150字准确讲明原文如何推出该答案，逐一解释同义改写和推理。trap用50至100字指明具体错误选项或易错判断为什么错。填空说明句法、字数、原词。NOT GIVEN必须指出原文缺少的条件和为何不能判反，FALSE或NO必须说明相反事实。task设计一句紧扣本题的无答案自测，改变一处限定词或挖空，check给答案及区分理由。拒绝套话。不能在选读部分定位则n=0，quote为空，不补写。仅依照文章讲阅读理解。"""
G="""你是英语精读教师。只分析目标句target，prev仅供消解指代。core用英文抽出最小主干并保留否定和时态，不拼接无关内容。subject写完整主语及中心词，verb列出所有限定谓语的时态、语态和情态，object解释宾语或补语，包括实际从句功能。branches按顺序分析2至5个结构难点，每个en必须逐字复制目标句中连续片段，role用中文指出结构名称和所依附的词，link详细说明修饰关系、指代、逻辑主语或省略，并给局部译法。logic写出分层阅读和整句逻辑，trap列出一个原句中的具体误读和改正依据，rebuild示范按中文语序怎样重组。必须引用目标句实际用词，讲清楚而不泛论，术语准确。"""
def clean(s):return ' '.join(re.findall('[a-z0-9]+',s.lower()))
def score(s):
    return len(s.split())+len(re.findall(r"\b(?:if|once|unless|although|which|how|where|that|whose|whether|while|as|when|because|despite|until|whom|since|who|ing)\b|[;:,()]",s,re.I))*4
def make(pid):
    doc=paper(pid)
    rows=json.loads((B/'备选'/f'{pid}.json').read_text())
    source={r['n']:r['en'] for r in rows}
    stem={k:v for k,v in doc['pages'].items()}
    prompts='\n'.join(stem.values())
    qs={};syntax={}
    def save():
        (OUT/(pid+'.json')).write_text(json.dumps(dict(pid=pid,questions=qs,syntax=syntax),ensure_ascii=False,indent=1)+'\n')
    for no,key in doc['answers'].items():
        if key=='—':continue
        spec=dict(text=source,paper=prompts,answers=doc['answers'],question=int(no),key=key)
        for a in range(2):
            try:
                r=request_json(P,spec,Q,a,960)
                n=r['n'];ev=clean(r['quote']);needle=clean(r['cue'])
                if ev and ev not in clean(source.get(n,'')):
                    matches=[k for k,s in source.items() if ev in clean(s)]
                    if len(matches)==1:r['n']=n=matches[0]
                flags=[]
                if not ev or ev not in clean(source.get(n,'')):flags+=['找不到逐字证据']
                if not needle or needle not in clean(prompts):flags+=['题面词不匹配']
                if len(r['infer']+r['trap'])<70:flags+=['解释不足']
                r.update(flags=flags,key=key)
                if no not in qs or len(flags)<len(qs[no]['flags']):qs[no]=r
                if not flags:break
            except Exception as ex:print(pid,no,str(ex))
        print(pid,'Q',no,qs.get(no,{}).get('flags','missing'),flush=True)
        save()
    ranked=sorted(rows,key=lambda r:-score(r['en']))
    selected=set()
    for p in {r['p'] for r in rows}:
        top=next(r for r in ranked if r['p']==p)
        if score(top['en'])>=40:selected.add(top['n'])
    selected.update(r['n'] for r in ranked if score(r['en'])>=58)
    selected.update(r['n'] for r in ranked[:7])
    for n in sorted(selected):
        for a in range(2):
            try:
                r=request_json(G,dict(prev=source.get(n-1,''),target=source[n]),S,a,1250)
                issues=[s['en'] for s in r['branches'] if not clean(s['en']) or clean(s['en']) not in clean(source[n])]
                if len(r['branches'])<2:issues+=['缺分层']
                r.update(flags=issues)
                if n not in syntax or len(issues)<len(syntax[n]['flags']):syntax[n]=r
                if not issues:break
            except Exception as ex:print(pid,n,str(ex))
        print(pid,'S',n,syntax.get(n,{}).get('flags','missing'),flush=True)
        save()
    assert len(qs)==sum(v!='—' for v in doc['answers'].values()) and len(syntax)==len(selected)
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    failures=[]
    for f in sorted((B/'题本').glob(sys.argv[1]+'.json')):
        if f.stem=='C5T1P1':continue
        try:make(f.stem)
        except Exception:
            traceback.print_exc()
            failures.append(f.stem)
    if failures:raise SystemExit(failures)
