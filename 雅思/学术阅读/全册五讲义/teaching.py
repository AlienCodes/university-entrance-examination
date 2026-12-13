from press import *
from classroom import *
paper=read('paper.json')
def sheets(d):
 return paper.get(d['k'],[])
def paperbank(b,d):
 page={}
 for j,a in enumerate(sheets(d)):
  tag='D'+str(j)
  b.start(a['title'],tag,'图示与题干核对')
  im=ImageReader(a['file']);w,h=im.getSize()
  top=100
  if a['hint']:
   top=content(b.c,34,top,b.body,[note(a['hint'],'图中先看什么',blue,sky)],1.0)
  sc=min(b.body/w,(782-top)/h,2.0)
  b.c.drawImage(im,(b.w-w*sc)/2,b.h-top-h*sc,w*sc,h*sc)
  single(b.c,35,797,'剑桥雅思 '+d['k'][:-2]+'  ·  原卷 PDF 第 '+str(a['pdf'])+' 页',10.6,'R',sub,310)
  if a['start']:
   q=next(q for q in d['q']if q['i']==a['start'])
   single(b.c,438,795,'打开第 '+str(a['start'])+' 题的推理',11.3,'B',teal,132)
   link(b.c,(425,791,150,28),mark(q))
   for i in range(a['start'],a['end']+1):page[i]=tag
 if d['k']=='1641':page.update({i:'diagrams'for i in range(1,7)})
 if d['k']=='343':page.update({37:'D0',38:'D0',39:'D1',40:'D1'})

 return page
def optgroups(d):
 banks={}
 for q in d['q']:
  if q['opts'] and q['typ'] not in ('C','M'):
   key=json.dumps(q['opts'],sort_keys=True,ensure_ascii=False)
   banks.setdefault(key,[]).append(q)
 return list(banks.values())
def optionbank(b,d):
 tags={}
 for g in optgroups(d):
  q=g[0];tag='A'+str(q['i'])
  ns=unique([str(i)for u in g for i in u['nums']])
  t='第 '+ns[0]+('–'+ns[-1] if len(ns)>1 else '')+' 题'
  bl=[note(rules(q)+'。先用下列各项尝试作答，再点击下方题号核对。','作答要求',teal,lite)]
  for letter,txt in q['opts'].items():
   line=str(letter)+'     '+str(txt)
   bl.append(para(line,sz=15.7,font='R'if re.search('[一-鿿]',line)else'E',after=10,leading=1.27))
  for u in g:
   bl.append(block(qhead(u)+'    /    '+snippet(u['stem'],48),11.7,'B',blue,sky,goto=mark(u)))
   tags[u['i']]=tag
  b.page(t+'   /   备选项',bl,tag,types[q['typ']])
 return tags
def nav(b,intro,code=''):
 d=b.d;q=d['q']
 pre=[('题面与图示',a['title'],'D'+str(j))for j,a in enumerate(sheets(d))]
 if d['k']=='1641':pre+=[('题面与图示','隧道图    /    第 1–6 题','diagrams')]
 pre+=[('备选项',types[group[0]['typ']]+'    /    '+'、'.join(q['nums_label']for q in group)+' 题','A'+str(group[0]['i']))for group in optgroups(d)]
 navigation(b,['','','从题干到原文 · 逐题推理','','先练习，再逐题订正','本篇怎么做 · 方法索引'][b.t],intro,pre+[(qhead(i),types[i['typ']]+'   /   '+snippet(i['stem'],40),code+mark(i)) for i in q],d['ref']+'。段号依精读顺序，句序从全篇开头起算。含共用题干的题组请结合整组要求作答。')
def anchor(d,q):
 r=[row(d,n) for n in q['refs']]
 if q['key'] in notes:return notes[q['key']][1]
 if q['quote'] and any(near(q['quote'],a['en'])for a in r[:1])and len(q['quote'])<135:return q['quote']
 terms=keywords(q['stem']+' '+q['chosen']+' '+q['answer'])
 choices=[]
 for a in r[:1]:
  for x,y in vocab(a):
   score=5*sum(w in terms for w in keywords(x))+10*int(near(x,q['guide']))+3*int(near(q['answer'],x))+min(len(x),30)/20
   choices.append((score,x))
 return max(choices)[1] if choices else q['cue']
