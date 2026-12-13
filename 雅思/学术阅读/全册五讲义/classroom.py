from inputs import *
# Each entry defines observable operations, a check and a transfer problem with a worked solution.
def material(lines):
 return {p[0]:p[1:] for p in (s.split('|')for s in lines.strip().splitlines())}
method=material("""F|把一句话拆成可核实的条件|圈出对象、动作与范围，再把题干写成一条完整事实。改一个量词，能改变整句话的真假。|找同一对象在同一时间的叙述。每个必要条件都成立才填 TRUE。若原文明说相反的事实，填 FALSE。其余情况要继续查有无信息缺口。|“并非所有”只要求有一个例外。“一个也没有”却要求所有成员都不满足。判断前先口头改写否定。|原文 Only six of the ten rooms have windows. 题干 All ten rooms have windows. 如果只说 Six rooms were inspected，判断有何不同？|第一种是 FALSE，有四间明确没有窗。第二种是 NOT GIVEN，只知道检查了六间，十间都有窗或至少一间无窗均未被排除。
Y|辨认谁在主张什么|看试卷要求核对作者观点还是文中信息。区分作者认可、转述他人、提出假设和暂未表态。|把引述者、评价词和作者的转折句放到一起。与所问立场一致用 YES，明确相反用 NO。缺少立场或关键条件则用 NOT GIVEN。|试把“有人说”删掉。若删后才像作者的结论，就必须找到作者进一步支持它的证据。|原文 Some managers favour the plan. I doubt that it would help. 题干 The writer is confident the plan would help. 如果只给第一句呢？|两句齐全应选 NO，作者表达了怀疑，与确信有效相冲突。只给第一句则为 NOT GIVEN，管理者支持计划时作者仍可以支持或反对。
H|判断整段在回答什么问题|先遮住标题，读首句和转折后的主张。把人名和具体数据换成类别词，用一个短语概括本段。|核对段中至少两个细节能否解释这个概括。若一项只贴合例子，另一项还覆盖原因、结果或转折，后者更完整。|删除最醒目的例子，看看剩下的句子是否还支持你选的标题。按卷面要求填写标题编号。|A town planted trees along busy roads. It also installed quieter surfaces to protect residents from noise. 选标题 A 种树的步骤，B 降低道路噪声的措施。|选 B。树和路面是两种并列措施，都为降低噪声服务。A 只抓第一项，原文也没写种树步骤。
I|从具体细节反查所在段|把题目要求标成例子、统计、比较、解释或建议。先找可能出现该信息的段，再查它是否真的完成了这个任务。|把题干换成一个问句，要求候选段能直接回答。谈到了同一主题，却没给所问信息的段落要排除。|检查填的是段落字母。段落可否重复以本组题面的说明为准，定位不必强求按段落顺序。|A 段 The town has a library. B 段 Membership doubled after evening opening began. 哪段给出调整开放时间后的量化结果？|B。evening opening 对应时间调整，doubled 给出变化幅度。A 只有设施名称，不能回答结果。
C|先回答问题，再核对选项|在题干动词旁标出所问是起因、目的、结果、态度还是主旨。先用自己的话回答，暂时不看选项。|逐项比对主语、方向和限制条件。一个选项有两项主张，即使第一项能在原文找到，第二项也不能越过证据。|给被排除的选项写一个短理由，如时间不符、张冠李戴、结果当原因或只讲了一个例子。|The library stayed open later to help shift workers. Visits then rose. 延时开放的直接目的是什么？A 增加客流。B 方便轮班员工。|选 B。to help 引出事先目的，then 后面是事后结果。A 提到的变化确实发生了，却答错了问题。
M|每个选择单独找证据|读清要选几项，把共用题干分别接到每个选项前。先独立判断，再核对选项数。|在题号旁记下每一项的依据。并列条件要逐一满足，不能把三个例子当作三个不同理由。|核对每个选项有没有被作者明确支持。按题面要求写字母，不把同一个意思重复填进两个空。|Reports cite poor lighting and high fares. They make no mention of delays. 选两项确实被报告列出的问题。A 票价，B 延误，C 照明。|A 和 C。high fares 对应票价过高，poor lighting 对应照明不足。报告未提 B，不能因为延误听起来合理就选它。
K|把对象和特征配成一对|先把备选对象列出来。读陈述时圈动作或特征，尤其留意是提出、采纳、反驳还是观察到。|定位对象后向前后各读一句，核清代词与转述边界。把人、地点或类别放回陈述，确认关系成立。|同一段可同时涉及多个对象。把候选对象互换再读，找出身份或动作不合的一处。|Lin suggested the change. Park tested it in May. Chen published the results. 谁实际检验方案？|Park。suggested 是提出，tested 是检验，published 是公布。同一项研究的三个动作分属三人。
P|把研究者和陈述对应起来|先把人名列成一栏，再用短语写出各人的实际动作。发起研究、转述意见、反驳结论要分开。|从人名沿 reporting verb 读到完整的引语或宾语从句，再核对后一句代词指向谁。|不要因为姓名离某句话最近就选他。可否重复使用同一人，按题面指示检查。|Lee reported Kim’s finding that light improved recall. Patel questioned it. 将“发现光照能提高回忆表现”归给谁？|Kim。Lee 报道研究，Patel 提出质疑。finding 的所有格 Kim’s 标明了发现属于谁。
E|让句首和句尾同时满足语法与原意|先判断所给半句缺谓语、宾语、补语还是后果。筛掉结构不通的结尾，再看句意。|在原文中把动作发出者和受影响者写清。把选中的尾句接回去，核对比较方向、原因与结果。|把两个都能接通的结尾分别翻译出来，检查哪一项需要额外添加事实。|A discount was introduced … 原文 The shop cut prices to clear old stock. 选 A to sell remaining goods 或 B because new stock had sold out。|A。clear old stock 指卖掉剩货，to 表示目的。B 虽能接通，但新货售罄的原因没有依据。
B|以完整句为单位填空|读到空格先不停，读完句尾。划出空前的介词、冠词或谓语，预测所缺词的词性和单复数。|在原文中找能同时接上左右两边的短语。题目已经提供的修饰词不要重复抄。|填回整句检查搭配和含义，再按题目核对取词来源和词数。|原文 Volunteers repaired several wooden benches. 填一词。Several wooden ______ were repaired. |benches。several 要求复数，wooden 已给出，故只填中心名词。主动态变被动态不改变被修理的对象。
S|先读摘要逻辑，再回填关键词|先读整段摘要，划出转折、并列和因果。用空格前后的实词确定原文讨论的对象。|找到原文中已被改写的部分，再辨认尚缺的概念。有词库时看候选词在句中的词性和语义。|检查应填原文词、词库词还是字母。把完整摘要连读，核对前后指代和单复数。|原文 Engineers reduced noise by fitting barriers. 填一词。The installation of ______ made the road quieter. |barriers。installation of 对应 fitting，quieter 对应 reduced noise，余下的是安装的东西。填 noise 会把结果错作设施。
N|用小标题和并列层次预测答案|把笔记的小标题补回这一行。先问该填时间、人、地点、原因、工具还是结果，再看并列项。|用已经给出的半边反查原句，划去已用的信息，空里填仍然缺少的同层概念。|若有 and，检查左右是否处于同一语法层级。最后看拼写、单复数与词数限制。|原文 The archive contains diaries and letters. 笔记中写 Collections: letters and ______。限填一个原文词。|diaries。题目把并列顺序反过来，letters 已出现，不能再填。保留复数拼写，正好一个词。
T|交叉核对表头和行名|先把行标题与列标题连成一句话。沿同一列看答案属于数量、类别还是性质。|到对应对象的原句查这一项数值或属性。留意单位是否已在表头、行名是否相同而年代不同。|横向核对是不是同一对象，纵向检查格式是否与同列一致。若要求字母，一定换回选项编号。|原文 East Park has 12 gates and 3 ponds. West Park has 5 gates. 行名 East Park，列名 ponds，应填哪个数字？|3。East Park 排除 5，ponds 排除 12。只有 3 同时落在指定的行和列。
D|沿图上的引线辨认对象|先看图题和方向，再沿引线找到端点。区分整体与部件、结构与功能、材料与名称。|寻找原文里与图示对象相邻的位置词、动作或作用。用图上已经给出的标签作第二次确认。|若要填词，按引线附近的语法和词数作答。若要选图号，读清坐标与图例。|原文 The lid covers a tank. A pipe leads out of the base. 假设引线落在水箱顶端的覆盖物上，应写 lid、tank 还是 pipe？|lid。covers 与顶端的覆盖关系对应。tank 是整体，pipe 位于底部，两者都不符合引线位置。
Q|先确定问句需要哪类信息|先用中文说出疑问词要的答案类型。where 指地点，what 结合后面的名词确定对象，how many 指数量。|找出句中给定动作，确认依据中的主语和宾语。问题若问原因，必须越过现象继续读。|保留必要的限定词，删去题面已有成分。按要求取原文词或数字，避免多写整句话。|原文 A second survey took place in June in Bristol. 问 Where was the second survey held? 限一词。|Bristol。held 对应 took place，Where 要地点。June 同在一句里，回答的是时间。
L|按箭头找每一步的输入与结果|从已知步骤出发，在原文中圈出先后顺序。把材料、动作和动作产生的结果分成三列。|看空格位于箭头哪一侧。前一步的结果常成为下一步的材料。核对被动句中接受动作的对象。|从填好的空格向前、向后各读一步。若先后颠倒，或物品变成了动作，就需要重查。|原文 Water passes through a filter before entering a tank. 流程图是 water → ______ → tank。填一个词。|filter。passes through 给出中间经过的部件，before 表明进入水箱在后。不能重复填已经给出的 tank。""")
assert set(types)==set(method)
def nudge(s):
 for pat,detail in [
 (r'百分|比例|分母|百分点|多少|倍数|数字|%|数字|\\d+ ?年','把数字和它衡量的对象放在一起读。再核对基数、年份和单位。相同的数字如果换了统计对象，原来的推断就不再有效。'),
 (r'回指|先行词|指代|代词|指的是|指什么|指谁','从代词向前找候选名词，先检查单复数，再把候选原样代回。替换后动作由谁完成、谁受影响，都要符合上下文。'),
 (r'时间|先后|之前|以后|以前|后来|何时|什么时候|日期|年代','把事件分两栏记下，左边写动作，右边写时间。换一种说法后，再查时间仍然修饰同一个动作吗？'),
 (r'因果|原因|目的|导致|因为|结果|为什么|为何','把材料写成“条件 → 发生了什么 → 结果”。分别标出已明说和需要推断的部分。若问题问动机，不能用后来发生的结果代替。'),
 (r'哪个词|哪一个词|词性|填入|填空|改写|原形|短语|搭配|介词|宾语|主语|单数|复数|几个词|补全|原词|只填','先不看答案，读空格前后的搭配。把候选表达放回句子，检查句子成分、词形和语义。改写时尤其要检查动词后面的介词。'),
 (r'文中哪|哪一段|哪两段|哪句|哪一句|哪个段|选哪|哪两句|哪一项','先把提问化成一句需要验证的陈述，再找能够直接回答它的词组。把相邻句与候选句对读，辨别谁提供背景、谁真正给出了答案。'),
 (r'一定|只有|全部|可能|所有|必然|完全|仅仅|总是|大多数|肯定|限定|唯一|并非','圈出决定范围或语气的词，再试着构造一个反例。改写若要求更强的结论，就要找证据排除这个反例。'),
 (r'比较|更|不同|相同|区别|两者|分别','写出两端各自指什么，再在中间标明比较的属性和方向。若两端谈的属性不同，先补齐信息，不能直接排序。'),
 (r'评价|作者|谁|赞成|反对|观点|研究者','先给句子标出说话人，再把“观察到的事”和“对此作出的评价”分两栏写。看问题要求哪一栏，并检查有没有换人。')]:
  if re.search(pat,s):return detail
 return '把原句与题目的表达并排读，先保留共同的信息，再把新增或替换的部分圈出来。将你的答案放回上下文，检查是否需要再加一条原文没有提供的前提。'
