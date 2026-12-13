from inputs import *
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
import fitz, io, math, unicodedata, time
for name,path in [('R','415.ttf'),('B','690.ttf'),('E','/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf'),('J','/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'),('U','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]:
 pm.registerFont(TTFont(name,path))
ink='#132F3E'; dark='#092D36'; sub='#405B68'; steel='#4D6A77';teal='#046963'; gold='#A14320';lite='#E9F6F2'; sky='#EFF4F8';rose='#FFF3E9';line='#CDDEDE';white='#FFFFFF';blue='#285586';plum='#713B68'
themes=[None,teal,blue,plum,gold,'#036359']
titles=['','视频同款精读','逐题推理与双语证据','长难句拆解与写作迁移','同义替换与错题复练','阅读解题方法与实战']
F=functools.lru_cache(maxsize=150000)
@F
def face(t,f):
 if all(ord(c) in pm.getFont(f).face.charWidths for c in t):return f
 for x in ['R','U']:
  if all(ord(c) in pm.getFont(x).face.charWidths for c in t):return x
 return f
@F
def wid(t,f):return pm.stringWidth(t,f,1.0)
def fix(s):
 return squash(s).translate(str.maketrans({'\u200b':'','\u200e':'','\u2028':' ','\u00ad':'','\ufeff':'','\u200c':'','\u2009':' ','\u202f':' ','\u3000':' ','\xa0':' ','\u2060':'','\ufb01':'fi','\ufb02':'fl','\u200d':'','\u2011':'-','\u2010':'-','\u200a':' '}))
tokre=re.compile(r"[a-zA-Z\u00c0-\u024f0-9]+(?:['’\-\.][a-zA-Z\u00c0-\u024f0-9]+)*|_+|[ ]+|.")
def layout(text,width,size,font):
 ts=tokre.findall(fix(text));pieces=[];ln=[];w=0
 def close():
  nonlocal ln,w
  while ln and ln[-1][0].isspace():ln.pop()
  if ln:pieces.append(ln)
  ln=[];w=0
 for t in ts:
  f=face(t,font);l=wid(t,f)*size
  if ln and l+w>width+.0001:
   prev=ln[-1][0]
   if t[0]in '，。；、：”？！,.?;:）)]】》”’%…' or prev in '“（「‘《【(':
    rem=ln.pop()
    while ln and ln[-1][0] in '“（「‘《【(':rem=(ln.pop()[0]+rem[0],rem[1],0)
    close();ln.append((rem[0],rem[1],wid(rem[0],rem[1])*size));w=ln[-1][-1]
   else:close()
  if t.isspace()and not ln:continue
  if l>width:
   for c in t:
    z=wid(c,f)*size
    if w+z>width:close()
    ln.append((c,f,z));w+=z
  else:ln.append((t,f,l));w+=l
 close()
 return pieces
def textlines(c,x,y,ls,size,color,lead=None):
 lead=lead or 1.51*size;c.setFillColor(HexColor(color))
 for ln in ls:
  px=x
  for f,items in itertools.groupby(ln,lambda a:a[1]):
   s=''.join(t[0]for t in items)
   c.setFont(f,size);c.drawString(px,c._pagesize[1]-y-size,s);px+=wid(s,f)*size
  y+=lead
 return y
def rect(c,x,y,w,h,clr,r=0):
 c.setFillColor(HexColor(clr))
 if r:c.roundRect(x,c._pagesize[1]-y-h,w,h,r,fill=1,stroke=0)
 else:c.rect(x,c._pagesize[1]-y-h,w,h,fill=1,stroke=0)
def draw(c,x,y,s,size=12,f='R',color=ink,width=505,lead=None):
 return textlines(c,x,y,layout(s,width,size,f),size,color,lead)
def single(c,x,y,s,size=12,f='R',color=ink,width=510):
 s=fix(s);f=face(s,f);chars=[(ch,face(ch,f),0)for ch in s];z=min(size,width/max(.01,sum(wid(ch,ff)for ch,ff,_ in chars)))
 assert z>=7.15,(s,z)
 textlines(c,x,y,[chars],z,color)
def link(c,loc,tag):
 x,y,w,h=loc;H=c._pagesize[1]
 c.linkRect('',str(tag),(x,H-y-h,x+w,H-y),relative=0,thickness=0)
def block(s,sz=13.2,font='R',color=ink,bg=None,label='',accent=teal,after=10,indent=0,leading=1.54,goto=None):
 return dict(s=s,sz=sz,font=font,color=color,bg=bg,label=label,accent=accent,after=after,indent=indent,leading=leading,goto=goto)
def head(s,c=teal):return block(s,13,'B',c,after=4)
def EN(s,label='',bg=None,a=teal):return block(s,16.3,'E',ink,bg,label,a,9,leading=1.30)
def para(s,**kv):return block(s,**kv)
def note(s,label='',a=teal,bg=lite):return block(s,12.7,'R',ink,bg,label,a,11)
def small(s):return block(s,11.6,'R',sub,after=7)
def steps(label,s,c=teal):return block(s,13.1,'R',ink,None,label,c,13)
def boxes(blocks,width,scale):
 l=[]
 for d in blocks:
  gap=11*scale if d['bg'] else 0;sz=d['sz']*scale
  t=width-2*gap-d['indent'];ls=layout(d['s'],t,sz,d['font']);lab=layout(d['label'],t,11.4*scale,'B') if d['label'] else []
  h=gap*2+len(ls)*sz*d['leading']+(len(lab)*16.1+3 if lab else 0)*scale
  l.append((d,ls,lab,sz,h,gap))
 return l
def content(c,x,y,width,blocks,sc):
 for d,ls,lab,sz,h,gap in boxes(blocks,width,sc):
  if d['bg']:
   rect(c,x,y,width,h,d['bg'],4);rect(c,x,y+1,2.5,h-2,d['accent'])
  px=x+gap+d['indent'];py=y+gap
  if lab:py=textlines(c,px,py,lab,11.4*sc,d['accent'],16.1*sc)+3*sc
  textlines(c,px,py,ls,sz,d['color'],sz*d['leading'])
  if d['goto']:link(c,(x,y,width,h),d['goto'])
  y+=h+d['after']*sc
 return y
def ht(bl,w,sc):
 return sum(h+d['after']*sc for d,ls,lab,sz,h,g in boxes(bl,w,sc))
def fit(bl,w,h,minsc=.81,maxsc=1.1):
 for sc in (maxsc,1.04,1,.965,.93,.90,.87,.84,.81,.78,.75,.72,.69,.66):
  if minsc-0.001<=sc<=maxsc and ht(bl,w,sc)<h:return sc
 return None
class Book:
 def __init__(self,d,t,out):
  self.t=t;self.d=d;self.color=themes[t];self.k=d['k'];self.title=titles[t];self.out=Path(out)/d['title'];self.out.mkdir(parents=True,exist_ok=True)
  self.w,self.h=(900,600) if t in (1,3) else (612,866)
  self.path=self.out/('%02d '%t+self.title+'.pdf')
  self.c=c=canvas.Canvas(str(self.path),pagesize=(self.w,self.h),pageCompression=1,invariant=1)
  c.setTitle(d['title']+' · '+self.title);c.setAuthor('剑桥雅思学术阅读 · 精读讲义')
  self.i=0;self.labels={};self.minsc=2;self.stats=[];self.m=34;self.body=self.w-68
 def start(self,title,tag=None,sec='',outline=True):
  c=self.c
  if self.i:c.showPage()
  self.i+=1;w,h=self.w,self.h;a=self.color;m=self.m
  if tag:
   assert tag not in self.labels,(self.k,tag)
   self.labels[tag]=self.i;c.bookmarkPage(tag)
   if outline:c.addOutlineEntry(fix(title),tag)
  rect(c,0,0,w,4,a);rect(c,m,20,24,20,a,3)
  single(c,m+5,22,f'0{self.t}',10.5,'B',white,20)
  single(c,m+32,21,'剑桥雅思  /  '+self.d['title'],11.3,'B',a,w-282)
  c.setFont('B',10.7);c.setFillColor(HexColor(sub));c.drawRightString(w-m,h-33,self.title)
  rect(c,m,49,self.body,.65,line)
  single(c,m,61,title,21.8,'B',dark,self.body-(130 if sec else 0))
  if sec:single(c,w-m-123,69,sec,10.3,'B',a,123)
  rect(c,m,h-38,self.body,.55,line)
  single(c,m,h-30,self.d['en'],9.4,'E',sub,self.body-175) if len(self.d['en'])<=82 else single(c,m,h-30,self.d['title'],9.3,'R',sub,self.body-175)
  if self.i>1 and 'index'in self.labels:
   single(c,w-192,h-29,'返回目录',9.2,'B',a,52);link(c,(w-200,h-34,64,25),'index')
  single(c,w-112,h-29,'CAM  '+str(self.d['k'][:-2]),9,'B',steel,50)
  single(c,w-54,h-30,str(self.i).zfill(2),10.2,'B',ink,26)
 def page(self,title,bl,tag=None,sec='',maxsc=1.09):
  w=self.body;limit=self.h-141
  while bl:
   sc=fit(bl,w,limit,.815,maxsc)
   if sc:
    chunk=bl;bl=[]
   else:
    cut=len(bl)-1
    while cut>1 and ht(bl[:cut],w,.88)>limit:cut-=1
    if cut>=1 and cut<len(bl) and bl[cut-1]['font']=='B' and cut>1:cut-=1
    if len(bl)-cut==1 and cut>2 and ht(bl[cut-1:],w,.85)<limit:cut-=1
    chunk,bl=bl[:cut],bl[cut:]
    sc=fit(chunk,w,limit,.715,maxsc)
   assert sc and chunk,(self.k,title,[(q['s'][:22],len(q['s']))for q in chunk])
   self.start(title,tag,sec);tag=None
   y=content(self.c,34,99,w,chunk,sc);assert y<self.h-41,(title,y)
   self.minsc=min(self.minsc,sc)
   if bl and not title.endswith('（续）'):title+='（续）'
 def finish(self):
  self.c.save();return dict(file=self.path.name,pages=self.i,links=self.labels,min_scale=self.minsc,bytes=self.path.stat().st_size,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest())
def navigation(b,title,lead,links,tail=''):
 if b.k=='511':lead+=' 本卷写作 1764 年签约、1775 年出版。史实为 1746 年签约、1755 年初版。解题按本卷文字核对。'
 c=b.c;W=b.body;N=len(links)
 cap=14 if b.h>700 else 9
 for n in range(0,N,cap):
  b.start(title if n==0 else title+'（续）','index' if not n else 'ix'+str(n),'点击条目直达正文')
  y=content(c,34,100,W,[note(lead,'本篇怎样读',b.color,sky)],1.0)
  ls=links[n:n+cap];dh=min(54,(b.h-y-(108 if tail else 55))/len(ls))
  for j,(label,text,tag)in enumerate(ls):
   if j%2==0:rect(c,34,y,W,dh-.5,'#F2F6F6',3)
   single(c,43,y+(dh-16)/2,label,11.7,'B',b.color,97)
   single(c,150,y+(dh-16)/2,text,12,'R',ink,W-151)
   single(c,b.w-65,y+(dh-14)/2,'GO',9.8,'B',b.color,25);link(c,(34,y,W,dh),tag);y+=dh
  if tail:draw(c,35,y+10,tail,10.5,'R',sub,W-2)
def qhead(q):return '第 '+q['nums_label']+' 题'
def hdr(q):return qhead(q)+'　'+types[q['typ']]
def mark(q):return 'Q'+str(q['i'])
def number(n):return str(n).zfill(2)
def prefix(n):return '第 '+str(n)+' 段'
def loc(d,n):return refname(d,n)
def snippet(s,limit=35):
 s=fix(s);return s if len(s)<=limit else s[:limit-1]+'…'
def ID(n):return f'S{n}'
def Qrow(d,r):return refname(d,r['n'])
def row(d,n):
 r=d['rows'][n-1];assert n==r['n'];return r
def vocab(r):
 return [(x,y) for x,y in r['v']if x and y and near(x,r['en'])]
def print01(d,out):
 b=Book(d,1,out);c=b.c
 navigation(b,'逐句精读 · 段落导航','句序与视频一致。读完英文先遮住译文，用自己的话复述，再对照右栏检查搭配。正文采用视频定稿，词组按句中含义理解。',[(prefix(p)+((' · '+rs[0]['tag'])if rs[0]['tag']else ''),'第 '+str(rs[0]['n'])+'–'+str(rs[-1]['n'])+' 句     '+snippet(rs[0]['en'],62),ID(rs[0]['n'])) for p,rs in d['paras'].items()])
 for r in d['rows']:
  n=r['n'];a=b.color;v=vocab(r)
  b.start('句 '+number(n)+'   /   '+prefix(r['p'])+('    '+r['tag'] if r.get('tag')else ''),ID(n),'ENGLISH    /    中文')
  w=526
  kw=[block(x,15.2,'J',a,after=3,leading=1.17) if j==0 else block(y,11.8,'R',sub,after=13,leading=1.38) for x,y in v for j in (0,1)]
  sc=fit(kw,240,398,.66,1.07)
  if sc is None:
   kw=[block(x+'   '+y,11.8,'R',sub,after=8,leading=1.38)for x,y in v];sc=fit(kw,240,398,.66,1.03)
  overflow=[]
  if sc is None:
   overflow=kw[12:];kw=kw[:12];sc=fit(kw,240,398,.66,1.02)
  assert sc,(d['k'],n,len(v))
  rect(c,596,104,270,442,sky,7);single(c,611,116,'文中表达   /   IN CONTEXT',11.5,'B',a);content(c,611,147,240,kw,sc)
  bl=[block('01   先读英文',11.5,'B',a,after=7),block(r['en'],20.4,'E',ink,after=19,leading=1.43),block('02   对照中文',11.5,'B',a,after=8),block(r['zh'],15.2,'R',sub,after=4,leading=1.67)]
  sc=fit(bl,w,427,.66,1.1)
  if sc is None:
   bl[1].update(sz=16.2,leading=1.23);bl[-1].update(sz=12.9,leading=1.39);sc=fit(bl,w,434,.66,1)
  assert sc,(d['k'],n)
  content(c,34,108,w,bl,sc);b.minsc=min(b.minsc,sc)
  if overflow:b.page('第 '+str(n)+' 句   /   文中表达（续）',overflow)
 return b.finish()
if __name__=='__main__':print(print01(docs['2111'],'test')['pages'])
