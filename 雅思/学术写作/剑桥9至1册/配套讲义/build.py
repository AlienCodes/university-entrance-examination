"""Print the four text handouts; embed each complete approved figure losslessly."""
import argparse,hashlib,html,io,json,os,re,shutil,tempfile
from pathlib import Path
import fitz
from PIL import Image
from playwright.sync_api import sync_playwright
from sources import HERE,BASE,IDS,FILES,NAMES,load,aligned,plan,folder,sha,clean,require
from lossless import png_idat,compact_xref
E=html.escape
CSS=(HERE/'handouts.css').read_text()+'''\nbody {width:176mm;} .prompt-block{margin:0 0 3mm;break-inside:avoid;} .prompt-block p{margin:.8mm 0;white-space:pre-line;} .prompt-block .en{font-size:11.8pt;} .question-figure{break-before:page;} .question-figure p{margin-top:2mm;} .figure-title{margin-top:0;} td{word-break:normal;} .struct th:nth-child(1){width:25%;}.struct th:nth-child(2){width:24%;}.struct th:nth-child(3){width:20%;}.struct th:nth-child(4){width:31%;}'''

def header(d,name):return f'<header><div class="nameplate">剑桥雅思 {d["book"]} · Test {d["test"]} · Writing Task {d["task"]}</div><h1>{E(name)}</h1><p class="topic">{E(d["title"])}</p></header>'
def original(d,i,j,s):return f'<h3>第 {i} 段 · 第 {j} 句</h3><div class="original"><p class="en" lang="en">{E(s["en"])}</p><p>{E(s["zh"])}</p></div>'
def bilingual(d):return '<h2 class="page">范文与中文对照</h2>'+''.join(f'<section class="pair"><h3>第 {i} 段</h3><p class="en" lang="en">'+E(' '.join(s['en'] for s in g))+'</p><p>'+E(''.join(s['zh'] for s in g))+'</p></section>' for i,g in enumerate(d['paragraphs'],1))
def intro(d,name):
 p=header(d,name)+'<section class="prompt">'
 for x in d['prompt_blocks']:p+='<div class="prompt-block"><p class="en" lang="en">'+E(x['en'])+'</p><p>'+E(x['zh'])+'</p></div>'
 return p+'</section><section class="question-figure"><h2 class="figure-title">'+d['asset']['kind']+'</h2></section>'
def editorial(d,p):
 note=p.get('editorial_evidence')
 if note is None:return ''
 if isinstance(note,str):return '<h3>从这道题出发</h3><p>'+E(note)+'</p>'
 if isinstance(note,list):return '<h3>从这道题出发</h3>'+''.join('<p>'+E(str(x))+'</p>' for x in note)
 skip={'id','sha256','question_sha256','source','book','test','task','title','title_zh','question','prompt_en','prompt_zh','status'}
 texts=[]
 def add(v):
  if isinstance(v,str) and len(v)>5:texts.append(v)
  elif isinstance(v,list):
   for x in v:add(x)
  elif isinstance(v,dict):
   for k,x in v.items():
    if k not in skip and 'sha256' not in k:add(x)
 add(note)
 return '<h3>从这道题出发</h3>'+''.join('<p>'+E(x)+'</p>' for x in texts)
def writing(d):
 p=plan(d['id'],d);patterns=aligned(d['id'],'句式示例',d);out='<h2>从审题到落笔</h2>'+editorial(d,p)+'<ol>'+''.join('<li>'+E(x)+'</li>' for x in [p['read'],p['choose'],*[g['aim'] for g in p['paragraphs']]])+'</ol><h2 class="page">跟着范文逐句写</h2>'
 for i,g in enumerate(d['paragraphs'],1):
  for j,s in enumerate(g,1):
   v=patterns[i-1][j-1];why=p['paragraphs'][i-1]['sentences'][j-1][1]
   out+='<section class="lesson keep">'+original(d,i,j,s)+'<h4>这一句怎样写</h4><p>'+E(why)+'</p><div class="usage"><b>'+E(v['pattern'])+'</b><p>'+E(v['use'])+'</p></div><div class="example"><b>同句式例句</b>　<span class="loc">'+E(v.get('from','自拟例句'))+'</span><p class="en" lang="en">'+E(v['example'])+'</p><p>'+E(v['zh'])+'</p></div></section>'
 return out+bilingual(d)
