"""The slides PDF is the one and only input for the video frames."""
from lesson5 import *
from html import escape as esc
import fitz,os,shutil,tempfile,unicodedata
from playwright.sync_api import sync_playwright
def highlight(s,v,k,pid='',n=0):
    def position(a):
        if pid=='C5T1P1' and n==11 and k==1 and a==('himself','自己'):
            assert s.count('自己')==2 and s.count('自己编一部词典')==1
            return s.index('自己编一部词典')
        return s.index(a[k])

    final=[];last=0
    for start,i in sorted((position(a),i) for i,a in enumerate(v)):
        end=start+len(v[i][k]);assert start>=last
        final+=[esc(s[last:start]),f'<span class="c{i}">{esc(s[start:end])}</span>']
        last=end
    return ''.join(final)+esc(s[last:])
def label(d):return f"剑桥雅思 {d['book']}　/　Test {d['test']}　/　Passage {d['passage']}"
def slides(d):
    title=esc(d['title_zh'])
    n=len(d['rows'])
    def wrap(html,i=0,p=0):
        badge=(f"{d['labels'][p-1]} 段" if d.get('labels') and d['labels'][p-1] else f"第 {p} 段") if i else "学术类阅读"
        if i and d["pid"] in ("C5T3P3","C1T4P2") and p==1:badge="导语"
        if i and d["pid"]=="C4T1P2" and p==1:badge="副标题"
        lead=title if i else '学术类阅读精读'
        start=f'<header><b>IELTS</b><div class="label">{lead}</div><span>{label(d)}</span><em>{badge}</em></header>'
        end=f'<footer><div><strong>第 {i:02} 句</strong>　/　共 {n} 句</div><div class="track"><div style="width:{100*i/n}%"></div></div></footer>' if i else '<footer>英文原文　 /　 逐句译读　 /　 语境词义</footer>'
        if d['pid']=='C1T1P3' and i==7:
            assert 'concrete strengthened with steel bars' in d['rows'][6]['en']
            end=end.replace('<div class="track">','<div>校读说明　原卷此处未印 with，讲解时补入</div><div class="track">')
        return f'<section>{start}{html}{end}</section>'
    flag=d.get('notes','') or '相同颜色标出英文和中文里的对应表达'
    pages=[wrap(f'''<div class="ix">{int(d['passage']):02}</div><div class="big"><h5>ACADEMIC READING</h5><h1>{title}</h1>
    <strong>{esc(d['title'])}</strong><p>{esc(flag)}</p></div>''')]
    for r in d['rows']:
        v=r['v']
        left=f'''<div class="left"><article><div class="eng" lang="en">{highlight(r['en'],v,0,d['pid'],r['n'])}</div><div class="line"></div><div class="src">{highlight(r['zh'],v,1,d['pid'],r['n'])}</div></article></div>'''
        right=''.join(f'<div class="pair c{i}"><b>{esc(a)}</b><div>{esc(b)}</div></div>' for i,(a,b) in enumerate(v))
        pages.append(wrap(left+f'<aside><h3>本句表达<b>IN CONTEXT</b></h3><div class="pairs">{right}</div></aside>',r['n'],r['p']))
    return ''.join(pages)
FIT="""() => {
let result=[]
for (let [idx,s] of [...document.querySelectorAll("section")].entries()){
 const q=x=>s.querySelector(x), all=x=>[...s.querySelectorAll(x)], set=(e,x)=>e.style.fontSize=x+'px';
 const thin=(e,max,min,height)=>{while((e.scrollWidth>e.clientWidth+1||e.offsetHeight>height)&&max>min)set(e,max-=.5)}
 thin(q('.label'),28,17,55);
 if(q('h1')){
 thin(q('h1'),100,59,232);thin(q('strong'),46,30,120);
 if(q('.big').offsetHeight>603)throw Error('Cover');
 continue}
 let f=61,z=36,g=36;
 while(q('article').offsetHeight>635 && f>28){set(q('.eng'),f-=.5);set(q('.src'),z=Math.min(36,f*.75))}
 let used=()=>all('.pair').reduce((a,e)=>a+e.offsetHeight,0)
 while(used()>578 && g>21){g-=.5;for(let t of all('.pair')){set(t,g);t.style.paddingBlock=Math.max(6,g-23)+'px'}}
 if(q('article').offsetHeight>641||used()>581||g<22||f<30)throw Error('Slide '+idx+' '+[f,z,g,used()]);
 for(let e of all('.src,.eng,.pair b,.pair div,.label')) if(e.scrollWidth>e.clientWidth+1)throw Error('Width '+idx+' '+e.innerText)
 result.push([f,z,g])
}
return result}"""
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('\u00ad','')
def printout(html,css,fit,out,title,toc):
    with tempfile.TemporaryDirectory() as t,sync_playwright() as pl:
        opts={'executable_path':shutil.which('chromium') or shutil.which('google-chrome')} if (shutil.which('chromium') or shutil.which('google-chrome')) else {}
        browser=pl.chromium.launch(**opts,headless=True,args=['--no-sandbox','--disable-gpu','--disable-dev-shm-usage'])
        pg=browser.new_page()
        pg.set_content('<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><style>'+css+'</style><body>'+html+'</body></html>')
        pg.emulate_media(media='print')
        pg.evaluate('document.fonts.ready')
        result=pg.evaluate(fit)
        pg.pdf(path=t+'/tmp.pdf',prefer_css_page_size=True,print_background=True,tagged=False)
        browser.close()
        with fitz.open(t+'/tmp.pdf') as pdf:
            assert len(pdf)==len(toc),(len(pdf),len(toc))
            pdf.set_toc([[1,k,i] for i,k in enumerate(toc,1)])
            pdf.set_metadata({'title':title,'subject':'IELTS · Academic Reading'})
            pdf.save(out,garbage=4,deflate=True)
        return result
def board(d,path):
    def position(r):
        if d['pid']=='C4T1P2' and r['p']==1:return '副标题'
        if d['pid'] in ('C5T3P3','C1T4P2'):return ('导语' if r['p']==1 else d['labels'][r['p']-1]+' 段')
        return f"段 {r['p']}"
    f=printout(slides(d),(B/'screen.css').read_text(),FIT,path,d['title_zh']+' · 视频同款精读',['篇目']+[f"{position(r)}　句 {r['n']:02}　{r['en'][:36]}" for r in d['rows']])
    with fitz.open(path) as pdf:
        assert norm(d['title']) in norm(pdf[0].get_text())
        for i,r in enumerate(d['rows'],1):
            p=pdf[i]
            assert abs(p.rect.width-1200)<.2 and abs(p.rect.height-675)<.2
            if d['pid']=='C1T1P3' and i==7:
                assert norm('原卷此处未印 with，讲解时补入') in norm(p.get_text())
            left=norm(p.get_text(clip=fitz.Rect(0,85,774,612)))
            right=norm(p.get_text(clip=fitz.Rect(788,85,1200,612)))
            for s in [r['en'],r['zh']]:
                assert norm(s) in left,(i,s,left)
            for a,b in r['v']:
                assert norm(a+b) in right,(i,a,b,right)
        print(path.name,len(pdf),[min(u) for u in zip(*f)],flush=True)
        return dict(pid=d['pid'],sha256=sha(path),slides=len(pdf),fonts=f)
if __name__=='__main__':
    d=read(sys.argv[1]);o=Path(sys.argv[2]);o.mkdir(exist_ok=True,parents=True)
    save(board(d,o/'01 视频同款精读.pdf'),o.parent/'排版核对.json')
