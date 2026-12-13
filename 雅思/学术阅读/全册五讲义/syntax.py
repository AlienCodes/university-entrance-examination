from inputs import *
manual={}
for text in Path('校订句法.txt').read_text().splitlines():
 a,*parts=text.split();manual[a]={int(n):lb for n,lb in (re.match(r'(\d+)(.+)',seq).groups()for seq in parts)}
patterns={}
for s in Path('写作方法.txt').read_text().splitlines():
 k,pat,*v=s.split('|');assert len(v)==5,s
 patterns[k]=[pat,*v]
headings=set('1033-1 1222-1 1322-1 1343-1 613-1 521-1 412-1 431-9 323-7 342-3 343-30 1112-1 1131-1 1221-1 1343-2 1832-1 1843-1 1843-2 2031-1 2143-1 633-12 633-27 911-1'.split())
def sent(d,rs):
 def score(r):
  n=r['n'];key=ids(d['k'],n);ts=parse[key];en=r['en'];n1=len(ts)
  if key in manual:return 500+n1
  x=sum(1 for _,dep,h,p,t in ts if dep in ('relcl','advcl','nsubj','xcomp','csubj','ccomp','conj','appos','nsubjpass','oprd'))
  simple=any(p in('VERB','AUX')and dep=='ROOT'for w,dep,h,p,t in ts)
  valid=any(dep in('nsubj','nsubjpass','csubj','expl') and ts[h][1]=='ROOT'for w,dep,h,p,t in ts)
  return min(n1,44)*.74-abs(n1-40)*.2+min(5,x)*3+22*simple+16*valid+11*bool(re.search(r'\b(although|rather than|despite|whereas|unless|even if|whether|who|which|whose|when|while)\b',en,re.I))-58*(key in headings)
 selected=[r for r in rs if r['n']in d['gram'] or ids(d['k'],r['n']) in manual]
 for r in sorted(rs,key=score,reverse=True):
  if len(selected)>=2:break
  if r not in selected:selected.append(r)
 return sorted(selected,key=lambda r:r['n'])
def textof(tok,a,h):return ''.join(v[0] for v in tok[a:h]).strip()
def span(ts,labs):
 sd=sorted(labs);assert 0==sd[0] and sd[-1]<len(ts)
 return [(labs[a],textof(ts,a,b),a,b)for a,b in zip(sd,sd[1:]+[len(ts)])]