def sel(d,q):
 opts=q['opts']
 if q['chosen']:return q['chosen']
 return ' / '.join(opts[x] for x in q['answer'].split('、') if x in opts)
def answers(q):
 return ('本组答案  ' if q['multi'] and len(q['nums'])>1 else '参考答案  ')+q['answer']+('   ·   本项按讲解顺序列出' if q['multi'] and q['src']=='early'else '')
def proof(d,q,n,ix=0):
 r=row(d,n);p=loc(d,n)
 if q['key']=='111-14':p+='   ·   仅标明节选断点'
 return [block(r['en'],15.5,'E',ink,None,p,blue,3,leading=1.31),block(r['zh'],12.7,'R',sub,after=14,leading=1.52)]
def notesfor(q):
 if q['key'] in notes:
  p,en,zh=notes[q['key']]
  return [note(en+'   /   '+zh,'节选外的核对线索   ·   '+p,gold,rose)]
 return []
def learn(d,q):
 s=guidefocus(q);x=anchor(d,q);c=q['typ']
 if q['src']=='early' and q['key']not in ng:return '把这组表达放回原句核对，留意含义是否改变。'+q['cue']
 if q['src']=='late' and q['cue']:return q['cue']+' 先从这句的「'+x+'」读起，连同上下文核对这一点。'
 if q['key']in ng:return '围绕“'+ng[q['key']][0]+'”找信息。先查题干的对象，再查题干给它增加的条件。'
 if c in 'FY':return '对照题干的「'+demonstrator(q)+'」，回读原文中的「'+x+'」。把动作与限定语一起比较。'
 if c=='I':return '回读段落中的「'+x+'」，再看相邻句如何展开。题目要的具体信息必须能在这个范围内找到。'
 if c=='D':return '先跟图上的引线找到所问的部位，再回读「'+x+'」所在的说明。把部位、功能和动作分开核对。'
 if c=='H':return '用「'+x+'」确认段落在谈什么，再看本段其他信息能否一起放在同一标题下。'
 if c in 'KEPCM':return '给「'+x+'」补上主语或所指对象，把这一层关系和备选项逐个比较。'
 return '在原句中圈出「'+x+'」。核对空格前后哪些内容已经给出，留下这一行仍然缺少的信息。' if c!='Q' else '从「'+x+'」回到完整的句子，再按疑问词确定应当截取的部分。'
def boundary(q):
 c=q['typ'];a=q['answer'];pos,neg=('TRUE','FALSE') if c=='F' else ('YES','NO')
 if a in ('TRUE','YES'):
  return '如果改判 '+neg+'，就得找到与上面这层关系相反的依据。原文已经正面给出题目要求的信息，换了说法仍可对应，因而也不能仅因没找到一模一样的词就选 NOT GIVEN。'
 if a in ('FALSE','NO'):
  return '按本卷的对照，问题出在陈述的内容或方向。单纯找不到题干原词只能说明还需核查，不能单靠这一点选 '+neg+'。请把与原文不符的那一处改正，再读完整句。'
 return method[c][3]
def logic(q):
 return q['guide'].strip().replace('————','').replace('；','。')
def evidencerefs(d,q,practice=False):
 ns=list(q['refs'])
 if practice:
  s=q['test']+'。'+q['why']
  opt=[int(t) for t in re.findall(r'第\s*(\d+)\s*句',s)if 1<=int(t)<=len(d['rows'])]
  if q['key']=='312-22':opt=[20]
  if q['key']=='312-28':opt=[8,9]
  if q['key']=='511-2':opt=[20,29]
  if q['key']=='511-10':opt=[29]
  ns=unique(opt+ns)
 return ns
