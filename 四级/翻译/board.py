"""Vector masters: these pages, without any reflow, are rendered inside the 4K films."""
from corpus import *
from playwright.sync_api import sync_playwright
from html import escape as esc
import shutil,fitz,tempfile,os
STYLE="""
@page{size:1600px 900px;margin:0}
*{box-sizing:border-box;margin:0;padding:0;-webkit-print-color-adjust:exact}
body{font-family:'Liberation Sans','Noto Sans CJK SC',sans-serif}
section{position:relative;width:1600px;height:900px;page-break-after:always;background:#112f30;color:#fbf9ed;overflow:hidden}
section:last-child{page-break-after:auto}
header,footer{display:flex;position:absolute;align-items:center;left:70px;right:70px}
header{top:0;height:111px;border-bottom:2px solid #49706b;gap:26px;font-size:28px;font-weight:600}
header b{background:#b0e3d5;color:#123739;border-radius:5px;font-size:25px;letter-spacing:1px;padding:7px 13px}
header span{color:#b5d3ca;margin-left:auto;letter-spacing:1px;font-size:26px}
header em{font-size:28px;color:#f5d38c;border-left:2px solid #587975;padding-left:25px;font-style:normal}
footer{height:82px;bottom:0;border-top:2px solid #49706b;justify-content:space-between;color:#abc9c2;font-size:24px;font-weight:600;letter-spacing:2px}
footer b{color:#ffdd99}
footer i{display:inline-block;width:54px;height:6px;background:#42655f;border-radius:2px;margin-left:9px}
footer i.on{background:#9adac7}
.intro {background:#102f30}
.ix{position:absolute;right:54px;top:160px;font:700 490px/1 'Liberation Sans';letter-spacing:-20px;color:#1c4543}
.big{position:absolute;top:182px;left:91px}
.big h5{font:600 31px 'Liberation Sans';letter-spacing:5px;color:#91d4c3}
h1{font:bold 109px/1.3 'Noto Serif CJK SC';letter-spacing:1px;margin:44px 0;color:#fffcf0}
.big strong{font-size:46px;font-weight:600;color:#ffda8f}
.big p{font-size:32px;letter-spacing:4px;margin-top:60px;color:#b5d3ca}
.para{position:absolute;left:92px;right:92px;top:138px;height:637px;display:flex;align-items:center;justify-content:center}
.para article{font:500 41px/1.76 'Noto Sans CJK SC';line-break:strict;letter-spacing:1px}
.para p{text-indent:2em;text-align:justify}
aside{position:absolute;top:146px;bottom:120px;width:505px;right:58px;border-left:2px solid #49706b;padding-left:41px}
aside h3{font-size:26px;color:#b1d2c8;letter-spacing:4px;font-weight:600}
aside h3 b{font:bold 21px 'Liberation Sans';margin-left:19px;letter-spacing:2px;color:#8bb4a9}
.pairs{margin-top:13px;display:flex;flex-direction:column;justify-content:center;height:587px}
.pair{padding:16px 0 16px;font-size:35px;line-height:1.12;border-bottom:1px solid #355754}
.pair:last-child{border:none}
.pair b{display:block;text-wrap:pretty}
.pair div{font-size:.83em;color:#f3f6ed;line-height:1.38;margin-top:6px;line-break:strict}
.left{width:899px;position:absolute;left:70px;top:138px;height:645px;display:flex;align-items:center}
.eng{font:normal 59px/1.32 'Liberation Serif';text-wrap:pretty;letter-spacing:.1px}
.src{font:500 36px/1.6 'Noto Sans CJK SC';text-wrap:pretty;line-break:strict}
.line{width:68px;height:5px;border-radius:5px;background:#66988b;margin:32px 0 26px}
.c0{color:#ffdb87}.c1{color:#86ead1}.c2{color:#a3d7ff}.c3{color:#ffb89b}.c4{color:#e0c1ff}
.eng span{font-weight:600}
"""
def category(pair):
    return 'phrase' if ' ' in pair[0] else 'word'
def highlight(s,ps,i):
    chunks=[];last=0
    def offset(token):
        if i: return s.index(token)
        return re.search(r'(?<![A-Za-z])'+re.escape(token)+r'(?![A-Za-z])',s).start()
    for a,b,n in sorted((offset(q[i]),offset(q[i])+len(q[i]),j) for j,q in enumerate(ps)):
        assert a>=last,(s,ps)
        chunks.extend((esc(s[last:a]),f'<span class="{category(ps[n])}">{esc(s[a:b])}</span>'))
        last=b
    return ''.join(chunks)+esc(s[last:])
