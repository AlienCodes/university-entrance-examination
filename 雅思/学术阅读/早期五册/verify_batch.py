"""Resolve editorial issues against the paper before laying out the remaining lessons."""
from booklets import *
from extract import select,ERRATA
from align import checks,compatible
from guide_draft import record,TEXT,request_json
from classroom import amendments,fixed_questions
from review_schema import question,analyse
from align import GUIDE,SCHEMA,lock
def lengths(q):
    return len(q['meaning']+q['infer']+q['trap'])
def haszh(s):
    return bool(re.search('[一-鿿]',s)) and not re.search(r'无法确定|无法定位|无法分析|未提供|不够明确无法|需要进一步确认|以下是|[/]{2}|待核对|题目缺失|作为人工智能|未找到|本题无法|答案可能有误|无法提供|(?i:as an ai)',s)
def lit(fragment,text):
    # Locate the exact source words with punctuation restored.
    pat=re.findall('[a-z0-9]+',fragment.casefold())
    if not pat:return ''
    match=re.search(r'(?<![a-z0-9])'+r'[^a-z0-9]+'.join(pat)+r'(?![a-z0-9])',text,re.I)
    return match.group(0) if match else ''
def testq(d,i,r,source):
    errors=[]
    if not r:return ['未生成']
    prompt='\n'.join(d['pages'].values())
    cue=lit(r['cue'],prompt)
    if not cue:errors.append('定位关键词未见于试卷')
    else:r['cue']=' '.join(cue.split())
    quote=r['quote']
    hits=[no for no,s in source.items() if lit(quote,s)]
    if r['n'] not in hits and len(hits)==1:r['n']=hits[0]
    if r['n'] not in hits or len(quote.split())<2:errors.append('证据必须从给定句中逐字摘出')
    else:r['quote']=lit(quote,source[r['n']])
    if not r['stem'] or not clean(r['stem']):errors.append('题干缺失')
    if not all(haszh(r[f]) for f in ['meaning','infer','trap','check']) or not r['task']:errors.append('中文讲解、练习或答案缺失')
    if lengths(r)<115 or len(r['infer'])<43 or len(r['trap'])<24:errors.append('推导或错项分析不够详细')
    if not haszh(r['kind']) or not 1<=len(r['kind'])<=18:errors.append('题型名称不当')
    if clean(r['stem']) and len(r['stem'].split())>4:
        words=set(clean(r['stem']).split())
        missing=words-set(clean(prompt).split())
        if len(missing)>max(1,len(words)*.15):errors.append('检查题干有无混入其他题目的内容')
    if r.get('key')!=d['answers'][i]:errors.append('答案与纸本不符')
    return errors
def tests(r,original):
    if not r:return ['缺长难句']
    errors=[]
    for f in ['subject','verb','object','logic','trap','rebuild']:
        if not haszh(r[f]):errors.append('用中文详细讲解 '+f)
    if not r['core'] or not clean(r['core']):errors.append('需要原句英文主干')
    if not 2<=len(r['branches'])<=5:errors.append('分层应有 2 至 5 项')
    for a in r['branches']:
        quote=lit(a['en'],original)
        if quote:a['en']=quote
        else:errors.append('必须连续复制原文片段 '+a['en'])
        if not haszh(a['role']) or not haszh(a['link']):errors.append('缺少语法成分说明')
    return errors