def prompt(q):
 s=q['stem'];c=q['typ']
 if c in 'FY':
  for pat,how in [(r'\b(?:all|every|any|never|only|entire|none|sole|always|completely|no one|each)\b','把范围词 {w} 圈起来。只要能找到一个反例，就可能改变整句结论。先看它限制谁，再判断例外是否确实存在。'),(r'\b(?:more|higher|lower|highest|most|less|greater|largest|than|best|first|easier|earlier|better|same)\b','圈出 {w}，写清要比较的双方和维度。只描述其中一方，不能直接推出双方的次序。'),(r'\b(?:because|since|due to|result|caused|cause|led to|effect|influence|affect|impact|encouraged)\b','先读 {w} 左右两部分，把条件、动作、结果分别写出。检测题干是否把相关写成因果，或把原因和后果对调。'),(r'\b(?:may|could|can|must|likely|always|should|possible|will|unlikely)\b','题干中的 {w} 决定语气。先看原文是在说可能发生、确实发生、应该发生，还是必然发生。'),(r'\b(?:during|currently|recently|until|before|after|now|initially|later|already|still|in the past|today)\b','给 {w} 画一条时间线。把原文中有日期的动作一一放上去，避免把当时的情况当成现在的判断。')]:
   m=re.search(pat,s,re.I)
   if m:return how.format(w=m[0])
  return method[c][1]
 if c in 'SNTBLQ':
  t=re.search(r'((?:\b[^\s]{1,22}\s+){0,4})(?:_{2,}|\.{3,})([^,，.]{0,31})',s)
  if t and t[1].strip():return '从「'+t[1].strip()+'」读到空格，再把空后的内容一起读完。'+method[c][1]
 return method[c][1]