def slides(t):
    n=len(t['lines'])
    def wrap(c,part,foot,i=None,extra=''):
        bars=''.join(f'<i class="{("on" if x<=i else "")}"></i>' for x in range(1,n+1)) if i else ''
        tag='大学英语四级 · 翻译真题' if i is None else t['title']
        return f'<section class="{extra}"><header><b>CET-4</b>{tag}<span>{t["label"]}</span><em>{part}</em></header>{c}<footer><div>{foot}</div><div>{bars or "CHINESE  /  ENGLISH"}</div></footer></section>'
    res=[wrap(f'<div class="big"><span class="seal">四级<br>翻译</span><h5>CET-4 &nbsp; / &nbsp; TRANSLATION &nbsp; · &nbsp; {t["num"]:02d}</h5><h1>{t["title"]}</h1><strong>{t["label"]}</strong><p>完整原题　／　逐句对译　／　重点表达</p></div>',f'{t["num"]:02d}  /  42','汉译英　·　真题精读',None,'intro')]
    zh=''.join(f'<p>{esc(p)}</p>' for p in t['source']['paragraphs'])
    remark='　·　原卷有脱误，逐句页已校正' if t['id'] in ('201812-1','202312-3','201906-2') else ''
    if t['id'] in ('202009-1','202106-1','202106-2','202106-3'): remark='　·　原题仅供翻译练习，不作健康建议'
    res.append(wrap('<div class="para"><article>'+zh+'</article></div>','中文原题',f'<b>{t["title"]}</b>　　将下列段落译成英语　·　考试限时 30 分钟{remark}',0))
    for i,l in enumerate(t['lines'],1):
        ps=l['pairs']
        hd=f'<div class="left"><article><div class="eng">{highlight(l["en"],ps,0)}</div><div class="line"></div><div class="src">{highlight(clean(l["zh"]),ps,1)}</div></article></div>'
        gl=''.join(f'<div class="pair"><em class="{category(ps[j])}">{j+1}</em><b class="{category(ps[j])}">{esc(a)}</b><div>{esc(b)}</div></div>' for j,(a,b) in enumerate(ps))
        res.append(wrap(hd+f'<aside><h3>本句表达<b>IN CONTEXT</b></h3><div class="pairs">{gl}</div></aside>',f'{i:02d} / {n:02d}',f'<b>汉译英</b>　｜　参考译文与原句对照{remark}',i))
    return ''.join(res)
FIT="""
() => {
const stats=[];
document.querySelectorAll("section").forEach((s,j)=>{
const q=v=>s.querySelector(v),all=v=>[...s.querySelectorAll(v)],f=(el,p)=>el.style.fontSize=p+'px';
if(q('.big')){
 let v=106;while(q('h1').offsetHeight>150&&v>68)f(q('h1'),v-=1);if(q('h1').offsetHeight>150)throw Error('title '+j)
}
if(q('.para')){
 let v=44;while(q('article').offsetHeight>617&&v>24)f(q('article'),v-=.5);
 if(q('article').offsetHeight>630)throw Error('prompt '+j);
 stats.push([0,v,0]);
}
if(q('.left')){
 let z=37,x=63,w=37;
 while(q('article').offsetHeight>620 && x>32){f(q('.eng'),x-=.5);f(q('.src'),z=Math.min(37,x*.78))}
 let ps=all('.pair');
 function used(){return ps.reduce((n,p)=>n+p.offsetHeight,0)}
 while(used()>571&&w>20){w-=.5;for(let p of ps){ f(p,w);p.style.paddingBlock=Math.max(6,w-22)+'px'; }}
 if(q('article').offsetHeight>628||used()>576||w<23||x<35)throw Error('overflow '+j+' '+[x,z,w]);
 for(let e of all('.eng,.src,.pair b,.pair div')) if(e.scrollWidth>e.clientWidth+1)throw Error('wide '+j+e.innerText);
 stats.push([x,z,w]);
}
});return stats
}"""
def norm(s):
    import unicodedata
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
def get_pdf(html,fit,out):
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=shutil.which('chromium') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        pg=b.new_page(viewport={'width':1600,'height':900})
        pg.emulate_media(media="print")
        pg.set_content('<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8">'+html+'</html>')
        pg.evaluate('document.fonts.ready')
        stat=pg.evaluate(fit)
        pg.pdf(path=out,print_background=True,prefer_css_page_size=True,tagged=False)
        b.close()
    return stat
def verify_slides(master,items):
    pdf=fitz.open(master)
    assert sum(len(t['lines'])+2 for t in items)==len(pdf)
    index=0;rows=[]
    for t in items:
        p=pdf[index]
        assert norm(t['title']) in norm(p.get_text()) and norm(t['label']) in norm(p.get_text()),t['name']
        assert norm(''.join(t['source']['paragraphs'])) in norm(pdf[index+1].get_text()),t['name']
        for j,l in enumerate(t['lines']):
            pg=pdf[index+2+j]
            assert abs(pg.rect.width-1200)<0.1 and abs(pg.rect.height-675)<0.1
            left=norm(pg.get_text(clip=fitz.Rect(0,90,770,610)))
            right=norm(pg.get_text(clip=fitz.Rect(780,90,1200,610)))
            for s in [l['en'],clean(l['zh'])]:
                assert norm(s) in left,(t['name'],j,s,left)
            for a,b in l['pairs']:
                assert norm(a+b) in right,(t['name'],j,a,b,right)
        rows.append(dict(id=t['id'],sig=t['sig'],first=index,pages=len(t['lines'])+2))
        index+=len(t['lines'])+2
    return rows
def make():
    from 书卷 import style,hills
    items=lessons(verify=True); out=HERE/'board.pdf'
    ink=style()+':root{--mountain:'+hills()+'}'
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/'raw.pdf'
        stats=get_pdf('<style>'+STYLE+ink+'</style><body>'+''.join(slides(t) for t in items)+'</body>',FIT,src)
        print('min font sizes', [min(x for x in a if x) for a in zip(*stats)])
        p=fitz.open(src)
        for pg in p:pg.set_cropbox(fitz.Rect(0,0,1200,675))
        at=1; toc=[]
        for t in items:
            toc.append([1,t['name'],at]);at+=len(t['lines'])+2
        p.set_toc(toc);p.set_metadata(dict(title='大学英语四级翻译真题 · 视频同款｜2018.06—2026.06',author='CET-4 · 汉译英'))
        p.save(out,garbage=4,deflate=True)
    rows=verify_slides(out,items)
    (HERE/'board.json').write_text(json.dumps(dict(sha=sha(out),list=rows),ensure_ascii=False,indent=1)+'\n')
    print(len(p),out.stat().st_size)
if __name__=='__main__':make()
