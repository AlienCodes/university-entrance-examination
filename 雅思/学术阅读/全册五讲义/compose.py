from press import *
from syntax import *
special={
'2112-3':'先去掉句首目的状语，主句是 our internal chemistry alters，体内化学状态发生变化。再追溯这么变化是为了什么。ensure 后另有一套主谓 noises get。they deserve 修饰 attention，they 和句末 them 都指向 noises。',
'2112-14':'冒号前先提出更具体的措施，冒号后展开两个例子。华盛顿的主语是 ban，谓语是 came into effect。while 后换成纽约，legislation 是获批的对象。who 指人，them 指车辆，noisier 说明改装后车辆的状态。',
'511-2':'先把两个 no 连起来。第一个管 way，第二个管 agreement，因此有两件事都没有形成。第一个 of 说明说写方式，as to 引出无法达成共识的问题，最后再译怎样让混乱的拼写有些章法。不要把 and 后的内容缩成另一种写作方式。',
'2143-18':'暂时跳过两道破折号之间的插入句，再把圆括号里的定义括起来。Finding 和 locating 是并列的两件事，一起作 took 的主语。took 后一项衡量时间，另一项衡量金钱。中文可分成“费了几个月，还花去一大笔积蓄”。did the trick 只说明空气压缩机解决了脱模问题。',
'1613-30':'用 It is … that 的骨架找到强调对象。先看 laws 后面的 that restrict，复数动词说明它修饰 laws。逗号后 not 排除新技术的出现。读到句尾再把原因与失业相连。原文 causes 用单数，仿写时可改用 The laws … cause unemployment 来避免数的一致问题。',
'713-2':'先抓 One theory is that。这里 that 替代前面的 theory，后面 proposed by … 是省略了关系代词和 be 的过去分词结构。把它还原为 the theory proposed by … 就会发现 that 不是引出完整分句的连词。最后由 which 介绍这套理论关注什么。',
'141-35':'As for 引出话题。changing colours instantly 说明玻璃发生什么变化。that 回指这种设想，come true 表示成为现实，may 把判断限制在可能的范围内。',
'432-46':'That 指向上一句所谈现象。先把 That is because 一起读成“这是因为”，再看原因从句。not 否定的是两种时间尺度相像，不能把 not 翻到前一句中。',
'1142-8':'先把句首与舞台剧的比较暂时放下。dialogue 是两个动作的共同主语，serves 和 expresses 同为第三人称单数。to tell 只跟在 serves 后面。若把 expresses 接到 to 后，动词形式就无法解释。',
'2023-1':'先认出 Fred DeJesus became the first umpire。from … 补人物来历，to use … 说明他在哪件事上是第一个。called 给出系统全称，referred to as 又给出它的俗称，两处命名都指系统。',
'1312-5':'先译 There isn’t even agreement，保留否定和“甚至”。over 后接两个由 or 连接的 whether 从句，讲的是两处没有共识的地方。前面问无聊是否总是低能量、平淡的情绪。后面问焦躁不安是否也算无聊。feeling 后面两个形容词并列，整个动名词结构作主语，故用 counts。', 
'2111-1':'先认出动作 amassed 和两位收藏者，再沿 one of 找到 collections，最后把两个世纪合并成一段时期。one of the largest 限定的是收藏规模的排名，不能译成英国最大的一批。这里握住的是“规模位居前列”。',
'2111-2':'把括号中的生卒年暂时拿掉。姐妹和 David Davies 的关系先说完，a Welshman 与 David Davies 同指，who 继续介绍祖父如何致富。采矿和航运的经营者都是祖父。',
'2111-3':'先读 the sisters were said to be …，译成“据说姐妹俩……”，保留转述语气。when 标出格温多琳继承遗产的时间。括号里的 follow 省去了同样的动作，玛格丽特在两年后也继承了遗产。',
'2111-4':'gave 后面先是接受者 them，再是得到的东西 a deep sense of social responsibility。中文先交代成长背景与责任感，再换成姐妹作主语，说明她们决定怎样使用遗产。',
'2111-5':'主句的主语是 education，such pursuits 回指前面说的收藏艺术品。句首 While 让步，否定的是家族传统，不能把 no 移到姐妹接受的教育上。',
'2111-6':'前半以 school 作主语，rather than 比较两种教育侧重。and 后主语换成姐妹，Jane Blaker 补充家庭女教师的姓名。visiting 和 making 并列说明外出时的活动，中文可将这两个动作依次展开。',
'2111-8':'先读 took advice，再按 from 寻找提供建议的人。括号只解释 Blaker 和 Jane 的关系。末尾 who 紧接 Thompson，also 表示他和 Blaker 的职业相同。',
'2111-12':'while 先承认相对富裕，再拿姐妹的收入和同时期美国收藏家的财富比。nothing compared to 是相形见绌，不能按字面译成没有收入。',
'2111-13':'主语是 works，were 与后面的 beyond 相连。if not A, then B 在这里退一步说，即便没有贵到买不起，也贵过了她们愿意出的价。能力和意愿必须分开。',
'2111-16':'两个 we know 带两个宾语从句。前者说 Blaker 参与了决定，后者以 would have seen 推想姐妹的经历。不要根据一处参与就替作者补写决策经过。',
'2111-18':'先读时间、人物和 amassed the bulk，确定主要藏品是在这段时间内取得的。逐项恢复省略的 works，最后一个 including 说的是雷诺阿作品中的一幅。',
'2111-20':'从 response 连到 was to finance，先说她们出资做了什么，再读 as 与 with 分别说明的动机。with the hope of 表达愿望，不能译成艺术家群体已经建立。',
'2111-21':'在志愿服务这层意思上逐项加地点。canteen 是场所，for troops 说明服务对象，Troyes 是城市。分号后省去重复的动作，应把两个年份分别配给两个人。',
'2111-22':'先回看 It 指代的工作。which 补充这项工作带来的后果，would have 在这里是从过去看将来，have 的宾语是 effect。',
'2111-25':'先说画运到哪里，再把 where 译成“在那里”。the first 的范围要读到句末，限定的是塞尚作品在英国公共美术馆的展出，不能据此推断观众的反响。',
'2111-28':'第一组否定落在 feel obliged 上，表示不觉得有义务迎合流行趣味。第二组继续使用 they。把 were free to 译成能够自由地做选择。',
'2111-30':'felt 连接主语与感受。buying 表明是什么事让她不安，when faced with 省去与前面相同的人，created by 则转去修饰贫困与动荡。译时可先交代处境，再写感受变化。',
'2111-31':'把 focused on 当成整体来理解。on 后面一项是社会事业，另一项是对住宅的改造。into 后说明改造用途，不能把文化节译成第三项独立的公益事业。',
'2111-34':'at a time when 界定当时的环境，such art 回指印象派画作。主句说少数人在收藏，后面给出当时个人和机构的普遍态度，alike 把两类人并在一起。',
'2111-35':'先连读 collection 和 contains。donated 不承担主句时态，补充说明捐赠情况。respectively 要按上文顺序分配年份。leading 直接说明画家的地位。',
'2111-36':'先说姐妹留下的遗产，再读句首 In collecting，补出这一结果是在做什么的过程中产生的。that they loved 修饰 paintings，beyond 把受益范围延伸到威尔士以外。',
'1013-1':'why 问原因，are 提到主语之前。还原后 so few companies 是主语，truly innovative 是表语，few 强调数量少。',
'1313-13':'Consider 是祈使语气，省略的主语是 you。先说明对象是哪一个，再用两个同位成分把名称和身份补齐。paintings 是动作的承受者。',
'1411-37':'Let’s 等于 let us，发出共同采取行动的邀请。not 否定 lose sight of。读到 contributions 时，补回 it makes 后省略的宾语位置。',
'1722-24':'这是一句简短的口语评价。a little bit 限制 strong 的程度。谁或什么有点过头要从上文确定，不能把补出的主语当成原文写明的信息。',
'423-1':'先还原成 Play does help develop …，再辨认前置助动词提出的一般疑问。play 在这里指玩耍，brains 是 develop 所带的宾语。',
'423-2':'Bryant Furlow 是完整人名，investigates 是第三人称单数谓语。题头说明调查者，调查的具体问题在上一句。',
'511-1':'先读 there had been concern，过去完成时把担忧放在词典出版之前。For the century 表示持续时间，before 从句给它划出终点。译文按试卷保留 1775，史实初版为 1755。'}
def context(key,parts,r,g):
 if key in special:return special[key]
 if g:return g.get('analysis')or g['main']
 if key in headings:return mainline(key,parts,r)
 details=rels(key,parts);m=mainline(key,parts,r)
 return m+' '+(''.join(details[:2]) if details else(phrase(parts,r) if '再按本句语境' not in m else''))