def ngpair(d,q):
 info=ng[q['key']];target,yes,no=info[:3];a,b=('TRUE','FALSE') if q['typ']=='F' else ('YES','NO')
 return [head('方法一   /   列出仍然存在的可能',teal),
 para('保留前面所有事实，只改变一个尚未说清的条件。这里检验的是能否成立，不计算哪种情况更常见。',sz=12.4),
 note('甲   '+yes+'。\n乙   '+no+'。'.strip(),'两种假设，均非原文新增事实',teal,lite),
 head('方法二   /   分别检验题干和否定',blue),
 steps('题干成立的情形能否被排除？','不能。假设甲仍与本文相容，缺少排除它的反证，不能选 '+b+'。',blue),
 steps('题干不成立的情形能否被排除？','不能。假设乙也与本文相容，作者没有把结论限定在甲，不能选 '+a+'。',blue),
 note((info[3] if len(info)>3 else '本文还缺能直接判定“'+target+'”的资料。')+' 因此填 NOT GIVEN。','结论   /   '+target,gold,rose),
 steps('换一个条件，答案怎样变','假如文中明确确认“'+yes+'”，就有了支持，可选 '+a+'。若同一语境明确说“'+no+'”，结论就改为 '+b+'。两句都只是教学假设。')]
def comparison(d,q):
 a=q['answer'];color=teal if a in ('TRUE','YES') else gold
 if q['key']in ng:return '缺失的条件',ng[q['key']][0]
 if a in ('TRUE','YES'):return '逐项相符   /   为什么可以肯定',logic(q)
 if a in ('NO','FALSE'):return '冲突在哪里   /   为什么要否定',logic(q)
 return '按条件推到答案',logic(q)
def evidencepages(b,d,q):
 ns=evidencerefs(d,q);w=b.body;groups=[];current=[]
 for n in ns:
  z=proof(d,q,n)
  if current and ht(current+z,w,.86)>645:groups.append(current);current=[]
  current+=z
 groups.append(current)
 for j,bl in enumerate(groups):
  b.page(qhead(q)+'   /   逐句核对证据',[small('相邻句用于核对语境，须结合题干判断哪些词直接决定答案。')]+bl+([block('回到第 '+q['nums_label']+' 题的推理',11.6,'B',blue,sky,goto=mark(q))] if j+1==len(groups)else[]),mark(q)+'Ev'+str(j),'原文与译文')
def judgerule(b):
 b.page('判断题先做这两次检验',[
 note('The school has printers.','原文  /  学校有打印机。',blue,sky),
 EN('The school has at least one colour printer.','题干  /  学校里至少有一台彩色打印机。'),
 steps('01   先列可能性','学校可能只有黑白打印机，也可能同时有黑白和彩色打印机，还可能全是彩色打印机。三种情形都满足原文。枚举的目的是检验条件是否充分，不能把三种情形当作概率相等。'),
 steps('02   再检验题干和它的否定','假如全部只能黑白打印，校内仍有打印机，题干却不成立。假如其中一台能彩印，也符合原文。原文既没有保证至少一台能彩印，也没有排除这种可能，所以判 NOT GIVEN。'),
 note('One printer in the library can print in colour.   图书馆有一台打印机可以彩印。只要有一台，便满足 at least one。','增加明确支持   /   TRUE',teal,lite),
 note('All the school’s printers print in black and white only.   学校所有打印机都只能黑白打印。这里 all 与 only 共同排除了彩印。','增加直接反证   /   FALSE',gold,rose),
 small('“有一台黑白打印机”仍未排除其他打印机可以彩印。遇到 YES / NO / NOT GIVEN，按题目要求核对作者观点或文中陈述，别把文中引用的他人看法当作作者自己的立场。')],'judge','条件与结论')