def subparts(key,gg=None):
 ts=parse[key];L=len(ts);full=textof(ts,0,L);word=[v[0].strip() for v in ts];low=[s.lower() for s in word]
 if key in manual:return span(ts,manual[key])
 if key in headings:
  idx=next((i for i,w in enumerate(low) if i>0 and w in ['of','on','who','in','by','to','and','at']),L)
  if low[0]=='by':return span(ts,{0:'署名引词',1:'作者姓名'})
  return span(ts,{0:'题名或提要',**({idx:'补充限定'}if idx<L else {})})
 roots=[i for i,t in enumerate(ts)if t[1]=='ROOT']
 ch=[[]for i in ts]
 for i,(w,dep,h,p,tg) in enumerate(ts):
  if i!=h:ch[h].append(i)
 def verb(i):return ts[i][3] in ('VERB','AUX')
 def children(i,ds):return [w for w in ch[i]if ts[w][1] in ds.split()]
 def descendants(i):
  return [i]+[j for c in ch[i] for j in descendants(c)]
 def first(i):
  return min([j for j in descendants(i) if ts[j][1]not in ('punct','space')]+[i])
 def has(i,ds):return bool(children(i,ds))
 labels={}
 def put(i,name):
  labels[i]=name
 def clause(i,prefix=''):
  name='谓语'
  ex=has(i,'expl')and any(low[t]=='there'for t in ch[i])
  cop=not ex and (low[i]in ('am','is','was','were','are','been','be',"'s","’s","'re","’re","'m","’m") or low[i] in ('became','become','becomes','seem','seems','seemed','remain','remains','remained','appeared','appear','looks','looked','felt','feel','grew','turned')and has(i,'acomp attr oprd')and not has(i,'dobj'))
  passive=has(i,'auxpass nsubjpass')
  if passive:name='被动谓语'
  elif cop:name='系动词'
  elif ex:name='存在句谓语'
  if not verb(i):name='中心成分'
  if prefix=='并列' and ts[i][4] in ('VBN','VBG')and not has(i,'nsubj nsubjpass aux auxpass'):name='动词结构'
  put(i,prefix+name)
  for j in ch[i]:
   w,dep,h,p,tg=ts[j];l=low[j];ln=low[first(j)]
   if dep=='punct' or p=='SPACE':continue
   if dep in ('nsubj','nsubjpass','csubj','csubjpass'):
    put(j,prefix+('主语从句' if dep.startswith('csubj') else '主语'))
   elif dep=='expl':put(j,'存在句引词' if l=='there' else '形式主语' if l=='it' else '引导成分')
   elif dep in ('aux','auxpass','neg','prt'):
    put(j,labels[i])
   elif dep=='conj'and verb(i) and verb(j):
    clause(j,'并列')
   elif dep in ('conj','dep','intj','meta'):
    if dep=='conj' and p=='ADP':put(j,'并列介词结构')
    elif dep=='conj' and p in ('ADJ','ADV'):put(j,'并列修饰')
    elif dep=='conj':put(j,'并列成分')
    elif p=='ADP':put(j,'介词结构')
    elif p=='VERB' and tg in ('VBD','VBZ','VBP'):clause(j,'并列')
    elif p in ('ADJ','ADV'):put(j,'补充修饰')
    elif dep in ('meta','intj'):put(j,'插入语')
    else:put(j,'补充说明')
   elif dep=='predet':put(j,'范围')
   elif dep in ('attr','acomp'):
    put(j,'存在句主语' if ex else prefix+'表语' if cop else '补充成分')
   elif dep=='oprd':put(j,'宾语补足语' if has(i,'dobj')else '补足成分')
   elif dep=='dobj':put(j,prefix+('表语' if cop else '直接宾语' if has(i,'dative') else '宾语'))
   elif dep=='dative':put(j,'间接宾语' if p!='ADP'else'对象')
   elif dep=='prep':put(j,'介词结构' if l not in ('including','except')else '范围说明')
   elif dep=='agent':put(j,'施事或方式')
   elif dep=='cc':put(j,'并列连接')
   elif dep=='mark':put(j,'引导词')
   elif dep=='advcl':
    lab={'unless':'条件从句','though':'让步从句','although':'让步从句','before':'时间从句','after':'时间从句','while':'时间或对照','because':'原因从句','if':'条件从句','when':'时间从句','once':'时间或条件'}.get(ln)
    if not lab:
     lab='不定式结构' if ln=='to' else '分词状语' if tg in ('VBG','VBN') and not has(j,'nsubj nsubjpass aux auxpass') else '状语分句'
    put(j,lab)
   elif dep=='advmod':
    if j<i and any(j>a for a in children(i,'aux auxpass')):put(j,labels[i])
    elif j==0 and l in ('why','when','where','how'):put(j,'疑问成分')
    else:put(j,'状语')
   elif dep=='npadvmod':put(j,'附加信息')
   elif dep=='ccomp':
    put(j,'内容从句'if verb(i)else'补充说明')
   elif dep=='xcomp':
    put(j,'不定式结构'if ln=='to'else'补足结构')
   elif dep=='parataxis':put(j,'补充分句')
   elif dep=='appos':put(j,'同位说明')
   elif dep=='acl':put(j,'后置修饰')
   elif dep=='relcl':put(j,'定语从句')
 for root in roots:clause(root)
 for i,(w,dep,h,p,tg)in enumerate(ts):
  if i in labels:continue
  if dep=='relcl' and len(descendants(i))>=2:put(i,'定语从句')
  elif dep=='acl' and len(descendants(i))>=3 and tg in ('VBG','VBN','VB'):put(i,'不定式修饰' if low[first(i)]=='to'else'分词修饰' if tg in ('VBG','VBN') else '后置修饰')
  elif dep=='appos'and len(descendants(i))>=3:put(i,'同位说明')
  elif dep=='prep'and i>0 and len(descendants(i))>=4 and len(descendants(h))>6 and ts[h][1]in ('nsubj','dobj','nsubjpass','attr','acomp'):
   put(i,'后置限定')
  elif dep=='ccomp'and low[first(i)]in ('that','whether','what','how')and len(descendants(i))>=4:put(i,'内容从句')
 roles=[]
 for i,(w,dep,h,p,tg)in enumerate(ts):
  ind=i
  while ind not in labels and ts[ind][2]!=ind:ind=ts[ind][2]
  tag=labels.get(ind,'语义单位')
  if dep=='punct' or p in ('PUNCT','SPACE')or w.strip()in ['*','**','***']:
   tag=roles[-1]if roles else ''
  if i and p=='PART'and w.strip()in ("'s","’s"):tag=roles[-1]
  roles.append(tag)
 # Keep punctuation on the word it introduces or closes.
 for i in range(L-2,-1,-1):
  if not roles[i]or word[i]in ('(','[','“','‘')or ts[i][1]=='punct' and word[i]=='"'and (i==0 or ts[i-1][0].endswith(' ')):roles[i]=roles[i+1]
 if gg and gg.get('subject')and gg.get('verb'):
  def positions(x):
   return [(i,j)for i,s in enumerate(low) if clean(x).startswith(clean(s))for j in range(i+1,min(L,i+len(x.split())+11)+1)if clean(textof(ts,i,j))==clean(x)]
  xs=positions(gg['subject']);vs=positions(gg['verb'])
  if len(xs)==1 and len(vs)==1:
   x,y=xs[0];u,v=vs[0]
   if y<=u and (not any('主语'in a for a in roles[x:y]) or not any('谓语' in a or '系动词'in a for a in roles[u:v])):
    if low[x]!='there'and not any(roles[z]=='定语从句' for z in range(x,y)):roles[x:y]=['主语']*(y-x)
    if low[u]!='to' and not any(roles[z]=='系动词'for z in range(u,v)):roles[u:v]=['谓语部分']*(v-u)
 for i in range(1,L-1):
  if ts[i][1] in ('aux','auxpass','neg')and roles[i-1].endswith('主语') and roles[i+1].endswith('主语') and roles[i-1]==roles[i+1]:roles[i]=roles[i-1]
  if not re.search(r'\w',word[i])and word[i]not in ('(','[','“','‘')and ts[i][1]=='punct':roles[i]=roles[i-1]
 seq=span(ts,{i:l for i,l in enumerate(roles) if i==0 or roles[i-1]!=l})
 for j,(l,t,u,v) in enumerate(seq):
  if (l.endswith('谓语')or l.endswith('系动词'))and not any(pos in ('VERB','AUX')or dep in ('prt','neg') for w,dep,h,pos,tag in ts[u:v]):
   alt='并列成分'if any(dep=='conj'for w,dep,h,pos,tag in ts[u:v])else'补充说明'
   if low[u]in ('and','but','or','yet','so')and v-u<=2:alt='并列连接'
   if ts[u][3]=='ADP':alt='介词结构'
   if ts[u][3]=='ADV':alt='状语'
   seq[j]=(alt,t,u,v)
 return seq
