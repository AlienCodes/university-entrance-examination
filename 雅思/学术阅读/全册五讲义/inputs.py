import json, re, collections, pathlib, itertools, hashlib, os, sys, random, functools
from pathlib import Path
def read(path):
 return json.loads(Path(path).read_text())
p51=Path('雅思/学术阅读/早期五册')
alltitles=read('titles.json')
ref=read('db.json')
data=read('db192.json')
gram=read('grammar.json')
parse=read('fullparse.json')
def squash(s):return re.sub(r'\s+',' ',str(s)).strip()
def clean(s):return re.sub(r'\s+',' ',str(s).replace('\u00ad','').replace('’',"'").replace('‘',"'").replace('“','"').replace('”','"').replace('–','-').replace('—','-').replace('…','...')).lower().strip()
def unique(seq):return list(dict.fromkeys(seq))
def near(s,h):return clean(s) in clean(h)
ng={}
for line in Path('可能性逐题.txt').read_text().strip().splitlines():
 k,r=line.split(' ',1);ng[k]=r.split('|')
for line in (p51/'判断双检.txt').read_text().strip().splitlines():
 k,*r=line.split('|');ng[k]=r
ng['143-31']=['作者在 Part A 是否把灭绝归为自然现象','作者也许会进一步把灭绝界定为自然发生的现象','作者也可能不认同这一概括','两种立场都能与文中的偶然性相容。人为活动同样可能有意外后果。另一部分的材料不能用来代替 Part A 的表态。']
ng['2121-12'][2]='这些动物的梦也可能完全不依赖听觉，声音并不重要'
ng['742-17'][2]='两类合计所占比例与九成明显不同'
ng['832-24'][2]='作者反对以保留全部人才为理由提出这一研究主张'
ng['713-35'][2]='教师明确表示并不偏爱暗示教学法'
ng['1633-30'][2]='即使作物有其他改良，仍可能无法培育出需水量更低的品种'
ng['632-23'][2]='作者认为不应由员工负责设计'
assert len(ng)==258
extra=dict(l.split(' ',1)for l in (p51/'复练细读.txt').read_text().splitlines()if l.strip())
names={'True / False / Not Given':'F','Summary Completion':'S','Yes / No / Not Given':'Y','Matching Information':'I','One Choice':'C','Note Completion':'N','Matching Features':'K','Matching Headings':'H','Sentence Completion':'B','Matching Sentence Endings':'E','Table Completion':'T','Diagram Labeling':'D','Two Choices':'M','Short Answers':'Q','Flow Chart Completion':'L','Multiple Choices':'M'}
types=dict(F='事实判断',Y='立场与陈述判断',S='摘要填空',I='段落信息匹配',C='单项选择',N='笔记填空',K='特征配对',H='段落标题',B='句子填空',E='匹配句尾',T='表格填空',D='图示定位',M='多项选择',Q='简答题',L='流程填空',P='人物与观点')
index={s.split()[0]:[re.fullmatch(r'(\d+)([A-Z])(.+)',r).groups()for r in s.split()[1:]]for s in (p51/'题型索引.txt').read_text().splitlines()if s.strip()}
patch={}
for n,st in enumerate(['______ to direct the tunnelling','water runs into a ______ used by local people','vertical shafts to remove earth and for ______','______ made of wood or stone','______ attached to the plumb line','handholds and footholds used for ______'],1):
 patch['1641-'+str(n)]=st