def print02(d,out):
 b=Book(d,2,out);c=b.c;qs=d['q'];has=any(q['typ']in 'YF' for q in qs)
 nav(b,'先读题，再按编号查证据。每题都有英文与对应中文，句序与第 01 本一致。'+('判断题请先读目录后的打印机例题，再从本题条件出发。' if has else '从一个能定位的词开始，最后用完整句意检验答案。'))
 if has:judgerule(b)
 sheetmap=paperbank(b,d);optmap=optionbank(b,d)
 if d['k']=='1641':
  b.start('第 1–6 题   /   引线和空格','diagrams','每空一个原文词')
  y=104
  for name in ['r2.jpg','r1.jpg']:
   im=ImageReader(name);w,h=im.getSize();hh=535*h/w
   b.c.drawImage(im,38,b.h-y-hh,535,hh);y+=hh+13
  draw(b.c,36,y,'题图核对   /   IELTS Training Online · Cambridge 16, Reading Test 4',10,'R',sub)
 for q in qs:
  n=q['i'];a=q['answer'];key=q['key'];tag=mark(q);t=q['typ'];choice=sel(d,q);ev=q['refs'];z=anchor(d,q)
  intro=[EN(q['stem'],'题干  /  '+rules(q),sky,blue)]
  if q.get('context') and isinstance(q['context'],str)and not near(q['context'],q['stem']):intro.append(small('本题语境   '+q['context']))
  if q['key']=='2121-3':intro.append(small('转写校读   底稿在 awake 前重复了一个 their，已删去重复词。'))
  if n in sheetmap:intro.append(block('打开本题的原图与题面' if not(d['k']=='343' and n>=37) else '打开作答所需的原文图表',11.7,'B',teal,lite,goto=sheetmap[n]))
  if d['k']=='343' and n>=37:intro.append(block('打开第 37–40 题的标题选项',11.7,'B',teal,lite,goto='D4'))
  if n in optmap:intro.append(block('打开本组全部备选项',11.7,'B',teal,lite,goto=optmap[n]))
  intro.extend([steps('01   审题   /   '+method[t][0],prompt(q),blue)])
  if q['key']in notes:intro+=notesfor(q)
  else:intro+=[steps('02   定位   /   '+loc(d,ev[0]),learn(d,q))]
  if len(ev)==1:
   pre=proof(d,q,ev[0])
  else:pre=[block('    /    '.join('第 '+str(i)+' 句'for i in ev)+'    ·    点此查看完整英中证据',11.5,'B',blue,sky,goto=tag+'Ev0')]
  h,why=comparison(d,q)
  bl=intro+pre+[steps('03   '+h,logic(q),gold if a in ('NO','FALSE')else teal)]
  if a=='NOT GIVEN':
   bl+=[note('本题需要判断“'+why+'”。对照下一页两种情形，再检验能否排除其中任意一种。','原文能确定到哪里',gold,rose)]
  else:
   if key in manualproof:bl.append(steps('04   用题干再验一次',manualproof[key],blue))
   if q['hint']:bl.append(steps('排除容易混淆的读法',q['hint'],gold))
   elif t in 'FY'and key not in manualproof:bl.append(small(boundary(q)))
   if key not in manualproof and not q['hint']and t not in 'FY':bl.append(small(boundary(q)))
   bl.append(note(choice if choice else ('判断须保留题干原有的范围与语气。' if t in 'FY' else rules(q)+'。将答案放回题目，核对对象和内容。'),answers(q),blue,sky))
  b.page(hdr(q),bl,tag,'推理与检验')
  if a=='NOT GIVEN':
   b.page(qhead(q)+'   /   为什么是 NOT GIVEN',ngpair(d,q)+([steps('再核对题干',manualproof[key])] if key in manualproof else [])+([small(q['hint'])] if q['hint'] else []),tag+'NG','两种方法交叉验证')
  if len(ev)>1:evidencepages(b,d,q)
  if q['opts'] and (q['typ'] in 'CM' or q.get('traps')):
   traps={u['option']:u['why'] for u in q.get('traps',[]) if isinstance(u,dict) and 'option'in u and 'why'in u}
   more=[]
   for x,y in q['opts'].items():
    win=x in a.split('、')
    more.append(EN(str(x)+'   '+str(y),'与题意相合'if win else '',lite if win else None))
    if x in traps:more.append(small(traps[x]))
   if more:b.page(qhead(q)+'   /   比对备选项',more+[note('逐一核对上页的依据。如果某项包含两个条件，就必须分别找到支持。','对应答案   '+a)],tag+'O','逐项核查')
 return b.finish()