def grammar(d):
 data=aligned(d['id'],'句法数据',d);out=bilingual(d).replace('class="page"','',1)+'<h2 class="page">按分句拆解</h2><p>先识别各分句的主语与谓语，再看宾语、补语、修饰成分和非谓语形式。时态与语态逐句对应原文。</p>'
 for i,g in enumerate(d['paragraphs'],1):
  for j,s in enumerate(g,1):
   v=data[i-1][j-1];out+='<section class="lesson"><div class="keep">'+original(d,i,j,s)+'</div><table class="struct"><thead><tr>'+''.join('<th>'+x+'</th>' for x in ['分句与作用','主语','谓语','时态、语态或形式'])+'</tr></thead><tbody>'
   for c in v['clauses']:out+='<tr>'+''.join('<td>'+E(c[x])+'</td>' for x in ['role','subject','predicate','tense'])+'</tr>'
   out+='</tbody></table>'
   for role,quote,why in v['details']:out+='<p class="detail"><b>'+E(role)+'</b>　<q lang="en">'+E(quote)+'</q>　'+E(why)+'</p>'
   out+='</section>'
 return out

def locate(d, quote):
 for paragraph, group in enumerate(d['paragraphs'], 1):
  for number, sentence in enumerate(group, 1):
   if clean(quote) in clean(sentence['en']):
    return f'第 {paragraph} 段 · 第 {number} 句'
  if clean(quote) in clean(' '.join(sentence['en'] for sentence in group)):
   return f'第 {paragraph} 段 · 相邻句'
 raise ValueError((d['id'], '评分证据与原文不一致', quote))


def assessment(d):
 rubric=json.loads((BASE/'评分依据.json').read_text())
 model=json.loads((BASE/'范文'/(d['id']+'.json')).read_text())
 codes=['TA' if d['task']==1 else 'TR', 'CC', 'LR', 'GRA']
 grades=list(zip(codes,d['assessment']['criteria'],model['primary'],strict=True))
 rows=[]
 sections=[]
 for code,peer,primary in grades:
  criterion=rubric['criteria'][code]
  rows.append(f"<tr><td>{E(criterion['name'])}</td><td>{E(criterion['en'])}</td><td>{peer['band']} / 9</td></tr>")
  blocks=[]
  for evidence in [peer,primary]:
   if blocks and peer['why']==primary['why'] and peer['quote']==primary['quote']:continue
   loc=locate(d,evidence['quote'])
   show_quote=not blocks or clean(primary['quote'])!=clean(peer['quote'])
   quote='<p class="en" lang="en">'+E(evidence['quote'])+'</p>' if show_quote else ''
   blocks.append('<div class="evidence"><p class="loc">'+loc+'</p>'+quote+'<p>'+E(evidence['why'])+'</p></div>')
  sections.append(f"<section><h2>{E(criterion['name'])}　{peer['band']} / 9</h2><p>{E(criterion['text'])}</p>"+''.join(blocks)+'</section>')
 total=sum(peer['band'] for _,peer,_ in grades)/len(grades)
 out=f'<h2>整篇教学评定</h2><p>依据 IELTS Academic Writing 公开评分描述对本篇估分。四项各占本篇评分的四分之一。</p><p>本篇教学估分　<strong class="rating">{total:g} / 9</strong></p>'
 out+='<table class="marks"><thead><tr><th>评分项</th><th>英文名称</th><th>教学估分</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'
 out+='<h3>'+('与题图逐项对照' if d['task']==1 else '论点与题目要求')+'</h3><ul>'+''.join('<li>'+E(x)+'</li>' for x in d['fact_checks'])+'</ul>'
 url=rubric['descriptors']+('#page=3' if d['task']==1 else '#page=7')
 out+=''.join(sections)+f'<p class="note"><a href="{E(url)}">IELTS Writing Band Descriptors（2023 年 5 月）</a>　·　<a href="{E(rubric["scoring"])}">IELTS 官方计分说明</a></p>'
 return out+bilingual(d)