patch['2121-3']='still have ______ their brain awake when they sleep'
patch['1943-36']='Some anthropologists are mistaken about the point when the number of societies such as the !Kung began to decline.'
newlogic={'1641-1':'两条引线指向山坡上的一列竖直标记。沿 to direct 找表示目的的 to ensure，再往前读 placing 的宾语。标记沿直线排列，作用是让隧道按预定路线延伸。这里要写复数 posts。','1641-2':'从 water runs into 确定要找水流的去处。第 6 句先写水沿山坡向下，再用 towards a canal 说明去向。后面的 which supplied water 又核对了当地人用水这一条件。','1641-3':'同一竖井有两个作用。图中已经给出 remove earth，故从 which also provided 后取第二项用途。介词 for 也要求这里用名词 ventilation。','1641-4':'箭头指向井口覆盖物，wood or stone 说的是制作材料。原文将材料变成 wooden or stone 放在名词前，取中心词 lid，不能填图上已经给出的 rod。','1641-5':'沿线向下看到末端的小重物。原文的 at the end of it 中 it 回指 plumb line。题目问与线相连的东西，所需名词是 weight，与顶端的横杆分开。','1641-6':'箭头指向手攀脚踏处。used for 要求填用途，回到 help those 后寻找人借此完成的动作。直接抄 climbing，保留 -ing，不能再带 in and out。','2121-3':'把 not … entire 和 but only half 连起来读。睡眠时一半脑部休息，剩下的一半保持清醒。用整体减去休息的一半，仍是一半。空格限填一个词，故填 half。题源转写在 awake 前多出一个 their，本页已校读。'}
notes={'111-9':('原卷 PDF 第 27 页右栏','Lundstrom’s safety matches were safe because the red phosphorus was non-toxic','伦德斯特伦的安全火柴之所以安全，是因为红磷无毒。'),'111-11':('原卷 PDF 第 27 页左栏','Charles Sauria produced the first “strike-anywhere” match','夏尔·索里亚制出了首款可以在任意表面擦燃的火柴。'),'111-12':('原卷 PDF 第 27 页左栏','Congreves','产品名。把这一名称与前一句提到的沃克联系起来。'),'111-14':('原卷 PDF 第 27 页左栏','Ethereal Match, a sealed glass tube','乙醚火柴，一根密封的玻璃管。'),'111-15':('原卷 PDF 第 27 页左栏','Congreves','产品名。与前文 Congreve 的姓名相照应。'),'311-8':('原卷 PDF 第 19 页末至第 20 页，D 段','The Chinese','原卷作历史归属时所用的主语，即中国人。此处沿用历史节选范围。')}
def getans(g):
 return g['answer'].lstrip('*')
def words(text):
 return re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*|\d+(?:[.,]\d+)*",text.lower())
stop=set('the a of to an or in about on which be it this has he will have as for its into that what from are at is there their do they these and had by not some who would we were she been was many two his when can more other than with being so such could like first people under one other most both some'.split())
def keywords(text):
 return [w for w in words(text)if w not in stop and len(w)>=3]
def refname(d,n):
 r=d['rows'][n-1];p=r['p'];l=r.get('tag','') or ''
 return ('第 '+str(p)+' 段'+(' · '+l+' 段' if l else ''))+'　/　全篇第 '+str(n)+' 句'
def ids(k,n):return k+'-'+str(n)
def ggroup(d):
 return [(key,list(items)) for key,items in itertools.groupby(d['q'],lambda q:(q['typ'],q['limit']))]
docs={}
for k,(d,qs,_)in ref.items():
 pid=d['pid']; rs=d['rows']
 for i,u in enumerate(rs):
  u['tag']=(d['labels'][u['p']-1] or '') if d['labels']else ''
  assert u['n']==i+1
 qq=[]
 for u in qs:
  n=u['i'];code=ids(k,n);_,c,l=next(b for b in index[k] if int(b[0])>=n)
  a=d['answers'][str(n)]
  qq.append(dict(**u,code=code,nums=[n],typ=c,limit=l,answer=a.lstrip('*'),multi=a.startswith('*'),opts={},chosen='',quote='',guide=u['mean'],hint=u['infer'],src='early'))
 docs[k]=dict(k=k,pid=pid,title='-'.join(k)+' '+d['title_zh'],rows=rs,q=qq,gram={t['n']:t for t in gram[k]},en=d['title'],ref='试卷 PDF 答案页 '+str(d['key_page']))
