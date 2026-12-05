import glob,re,os
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import fitz
from PIL import Image,ImageDraw,ImageFont
img=Image.new('RGB',(1920,1080),'#14233B'); d=ImageDraw.Draw(img)
def label(pos,s,size,color):
 f=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',size,index=2);d.text(pos,s,font=f,fill=color,anchor='lt')
d.rectangle((95,97,109,963),fill='#FF7452')
label((160,110),'CAMBRIDGE IELTS   /   ACADEMIC WRITING',44,'#C9D5DE')
label((150,235),'彻底搞定',205,'#FFF4DF')
label((145,475),'雅思写作',245,'#FECF64')
label((1370,240),'满分范文',85,'#FFF4DF')
d.line((1367,365,1780,365),fill='#FF7452',width=8)
label((1370,410),'TASK 1',70,'#C9D5DE'); label((1370,520),'TASK 2',70,'#C9D5DE')
label((160,895),'剑桥 21—10 册     /     48 套真题     /     96 篇范文逐句精讲',51,'#FFF4DF')
img.save('cover.jpg',quality=96)
titles={}; counts={}
with ZipFile('IELTS-Writing-Complete.zip','w',compression=ZIP_DEFLATED,compresslevel=1) as out:
 out.write('cover.jpg','封面.jpg')
 with ZipFile(glob.glob('materials/*.zip')[0]) as z:
  for n in z.namelist():
   data=z.read(n);out.writestr('资料/整册原件/'+n,data)
   if not n.endswith('.pdf'):continue
   doc=fitz.open(stream=data,filetype='pdf');rows=[]
   for level,t,p in doc.get_toc():
    if level==1 and re.match(r'第\d+册',t):book=int(re.search(r'\d+',t)[0])
    elif level==2 and 'Test' in t:test=int(re.search(r'\d+',t)[0])
    elif level==3 and 'Task' in t:
     task,title=re.match(r'Task\s*(\d+)\s+(.+)',t).groups(); k=f'{book}-{test}-{task}'; title=title.strip().replace('/','／')
     assert titles.setdefault(k,title)==title
     rows.append((k,p-1))
   kind='评分记录' if 'Assessment' in n else '逐篇精讲' if 'Commentary' in n else '双语范文'
   for i,(k,p) in enumerate(rows):
    end=rows[i+1][1] if i+1<len(rows) else len(doc)
    cut=fitz.open();cut.insert_pdf(doc,from_page=p,to_page=end-1);out.writestr(f'资料/{k} {titles[k]}/{kind}.pdf',cut.tobytes(garbage=3,deflate=True));counts[k]=counts.get(k,0)+1
 assert len(titles)==96 and set(counts.values())=={3}
 for folder,edition in [('vocab','词汇精讲版'),('original','双语精讲版')]:
  seen=set()
  with ZipFile(glob.glob(folder+'/*.zip')[0]) as z:
   for n in z.namelist():
    if not n.endswith('.mp4'):continue
    k=re.search(r'(\d{2}-\d+-[12])',Path(n).name)[1];assert k in titles and k not in seen;seen.add(k)
    out.writestr(f'视频/{edition}/{k} {titles[k]}.mp4',z.read(n))
  assert seen==set(titles)
with ZipFile('IELTS-Writing-Complete.zip') as z:assert z.testzip() is None