def crole(label):
 if '主语'in label:return blue,sky
 if '谓语'in label or '系动词' in label or '使役' in label:return gold,rose
 if '宾语'in label or '表语'in label or '宾补'in label:return teal,lite
 if any(x in label for x in ['从句','定语','分词']):return plum,'#F5EFF5'
 return sub,'#F1F4F7'
def boxplan(parts,sc,W):
 gap=6*sc;mx=365*sc;size=16*sc;ls=10.9*sc;roww=0;rows=[];line=[]
 for label,t,u,v in parts:
  w=max(62*sc,min(mx,wid(fix(t),face(fix(t),'E'))*size+21*sc),wid(label,'B')*ls+18*sc)
  if roww+w>W and line:rows.append(line);line=[];roww=0
  lines=layout(t,w-16*sc,size,'E')
  h=(32+len(lines)*19.4)*sc
  line.append((label,t,w,h,lines));roww+=w+gap
 if line:rows.append(line)
 return rows,sum(max(e[3] for e in ln)+gap for ln in rows)
def boxpaint(c,parts,sc,x,y,W):
 lines,ht1=boxplan(parts,sc,W);X=x
 for ln in lines:
  H=max(e[3]for e in ln);x=X
  for lab,t,w,h,l in ln:
   clr,bg=crole(lab)
   rect(c,x,y,w,H,bg,3);rect(c,x,y,w,1.6*sc,clr)
   single(c,x+8*sc,y+5*sc,lab,10.9*sc,'B',clr,w-14*sc)
   textlines(c,x+8*sc,y+22*sc,l,16*sc,ink,19.4*sc)
   x+=w+6*sc
  y+=H+6*sc
 return y
