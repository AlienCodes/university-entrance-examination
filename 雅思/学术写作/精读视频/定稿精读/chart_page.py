"""Show the complete approved vector and bilingual question at the largest readable scale."""
import html
import json
from functools import cache
from pathlib import Path
from xml.etree import ElementTree

from edition import RULES, require, sha


@cache
def _certificates():
    return json.loads(Path(__file__).with_name('chart_geometry.json').read_text())['charts']


def _inside(inner, outer):
    x, y, w, h = inner
    left, top, width, height = outer
    return w > 0 and h > 0 and left <= x and top <= y and x+w <= left+width and y+h <= top+height


def geometry_options(row):
    """Return exact source partitions and certified visible windows, in original SVG units."""
    key = row['id']
    svg = row['chart'].read_bytes()
    view = list(map(float, ElementTree.fromstring(svg).attrib['viewBox'].split()))
    require(sha(svg) == row['chart_sha256'], key + ' original chart changed')
    options = [dict(name='original', regions=[dict(role='whole', source=view, visible=view)])]
    certificate = _certificates().get(key)
    if certificate is None:
        return options
    require(certificate['sha256'] == row['chart_sha256'] and certificate['viewbox'] == view,
            key + ' chart geometry belongs to a different SVG')
    whole = certificate['whole']
    require(_inside(whole, view), key + ' invalid outer white margins')
    if whole != view:
        options.append(dict(name='trimmed', regions=[dict(role='whole', source=view, visible=whole)]))
    if panels := certificate.get('panels'):
        x, y, width, height = view
        end = y
        regions = []
        for pane in panels:
            start, stop = pane['range']
            source = [x, start, width, stop-start]
            require(start == end and _inside(pane['visible'], source), key + ' invalid chart section')
            regions.append(dict(role=pane['role'], source=source, visible=pane['visible']))
            end = stop
        roles = [r['role'] for r in regions]
        allowed = (['left','right'], ['shared_header','left','right'],
                   ['left','right','shared_footnote'], ['shared_header','left','right','shared_footnote'])
        require(end == y+height and roles in allowed, key + ' incomplete source partition')
        options.append(dict(name='columns', regions=regions))
    return options


def question_lines(row, script):
    if blocks := script.get('prompt_blocks'):
        return tuple(tuple(block[language] for block in blocks) for language in ('en', 'zh'))
    instruction, translation, minutes, minimum = RULES[row['task']]
    return (
        (f'You should spend about {minutes} minutes on this task.', row['question'],
         instruction, f'Write at least {minimum} words.'),
        (f'建议用时约{minutes}分钟。', script['question_zh'], translation, f'至少写{minimum}词。'),
    )


def page(theme, meta, row, script):
    options = geometry_options(row)
    view = options[0]['regions'][0]['source']
    english, chinese = question_lines(row, script)
    def column(lines, language):
        return (f'<section lang="{language}"><p class="ask">{html.escape(lines[1])}</p>'
                f'<p class="instruction">{html.escape(lines[2])}</p>'
                f'<footer><span>{html.escape(lines[0])}</span> <span>{html.escape(lines[3])}</span></footer></section>')
    attrs = html.escape(json.dumps(dict(view=view, options=options)), quote=True)
    url = html.escape(row['chart'].as_uri(), quote=True)
    return theme.page(STYLE + f'<main class="chartstage" data-geometry="{attrs}">'
        f'<figure class="chartarea" aria-label="{html.escape(row["title"], quote=True)}">'
        f'<div class="viewport"><img src="{url}" alt="{html.escape(row["title"], quote=True)}"></div></figure>'
        f'<article class="questioncopy"><header>{html.escape(meta["paper"])} <b>Writing Task 1</b></header>'
        f'<div class="languages">{column(english, "en")}{column(chinese, "zh-CN")}</div></article></main>')


STYLE = """<style>
.chartstage{position:absolute;inset:0;z-index:20;background:white;color:#142e33;overflow:hidden;isolation:isolate}
.chartstage figure,.chartstage article{position:absolute;margin:0;background:white}
.chartstage .viewport{position:absolute;overflow:hidden;background:white}
.chartstage .viewport img{position:absolute;display:block;max-width:none;max-height:none}
.chartstage .questioncopy{background:#fcfaf4;font-size:var(--main);line-height:1.18;box-sizing:border-box}
.chartstage .questioncopy header{font:700 20px 'ZH Bold',sans-serif;letter-spacing:.45px;color:#506365;margin:0 0 12px}
.chartstage header b{font-family:'Nunito','Inter',sans-serif;font-weight:800;color:#805312;padding-left:14px;margin-left:12px;border-left:2px solid #d9c99e}
.chartstage .languages{display:grid;align-content:start}
.chartstage section{min-width:0}
.chartstage [lang=en]{font-family:'Nunito','Inter',sans-serif}
.chartstage [lang=zh-CN]{font-family:'ZH Regular',sans-serif}
.chartstage p{margin:0;overflow-wrap:break-word}
.chartstage .ask{font-size:var(--main);line-height:1.23;font-weight:700;color:#183438}
.chartstage [lang=zh-CN] .ask{font-family:'ZH Bold',sans-serif;font-weight:700}
.chartstage .instruction{font-size:var(--rule);line-height:1.27;margin-top:8px;color:#324b4e}
.chartstage footer{font-size:var(--notes);line-height:1.3;margin-top:7px;color:#4f605d}
.chartstage.below .questioncopy{left:0;right:0;bottom:0;padding:12px 30px 16px;border-top:2px solid #d9ceaf}
.chartstage.below .questioncopy header{margin-bottom:6px}
.chartstage.below .languages{grid-template-columns:1.15fr 1fr;gap:34px}
.chartstage.beside .questioncopy{right:0;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;padding:28px 34px;border-left:2px solid #d9ceaf}
.chartstage.beside header{margin-bottom:22px}
.chartstage.beside .languages{gap:28px}
.chartstage.beside .instruction{margin-top:18px}
.chartstage.beside footer{margin-top:13px}
</style>"""


