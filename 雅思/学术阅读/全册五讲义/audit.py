from press import *
from syntax import *
from teaching import practice,logic,revisit,optgroups,sheets,relearn,pair
import multiprocessing
def sig(s):return re.sub(r'[\s\u200b\u00ad]+','',unicodedata.normalize('NFKC',fix(str(s)))).replace("’","'").replace('‘',"'")
def check(k):
 d=docs[k];bad=[];cnt=collections.Counter();bookdir=Path('build')/d['title']
 assert len(list(bookdir.glob('*.pdf')))==5,k
 for t in which:
  st=read(f'status/{k}-{t}.json');p=bookdir/st['file'];tags=st['links']
  assert hashlib.sha256(p.read_bytes()).hexdigest()==st['sha256'],(k,t)
  doc=fitz.open(p);assert doc.page_count==st['pages'];a=[]
  def fail(page,what,other=''):
   bad.append((k,t,page,what,str(other)[:128]))
  for i,pg in enumerate(doc,1):
   cnt['pages']+=1;tl=pg.get_textpage(flags=fitz.TEXT_PRESERVE_LIGATURES|fitz.TEXT_PRESERVE_WHITESPACE|fitz.TEXT_MEDIABOX_CLIP)
   raw=tl.extractText()
   if any(z in raw for z in ['\ufffd','\x00','\u25a1','NoneType','undefined','NaN','{{','TODO','待审稿']):fail(i,'characters',repr(raw[:70]))
   if len(sig(raw))<40:fail(i,'blank')
   H=pg.rect.height;W=pg.rect.width;check=[]
   for x0,y0,x1,y1,txt,*rest in tl.extractBLOCKS():
    if x0<14 or x1>W-14 or y0<1 or y1>H-3:fail(i,'bounds',(x0,y0,x1,y1,txt[:20]))
   li=pg.get_links();cnt['links']+=len(li)
   if not li:fail(i,'links missing')
   for lk in li:
    if ('page'not in lk or (isinstance(lk['page'],str)and not 1<=int(lk['page'])<=st['pages']) or (isinstance(lk['page'],int)and not 0<=lk['page']<st['pages'])):fail(i,'invalid link',lk)
   a.append(sig(raw))
  def has(tag,text,mode='content'):
   i=tags[tag];end=min([x for x in tags.values()if x>i]+[len(a)+1])
   area=''.join(a[i-1:end-1])
   if sig(text)not in area:
    fail(i,mode,(tag,text[:93]))
   cnt[mode]+=1
  if t==1:
   for r in d['rows']:
    tag=ID(r['n']);has(tag,r['en'],'original_en');has(tag,r['zh'],'original_zh')
    for x,y in r['v']:has(tag,x,'keyword');has(tag,y,'gloss')
  elif t==3:
   chosen=set()
   for n,rs in d['paras'].items():
    c=[x for x in st['samples']if x[0]==n];cnt['paragraphs']+=1
    if len(c)<min(2,len(rs)):fail(0,'short paragraph',n)
    if len(rs)==1:cnt['single']+=1
    if len(rs)>1 and len(c)>=2:cnt['two_plus']+=1
    for p,j,_,pat in c:
     r=row(d,j);assert r['p']==n and j not in chosen;chosen.add(j);g=d['gram'].get(j);tag=ID(j)
     has(tag,r['en'],'structure_english');has(tag,r['zh'],'structure_chinese')
     fr=subparts(ids(k,j),g);assert sig(''.join(t[1]for t in fr))==sig(r['en'])
     for lab,txt,_,_ in fr:has(tag,lab,'syntax_label');has(tag,txt,'syntax_part')
     if not any(v in ''.join(a[tags[tag+'W']-1:tags[tag+'W']+1])for v in ['写作迁移','适用场景']):fail(tags[tag+'W'],'writing')
     if g and 'main'in g:has(tag+'W',g['s'],'example');has(tag+'W',g['z'],'example_cn')
     elif g and ids(k,j)!='2111-29':has(tag+'W',g['example'],'example');has(tag+'W',g['example_zh'],'example_cn')
     else:has(tag+'W','迁移示范','applications')
   if set(d['gram'])-chosen:fail(0,'missing detail')
  else:
   if t==2:
    for j,reg in enumerate(sheets(d)):
     idx=tags['D'+str(j)]
     if not doc[idx-1].get_images():fail(idx,'no original image')
     if hashlib.sha256(Path(reg['file']).read_bytes()).hexdigest()!=reg['sha256']:fail(idx,'wrong image')
     cnt['original_images']+=1
    if k=='1641':
     assert len(doc[tags['diagrams']-1].get_images())==2
     cnt['original_images']+=2
    for g in optgroups(d):
     for val in g[0]['opts'].values():has('A'+str(g[0]['i']),val,'bank_option')
   exercises=set()
   for q in d['q']:
    tag=mark(q);key=q['key'];cnt['qty'+str(t)]+=len(q['nums'])
    if t in [2,5]:
     has(tag,q['stem'],'stem');has(tag,logic(q),'reason')
     has(tag,q['answer'],'answer')
     if t==2:
      if q['typ']=='D':
       if k!='1641' and not any(im['start']<=q['i']<=im['end']for im in sheets(d)):fail(0,'missing diagram',q['i'])
       cnt['diagram_questions']+=len(q['nums'])
      for n in q['refs']:
       lab=tag
       if len(q['refs'])>1:
        opts=[v for v in tags if v.startswith(tag+'Ev')]
        lab=next((v for v in opts if sig(row(d,n)['en'])in a[tags[v]-1]),opts[0])
       has(lab,row(d,n)['en'],'evidence');has(lab,row(d,n)['zh'],'evidence_cn')
      if key in ng:
       for m in ['方法一','方法二',ng[key][1],ng[key][2],'NOT GIVEN']:has(tag+'NG',m,'two_methods')
       cnt['NG']+=1
      if key in notes:has(tag,notes[key][1],'additional')
     if t==5:
      x,y=revisit(d,q);has(tag,x,'retry');has(tag,y,'retry_solution')
    if t==4:
     test,hint,solution,idx,fill=practice(d,q);has('T'+tag,test,'practice');has(tag,hint,'approach');has(tag,solution,'full_solution')
     if fill:
      has('T'+tag,fill,'cloze');assert fill.count('________')==1
      assert fill.replace('________',pair(d,q)[1])==row(d,idx)['en'],(k,q['key'])
      if fill in exercises:fail(tags[tag],'duplicate exercise',q['key'])
      exercises.add(fill);has(tag,relearn(d,q),'cloze_to_original');has(tag,q['stem'],'exercise_stem')
     has(tag,logic(q),'original_reason')
     if key not in ('111-14','311-8'):has(tag,row(d,idx)['en'],'retry_quote');has(tag,row(d,idx)['zh'],'retry_quote_zh')
  doc.close()
 return cnt,bad
if __name__=='__main__':
 which=[int(t) for t in sys.argv[1]]
 ks=[k for k in docs if len(sys.argv)<3 or k in sys.argv[2].split(',')]
 cnt=collections.Counter();nerr=[]
 with multiprocessing.get_context('fork').Pool(3)as pool:
  for i,(c,errors) in enumerate(pool.imap(check,ks,chunksize=1)):
   cnt+=c;nerr+=errors
   if i%10==0:print(i,cnt['pages'],len(nerr),flush=True)
 print(cnt,len(nerr),collections.Counter(b[3] for b in nerr))
 Path('qa'+sys.argv[1]+'.json').write_text(json.dumps(dict(counts=cnt,issues=nerr),indent=1,ensure_ascii=False))