def _choose(d,q,avoid):
 key=q['key'];ans=q['answer'];t=q['typ']
 if key in notes and key in ('111-14','311-8'):
  return '原卷阅读','先按题号找原卷对应段落。','核对上面的原卷提示。'
 cand=[]
 for i in q['refs']:
  r=row(d,i)
  for j,(x,y) in enumerate(vocab(r)):
   m=re.search(r'(?<!\w)'+re.escape(x)+r'(?!\w)',r['en'],re.I)
   if not m or len(x)>68 or len(x)<3 or len(keywords(x))==0:continue
   score=(20 if near(x,q['guide']) else 0)+(12 if near(x,q['quote']) else 0)+(8 if near(ans,x)else 0)+min(len(x),24)*.18 + 4*len(set(keywords(x))&set(keywords(q['stem']))) - q['refs'].index(i)*1.1
   if ans not in ('YES','NO','TRUE','FALSE','NOT GIVEN') and len(ans)>=3 and clean(x)==clean(ans):score+=19
   if clean(x)in ('near the town of','in the lab','the area of','a large number of','the rest of','in the form of','along with','at the time','one of the','in the past'):score-=17
   if any(w in clean(x) for w in ['first','only','size','more than','increase','decrease','before','different','similar']):score+=3
   if q['key']=='2111-9' and i==14:score+=49
   cand.append((score,i,j,m.group(0),y,m.start(),m.end()))
 if not cand:
  r=row(d,q['refs'][0]);x,y=vocab(r)[0];m=re.search(re.escape(x),r['en'],re.I)
  if not m:
   m=re.search(r'[a-zA-Z]{4,}',r['en']);y='按原文拼写复原'
  cand=[(0,r['n'],0,m.group(0),y,m.start(),m.end())]
 _,i,j,x,y,l,h=next((c for c in sorted(cand,reverse=True)if (c[1],c[5],c[6])not in avoid),max(cand));avoid.add((i,l,h));r=row(d,i)
 return r['en'][:l]+'________'+r['en'][h:],x,(y,i)
@functools.lru_cache(None)
def _chosen(k):
 d=docs[k];used=set()
 return {q['key']:_choose(d,q,used)for q in d['q']if q['src']=='late'}
def pair(d,q):return _chosen(d['k'])[q['key']]
def practice(d,q):
 if q['src']=='early':
  text=q['test'];why=q['why'];idx=evidencerefs(d,q,True)[0];e=extra.get(q['key'],nudge(text))
  return text,e,why,idx,''
 p,x,(y,n)=pair(d,q);r=row(d,n)
 ask='在横线处还原原句中与「'+y+'」相应的英文，再写出它在这里联系的对象。'
 m=re.search('_{6,}',p);b=p[:m.start()].split();e=p[m.end():].split()
 l=' '.join(b[-4:]);h=' '.join(e[:4])
 if l and h:focus='先读「'+l+'」与「'+h+'」之间的缺口。'
 elif l:focus='先看空格前的「'+l+'」，顺着句子的意思向后补足。'
 else:focus='从空格后的「'+h+'」倒推前面需要的成分。'
 ans='原句用 '+x+'，这里对应“'+y+'”。将它填回，逐词核对上方原句与中文。'
 return ask,focus+'再把本题给出的中文提示放进整句，确定它在原文中覆盖几个词。最后按原句还原词形，保留搭配中的介词或限定词。',ans,n,p