def scen(g):
 s=g['s'].lower()
 for pat,t in [
 ('student|teach|class|pupil|school|exam|learn|tutor|librar|course|parent|university|education','教育类论述，交代对象、学习条件与结果'),
 ('train|bus |traffic|city|road|rail|commut|town|urban|station|journey|transport|housing|rent','城市生活，说明现实条件与具体影响'),
 ('data|survey|percent|in 20|in 19|rose|fell|number|compared|figure|respondent|chart|projected|increase|twice','数据与研究，区分观察到的情况和推测'),
 ('plant|forest|tree|energy|pollution|water|environment|climate|waste|recycling','环境议题，说明变化的条件或作用'),
 ('report|research|study|sample|experiment|findings|evidence|researcher|scientist','研究类论述，交代资料来源与结论范围'),
 ('work|staff|job|employ|manag|company|office|wage|firm','工作场景，说明不同群体的选择及影响')]:
  if re.search(pat,s):return '写作迁移   /   '+t
 return '写作迁移   /   在论述段中补充具体的背景或限定'
def follow(d,r,parts,key,g,used):
 p=pickpat(key,parts,used);used.add(p)
 pat,model,topic,how,ex,zh=patterns[p]
 if g and 'analysis'in g:
  model=g['pattern'];topic=g['task'];how=g['usage'];ex=g['example'];zh=g['example_zh']
 if key=='2111-29':
  model='have + 宾语 + 过去分词';topic='Task 2 · 说明委托专业人员完成某项工作';how='原句 had paintings sent 里，姐妹安排别人把画送来。写作时让受动作影响的对象紧跟 have，其后用过去分词。比较 had the volunteers send the paintings。这里志愿者是执行者，所以后接动词原形 send。'
  ex='The school had its drinking water tested before reopening.';zh='学校在重新开放前请人检测了饮用水。'
 if key=='1722-24':model='a little + 形容词';topic='Task 2 · 温和地评价论证强度';how='口语回答可以省略主语和谓语。正式议论文宜补出评价对象和系动词，并明确为什么要弱化语气。';ex='The conclusion seems a little strong given the small sample.';zh='考虑到样本量很小，这个结论似乎有些过强。'
 if key in ('141-32','141-33','1313-13'):
  model='Consider + 名词短语';topic='Task 2 · 举例说明抽象观点';how='祈使句中通常省略主语 you。正式作文也可以把例子本身放在首位，避免反复要求读者设想。';ex='Consider the case of a rural school with only one science teacher.';zh='以一所只有一名科学教师的乡村学校为例。'
 if key=='1411-37':
  model='We should not lose sight of + 名词或从句';topic='Task 2 · 在讨论代价后提醒读者留意收益';how='原文用 Let’s 提醒读者一起考虑。正式论述可以用 we should not，后接动词原形。用 of 引出先前可能被忽视的另一面。'
  ex='In discussing the cost of public libraries, we should not lose sight of their value to children without internet access.';zh='讨论公共图书馆的成本时，我们不应忽略它们对无法上网的孩子的价值。'
 if key=='2143-18':
  model='Doing A and doing B + 复数谓语';topic='Task 2 · 说明两项独立工作共同占用的资源';how='先把两个动作分别写成名词性短语，再用 and 并列。原句的 took 看不出单复数，换成一般现在时后，两项独立工作共同作主语，写 require。'
  ex='Designing lessons and assessing written work both require uninterrupted time.';zh='设计课程和批改书面作业都需要不受打扰的时间。'
 if key=='511-2':
  model='There is no A and no B.';topic='Task 2 · 区分政策实施中的两项缺口';how='第一项指出缺少统一规定，第二项提出人们尚未达成共识的具体问题。重复 no 让否定分别落在两项上。用 agreement on 引出争议内容。'
  ex='There is no national standard for class size and no agreement on how to fund smaller classes.';zh='目前既没有全国统一的班额标准，也没有就如何为小班教学筹资达成共识。'
 if key=='1613-30':
  model='It is A, not B, that …';topic='Task 2 · 辨别现象背后真正的原因';how='先确认 A 能解释结果，再用 not B 排除另一种解释。若没有排除 B 的证据，应保留推测语气。例句两项都用单数，避免谓语单复数引起误读。'
  ex='It is the lack of a reliable bus service, not the distance itself, that makes the journey difficult.';zh='使这段行程变得困难的是公交服务不可靠，而非距离本身。'
 if g and 'main'in g:
  x=[note(g['core'],'读法   /   先把原句压缩成能读通的主干，以下为教学改写',blue,sky)]
  for i,(w,e)in enumerate(g['branches']):x+=[steps(str(i+1).zfill(2)+'    '+w,e,blue)]
  x+=[note(g['trap'],'翻译时别漏掉',gold,rose),EN(g['s'],scen(g)),para(g['z'],sz=12.8)]
  x+=[small('先分别圈出上面例句的主干和附加说明。把原文与例句的主语互换后，检查谓语形式和修饰对象是否还合适。')]
  return x,p
 note0=''
 if not g and key not in ('2143-18','511-2','1613-30','1411-37','1722-24','1313-13') and p not in ('title','basic') and not pat.startswith('#'):
  z=re.search(r'\b'+pat+r'\b',r['en'],re.I)
  if z:
   a=r['en'][max(0,z.start()-28):z.start()];v=r['en'][z.end():z.end()+44]
   if z.start()>28:a='…'+a.partition(' ')[2]
   if z.end()+44<len(r['en']):v=v.rpartition(' ')[0]+'…'
   note0='原句观察   '+a+z[0]+v
 x=[note(model,'适用场景   /   '+topic,plum,'#F5EFF5')]
 if note0:x.append(small(note0))
 x+=[steps('怎么写   /   替换内容，保留逻辑',how,plum),EN(ex,'迁移示范   /   例句及数据仅用于练习',lite),para(zh,sz=13.3)]
 if g and 'subject'in g and key!='1312-5':x+=[small('回看原句   /   对照「'+g['subject']+'」与「'+g['verb']+'」，检查插入内容和从句是否影响这组主谓的对应。')]
 x+=[steps('动笔试一遍','保留“'+model+'”中的结构关系，换一个讨论对象造句。再把你写的句子译回中文，看看比较范围、时间、可能性和动作发出者有没有发生变化。',blue)]
 return x,p