for pid,d in data.items():
 k=re.sub('[CTP]','',pid);qs=[];rows=d['sentences'];a=d['guide'];info=dict(title=alltitles[pid])
 for u in d['questions']:
  n=u['numbers'][0];code=ids(k,n);g=a['questions'][str(n)];c=names[u['kind']];ev=unique(g['evidence']+u['evidence']);qtext=patch.get(code,u['question'])
  options=u.get('options')or u.get('word_bank')or {}
  assert isinstance(options,dict)
  chosen=u.get('chosen_text')or ' / '.join(str(options[a]) for a in u['answer'].split('、')if a in options)
  if not isinstance(chosen,str):chosen=' / '.join(chosen)
  limit=u.get('word_limit','')or ('填选项字母' if c in 'SNBT'and options else '')
  qs.append(dict(i=n,code=code,nums=u['numbers'],typ=c,limit=limit,answer=u['answer'],multi=len(u['numbers'])>1,opts=options,chosen=chosen,quote=g.get('quote',''),guide=newlogic.get(code,g['logic']),hint=g.get('check',''),cue=g.get('focus',''),stem=squash(qtext),refs=ev,src='late',test='',why='',kind=types[c],traps=g.get('distractors',[]),context=u.get('context','')))
 docs[k]=dict(k=k,pid=pid,title=d['display_title'],rows=rows,q=qs,gram={v['sentence']:v for v in a['grammar']},en=info['title'],ref='原卷答案第 '+str(d['paper_check']['pdf_answer_page'])+' 页'if 'paper_check'in d else '题号按本套试卷排列')
for k,d in docs.items():
 d['paras']={n:list(g)for n,g in itertools.groupby(d['rows'],lambda r:r['p'])}
 assert sum(map(len,d['paras'].values()))==len(d['rows']),k
 for q in d['q']:
  q['stem']=squash(q['stem']);q['nums_label']='–'.join(map(str,unique([q['nums'][0],q['nums'][-1]])))
  if q['answer']=='NOT GIVEN':assert q['code']in ng,q['code']
  if q['typ']in 'FY':assert q['answer']in ('TRUE','FALSE','YES','NO','NOT GIVEN'),q
  q['refs']=unique(q['refs']+[int(x)for x in re.findall(r'第\s*(\d+)\s*句',q['guide']+' '+q['hint']) if 1<=int(x)<=len(d['rows'])])
  assert q['refs'] and 1<=min(q['refs'])<=max(q['refs'])<=len(d['rows'])
  q['key']=ids(k,q['i'])
 assert len(d['q'])>0
assert len(docs)==252 and sum(len(q['nums']) for d in docs.values()for q in d['q'])==3354
if __name__=='__main__':
 print(len(docs),sum(len(d['paras'])for d in docs.values()),sum(len(d['rows'])for d in docs.values()))
 print(collections.Counter(q['typ']for d in docs.values()for q in d['q']))
 print('longest',max(len(v['en'])for d in docs.values()for v in d['rows']))
 print('answers',[(q['key'],q['answer']) for d in docs.values() for q in d['q'] if q['typ']=='F'and q['answer']in('YES','NO') or q['typ']=='Y' and q['answer']in('TRUE','FALSE')][:5])
corrections={}
for ln in Path('逐题校订.txt').read_text().splitlines():
 key,s,y=ln.split('|');corrections[key]=([int(x)for x in s.split(',')],y)
for k,d in docs.items():
 label=''
 explicit={'2012':'-ABCCDEFG','2032':'-ABCDDEF','2022':'-ABCDEF','2042':'ABCDEF','2043':'-ABCDEFG'}.get(k)
 if explicit:assert len(explicit)==len(d['paras'])
 for p,rr in d['paras'].items():
  if explicit:label=explicit[p-1].strip('-')
  else:label=rr[0]['tag']or label
  for r in rr:r['tag']=label
 for q in d['q']:
  key=q['key']
  if key in corrections:q['refs'],q['guide']=corrections[key]
  if q['src']=='late' and q['typ']=='I' and not any(d['rows'][n-1]['tag']==q['answer']for n in q['refs']):print('letter',key,q['answer'],[d['rows'][n-1]['tag']for n in q['refs']])
  if key=='511-4':q['answer']='clerks / copying clerks'
  if key=='2121-3':q['stem']='still have ______ their brain awake when they sleep'
  if key=='1943-36':q['guide']='题干把“数量何时开始下降”和“学者是否把这一时点说错了”放在一起。原文交代一种关于社会转变的解释，既没有给出可供纠正的准确起点，也没有将学者的说法判为错误。只有在两种时间记录之间建立了可核实的冲突，才能说有些学者弄错了日期。'
  if key=='1541-7':q['answer']='leaves / bark（两空都要填）'
  if key=='1641-13':q['guide']='按 protect 找威胁对象。threatening 的宾语是港口，后面的城市名只交代它属于哪里。题目要的是城市的哪一部分，答 harbour。所附英文底本使用美式拼写 harbor，两种拼法指同一事物。'