def pickpat(key,parts,used):
 ts=parse[key];en=textof(ts,0,len(ts));labels=' '.join(p[0]for p in parts)
 cand=[]
 def push(x):
  if x not in cand:cand.append(x)
 if key in headings:return 'title'
 if 'if' in en.lower()and '条件从句' in labels and re.search(r'\bif\b',en,re.I) and not re.search(r'\b(?:even|as) if\b',en,re.I):push('if')
 if '宾语补足语' in labels or '宾补' in labels:push('comp')
 for k,(p,*_) in patterns.items():
  if p.startswith('#') or k in ['that','if','what','how']:continue
  if k=='by doing' and not any(w.lower().strip()=='by' and j+1<len(ts) and ts[j+1][4]=='VBG' for j,(w,*_)in enumerate(ts)):continue
  if k=='because' and re.search(r'\bbecause of\b',en,re.I):continue
  if k=='by doing' and not any(w.strip().lower()=='by' and ts[j+1][1]=='pcomp' for j,(w,*rest)in enumerate(ts[:-1])):continue
  if k=='one of' and not re.search(r'\bone of the (?:[a-z\-]+ )?(?:[a-z]{2,}est|most|least|best|worst)\b',en,re.I):continue
  if k=='more than' and not re.search(r'\bmore than (?:[0-9]|half|a (?:third|quarter|million|hundred|dozen|thousand)|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|fifty)',en,re.I):continue
  if k in ('where','which','who','whose')and not any(w.strip().lower()==k and ts[h][1]=='relcl' for w,dep,h,pos,tg in ts):continue
  if k=='instead of' and not re.search(r'\binstead of [a-z]+ing\b',en,re.I):continue
  if k=='not only' and not re.search(r'\bnot only\b.*?\bbut\b',en,re.I):continue
  if re.search(r'\b'+p+r'\b',en,re.I):push(k)
 if len(re.findall(r'\b(?:1[1-9]\d\d|20[012]\d)\b',en))>=2 and re.search(r'\b(?:grew|increas\w*|decreas\w*|fell|rose|ris\w*|declin\w*)\b',en,re.I):push('date')
 if '被动' in labels or any(x[1]=='auxpass'for x in ts):push('pass')
 for k in ['if','what','that']:
  pick=next(((dep,h) for w,dep,h,pos,tg in ts if w.strip().lower()==k),None)
  if not pick:continue
  dep,h=pick
  if k=='that'and dep=='mark'and ts[h][1]=='ccomp':push(k)
  if k=='if'and dep=='mark'and ts[h][1]=='advcl'and not re.search(r'\b(?:even|as) if\b',en,re.I):push(k)
  if k=='what'and ts[h][1] in ('csubj','ccomp','pcomp') and dep in ('dobj','attr'):push(k)
 if '系动词' in labels:push('link')
 if any(x[4]=='MD'and x[0].lower().strip()in ('may','might','could','can')for x in ts):push('aux')
 if any(l in ('宾语','直接宾语','并列宾语','从句宾语','宾语核心')for l,t,u,v in parts):push('act')
 if any('主语'in lab and ' and 'in t.lower() for lab,t,*r in parts):push('list')
 if '介词' in labels:push('set')
 if not cand:push('basic')
 return next((p for p in cand if p not in used),cand[0])
