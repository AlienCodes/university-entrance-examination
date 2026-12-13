"""Second editorial pass. Bind both ends of each highlight to a span in the same sentence."""
import sys,os,re,json,unicodedata,collections,itertools
from pathlib import Path
from paper import B
sys.path.insert(0,str(B.parent/'tools'))
from draft_lesson import request_json,record,array,TEXT
from early_editor import scope_gaps
SCHEMA=record(zh=TEXT,terms=array(record(en=TEXT,zh=TEXT)),risk=TEXT)
GUIDE="""逐句审校供中国雅思考生精读的译文。唯一事实依据是英文原句source。context仅供理解代词，译文严禁把邻句的内容加进来。独立审读，不要盲从 draft、alternate 和提示词。确保人名、机构名、因果、范围、数量、单位、转折、否定、时态、语气一一准确。不要把可能性译成事实，不可无依据改写为主观评价。保留原句全部信息，译文应是顺畅自然的中文。量词按照中文习惯，但原文阿拉伯数字优先保留。terms按原句先后取最有教学价值的真实词组、动词、限定词，短句 1–3 组，中长句 4–5 组，不能重叠。每组en严格从source中连续复制，zh严格从你给出的完整译文中连续复制，只选与英文片段意义等价的部分。不要把主语、谓语混在不对应的短语里。避免大段，不要单独选介词冠词或人名。risk只写没有把握的具体歧义，无则留空。"""
def load(p):return json.loads(p.read_text())
def canonical(t):return unicodedata.normalize('NFKC',t).casefold().replace('‘',"'").replace('’',"'")
def compatible(en,z,terms,seed=()):
    items={}
    for t in [*terms,*seed]:
        if isinstance(t,dict):t=[t['en'],t['zh']]
        if len(t)!=2 or not all(isinstance(a,str) for a in t):continue
        a,b=[x.strip() for x in t]
        if not a or not 1<len(a)<=58 or not 1<=len(b)<=22 or b not in z or not re.search('[一-鿿]',b):continue
        if any(q in a+b for q in '\r\n=|；。！？'):continue
        if canonical(a) in {'have','has','had','are','were','in','an','the','for','if','but','or','to','is','of','on','at','by','and','it','from','that','as','they','with','was','this','its','do','be'}:continue
        m=re.search(r'(?<!\w)'+re.escape(canonical(a))+r'(?!\w)',canonical(en))
        if not m:continue
        a=en[m.start():m.end()]
        # The compositor uses the first literal occurrence. Ambiguous duplicated
        # strings would attach a colour to a different word in some sentences.
        if en.count(a)>1 or z.count(b)>1:continue
        if b in ('的','了','着','在','就','都','这','过','被','地','是','由','与','有','对','从'):continue
        if len(a.split())>=4 and len(b)==1:continue
        w=10+min(len(a.split()),4)*3+min(len(b),4)+(6 if t in terms or {'en':a,'zh':b} in terms else 0)
        items.setdefault((a,b),w)
    used=[set(),set()];take=[]
    for ab in sorted(items,key=lambda v:-items[v]):
        ranges=[set(range(t.index(b),t.index(b)+len(b))) for b,t in zip(ab,[en,z])]
        if any(x&y for x,y in zip(used,ranges)):continue
        for u,r in zip(used,ranges):u.update(r)
        take.append(ab)
        if len(take)==5:break
    return sorted(take,key=lambda t:en.index(t[0]))