def planning(d):
 p=plan(d['id'],d);out='<h2>从题意出发</h2>'+editorial(d,p)+'<h3>空白答卷上，先确定什么？</h3><p>'+E(p['read'])+'</p><h3>怎样选取材料？</h3><p>'+E(p['choose'])+'</p><h2>先想清全文顺序</h2><ol>'+''.join('<li>'+E(g['aim'])+'</li>' for g in p['paragraphs'])+'</ol>'
 for i,(g,notes) in enumerate(zip(d['paragraphs'],p['paragraphs']),1):
  out+='<h2 class="page">逐句构思 · 第 '+str(i)+' 段</h2><p class="why-paragraph">'+E(notes['turn'])+'</p>'
  for j,(s,(ask,why)) in enumerate(zip(g,notes['sentences']),1):out+='<section class="lesson keep decision"><p class="loc">第 '+str(i)+' 段 · 第 '+str(j)+' 句</p><h3>'+E(ask)+'</h3><p>'+E(why)+'</p><div class="original"><b class="loc">这样落笔</b><p class="en" lang="en">'+E(s['en'])+'</p><p>'+E(s['zh'])+'</p></div></section>'
 return out+bilingual(d)
FACTORIES={'2':writing,'3':grammar,'4':assessment,'5':planning}

def print_html(page,body,path):
 page.set_content('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>'+CSS+'</style></head><body>'+body+'</body></html>',wait_until='load');page.evaluate('document.fonts.ready');page.emulate_media(media='print')
 overflow=page.evaluate('''() => [...document.querySelectorAll('body *')].filter(e => e.children.length===0 && e.getBoundingClientRect().width>0 && e.getBoundingClientRect().right > document.body.getBoundingClientRect().right+1).map(e=>e.textContent.slice(0,80))''')
 require(not overflow,('horizontal layout overflow',overflow[:6]));page.pdf(path=str(path),prefer_css_page_size=True,print_background=True,tagged=True,outline=True)

def image_data(asset):
 with Image.open(asset['file']) as src:
  if 'A' in src.getbands():
   rgba=src.convert('RGBA');im=Image.new('RGB',rgba.size,'white');im.paste(rgba,mask=rgba.getchannel('A'))
  else:im=src.convert('RGB')
  raw=hashlib.sha256(im.tobytes()).hexdigest();buffer=io.BytesIO();im.save(buffer,format='PNG',compress_level=7);return buffer.getvalue(),list(im.size),raw

def verify(path,d,kind,expected_rgb,size):
 with fitz.open(path) as doc:
  require(len(doc)>=3 and doc.get_toc(),(d['id'],kind,'pages/bookmarks'))
  page_text = [clean(p.get_text('text',clip=fitz.Rect(0,0,p.rect.width,p.rect.height-43))) for p in doc]
  full = ''.join(page_text)
  require(clean(NAMES[kind]) in clean(doc[0].get_text()),(d['id'],kind,'title'))
  for x in d['prompt_blocks']:
   for lang in ['en','zh']:require(clean(x[lang]) in clean(doc[0].get_text()),(d['id'],kind,'complete opening prompt',x[lang]))
  if d['id']=='4-1-2':
   lines=[x.strip().lstrip('•').strip().casefold() for x in doc[0].get_text().splitlines()]
   require(all(x in lines for x in ['comics','books','radio','television','film','theatre']),(d['id'],kind,'six readable media options on separate lines'))
  for i,g in enumerate(d['paragraphs'],1):
   en=clean(' '.join(s['en'] for s in g));zh=clean(''.join(s['zh'] for s in g))
   require(any(en in page and zh in page for page in page_text),(d['id'],kind,'bilingual paragraph must be complete on one page',i))
   for s in g:
    for lang in ['en','zh']:require(clean(s[lang]) in full,(d['id'],kind,'sentence text',s[lang]))
  imgs=doc[1].get_images(full=True);require(len(imgs)==1,(d['id'],kind,'one complete figure'));rects=doc[1].get_image_rects(imgs[0][0]);require(len(rects)==1,(d['id'],kind,'one visible figure placement'));r=rects[0];require(r.x0>=47 and r.y0>=105 and r.x1<=doc[1].rect.width-47 and r.y1<=doc[1].rect.height-65 and abs(r.width/r.height-size[0]/size[1])<0.00001,(d['id'],kind,'uncropped proportional figure inside page/footer'));pix=fitz.Pixmap(doc,imgs[0][0]);require([pix.width,pix.height]==size and pix.n==3 and hashlib.sha256(pix.samples_mv).hexdigest()==expected_rgb,(d['id'],kind,'lossless complete approved figure'))
  thumbs=doc[0].get_images(full=True)
  if thumbs:
   require(len(thumbs)==1 and thumbs[0][0]==imgs[0][0],(d['id'],kind,'shared native image xref'))
   tr=doc[0].get_image_rects(thumbs[0][0])[0];words=[x for x in doc[0].get_text('words') if x[1]<doc[0].rect.height-45];require(tr.y0>=max(x[3] for x in words)+12 and tr.y1<=doc[0].rect.height-65 and abs(tr.width/tr.height-size[0]/size[1])<0.00001,(d['id'],kind,'front figure below bilingual prompt and above footer'))
  for pg in doc:
   words=pg.get_text('words');require(len(words)>=2 and all(-.7<=x[0] and -.7<=x[1] and x[2]<=pg.rect.width+.7 and x[3]<=pg.rect.height+.7 for x in words),(d['id'],kind,'page text/ink boundaries',pg.number+1))
  return {'pages':len(doc),'bytes':Path(path).stat().st_size,'sha256':sha(path),'figure':{'page':2,'source_file_sha256':d['asset']['file_sha256'],'dimensions':size,'rgb_sha256':expected_rgb,'extracted_pixels_match':True,'front_page_same_xref':bool(thumbs)}}