def relearn(d,q):
 p,w,(y,n)=pair(d,q);r=row(d,n);before,after=p.split('________',1)
 word=before.split()[-3:]+[w]+after.split()[:3]
 local=' '.join(word).strip(' ,.!?‘’“”";').replace(' ,',',').replace(' .','.')
 z=sel(d,q)
 s='把「'+w+'」放回「'+local+'」中。'
 if clean(w)==clean(q['answer']):s+='这里挖去的恰是原题答案。遮住下文，检查空前空后是否已经提供冠词、介词或连接词。'
 elif q['key']=='2111-9':s+='题干中的 in France 限定画廊的位置。原句的 French 限定 artist。换了被修饰的名词，法国这一信息便不能直接移到买画的地方。'
 elif q['key']=='2111-1':s+='原文把财富来源写成两项并列行业。shipping 对应题目已给出的 transportation businesses，另一项 mining 才落在原题空格内。'
 elif q['key']in ng:s+='即使能还原这个词，也必须另找“'+ng[q['key']][0]+'”的直接信息。请分别检验后面两种假设。'
 elif q['typ']in 'FY':s+='接下来回到原题，把对象和断言分别划出。判断整句话的方向时，不能只用这个原词是否出现来作答。'
 elif z:s+='把这处放回全句后，再比较备选内容「'+snippet(z,99)+'」。本题检验它们在语境中的关系，不要求两组词在其他场合也能互换。'
 elif q['typ']=='I':s+='这是核对 '+q['answer']+' 段的一个切入点。要证明段落选对了，还需读出题干所问的具体关系。'
 else:s+='复练问原句漏了哪个词，原题另有自己的空格和字数限制。两处不要自动填成同一个答案。'
 return s
def print04(d,out):
 b=Book(d,4,out);qs=d['q'];a=b.color
 prev=d['q'][0]['src']=='early'
 ds={q['key']:practice(d,q)for q in qs}
 navigation(b,'复练题与详解 · 先做后查','题号沿用原题。这里练习的是'+('改变条件后的判断、改写与同义辨析。复练答案可能与原题不同。' if prev else '在具体语境中从中文还原英文，再回到原题判断同义关系。横线长短不表示词数，按第 01 本原句复原。')+'先做前半本，再点题号查逐题解释。',[(qhead(q),snippet(ds[q['key']][0] if prev else ds[q['key']][2].split('，这里')[1],40) if prev else types[q['typ']]+'   /   第 '+str(ds[q['key']][3])+' 句   ·   语境还原','T'+mark(q))for q in qs])
 for q in qs:
  test,steps1,solution,idx,fill=ds[q['key']];tag=mark(q)
  x=[note(test,'独立完成   /   写出答案和依据',a,rose)]
  if fill:x+=[EN(fill,'复原英文'),small('不看原文，先说出整句意思。想不起原词时，可先记下自己会用的同义表达。')]
  else:x+=[EN(q['stem'],'原题参照   /   练习要求见上方'),small('本页考查的是上方的新条件。若需选项或图示，请对照第 02 本对应题号。')]
  x+=[steps('作答前先想','你准备到哪一段找依据？原文中哪个词能直接证明你的选择？把你不确定的词单独圈出来。',a)]
  for h in ['我的答案','支持答案的英文','我排除的另一种读法']:
   x+=[block('_________________________________________________________',11.8,'R',steel,None,h,teal,14)]
  x+=[block('写完再看  ·  点击打开本题逐步详解',12,'B',blue,sky,goto=tag)]
  b.page('复练 '+q['nums_label']+'   /   '+types[q['typ']],x,'T'+tag,'先独立作答')
 for q in qs:
  test,steps1,solution,idx,fill=ds[q['key']];tag=mark(q)
  x=[para(test,sz=13.2,font='B'),steps('01   从哪里开始判断',steps1,blue)]+notesfor(q)
  if not q['key'] in ('111-14','311-8'):x+=proof(d,q,idx)
  x+=[note(solution,'02   复练答案与理由',a,rose)]
  if fill:
   x+=[EN(q['stem'],'回到原题   /   '+rules(q),sky,blue),para(relearn(d,q),sz=12.5)]
   if q['cue']:x.append(small('核对重点   '+q['cue']))
  if not fill:
   ns=evidencerefs(d,q,True)
   if len(ns)>1 and q['key']not in notes:x+=[small('延伸核对   /   结合第 01 本第 '+'、'.join(map(str,ns[1:]))+' 句和第 02 本本题的完整证据阅读。')]
  if q['key']in ng:
   target,yes,no=ng[q['key']][:3]
   x+=[steps('03   对照原题   /   NOT GIVEN 的信息边界','只保留原文信息，“'+yes+'”与“'+no+'”都可能。原题问的是'+target+'。如果第一种成立，题干有支持。如果第二种成立，题干有反证。原文没有排除任何一边。')]
   x.append(small(logic(q)))
  else:x+=[steps('03   对照原题   /   '+answers(q),logic(q))]
  if q['hint']:x+=[small(q['hint'])]
  if q['src']=='early':x.append(small('原题表达对读   '+q['cue']))
  if q['key'] in manualproof:x.append(small(manualproof[q['key']]))
  x+=[block('回到复练 '+q['nums_label']+'   /   遮住答案再做一次',11,'B',blue,sky,goto='T'+tag)]
  b.page('详解 '+q['nums_label']+'   /   '+types[q['typ']],x,tag,'原题与改编分开核对')
 return b.finish()