for key,yes,no in [
 ('522-19','大多数喜剧演员从自身境遇取材','只有少数喜剧演员这样取材'),
 ('431-10','至少一个家庭可能需要该机构的经济援助','相关家庭都不可能需要该机构的经济援助'),
 ('442-15','考古工作必须具备翻译古代语言文献的能力','不具备这种翻译能力也可以借助专家译文工作'),
 ('323-29','作者认为更清晰地界定军人职责是个好主意','作者明确反对进一步细化军人职责'),
 ('331-4','这项纺织品收藏的规模超过世界各地其他机构的同类收藏','至少有一家机构的同类收藏规模更大'),
 ('123-37','经营者有意设法欺骗游客','经营者没有欺骗的意图，游客仍可能轻信'),
 ('143-31','作者在 A 部分明确认可灭绝属于自然现象','作者在 A 部分明确反对把灭绝归为自然现象'),
 ('1021-12','英国人过去有在家酿啤酒的习惯','英国人过去不在家酿啤酒'),
 ('1211-1','它的树皮比其他所有现存树种的都厚','有其他树种的树皮比它还厚'),
 ('1311-9','超过一半的访客一开始按地点查找','一开始按地点查找的访客不超过一半'),
 ('1343-38','美国以外的政府受到的影响最大','美国政府受到的影响大于美国之外的所有政府'),
 ('1421-3','二人都对实验结果感到意外','二人都觉得结果完全在意料之中'),
 ('1542-14','它是群岛中最多山的岛屿','群岛中另一个岛屿比它更多山'),
 ('1631-2','需要熟练工匠才能完成','没有熟练工匠参与也能完成'),
 ('1633-30','有可能培育出需水量更低的作物','根本不可能培育出需水量更低的作物'),
 ('1731-10','后来的检验证明方案不可行','实践证明方案能够实行'),
 ('1833-40','这些合作活动能够改善学生的课堂学习表现','这些活动不能改善学生的课堂学习表现'),
 ('1842-25','作者认为媒体对这些证据的报道不公','作者认为媒体对这些证据的报道公正'),
 ('1921-13','当地至少有一人同情这些被捕者','当地无人同情这些被捕者'),
 ('1941-4','春季升温使某些种类的蝴蝶寿命缩短','没有任何种类的蝴蝶因春季升温而缩短寿命'),
 ('1943-39','消极特征在某些现代文化中比在其他文化中更明显','这些特征在各现代文化中表现得同样明显'),
 ('2013-37','手机对压力水平的影响幅度比其他电子媒体设备更大','其他电子媒体设备对压力水平的影响同样大或更大'),
 ('2121-12','听觉可能在某些动物的梦中起重要作用','听觉不可能在任何动物的梦中起重要作用'),
 ('2123-37','作者认定支持人工智能的人对布鲁克斯的批评有失公允','作者认定这些批评完全公允'),
 ('2143-34','柏拉图因皮球这个比喻受到批评','柏拉图没有因这个比喻受到批评'),
 ('631-8','作者认为电影呈现的外国形象有偏见','作者认为电影呈现的外国形象公允'),
 ('832-24','作者主张为保留所有人才而科学研究天赋与天才的本质','作者反对以保留所有人才为理由提出这项研究主张')]:
 ng[key][1:3]=[yes,no]