def build_one(page,id,out,only,tmp):
 d=load(id);dest=out/folder(d);dest.mkdir(parents=True,exist_ok=True);raw,size,rgb=image_data(d['asset']);files={}
 for kind in only:
  name=NAMES[kind];front=tmp/(id+'-'+kind+'-front.pdf');body=tmp/(id+'-'+kind+'-body.pdf');print_html(page,intro(d,name),front)
  with fitz.open(front) as check:require(len(check)==2,(id,kind,'complete prompt must fit first page',len(check)))
  print_html(page,FACTORIES[kind](d),body)
  pdf=fitz.open(front);p=pdf[1];box=fitz.Rect(48,106,p.rect.width-48,p.rect.height-66);xref=p.insert_image(box,stream=raw,keep_proportion=True);
  if d['task']==2:compact_xref(pdf,xref,*size,png_idat(raw,*size))
  prompt_bottom=max(w[3] for w in pdf[0].get_text('words'));thumb=fitz.Rect(48,prompt_bottom+15,p.rect.width-48,p.rect.height-66);
  if thumb.height>=110:pdf[0].insert_image(thumb,xref=xref,keep_proportion=True)
  pdf.insert_pdf(fitz.open(body));pdf.set_toc([[1,'完整原题与中译',1],[1,d['asset']['kind'],2],[1,name,3]])
  for n,p in enumerate(pdf,1):
   label=f"CAMBRIDGE IELTS {d['book']}  /  TEST {d['test']}  /  TASK {d['task']}";p.insert_text((48,p.rect.height-26),label,fontsize=7.5,color=(.3,.4,.43));p.insert_text((p.rect.width-82,p.rect.height-26),f'{n} / {len(pdf)}',fontsize=7.5,color=(.3,.4,.43))
  pdf.set_metadata({'title':f"剑桥雅思{d['book']} Test {d['test']} Task {d['task']}｜{name}",'subject':d['title'],'author':'English Writing Study Materials'});path=dest/FILES[int(kind)-1];pdf.save(path,garbage=4,deflate=True);pdf.close();files[path.name]=verify(path,d,kind,rgb,size)
 return {'id':id,'folder':dest.name,'english_sha256':d['sha256'],'question_sha256':d['question_sha256'],'source_json_sha256':d['source_file_sha256'],'files':files}
def main():
 ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--id');g.add_argument('--book',type=int);g.add_argument('--all',action='store_true');ap.add_argument('--only',default='2345');ap.add_argument('--out',type=Path,required=True);ap.add_argument('--receipt',type=Path,required=True);a=ap.parse_args();require(set(a.only)<={'2','3','4','5'},'text handouts 2–5 only')
 ids=[x for x in IDS if a.all or x==a.id or (a.book and int(x.split('-')[0])==a.book)];require(ids,'known lesson');a.out.mkdir(parents=True,exist_ok=True);a.receipt.parent.mkdir(parents=True,exist_ok=True);records=[]
 with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as td,sync_playwright() as api:
  browser=api.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox','--disable-dev-shm-usage']);page=browser.new_page(viewport={'width':666,'height':1100})
  for id in ids:
   records.append(build_one(page,id,a.out,a.only,Path(td)));a.receipt.write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n');print(id,{x:y['pages'] for x,y in records[-1]['files'].items()},flush=True)
  browser.close()
if __name__=='__main__':main()