def revisit(d,q):
 code=q['code'];t=q['typ'];s=sel(d,q)
 if code in ng:
  a,b=('TRUE','FALSE')if t=='F'else('YES','NO')
  target,u,v=ng[code][:3]
  return '用“'+target+'”做改题实验。原文要添什么信息才能使题干成立？又要添什么才能使它不成立？','若能确定“'+u+'”，则有支持，选 '+a+'。若能确定“'+v+'”，则有反证，选 '+b+'。原文两者都容许，逐一试放也不能排除任何一边，因此仍为 NOT GIVEN。'
 if code in manualproof:return '把题干和原文里相互对应的词分别抄下。不看推导，试说出改变结论的最小条件。',manualproof[code]
 if q['src']=='early':return q['test'],q['why']
 if t in 'FY':
  a=q['answer'];opp={'YES':'NO','NO':'YES','TRUE':'FALSE','FALSE':'TRUE'}[a]
  return '保持原文不变，假设一道新题恰好完整否定了上面的陈述，应改填什么？否定的是整个命题，不能只替换某个形容词。','填 '+opp+'。'+('原文支持原陈述，完整否定它就与原文相冲突。'if a in('TRUE','YES')else'卷面将原陈述判为与文意相反。因此在相同对象、时间和条件下，原文支持它不成立。')+'尤其注意“并非所有”允许部分成立，不能换成“全都不”。'
 rs=[row(d,n) for n in q['refs']]
 if t not in 'QNTLSBD' and s and q['opts']:
  other=[a for a in q['opts'] if a not in q['answer'].split('、') and q['opts'][a] and clean(q['opts'][a])!=clean(s)]
  if other:
   a=other[q['i']%len(other)];v=next((opt['why']for opt in q.get('traps',[]) if opt.get('option')==a and opt.get('why')),None)
   if v:return '把第 '+q['nums_label']+' 题的备选项 '+str(a)+' 单独拿出来。'+str(q['opts'][a])+'。为什么不能用它替换答案？',v+' 对照本题结论，保留 '+q['answer']+'。'
 x=[(x,y,r['n'])for r in rs for x,y in vocab(r) if x and y and len(x)>=3 and x.lower()!=q['answer'].lower()]
 if not x:x=[(x,y,rs[0]['n'])for x,y in vocab(rs[0])]
 x=sorted(x,key=lambda l:(-len(set(keywords(l[0]))&set(keywords(q['stem']))),-len(l[0])))
 x,y,n=x[0];candidate=[(u,v)for rr in d['rows'] if rr['n']!=n for u,v in vocab(rr) if u and v and 4<=len(u)<35 and not near(u,row(d,n)['en']) and not near(x,u) and not near(u,x) and not near(v,y) and not near(y,v)]
 if candidate:
  u,v=candidate[(q['i']+n*3)%len(candidate)]
  l=[u,x] if n%2 else [x,u]
  return '遮住上方原句，只看译文。第 '+str(n)+' 句用了下面哪一项？它在本句中的意思是什么？  A. '+l[0]+'    B. '+l[1],('B' if n%2 else 'A')+'。第 '+str(n)+' 句实际用的是 '+x+'，这里表示“'+y+'”。另一项 '+u+' 在本文另处表示“'+v+'”，未在该句出现。找准原词后，再按上面的推导说明它在本句里表达了什么。'
 return '回到第 '+str(n)+' 句。解释文中的 '+x+'，再说出它所在句的意思。',x+' 在这里对应“'+y+'”。'+row(d,n)['zh']