FIT = """async () => {
 const main=document.querySelector('.chartstage'), area=main.querySelector('figure'), copy=main.querySelector('article');
 const original=area.querySelector('img'); await original.decode();
 const {view,options}=JSON.parse(main.dataset.geometry), [x,y,w,h]=view;
 if(Math.abs(original.naturalWidth/original.naturalHeight-w/h)>.005) throw Error('Unexpected SVG proportions');
 const W=innerWidth,H=innerHeight,D=devicePixelRatio,pad=7,gap=12;
 const copyElements=[...copy.querySelectorAll('header,p,footer')];
 function apply(b){
   main.className='chartstage '+b.flow;
   main.style.setProperty('--main',b.f+'px');
   main.style.setProperty('--rule',Math.round(b.f*.75)+'px');
   main.style.setProperty('--notes',Math.max(19,Math.round(b.f*.64))+'px');
   copy.style.width=b.cols?b.cols+'px':'';
   copy.querySelector('.languages').style.gridTemplateColumns=b.cols?'':b.ratio+'fr 1fr';
 }
 function fits(){
   const r=copy.getBoundingClientRect();
   if(r.left<-.02 || r.top<-.02 || r.right>W+.02 || r.bottom>H+.02)return false;
   for(const e of copyElements){
     if(e.scrollWidth>e.clientWidth+1)return false;
     const range=document.createRange();range.selectNodeContents(e);
     for(const rect of range.getClientRects()){
       if(rect.height<=0 || rect.top<r.top-.04 || rect.bottom>r.bottom+.04 ||
          rect.left<r.left-.04 || rect.right>r.right+.04)return false;
     }
   }
   return true;
 }
 function arrange(option,fw,fh){
   const sides=option.regions.filter(r=>['whole','left','right'].includes(r.role));
   const header=option.regions.find(r=>r.role==='shared_header');
   const footer=option.regions.find(r=>r.role==='shared_footnote');
   const bands=[header,footer].filter(Boolean),width=fw-2*pad,height=fh-2*pad;
   const rowWidth=sides.reduce((n,r)=>n+r.visible[2],0),rowHeight=Math.max(...sides.map(r=>r.visible[3]));
   const totalHeight=bands.reduce((n,r)=>n+r.visible[3],rowHeight);
   const scale=Math.min((width-(sides.length-1)*gap)/rowWidth,(height-bands.length*gap)/totalHeight,
                        ...bands.map(r=>width/r.visible[2]));
   const drawnHeight=totalHeight*scale+bands.length*gap,drawnWidth=rowWidth*scale+(sides.length-1)*gap;
   const boxes=[];let top=(fh-drawnHeight)/2;
   function box(r,left,upper){
     boxes.push({region:r,left,top:upper,width:r.visible[2]*scale,height:r.visible[3]*scale});
   }
   if(header){
     box(header,(fw-header.visible[2]*scale)/2,top);
     top+=header.visible[3]*scale+gap;
   }
   let left=(fw-drawnWidth)/2;
   for(const r of sides){
     box(r,left,top);
     left+=r.visible[2]*scale+gap;
   }
   if(footer)box(footer,(fw-footer.visible[2]*scale)/2,top+rowHeight*scale+gap);
   return {scale,boxes};
 }
 // A change smaller than floating-point layout precision leaves the original composition in place.
 function compare(a,b){
   if(Math.abs(a.scale-b.scale)>1e-7)return b.scale-a.scale;
   return a.rank-b.rank || b.f-a.f || b.cols-a.cols;
 }
 const best=new Map();
 function consider(flow,cols,ratio,f){
   const settings={flow,cols,ratio,f};
   apply(settings);
   if(!fits())return;
   const r=copy.getBoundingClientRect(),fw=cols?r.left:W,fh=cols?H:r.top;
   options.forEach((option,rank)=>{
     const candidate={...settings,fw,fh,option,rank,...arrange(option,fw,fh)};
     const prev=best.get(option.name);
     if(candidate.scale>0 && (!prev || compare(candidate,prev)<0))best.set(option.name,candidate);
   });
 }
 for(const f of [34,32,30,28]){
   for(const ratio of [1.15,1.35,1.55,1.75])consider('below',0,ratio,f);
   for(let cols=400;cols<=900;cols+=20)consider('beside',cols,0,f);
 }
 if(!best.has('original'))throw Error('The complete bilingual question does not fit');
 function whiteOutside(regions,scale){
   if(regions.length===1 && regions[0].visible.every((a,i)=>a===view[i]))return true;
   // Verify the actual approved SVG in this browser, with the fonts and scale used for this frame.
   const cv=document.createElement('canvas'),cw=cv.width=Math.ceil(w*scale),ch=cv.height=Math.ceil(h*scale);
   const ctx=cv.getContext('2d',{willReadFrequently:true});
   ctx.fillStyle='white';ctx.fillRect(0,0,cw,ch);
   ctx.drawImage(original,0,0,w*scale,h*scale);
   const pix=new Uint32Array(ctx.getImageData(0,0,cw,ch).data.buffer);
   const ranges=regions.map(({source,visible})=>({
     end:(source[1]+source[3]-y)*scale,
     l:Math.ceil((visible[0]-x)*scale),r:Math.floor((visible[0]+visible[2]-x)*scale),
     t:Math.ceil((visible[1]-y)*scale),b:Math.floor((visible[1]+visible[3]-y)*scale)
   }));
   let i=0;
   for(let row=0;row<ch;row++){
     while(i+1<ranges.length && row+.5>=ranges[i].end)i++;
     const b=ranges[i],from=row*cw,to=from+cw;
     const filled=row>=b.t && row<b.b;
     for(let p=from;p<(filled?from+b.l:to);p++)if(pix[p]!==0xffffffff)return false;
     if(filled)for(let p=from+b.r;p<to;p++)if(pix[p]!==0xffffffff)return false;
   }
   return true;
 }
 let b;
 for(const candidate of [...best.values()].sort(compare)){
   if(whiteOutside(candidate.option.regions,candidate.scale*D)){b=candidate;break;}
 }
 if(!b)throw Error('No complete chart composition');
 apply(b);area.style.cssText='left:0;top:0;width:'+b.fw+'px;height:'+b.fh+'px';
 const elt=area.firstElementChild.cloneNode(true);area.replaceChildren();
 const panes=[];
 for(const box of b.boxes){
   const {region:r,left,top,width,height}=box;
   const [sx,sy]=r.visible,cell=elt.cloneNode(true),im=cell.firstElementChild;
   cell.style.cssText='left:'+left+'px;top:'+top+'px;width:'+width+'px;height:'+height+'px';
   im.style.cssText='left:'+((x-sx)*b.scale)+'px;top:'+((y-sy)*b.scale)+'px;width:'+(w*b.scale)+'px;height:'+(h*b.scale)+'px';
   area.appendChild(cell);await im.decode();
   const a=area.getBoundingClientRect(),ir=im.getBoundingClientRect(),c=cell.getBoundingClientRect();
   if(c.left<a.left-.04 || c.right>a.right+.04 || c.top<a.top-.04 || c.bottom>a.bottom+.04 ||
      ir.left>c.left+.04 || ir.top>c.top+.04 || ir.right<c.right-.04 || ir.bottom<c.bottom-.04 ||
      Math.abs(ir.width/ir.height-w/h)>.001 || im.currentSrc!==original.currentSrc)throw Error('Figure outside its viewport');
   panes.push({...r,pixels:[c.left,c.top,c.width,c.height].map(n=>Math.round(n*D))});
 }
 if(!fits())throw Error('Bilingual question exceeded its final bounds');
 return {source_viewbox:view,views:panes,canvas:[W*D,H*D],scale:b.scale*D,
         original_scale:best.get('original').scale*D,layout:b.flow,composition:b.option.name,font_css:b.f,complete:true};
}"""