def rels(key,parts):
 s=[]
 def cut(t,m=54):
  t=t.strip(' ,“”‘’.!?;:()')
  return t[:m-1].rsplit(' ',1)[0]+'…'if len(t)>m else t
 def kv(name,v):
  if name not in s:s.append(name)
 ts=parse[key]
 for lab,t,u,v in parts:
  if '定语从句'in lab and u>0:
   a=next((w.strip()for w,dep,h,p,tg in ts[u:v]if w.strip().lower()in ['who','which','where','when','that','whose','whom']),'')
   if a and '主语'not in lab:kv('从 '+a+' 看回前面的名词或整件事。先把前面的意思说完，再把这层限定或补充接回。',1)
  if '被动' in lab:kv('读到 '+cut(t)+'，先确认谁承受动作。by 后若给出执行者，再决定中文把谁放在前面。',1)
  if '分词' in lab and '定语' in lab:kv('把 '+cut(t)+' 暂时括起，先让被修饰的名词与句子主干相接，再把这一层译成定语或另一个短句。',1)
  if '宾补'in lab or '宾语补足'in lab:kv('把宾语和 '+cut(t)+' 放在一起读，看它说明了宾语的身份、状态还是受到的动作。',1)
  if '不定式'in lab:kv('把 '+cut(t)+' 看作一组。先问它补足哪个动作或名词，再判断是否真能译为“为了”。',1)
  if '状语' in lab and len(t)>5 and u==0:kv('先把句首的 '+cut(t)+' 单列，译出它限定的情境，再往后找该情境中发生的事。',1)
  if '并列' in lab and t.lower().strip() in ('and','or','but','yet'):kv('在 '+t+' 两侧找同一级别的成分。若后半没有重复前面的主语，就先把共用的主语补回去理解。',1)
 return s
def phrase(seq,r):
 a=[(w,z)for w,z in r['v']if near(w,r['en'])]
 a.sort(key=lambda x:-min(len(x[0]),36))
 if not a:return ''
 return '再按本句语境核对 '+ '、'.join('“'+x+'”（'+y+'）'for x,y in a[:2])+'。'
def mainline(key,parts,r):
 if key in headings:return '这是一条标题、提要或署名。先找它点明的主题、范围或作者。不要为标题强加一个原文没有的主句。'
 a=[(lab,t.strip('.,;: '))for lab,t,u,v in parts if lab in ('主语','并列主语','谓语','被动谓语','谓语部分','助动词','谓语核心','系动词','表语','表语部分','存在句引词','存在句主语','存在句谓语','直接宾语','宾语','间接宾语','宾语补足语','宾语核心','形式主语','主句形式主语','否定谓语','主句谓语','使役动词','使役谓语','否定系动词结构','过去完成时谓语','完成时被动谓语') and t.strip('.,;: ')]
 def trunk():
  a2=[]
  for lab,t in a:
   if len(t)>66: t=t[:64].rsplit(' ',1)[0]+'…'
   a2.append(lab+'「'+t+'」')
  return '   →   '.join(a2[:6])
 if len(a)>=2 and any('谓语'in x or '系动词'in x for x,z in a) and any('主语'in x for x,z in a):return '先认出这些成分，暂留其余修饰。'+trunk()+'。'
 return '先按图中顺序核对各部分的关系。'+phrase(parts,r)
if __name__=='__main__':
 allrows=[]
 for k,d in docs.items():
  for p,rs in d['paras'].items():
   for r in sent(d,rs):
    key=ids(k,r['n']);parts=subparts(key,d['gram'].get(r['n']));ls=' '.join(x[0]for x in parts)
    assert squash(''.join(w[0]for w in parse[key]))==squash(r['en']),(key,r['en'])
    allrows.append((key,ls,'  '.join(l+':'+t for l,t,u,v in parts)))
 print(len(allrows),sum('谓语'not in l and '系动词'not in l for k,l,t in allrows),sum('主语'not in l for k,l,t in allrows))
 Path('trace.txt').write_text('\n'.join(k+' '+s for k,l,s in allrows))
 Path('weak.txt').write_text('\n'.join(k+' '+s for k,l,s in allrows if ('谓语'not in l and '系动词'not in l or '主语'not in l)and k not in headings))
