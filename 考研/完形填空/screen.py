"""4K page typesetting. The current word gets a fixed-width slot before the reveal."""
from course import *
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import os,math
M=2
INK='#142f42';DIM='#536876';DARK='#102f40';PAGE='#fbf9f2';LINE='#c5cfc9';ACC='#b54429';GR='#006e63';SEA='#b9ebda';LEMON='#ffdb83'
@lru_cache(None)
def font(s,face='cn'):
    if face.startswith('cn'):
        return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if face=='cnb' else 'Regular')+'.ttc',int(M*s),index=2,layout_engine=ImageFont.Layout.BASIC)
    return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVu'+{'en':'Sans','enb':'Sans-Bold','text':'Serif','bold':'Serif-Bold','it':'Serif-Italic'}[face]+'.ttf',int(M*s),layout_engine=ImageFont.Layout.BASIC)
@lru_cache(40000)
def measure(st,size,face):return font(size,face).getlength(st)/M
def fit(st,w,s,face='cn',low=18):
    while measure(st,s,face)>w:s-=1
    assert s>=low,(s,st,w)
    return s
class Page:
    def __init__(self,t,i,paint=True):
        self.t,self.i,self.paint=t,i,paint
        if paint:
            self.im=Image.new('RGB',(1920*M,1080*M),PAGE);self.d=ImageDraw.Draw(self.im)
    def box(self,x,y,w,h,c,r=0):
        assert 0<=x<=x+w<=1920.1 and 0<=y<=y+h<=1080.1,(x,y,w,h)
        if self.paint:self.d.rounded_rectangle(tuple(round(n*M) for n in (x,y,x+w,y+h)),radius=r*M,fill=c)
    def put(self,x,y,st,s,c=INK,f='cn',maxw=None,align='l',low=18):
        if maxw:s=fit(st,maxw,s,f,low)
        w=measure(st,s,f)
        x-=w if align=='r' else w/2 if align=='m' else 0
        assert x>=0 and x+w<=1920.01 and 0<=y<=1080,(x,y,w,st)
        if self.paint:
            fontobj=font(s,f)
            asc,desc=fontobj.getmetrics()
            base=y*M+(.375 if f.startswith('cn') else .338)*s*M
            self.d.text((round(x*M),round(base)),st,font=fontobj,fill=c,anchor='ls')
    def head(self):
        self.box(72,48,9,37,ACC)
        self.put(99,65,'考研英语',33,INK,'cnb')
        self.put(264,65,'/  完形填空',30,DIM,'cn')
        self.put(478,65,self.t['paper'],30,GR,'cnb')
        self.put(1845,65,self.t['title'],30,INK,'cnb',795,'r')
        self.box(72,116,1776,2,LINE)
    def foot(self,label,cn,cue=None):
        self.box(0,820,1920,260,DARK)
        self.box(76,870,6,117,LEMON)
        self.put(110,899,label,32,LEMON,'cnb',175)
        self.put(110,959,'阅读线索' if self.i<0 else '回到原文' if cue else '先想一想' if self.i else '全文主线',24,'#b6cec9','cn')
        if cue:self.put(318,882,cue,39,SEA,'bold',1501,low=28)
        m=1495
        s=38 if cue else 44
        if measure(cn,s,'cn')<=m:self.put(318,957 if cue else 940,cn,s,'#fffef8')
        else:
            cuts=[j for j in range(3,len(cn)-2) if cn[j] not in '，。？、”！' and cn[j-1] not in '“']
            def cost(j):
                return max(j,len(cn)-j)+(0 if cn[j-1] in '。？！，”' else 6)
            j=min(cuts,key=cost)
            for l,st in enumerate((cn[:j],cn[j:])):self.put(318,(942 if cue else 908)+l*56,st,s,'#fffef8','cn',m)
        for m in range(20):
            self.box(75+m*89,1035,78,5,SEA if m<self.i-1 or self.i<0 else LEMON if m==self.i-1 else '#3d5863',2)
    def cover(self):
        self.head()
        self.put(79,220,'SECTION  I     /     USE OF ENGLISH',27,GR,'enb')
        self.put(80,363,self.t['title'],102,INK,'cnb',1660)
        self.box(84,489,100,7,ACC)
        self.put(81,611,'带着问题读原文',48,INK,'cnb')
        for j,x in enumerate(['看语境，自己选','找出判断依据','听回读，辨易混项']):
            xx=86+575*j
            self.put(xx,722,'0'+str(j+1),35,ACC,'enb');self.put(xx+81,721,x,36,DIM,'cn')
        self.foot('本篇问题',self.t['start'])
    def review(self):
        self.head()
        self.put(75,204,'全篇回看',46,INK,'cnb')
        self.put(1841,210,'暂停核对，回到原句再读一遍',28,DIM,'cn',670,'r')
        for j,q in enumerate(self.t['questions']):
            x=75+(j//5)*454;y=321+(j%5)*99
            self.put(x,y,f"{j+1:02d}",23,DIM,'en')
            self.put(x+58,y,q['key'],32,GR,'enb')
            self.put(x+108,y,q['word'],32,INK,'text',296,low=21)
            self.box(x,y+46,408,1,LINE)
        self.foot('梳理逻辑',self.t['end'])
    def body(self,q,phase):
        self.head()
        ans=phase=='answer';hint=phase!='ask'
        self.box(74,168,82,53,INK,8)
        self.put(115,194,'%02d'%self.i,32,'white','enb',70,'m')
        self.put(175,192,'/  20',25,DIM,'en')
        self.put(294,192,{'ask':'先读语境','hint':'寻找依据','answer':'代回原文'}[phase],34,GR if ans else ACC,'cnb')
        self.box(1230,165,2,588,LINE)
        self.put(1293,193,'答案与易混项' if ans else '选择最合适的一项',31,INK,'cnb')
        self.passage(q,phase)
        self.box(76,640,1089,2,LINE)
        self.put(78,704,'原文线索',25,GR,'cnb')
        if hint:self.put(225,705,q['clue'],33,GR,'it',931,low=22)
        else:self.put(227,705,'先看空格两侧，再联系上下文。',30,DIM,'cn')
        for n,(b,st) in enumerate(zip('ABCD',q['choice'])):
            y=308+n*103
            correct=b==q['key'] and ans;other=ans and b==q['foil']
            if correct:self.box(1276,y-45,568,89,'#d8eee3',10)
            self.box(1293,y-26,53,53,GR if correct else '#f5daca' if other else '#e5eae8',7)
            self.put(1319,y,b,27,'white' if correct else ACC if other else INK,'enb',49,'m')
            self.put(1370,y,st,37,GR if correct else INK,'bold' if correct else 'text',364 if other else 461,low=24)
            if other:self.put(1831,y,'易混',24,ACC,'cnb',78,'r')
        if ans:
            self.put(1294,707,'此处意为',25,GR,'cnb');self.put(1436,707,q['gloss'],33,INK,'cnb',394)
            self.foot('为什么选 '+q['key'],q['why'],q['cue'])
        else:self.foot('找线索' if hint else '先自测',q['hint'])
    def passage(self,q,phase):
        ans=phase=='answer'
        left,right=q['before'],q['after']
        # Preserve the sentence boundaries whenever possible.
        sents=re.split(r'(?<=[.!?])\s+',left+'§'+right)
        idx=next(i for i,s in enumerate(sents) if '§' in s)
        sent=sents[idx];pos=sent.index('§')
        if len(sent)<106 and idx>0 and len(sents[idx-1])+len(sent)<206:sent=sents[idx-1]+' '+sent
        elif len(sent)<90 and idx+1<len(sents) and len(sent+sents[idx+1])<206:sent+=' '+sents[idx+1]
        sent=re.sub(r'\{(\d+)\}',r'[\1]',sent)
        words=sent.split()
        middle=next(i for i,w in enumerate(words) if '§' in w)
        a,b=0,len(words)
        def layout(size):
            rows=[[]];space=measure(' ',size,'text');w=0
            for word in ((['…'] if a else [])+words[a:b]+(['…'] if b<len(words) else [])):
                hit='§' in word
                if hit:
                    inner=max(110,measure(q['word'],size,'bold')+17)
                    w0=inner+measure(word.replace('§',''),size,'text')
                else:inner=0;w0=measure(word,size,'text')
                assert w0<1089
                if w+w0>1085:rows.append([]);w=0
                rows[-1].append((word,w,w0,inner));w+=w0+space
            return rows
        while True:
            for size in (46,44,42,40,38,36):
                lines=layout(size)
                if len(lines)*size*1.44<369:break
            else:
                if middle-a>b-middle-1:a+=1
                else:b-=1
                assert a<=middle<b
                continue
            break
        lineh=size*1.44
        for j,line in enumerate(lines):
            y=435+lineh*(j-(len(lines)-1)/2)
            for word,x,w,inner in line:
                x+=77
                if inner:
                    l,r=word.split('§')
                    self.put(x,y,l,size,INK,'text');x+=measure(l,size,'text')
                    self.box(x,y-size*.57,inner,size*1.23,'#cceede' if ans else '#ffe3a0',6)
                    self.put(x+inner/2,y,q['word'] if ans else '%02d'%self.i,size if ans else 28,GR if ans else '#854325','bold' if ans else 'enb',inner,'m')
                    self.put(x+inner,y,r,size,INK,'text')
                else:self.put(x,y,word,size,DIM if re.search(r'\[\d+\]',word) else INK,'text')
def render(t,i,stage,paint=True):
    page=Page(t,i,paint)
    if i==0:page.cover()
    elif i<0:page.review()
    else:page.body(t['questions'][i-1],stage)
    if paint:return page.im
if __name__=='__main__':
    for k,t in course().items():
        for j in range(-1,21):
            for phase in (['ask','hint','answer'] if j>0 else ['main']):render(t,j,phase,False)
    print('744 page states typeset')