def native(src,rows):
    warnings={};version=get(B/'逐句订正.json').get(src['pid'],{})
    basis=get(B/'备选'/(src['pid']+'.json'))
    revised=select(src['pid'],basis)
    if src['pid']=='C5T4P2':
        assert len(rows)==len(basis)==37 and len(revised)==46
        rows.extend(lock(b,version[str(b['n'])]) for b in revised[37:])
        basis=revised
    assert len(rows)==len(basis)==len(revised)
    for idx,(r,b) in enumerate(zip(rows,basis,strict=True)):
        assert r['n']==b['n']==idx+1 and r['en']==b['en'] and r['p']==b['p']
        if revised[idx]['en']!=b['en'] or revised[idx]['p']!=b['p']:
            assert str(idx+1) in version,(src['pid'],idx+1,'校读后需重译')
            b=revised[idx]
        if str(idx+1) in version:
            rows[idx]=lock(b,version[str(idx+1)]);continue
        issues=checks(r['en'],r['zh'],r['v'])
        if not issues and not r.get('issues') and len(r['v'])>=min(3,1+len(r['en'].split())//8) and not r.get('risk','').strip(' 。无否-'):continue
        for k in range(2):
            try:
                a=request_json(GUIDE+'请重点排除上一轮错误。若有需中英单位换算的情况，请在译文中保留英文原数值，中文语序仍要自然。',dict(source=r['en'],context=rows[idx-1]['en'] if idx else '',draft=r['zh'],terms=r['v'],issues=issues,note=r.get('risk')),SCHEMA,k+1,800)
                v=compatible(r['en'],a['zh'],a['terms'],r['v']+b['v'])
                err=checks(r['en'],a['zh'],v)
                if v and (len(err),-len(v)) <= (len(issues),-len(r['v'])):
                    issues=err
                    r.update(zh=a['zh'],v=v,issues=err,editor='回查',risk=a['risk'])
                if not issues and len(r['v'])>=min(2,1+len(r['en'].split())//7):break
            except Exception as ex:print('text',src['pid'],idx+1,ex,flush=True)
        if not r['v']:raise ValueError((idx+1,'无可核实的标色词对'))
        if issues:warnings[str(idx+1)]=list(issues)
        if r.get('risk','').strip(' 。无否-'):warnings.setdefault(str(idx+1),[]).append(r['risk'])
        if r.get('issues'):warnings.setdefault(str(idx+1),[]).extend(r['issues'])
    return warnings
def verify(pid,source,ast,dest):
    assert pid!='C3T1P1'
    d=paper(pid);warn={}
    ids=selected(source)
    source={r['n']:r['en'] for r in source}
    altered={n for n,_,_ in ERRATA.get(pid,[])}
    assert ast['pid']==pid
    keys=d['answers']
    missing=[]
    checked=fixed_questions(pid)
    for i,key_ in keys.items():
        if i in checked:
            item=checked[i]
            assert not testq(d,i,item,source) and all(n in source for n in item['refs'])
            item['flags']=[]
            ast['questions'][i]=item
            save(ast,dest)
            continue
        r=ast['questions'].get(i)
        if r and r['n'] in altered:r=None
        errs=testq(d,i,r,source)
        prompt=dict(text=source,paper='\n'.join(d['pages'].values()),question=int(i),key=key_,answer_key=keys)
        for k in range(3):
            if not errs and k>0:break
            try:
                # A new paper-grounded derivation. When necessary, retain the more complete verified evidence.
                z=question(prompt,r,errs,k)
                z['key']=key_;e=testq(d,i,z,source)
                if not r or (len(e),-min(295,lengths(z)))<=(len(errs),-min(295,lengths(r))):
                    if not errs and not e and r['n']!=z['n']:warn['证据'+i]=[r['n'],z['n']]
                    r,errs=z,e
            except Exception as ex:print(pid,i,ex)
        if not r:
            missing.append('题'+i);continue
        if errs:warn['题'+i]=errs
        r['flags']=errs;ast['questions'][i]=r
        save(ast,dest)
        print(pid,'Q',i,r['n'],errs,flush=True)
    ast['syntax']={k:v for k,v in ast['syntax'].items() if int(k) in ids-altered}
    manual=amendments(pid)
    assert set(map(int,manual))<=ids
    for n in sorted(ids):
        if str(n) in manual:
            part=manual[str(n)]
            assert not tests(part,source[n]) and part['example'] and part['translation']
            part['flags']=[]
            ast['syntax'][str(n)]=part
            save(ast,dest)
            continue
        s=ast['syntax'].get(str(n))
        errors=tests(s,source[n])
        for k in range(2):
            if not errors:break
            try:
                x=analyse(source.get(n-1,''),source[n],errors,k)
                e=tests(x,source[n])
                if not s or len(e)<=len(errors):s,errors=x,e
            except Exception as ex:print(pid,n,ex)
        if not s:
            missing.append('句'+str(n));continue
        for k in range(2):
            try:
                o=request_json('为目标句写一个独立、自然的英语仿写例句，主题换成学习、公共服务或日常生活。保留最有教学价值的从句或非谓语结构，不能照搬专名、数字或原句，控制在 12 至 23 个词。给一句准确中文译文。',dict(sentence=source[n],syntax=s['core']),record(example=TEXT,translation=TEXT),k,190)
                if haszh(o['translation']) and 7<=len(o['example'].split())<=29 and not re.search('[一-鿿]',o['example']) and clean(o['example']) not in clean(source[n]):
                    s.update(o);break
            except Exception as ex:print(pid,n,ex)
        if not s.get('example'):errors.append('缺仿写')
        if errors:warn['句'+str(n)]=errors
        s['flags']=errors
        ast['syntax'][str(n)]=s
        save(ast,dest)
        print(pid,'S',n,errors,flush=True)
    if missing:
        warn['未齐']=missing
    return warn
def main(root,pattern):
    failures=[]
    for file in sorted((B/'题本').glob(pattern+'.json')):
        pid=file.stem
        if (B/f'{pid}.txt').exists():continue
        out=root/pid;out.mkdir(exist_ok=True,parents=True)
        status=dict(id=pid,stage='在校',requires_review=True)
        try:
            text=get(Path('align')/file.name)
            nf=Path('notes')/file.name
            man=get(nf) if nf.exists() else dict(pid=pid,questions={},syntax={})
            status['词义']=native(paper(pid),text)
            save(text,out/'译稿.json')
            status['题句']=verify(pid,text,man,out/'讲义.json')
            if '未齐' in status['题句']:raise ValueError((pid,status['题句']['未齐']))
            status['stage']='已回查'
            status['排印']=bundle(pid,out/'已排版',text,man)
            status['stage']='已排样待终审'
        except Exception as error:
            traceback.print_exc()
            status['error']=str(error)
            failures.append(pid)
        save(status,out/'检查.json')
    if failures:raise SystemExit(failures)
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2])