def print05(d,out):
 b=Book(d,5,out);qs=d['q'];groups=list(ggroup(d));names5={}
 navigation(b,'方法导航 · 先看题型，再逐题做','上半本按本篇出题顺序示范方法，每组有一题独立小练习。下半本每题都回到原文演练。点击组号或题号即可跳转。',[(str(g[0]['i'])+'–'+str(g[-1]['nums'][-1])+' 题' if g[0]['i']!=g[-1]['nums'][-1] else qhead(g[0]),types[c]+'   /   '+method[c][0],'G'+str(i)) for i,((c,l),g) in enumerate(groups)]+[(qhead(q),types[q['typ']]+'   /   '+snippet(q['stem'],34),mark(q))for q in qs])
 for i,((t,limit),g)in enumerate(groups):
  h,f,two,z,ex,solution=method[t];tag='G'+str(i)
  for q in g:names5[q['i']]=tag
  b.page(types[t]+'   /   '+h,[small('本组题号   '+'、'.join(q['nums_label']for q in g)+'    ·    '+rules(g[0])),steps('第一步   /   拿到题先看什么',f),steps('第二步   /   用什么决定取舍',two,blue),steps('第三步   /   交卷前的检查',z,gold),note(ex,'换个语境试一题   /   原创练习',blue,sky),small('先在纸上写下选择和关键词，再往下核对。'),note(solution,'练习答案   /   推导'),block('回到本文实做   /   '+qhead(g[0]),12,'B',teal,lite,goto=mark(g[0]))],tag,'按题组练方法')
 for q in qs:
  ns=q['refs'];tag=mark(q);t=q['typ'];key=q['key'];ex,sol=revisit(d,q)
  bl=[EN(q['stem'],'本篇演示   /   '+rules(q),sky,blue),steps('01   '+method[t][0],prompt(q),blue)]
  if key in notes:bl+=notesfor(q)
  else:
   bl.append(steps('02   定位   /   '+loc(d,ns[0]),learn(d,q)))
   bl+=proof(d,q,ns[0])
  if len(ns)>1:bl.append(small('还要回读   '+'、'.join(str(n)for n in ns[1:])+' 句。对照第 02 本本题的全部对应句。'))
  bl.append(steps('03   实际推导   /   '+answers(q),logic(q)))
  if sel(d,q):bl+=[small('对应选项   '+sel(d,q))]
  if q['hint']:bl.append(small(q['hint']))
  if key in ng:
   a,u,v=ng[key][:3]
   bl+=[steps('04   列可能性，再作正反检验','只针对“'+a+'”。可以想象“'+u+'”，也可以想象“'+v+'”。原文不排斥前者，故不能认定题干错误。也未排斥后者，故不能认定题干正确。',gold)]
  bl+=[note(ex,'再做一步   /   遮住下方再作答',gold,rose),steps('练习解答',sol),block('返回本组方法与例题',11.7,'B',teal,lite,goto=names5[q['i']])]
  b.page('方法演练   /   '+qhead(q),bl,tag,types[t])
 return b.finish()