def check(page, row, script):
    layout = page.evaluate(FIT)
    key = row['id']
    require(layout['canvas'] == [3840,2160] and layout['complete'], key + ' invalid chart canvas')
    for language, lines in zip(('en','zh-CN'), question_lines(row, script)):
        block = page.locator(f'.questioncopy [lang="{language}"]')
        printed = [block.locator(s).inner_text() for s in ('footer span:first-child', '.ask', '.instruction', 'footer span:last-child')]
        require(printed == list(lines), key + ' differs from the complete ' + language + ' question')
    expected = next(option['regions'] for option in geometry_options(row) if option['name'] == layout['composition'])
    require(len(layout['views']) == len(expected) and layout['scale']+1e-6 >= layout['original_scale'],
            key + ' chart is incomplete or smaller than the original')
    for pane, region in zip(layout['views'], expected):
        require(all(pane[k] == v for k,v in region.items()), key + ' uncertified chart viewport')
        px,py,pw,ph = pane['pixels']
        vw,vh = pane['visible'][2:]
        require(0 <= px < px+pw <= 3840 and 0 <= py < py+ph <= 2160 and
                abs(pw-vw*layout['scale']) <= 1 and abs(ph-vh*layout['scale']) <= 1, key + ' distorted chart panel')
    return dict(**layout, chart_sha256=row['chart_sha256'])