def syntaxpage(b,d,r,parts,key,g):
 n=r['n'];w=b.body;t=b.color
 summary=context(key,parts,r,g)
 before=[block(r['en'],17.7,'E',ink,after=12,leading=1.27)]
 after=[block(r['zh'],14.1,'R',dark,None,'整句译文',teal,11,leading=1.47),block(summary.replace('；','。'),12.9,'R',sub,None,'回读与翻译   /   '+(g.get('heading')or g.get('title')if g else '先接主干，再放回限定'),plum,9,leading=1.48)]
 if key in headings:after[-1]['label']='题名、署名或提要   /   保留原貌'
 if key in ['141-32','141-33']:after[-1]['s']='祈使句省略听话人 you，直接从动词读起。'+after[-1]['s']
 if key=='511-1':after[-1]['s']=special[key]
 for sc in [1.06,1.03,1,.96,.93,.90,.87,.84,.81,.78,.75]:
  if ht(before+after,w,sc)+boxplan(parts,sc,w)[1]+8<459:break
 else:sc=None
 more=[]
 if not sc:
  more=after[1:];after=after[:1]
  for sc in [.93,.9,.85,.80,.75,.70,.67]:
   if ht(before+after,w,sc)+boxplan(parts,sc,w)[1]+8<459:break
  else:raise ValueError((key,len(parts),len(r['en'])))
 b.start('第 '+str(r['p'])+' 段   /   句 '+number(n)+'   ·   顺着原文拆结构',ID(n),'按原句从左向右读')
 y=content(b.c,34,99,w,before,sc)
 y=boxpaint(b.c,parts,sc,34,y,w)
 y=content(b.c,34,y+8,w,after,sc);b.minsc=min(sc,b.minsc);assert y<559,(key,y)
 return more