def rules(q):
 c=q['typ']
 if c in 'FY':return 'TRUE / FALSE / NOT GIVEN' if c=='F' else 'YES / NO / NOT GIVEN'
 return q['limit'] or {'I':'填段落字母','P':'核对人名或字母','H':'填标题编号','M':'按题面选择多项','K':'核对类别或名称','C':'只选一项','E':'接回完整句子'}.get(c,'按题面作答')
def demonstrator(q):
 used=set(stop)
 a=keywords(q['stem']); ls=[w for w in a if len(w)>3 and w not in used]
 return '  ·  '.join(unique(ls)[:5])or types[q['typ']]
def guidefocus(q):
 t=q['code']
 if t in ng:return '要确认的是'+ng[t][0]+'。'
 if q['src']=='early':return q['cue']
 if q['chosen']:return q['chosen']
 return demonstrator(q)
def manual():
 return {
 '2111-1':'把 and 两边的行业排成两列。shipping 已由 transportation businesses 表达，再写 shipping 就只剩一个行业。mining 是第二个行业，正好符合一词限制。',
 '2111-2':'主句主语后接单数 was，空格前是 their。把 London school、参观画廊、做笔记放在一起，能概括这些活动、又能和 was designed 搭配的上位名词是 education。',
 '2111-3':'先把 the things they saw 和 collections there 相连，锁定参观时记录的内容。lengthy 对应 extensive。名词要跟 took 构成记笔记的搭配，因此保留 notes 的复数。',
 '2111-4':'按“什么能反映偏好”找 showed 的同义动词 reveal，向左找主语 journals。第 13 句解释买得少的原因，属于旁证。若填 paintings，就把被喜欢的对象误当成偏好的记录。',
 '2111-5':'画一个三栏表，分别填画家、购买时间、画面地点。Monet 和 October 1912 分别进入前两栏，题干问画的是哪里，故从 scenes of 后提取 Venice。',
 '2111-6':'先问“人在哪个场所服务”，再读 at a… 和 for troops。troops 对应 soldiers，Troyes 是城市，而 canteen 才是她们实际工作的场所，和 a 也能连读。',
 '2111-7':'将 didn’t make friends with artists 还原为“没有艺术家朋友”。题面把 artists 移入 who 从句，主句缺少的是关系名词 friends，any 后保留这个可数名词的复数。',
 '2111-8':'先做反向检验。若童年教育与用钱的方式毫无关系，就无法解释作者为何把责任感的形成和遗产用途并列相连。原句包含成长背景、责任感、公益用途三环，题干概括的是这条联系。',
 '2111-9':'把画家、购买者、交易地点各写一行。French 修饰 artist，只回答谁创作。后文去巴黎买画的记录涉及塞尚，不能替柯罗的交易补出地点。',
 '2111-10':'把题干改成 “Blaker was involved in the decision.” 再读一次，就与 had a hand in 对应。原题另用了 opposed，结合他支持当代法国艺术的身份与这次决定的上下文，方向正好相反。单独的“参与”不能一概译成“赞成”。',
 '2111-11':'先把第 25 句分成运输地点和展出记录两栏。Bath 回答“在哪儿”，first 回答“次序如何”。题干却问 very popular。想象英国首次展出而几乎无人来看，原句的每一个词仍然成立。',
 '2111-12':'核对情绪变化发生在谁身上。贫困和社会动荡来自战争，increasingly uncomfortable 指向继续买画时的态度转变。reconsider 要求重新考虑，无须证明当场停止收藏。',
 '2111-13':'把 when 前后的主语分开读。姐妹在收藏，个人和机构通常忽视这类作品。这是以普遍冷淡反衬少数人的选择。very few 保留例外，不能改写成 nobody。',
 '511-9':'现在比当时更出名意味着今天的名气更大。原文用 as famous … as 把两端定成相等。同一比较上“大于”和“等于”不可能同时成立。',
 '511-10':'把 planning 和 worked 放在两个区间。九年只标在 worked 下。若能查到“动笔前只考虑了一周”，才有排除 several years 的反证。',
 '511-13':'把 not all 翻成“至少一人未活到出版时”。已有两人去世这一事实就足够，无须逐一考证其余四人。',
 '312-18':'范围错位是本卷判分的依据。30% 的分母是癌症死亡人数。若把这一数据改写为全部死亡中的比例，就不再是在报告同一项统计。仅凭这句话也算不出后一项的真实值。',
 '422-22':'本卷按调查入选条件判 NO。原文按到访诊所界定样本，题干换成按针灸治疗入选。不要误记成“诊所疗法很多，所以能断定其中必有人没做针灸”。这一步并无个人治疗记录支持。',
 '531-11':'本卷据作者对全组表现的概述判分。平均排名不能在数学上推出多数人的得分分布。做别的题时，如果原文只有均值，仍需另核对人数。',
 '333-30':'按本卷，作者对攻击性只作可能性的说明，题干却把它当作必要原因。这属于语气和因果强度的改写。仅有 possibly 本身不能从形式逻辑上排除必要性。',
 '143-29':'书后按两地对照判 NO。已成功使用写的是美国，澳大利亚写的是目前的潜力。潜力一词本身不能证明从未使用，不能把这个判例当成所有时间题的规则。',
 '213-39':'答案按实验中的功能等效处理。similar size 表示尺寸相近，未提供逐颗弹珠直径相等的精密测量。这里的 same 要结合实验条件读。'}
manualproof=manual()