def checks(en,z,v):
    issues=list(scope_gaps(en,z)) if z else ['空译']
    if not re.search('[一-鿿]',z) or re.search(r'[\r\n|]|译文如下|译者|作为人工智能|参考译|原文[：:]|\*\*|�',z):issues.append('非正文')
    if len(en.split())>=12 and (len(z)<len(en.split())*.94 or len(z)>len(en)*1.18):issues.append('长度')
    # Check complete decade ranges before individual numbers. The second decade may
    # share the century in Chinese. Do not let a neighbouring year hide an error.
    for span,target in [
        ('between the 1970s and 1980s','从20世纪70年代到80年代'),
        ('in the 1970s and 1980s','20世纪70年代和80年代'),
        ('the late 1980s and early 1990s','20世纪80年代末至90年代初'),
        ('between the mid-1970s and late 1980s','从20世纪70年代中期到80年代末')]:
        if span in en:
            if en.count(span)!=1 or z.count(target)!=1:
                issues.append('核对年代区间 '+span)
            if span.startswith('the late') and not all(vv in map(tuple,v) for vv in [('the late 1980s','20世纪80年代末'),('early 1990s','90年代初')]):
                issues.append('年代的起止与词条不符')
            en=en.replace(span,' ')
    if 'some 10,000 people die from pesticide poisoning' in en:
        for span,target in [('some 10,000','约有1万'),('another 400,000','另有40万')]:
            if (en.count(span)!=1 or z.count(target+'人')!=1 or (span,target) not in map(tuple,v)):
                issues.append('核对农药中毒人数 '+span)
            en=en.replace(span,' ')
    if 'about $250 billion' in en:
        if z.count('约为2500亿美元')!=1 or ('about $250 billion','约为2500亿美元') not in map(tuple,v):
            issues.append('核对补贴金额')
    # Quantities in the volcano article are converted in both the body and the matching colour span.
    # Check the full English expression and its Chinese counterpart before excluding a duration
    # from the "over N" comparison or a date from modal May.
    for amount,pair,zp in [
        ('3,500','for the last 3,500 million years','在过去35亿年间'),
        ('3,500','over 3,500 million years','35亿年间'),
        ('3,500','over 3,500 million years','按35亿年的时间'),
        ('500,000','over 500,000 years','在50万年间'),
        ('7.49','7.49 a.m.','上午7点49分'),
        ('8 May','8 May, 1902','1902年5月8日')]:
        if pair not in en:continue
        if not any(a==pair and re.sub(r'\s+','',b)==zp for a,b in v):continue
        if en.count(amount)!=1 or re.sub(r'\s+','',z).count(zp)!=1:continue
        if not re.search(r'(?<![\d.,])'+re.escape(pair)+r'(?![\d])',en):continue
        en=en.replace(pair,' ')
    tests=[(r'\b(?:not|never|cannot|no longer|nothing|nor|n.t)\b','不没非未无难仅别莫否缺拒绝排除毫未少异|反而|而是|很少|并非|极少|一无|毫无|直到|才|既非|避免|免于'),
           (r'\b(?:more than|greater than|over \d+)\b','多超高余比逾|以上|大于|超过|长于|更'),
           (r'\b(?:may|might|perhaps|possibly)\b','可许或也会能想怕不|大概|恐怕|有时|往往'),
           (r'\b(?:only|merely|solely)\b','仅只唯才独就不过|除了|无非|方能|单单')]
    for reg,c in tests:
        scope_text=en
        # A coordinated purpose can read 既是为了…也是为了… in Chinese.
        # Only consume the paired correlative. Any other "not" or "only"
        # still has to pass the regular scope tests below.
        if (en.count('not only')==1 and en.count(' but ')==1
            and 'understand not only humour but language understanding and reasoning in machines' in en
            and z.count('既是为了理解幽默，也是为了弄清机器如何理解语言和进行推理')==1
            and ('understand not only humour','既是为了理解幽默') in map(tuple,v)):
            scope_text=en.replace('understand not only humour but ', 'understand humour and ',1)
        # In the stag feeding cycle this May is a month. Only remove a dated noun
        # from the modal check when the same dated span is paired to the correct month.
        if ('may|' in reg and en.count('in May,')==1 and z.count('在5月')==1
            and ('in May','在5月') in map(tuple,v)):
            scope_text=scope_text.replace('in May,','',1)
        if 'more than' in reg and re.search(r'光有[^，。]{1,18}还不够',z):
            # In "need more than just a card" the card by itself is insufficient.
            # Leave any quantitative comparison in the same sentence to be checked.
            scope_text=re.sub(r'\bneed more than just a conventional ID card\b','',en,flags=re.I)
        if re.search(reg,scope_text,re.I) and not re.search('['+c.split('|')[0]+']|'+c.split('|',1)[1],z):issues.append('语气或范围 '+reg[5:19])
    # C4 Test 4. Compare complete clock times as durations. A leading
    # zero in 2:05:42 is not required in Chinese, but all three components
    # and the paired phrase must agree before stripping the English time.
    for duration,rendered in (('2:55:18','2小时55分18秒'),('2:05:42','2小时5分42秒')):
        if duration not in en:continue
        if (en.count(duration)==1 and z.count(rendered)==1 and
            re.search(r'(?<![\d:])'+re.escape(duration)+r'(?![\d:])',en) and
            re.search(r'(?<!\d)'+re.escape(rendered),z) and
            (duration,rendered) in map(tuple,v)):
            en=en.replace(duration,' ')
        else:issues.append('马拉松用时未与原文配对 '+duration)
    for num in re.findall(r'(?<![A-Za-z.])\d+(?:,\d{3})*(?:\.\d+)?',en):
        k=num.replace(',','')
        # Preserve the editor's Chinese denomination for the Woman’s Exhibition.
        # Accept only a pound amount with both the exact value and its linked span.
        if (num=='250,000' and en.count('£250,000')==en.count(num)==1 and
            re.search(r'(?<![0-9.,])25万英镑',z) and
            any(tuple(t)==('£250,000','25万英镑') for t in v)):continue
        # The original year group is part of a qualified decade, not a single year.
        # Count and pair the complete 'mid-' period before normal decade handling.
        if num=='1980' and 'mid-1980s' in en:
            if (en.count('1980')==en.count('mid-1980s')==1 and z.count('20世纪80年代中期')==1 and
                ('mid-1980s','20世纪80年代中期') in map(tuple,v)):continue
            issues.append('年代中期未与原文配对 '+num)
            continue
        # Require an exact decade and its highlighted Chinese equivalent.
        if re.fullmatch(r'1[89][0-9]0',num) and en.count(num+'s')==1:
            term=str(int(num)//100+1)+'世纪'+str(int(num)%100)+'年代'
            if (z.count(term)==1 and any(a.endswith(num+'s') and b.endswith(term) for a,b in v)):
                continue
        # Glass (C1T4P1). Guard both quantities together and retain the staff
        # estimate. Require the decade and the named machine in the second example.
        if 'a 16 billion dollar business employing some 150,000 workers' in en and num in ('16','150,000'):
            if (re.findall(r'[0-9,]+',z)==['160','15'] and
                '规模达160亿美元，雇用了约15万名工人' in z and
                ('some 150,000 workers','约15万名工人') in map(tuple,v)):continue
            issues.append('数值或单位 '+num)
            continue
        if num=='1920' and 'the ribbon machine by Corning in the 1920s' in en:
            if (re.findall(r'[0-9]+',z)==['20','20'] and '康宁公司在20世纪20年代发明的带式吹泡机' in z and
                ('in the 1920s','在20世纪20年代') in map(tuple,v)):continue
            issues.append('年代 '+num)
            continue
        # In The Motor Car the fleet size and annual increase have different units.
        # Each English amount must retain its own comparator and Chinese span.
        if en.startswith('There are now over 700 million motor vehicles') and num in ('700','40'):
            pair={'700':('over 700 million','超过 7 亿辆'),'40':('more than 40 million','超过 4,000 万辆')}[num]
            if (en.count(pair[0])==z.count(pair[1])==1 and pair in map(tuple,v) and z.count('每年')==1 and
                (z.index(pair[1])<z.index('每年'))==(num=='700')):continue
            issues.append('数值 '+num)
            continue
        if k not in z.replace(',','') and (len(k)>1 or '.' in k):issues.append('数值 '+num)
    if not v:issues.append('无明确对应词')
    return issues
def lock(r,s):
    z,*vv=s.split('|')
    v=[v.split('=',1) for v in vv]
    assert z and 1<=len(v)<=5 and all(a in r['en'] and b in z for a,b in v),(r['n'],v)
    return dict(n=r['n'],p=r['p'],en=r['en'],zh=z,v=v,issues=[],risk='',editor='逐句订正')
def join(pid,root,out,live=True):
    assert pid!='C3T1P1'
    rows=load(B/'备选'/f'{pid}.json');witness=load(root/f'{pid}.json')
    override=load(B/'逐句订正.json').get(pid,{})
    src=load(B.parent/'原稿'/f'{pid}.json')
    assert [r['en'] for r in rows]==sum(src['paragraphs'],[])
    output=[]
    for j,(r,w) in enumerate(zip(rows,witness,strict=True)):
        assert all(w[k]==r[k] for k in ['en','n','p']) and r['n']==j+1
        if str(j+1) in override:
            output.append(lock(r,override[str(j+1)]))
            continue
        en=r['en'];seed=w['v']+r['v']; choices=[]
        target=min(4,max(1,1+len(en.split())//7))
        def assess(z,v,source,risk):
            z=z.strip()
            v=compatible(en,z,v,seed)
            flags=checks(en,z,v)
            return 80*len(flags)+max(0,target-len(v))*6+(0 if source=='二校' else 16),dict(n=r['n'],p=r['p'],en=en,zh=z,v=v,issues=flags,editor=source,risk=risk)
        for z,v in [(w['zh'],w['v']),(w.get('mt',''),[]),(r['zh'],r['v'])]:
            if z:choices.append(assess(z,v,'对照',''))
        if live:
            errors=[]
            for trial in range(2):
                try:
                    o=request_json(GUIDE,dict(article=src['title'],context=[rows[j-1]['en'] if j else '',rows[j+1]['en'] if j+1<len(rows) else ''],source=en,draft=w['zh'],alternate=w.get('mt',''),hints=seed[:9],last_issues=errors),SCHEMA,trial,800)
                    cost,best=assess(o['zh'],o['terms'],'二校',o['risk'])
                    choices.append((cost,best))
                    if not best['issues'] and len(best['v'])>=min(2,target):break
                    errors=best['issues'] or ['重新对齐，至少选出两处彼此独立的对应表达']
                except Exception as ex:print(pid,j+1,ex,flush=True)
        _,q=min(choices,key=lambda c:c[0])
        if not q['issues'] and len(q['v'])<min(2,target):q['issues'].append('补词')
        output.append(q)
        if q['issues']:print(pid,j+1,q['issues'],flush=True)
        (out/f'{pid}.json').write_text(json.dumps(output,ensure_ascii=False,indent=1)+'\n')
    assert len(output)==len(rows)
    (out/f'{pid}.json').write_text(json.dumps(output,ensure_ascii=False,indent=1)+'\n')
    print(pid,len(rows),sum(len(r['v']) for r in output),sum(bool(r['issues']) for r in output),flush=True)
if __name__=='__main__':
    root,out=map(Path,sys.argv[1:3]);out.mkdir(exist_ok=True,parents=True)
    for p in sorted(root.glob(sys.argv[3]+'.json')):
        if p.stem!='C3T1P1' and not (B/(p.stem+'.txt')).exists():join(p.stem,root,out,'--test' not in sys.argv)