def print03(d,out):
 b=Book(d,3,out);used=set();records=[]
 pr=[(p,rs,sent(d,rs))for p,rs in d['paras'].items()]
 intro='先读原句，再按从左到右、从上到下的顺序看色块。蓝色标主语，橙色标谓语或系动词，绿色标宾语和表语等，紫色多为从句和修饰。紧接着的一页讲写法。单句段只取原有一句，署名和标题按其实际功能处理。'
 navigation(b,'逐段拆句 · 选句目录',intro,[(prefix(p)+((' · '+rs[0]['tag'])if rs[0]['tag']else ''),'全篇句序   '+ '、'.join(str(r['n'])for r in ss)+'     /     '+snippet(ss[0]['en'],50),ID(ss[0]['n']))for p,rs,ss in pr])
 for p,rs,ss in pr:
  for r in ss:
   key=ids(d['k'],r['n']);g=d['gram'].get(r['n']);parts=subparts(key,g)
   more=syntaxpage(b,d,r,parts,key,g)
   x,pat=follow(d,r,parts,key,g,used)
   h='第 '+str(p)+' 段   /   句 '+number(r['n'])+'   ·   '+('细读与仿写'if g and 'main'in g else '写作迁移')
   b.page(h,more+x,ID(r['n'])+'W','结构与应用')
   records.append([p,r['n'],len(parts),pat])
 return dict(**b.finish(),samples=records)
