"""校验逐句稿和题图；在本地排印可检索的中英对照 PDF。"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import re
import subprocess
import tempfile
import unicodedata
import zipfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
TEMPLATE = '雅思/学术写作/精读视频/定稿精读/edition.py'
BLOB = '08fd699917790cca56c4eb756564e1e11dd3e72c'
IDS = [f'{b}-{t}-{k}' for b in range(9, 0, -1) for t in range(1, 5) for k in (1, 2)]
PDF_NAME = 'Cambridge-IELTS-9-1-Bilingual-Close-Reading.pdf'
ZIP_NAME = 'Cambridge-IELTS-9-1-Close-Reading-Manuscripts.zip'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(data):
    return sha256(data).hexdigest()


def template_code():
    bundled = BASE / '核验依赖/edition.py'
    if bundled.is_file():
        code = bundled.read_bytes()
    else:
        code = subprocess.check_output(['git', '-C', str(HERE), 'cat-file', 'blob', BLOB])
    from hashlib import sha1
    assert sha1(f'blob {len(code)}\0'.encode() + code).hexdigest() == BLOB
    return code


def load_highlighter():
    virtual = HERE / TEMPLATE
    module = {'__name__': 'verified_edition', '__file__': str(virtual)}
    exec(compile(template_code(), str(virtual), 'exec'), module)
    return module['lexicon_spans']


def verify():
    highlighter = load_highlighter()
    docs = []
    proofs = []
    chart_root = BASE / '高清题图'
    chart_file = chart_root / '清单.json'
    charts = read(chart_file)['charts']
    assert set(charts) == {k for k in IDS if k.endswith('-1')}
    layout = read(HERE/'版式复核.json')
    assert layout['viewport_css_px'] == [1920,1080] and layout['device_scale_factor'] == 2 and set(layout['lessons']) == set(IDS)
    assert layout['modules'][TEMPLATE] == BLOB
    assert sorted(p.stem for p in HERE.glob('[1-9]-[1-4]-[12].json')) == sorted(IDS)
    change_rows = []
    for key in IDS:
        path = HERE / f'{key}.json'
        data = read(path)
        b, t, k = map(int, key.split('-'))
        assert (data['id'], data['book'], data['test'], data['task']) == (key,b,t,k)
        assert data['template'] == ('手账笔记本' if k == 1 else '晴空校园')
        assert digest(data['question'].encode()) == data['question_sha256']
        question = [x for x in data['prompt_blocks'] if x['role'] == 'question']
        assert len(question) == 1 and (question[0]['en'],question[0]['zh']) == (data['question'],data['question_zh'])
        instructions = [x['role'] for x in data['prompt_blocks']]
        assert 'response' in instructions and 'word_limit' in instructions
        if key == '2-3-2':
            assert instructions == ['word_limit', 'question', 'word_limit', 'response']
        else:
            assert instructions[0] == 'time'
        assert data['source']['pdf_page'] > 0
        paragraphs = data['paragraphs']
        reconstructed = '\n\n'.join(' '.join(s['en'] for s in group) for group in paragraphs)
        assert digest(reconstructed.encode()) == data['sha256'], key
        original_path = BASE / '范文' / path.name
        if original_path.exists():
            assert digest(original_path.read_bytes()) == data['source']['bilingual_file_sha256']
            original = read(original_path)
            assert data['question'] == original['prompt_en'] and data['source']['pdf_page'] in original['pdf_pages']
            assert [[s['en'] for s in g] for g in paragraphs] == [[s['en'] for s in g] for g in original['paragraphs']]
            comparisons = [('题干', data['question'], original['prompt_zh'], data['question_zh'])]
            for pn, (old_group, new_group) in enumerate(zip(original['paragraphs'], paragraphs),1):
                comparisons.extend((f'第{pn}段第{sn}句',s['en'],old['zh'],s['zh']) for sn,(old,s) in enumerate(zip(old_group,new_group),1))
            changes = [(c['location'],c['en'],c['previous_zh'],c['zh']) for c in data['translation_changes']]
            assert changes == [(pos,en,old,new) for pos,en,old,new in comparisons if old != new], key
        sentences = screens = terms = 0
        for group in paragraphs:
            assert group
            for s in group:
                sentences += 1
                assert s['parts'] and ' '.join(p['en'] for p in s['parts']) == s['en']
                assert ''.join(p['zh'] for p in s['parts']) == s['zh']
                for p in s['parts']:
                    screens += 1
                    assert p['zh'] and p['words'] and len(p['words']) <= 4, (key,p)
                    spans = highlighter(p)
                    for a,b_end,term,pos,meaning in spans:
                        assert p['en'][a:b_end] == term, (key,term)
                        before = p['en'][:a]
                        after = p['en'][b_end:]
                        assert not re.search(r"[A-Za-z]['’\-]$",before) and not re.match(r"['’\-][A-Za-z]",after), (key,term)
                    terms += len(spans)
        for c in data['translation_changes']:
            assert c['previous_zh'] != c['zh'] and c['reason']
            change_rows.append([key,c['location'],c['en'],c['previous_zh'],c['zh'],c['reason']])
        proof = {'id':key,'json_sha256':digest(path.read_bytes()),'question_sha256':data['question_sha256'],'english_sha256':data['sha256'],'sentences':sentences,'screens':screens,'terms':terms,'changes':len(data['translation_changes'])}
        if k == 1:
            assert data['chart'] == f'../高清题图/SVG/{key}.svg' and data['chart_index'] == '../高清题图/清单.json'
            c = charts[key]
            assert (c['id'],c['book'],c['test'],c['task'],c['question_sha256']) == (key,b,t,k,data['question_sha256'])
            assert c['svg_sha256'] == data['chart_sha256']
            for fmt in ('svg','png'):
                assert c[fmt] == f'{fmt.upper()}/{key}.{fmt}'
                assert digest((chart_root/c[fmt]).read_bytes()) == c[fmt+'_sha256'], key
            proof['chart_sha256'] = c['svg_sha256']
        else:
            assert 'chart' not in data
        visual = layout['lessons'][key]
        fingerprint = digest(json.dumps(paragraphs,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())
        assert visual['template'] == data['template'] and visual['paragraphs_sha256'] == fingerprint
        positions = [(n,pi) for n,s in enumerate((s for g in paragraphs for s in g),1) for pi,_ in enumerate(s['parts'],1)]
        assert positions == [(n,pi) for n,pi,fs,vs,variant in visual['screens']]
        assert all(fs>=64 and vs>=36 and variant in (0,1,2) for n,pi,fs,vs,variant in visual['screens'])
        docs.append(data)
        proofs.append(proof)
    with (HERE/'译文修订.tsv').open(encoding='utf-8-sig',newline='') as handle:
        assert list(csv.reader(handle,delimiter='\t'))[1:] == change_rows
    plan=read(HERE/'PDF分页.json')
    panels={d['id']:[] for d in docs}
    changed=[]
    starts={}
    for page_number,page in enumerate(plan['pages'],3):
        if page.get('section')=='changes':
            starts.setdefault(f'audit-{page["book"]}',page_number)
            changed.extend((key,i) for key,i in page['audit'])
        else:
            key=page['id']
            if page['question']:
                assert key not in starts
                starts[key]=page_number
            panels[key].extend(page['rows'])
    assert starts==plan['starts'] and len(starts)==81
    assert all(panels[p['id']]==list(range(p['screens'])) for p in proofs)
    assert changed==[(d['id'],i) for d in docs for i in range(len(d['translation_changes']))]
    return docs, proofs


def manifest(proofs):
    charts = BASE/'高清题图/清单.json'
    return {
        'edition':'剑桥雅思学术写作第9至1册·精读译稿第一版',
        'source_edition':'2ac0b9b',
        'highlighter':{'path':TEMPLATE,'git_blob':BLOB,'function':'lexicon_spans'},
        'chart_index_sha256':digest(charts.read_bytes()),
        'change_log_sha256':digest((HERE/'译文修订.tsv').read_bytes()),
        'layout_check_sha256':digest((HERE/'版式复核.json').read_bytes()),
        'pagination_sha256':digest((HERE/'PDF分页.json').read_bytes()),
        'lessons':proofs,
    }


CSS = """
@page { size:A4 portrait; margin:0 }
* {box-sizing:border-box}
html,body {margin:0; padding:0;background:white;color:#192c32;font-family:"Noto Sans CJK SC",sans-serif}
.sheet {position:relative;width:210mm;height:297mm;padding:12mm 16mm 15mm;break-after:page;overflow:hidden;--accent:#11665f;--faint:#eaf4f0;--edge:#a9ccc1}
.sheet:last-child{break-after:auto}
.sheet[data-task="2"]{--accent:#3e5181;--faint:#eef0f7;--edge:#c6cae0}
header{display:flex;align-items:baseline;justify-content:space-between;border-bottom:2px solid var(--accent);padding-bottom:6px;color:var(--accent);font-size:12px;line-height:1.35}
.badge{font-weight:700;letter-spacing:.08em} .details{font-family:"Liberation Sans",sans-serif;font-size:13px}
h1{font-weight:700;font-size:25px;line-height:1.38;margin:12px 0 12px;letter-spacing:.015em}
.main{position:absolute;left:16mm;right:16mm;top:35mm;bottom:16mm;overflow:visible}
footer{position:absolute;left:16mm;right:16mm;bottom:8mm;display:flex;justify-content:space-between;border-top:1px solid #c8d2d3;padding-top:4px;font-size:10.5px;color:#576a70}
.prompt{border-bottom:1px solid var(--edge);padding-bottom:7px;margin-bottom:8px}
.block{padding:3.2px 0}
.block .en{font-family:"Liberation Serif","Noto Serif CJK SC",serif;font-size:16px;line-height:1.24;white-space:pre-line}
.block .zh{font-size:12.4px;line-height:1.48;margin-top:2px;color:#445960}
.block.question{border-left:3px solid var(--accent);padding:8px 12px;margin:5px 0;background:var(--faint)}
.block.question .en{font-size:18px;line-height:1.3}.block.question .zh{font-size:14px;color:#223b44;padding-top:3px}
.source{font-size:10.5px;line-height:1.5;color:#56686e;margin:4px 0 0}.figure{width:100%;object-fit:contain;object-position:center top;display:block}
.row{display:grid;grid-template-columns:minmax(0,1.48fr) minmax(0,1fr);column-gap:14px;align-items:start;border-bottom:1px solid #d9e2e2;padding:8px 0}
.position{font-size:10px;line-height:1.4;color:var(--accent);font-weight:600;margin-bottom:4px;letter-spacing:.03em}
.left .en{font:17px/1.38 "Liberation Serif","Noto Serif CJK SC",serif}
.left .zh{font-size:13px;line-height:1.57;margin-top:6px}
mark{background:var(--faint);color:var(--accent);box-shadow:inset 0 -1px var(--edge);font-weight:600}
.right{border-left:2px solid var(--edge);padding-left:11px}
.entry+.entry{margin-top:4px}
.entry .term{display:block;color:var(--accent);font:600 15px/1.25 "Liberation Serif","Noto Serif CJK SC",serif}
.entry .meaning{font-size:12px;line-height:1.44;color:#324952}.entry .pos{color:#51656a;font-size:10.5px;margin-right:5px}
.contents h1{font-size:28px}.contents .main{top:38mm}
.toc-columns{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.chapter{margin:0 0 8px}.chapter h2{margin:0 0 3px;color:var(--accent);font-size:15px;line-height:1.45;border-bottom:1px solid var(--edge);padding-bottom:2px}
.toc-item{display:grid;grid-template-columns:36px 1fr 22px;gap:3px;align-items:baseline;line-height:1.45;margin:2px 0;font-size:11.4px}
.change{border-bottom:1px solid #d9e2e2;padding:8px 0}.change .ref{font-size:11px;color:var(--accent);font-weight:600}.change .en{font:16px/1.27 "Liberation Serif",serif;margin:3px 0 5px}.change .translation{display:grid;grid-template-columns:32px 1fr;gap:4px;font-size:12.7px;line-height:1.48;margin:2px 0}.change .label{font-size:11px;color:#496d72}.change .new{color:#163f3b}.change .why{color:#51666a}.toc-audit{color:var(--accent)}
.toc-key,.toc-num{font-family:"Liberation Sans",sans-serif;font-size:11.2px;color:#51666a}.toc-num{text-align:right}
"""


def escape(value):
    return html.escape(str(value),quote=True)


def row_html(p, label, highlighter):
    last = 0
    highlighted = []
    for start,end,term,_,_ in highlighter(p):
        highlighted.extend((escape(p['en'][last:start]),'<mark>'+escape(term)+'</mark>'))
        last = end
    highlighted.append(escape(p['en'][last:]))
    entries = ''.join(f'<div class="entry"><span class="term">{escape(term)}</span><div class="meaning"><span class="pos">{escape(pos)}</span>{escape(meaning)}</div></div>' for term,pos,meaning in p['words'])
    return f'<div class="row"><div class="left"><div class="position">{label}</div><div class="en">{"".join(highlighted)}</div><div class="zh">{escape(p["zh"])}</div></div><div class="right">{entries}</div></div>'


def payload(d, figures, highlighter):
    blocks = ''.join(f'<div class="block {b["role"]}"><div class="en">{escape(b["en"])}</div><div class="zh">{escape(b["zh"])}</div></div>' for b in d['prompt_blocks'])
    source = d['source']
    locate = f'原卷 · {source["paper"]} · PDF 第{source["pdf_page"]}页'
    blocks = f'<div class="prompt">{blocks}<div class="source">{escape(locate)} {escape(source.get("note",""))}</div></div>'
    img = ''
    if d['task'] == 1:
        chart = figures/f'{d["id"]}.png'
        img = 'data:image/png;base64,' + base64.b64encode(chart.read_bytes()).decode('ascii')
    panels = []
    for pi, group in enumerate(d['paragraphs'],1):
        for si, s in enumerate(group,1):
            total = len(s['parts'])
            for fi,p in enumerate(s['parts'],1):
                label = f'第{pi}段 · 第{si}句' + (f' · 分屏 {fi}/{total}' if total>1 else '')
                panels.append(row_html(p,label,highlighter))
    return {'id':d['id'],'title':d['title'],'book':d['book'],'test':d['test'],'task':d['task'],'prompt':blocks,'image':img,'rows':panels}


PAGINATE = """async lessons => {
 const sheets = [], rect = e=>e.getBoundingClientRect();
 function begin(d,first) {
   const sheet=document.createElement('section');sheet.className='sheet';sheet.dataset.task=d.task;
   sheet.innerHTML='<header><span class="badge">剑桥雅思 · 学术写作</span><span class="details"></span></header><h1></h1><main class="main"></main><footer><span></span><span class="folio"></span></footer>';
   sheet.querySelector('.details').textContent='Cambridge IELTS '+d.book+' · Test '+d.test+' · Writing Task '+d.task;
   sheet.querySelector('h1').textContent=d.title;
   sheet.querySelector('footer span').textContent=d.id+' · '+(first?'原题与作答要求':'逐句精读');
   document.body.append(sheet);
   let meta={id:d.id,question:first,rows:[]};
   sheets.push(meta);
   return [sheet.querySelector('.main'),meta];
 }
 for (const d of lessons) {
   let [main,meta]=begin(d,true); main.insertAdjacentHTML('beforeend',d.prompt);
   if (d.image) {
     const img=new Image();img.className='figure';img.src=d.image;main.append(img);await img.decode();
     const height=rect(main).bottom-rect(img).top-3;
     if(height<200)throw Error(d.id+' figure space '+height);
     img.style.height=height+'px';
     [main,meta]=begin(d,false);
   }
   for (let i=0;i<d.rows.length;i++) {
     main.insertAdjacentHTML('beforeend',d.rows[i]);const row=main.lastElementChild;
     if(rect(row).bottom>rect(main).bottom-1) {
       row.remove();
       [main,meta]=begin(d,false);main.append(row);
       if(rect(row).bottom>rect(main).bottom-1)throw Error(d.id+' row '+i+' too tall');
     }
     meta.rows.push(i);
   }
 }
 for(const p of document.querySelectorAll('.sheet')){
   const main=p.querySelector('main'),footer=p.querySelector('footer');
   if(rect(p.querySelector('h1')).bottom>rect(main).top+1 || rect(main).bottom>=rect(footer).top)throw Error('page headings '+p.innerText.slice(0,80));
   for(const el of p.querySelectorAll('.en,.zh,.right,.left,.term,.meaning,.source,.figure')) {
     const b=rect(el);
     if(b.left<rect(main).left-1||b.right>rect(main).right+1||b.bottom>rect(main).bottom+1||el.scrollWidth>el.clientWidth+1) throw Error('overflow '+el.innerText.slice(0,70));
   }
 }
 return sheets;
}"""


def change_payload(docs):
    changes=[]
    for d in docs:
        for i,c in enumerate(d['translation_changes']):
            def line(label,value,style=''):
                return f'<div class="translation {style}"><span class="label">{label}</span><span>{escape(value)}</span></div>'
            lines=line('原译',c['previous_zh'])+line('终稿',c['zh'],'new')+line('依据',c['reason'],'why')
            markup=f'<article class="change"><div class="ref">{d["id"]} · {escape(c["location"])}</div><div class="en">{escape(c["en"])}</div>{lines}</article>'
            changes.append({'id':d['id'],'index':i,'html':markup})
    return changes


AUDIT_PAGES = """records=>{
 const pages=[];
 let book,main,meta;
 function begin(n){
   const sheet=document.createElement('section');sheet.className='sheet';
   sheet.innerHTML='<header><span class="badge">剑桥雅思 · 学术写作</span><span class="details">译文修订</span></header><h1></h1><main class="main"></main><footer><span>精读终稿与已发布译文对照</span><span class="folio"></span></footer>';
   sheet.querySelector('h1').textContent='第'+n+'册 · 译文修订';document.body.append(sheet);
   main=sheet.querySelector('main');meta={section:'changes',book:n,audit:[]};pages.push(meta);
 }
 for(const c of records){
   const n=Number(c.id.split('-')[0]);if(n!==book){book=n;begin(n)}
   main.insertAdjacentHTML('beforeend',c.html);const r=main.lastElementChild;
   if(r.getBoundingClientRect().bottom>main.getBoundingClientRect().bottom-1){
     r.remove();begin(n);main.append(r);
     if(r.getBoundingClientRect().bottom>main.getBoundingClientRect().bottom-1)throw Error('revision too tall '+c.id);
   }
   for(const e of r.querySelectorAll('span,.en'))if(e.scrollWidth>e.clientWidth+1)throw Error('revision too wide '+c.id);
   meta.audit.push([c.id,c.index]);
 }
 return pages;
}"""


def toc_html(groups,starts,page):
    def group(book,docs):
        entries = ''.join(f'<div class="toc-item" data-target="{d["id"]}"><span class="toc-key">{d["id"]}</span><span>{escape(d["title"])}</span><span class="toc-num">{starts[d["id"]]}</span></div>' for d in docs if d['book']==book)
        pointer=f'audit-{book}'
        entries+=f'<div class="toc-item toc-audit" data-target="{pointer}"><span class="toc-key">附录</span><span>本册译文修订</span><span class="toc-num">{starts[pointer]}</span></div>'
        return f'<div class="chapter"><h2>第{book}册</h2>{entries}</div>'
    cols = ''.join('<div>'+''.join(group(b,groups['docs']) for b in books)+'</div>' for books in groups['cols'])
    return f'<section class="sheet contents"><header><span class="badge">剑桥雅思 · 学术写作</span><span class="details">Cambridge IELTS 9–1</span></header><h1>精读译稿目录</h1><main class="main"><div class="toc-columns">{cols}</div></main><footer><span>题号按册、Test、Writing Task 编排</span><span>第 {page} 页</span></footer></section>'


def pdf_text_check(path,docs,pages,starts,figures):
    import fitz
    from PIL import Image
    def opaque(image):
        if image.mode=='RGB':return image
        rgba=image.convert('RGBA')
        alpha=rgba.getchannel('A')
        if alpha.getextrema()==(255,255):return rgba.convert('RGB')
        paper=Image.new('RGB',rgba.size,'white')
        paper.paste(rgba,mask=alpha)
        return paper
    def check_diagram(doc,page,key):
        images=page.get_images(full=True)
        assert len(images)==1,key
        xref,mask=images[0][:2]
        pix=fitz.Pixmap(doc,xref)
        if pix.colorspace.n!=3:pix=fitz.Pixmap(fitz.csRGB,pix)
        embedded=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
        if mask:
            alpha=fitz.Pixmap(doc,mask)
            embedded.putalpha(Image.frombytes('L',(alpha.width,alpha.height),alpha.samples))
        with Image.open(figures/f'{key}.png') as source:
            assert embedded.size==source.size,key
            for y in range(0,source.height,256):
                strip=(0,y,source.width,min(y+256,source.height))
                assert opaque(embedded.crop(strip)).tobytes()==opaque(source.crop(strip)).tobytes(),(key,y)
        assert any(r.width>70 and r.height>40 for r in page.get_image_rects(xref)),key
    def norm(s):
        return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('\u00ad','')
    by_id = {d['id']:d for d in docs}
    panel_list = {d['id']:[p for g in d['paragraphs'] for s in g for p in s['parts']] for d in docs}
    with fitz.open(path) as pdf:
        assert len(pdf) == len(pages)+2 and len(pdf.get_toc()) == 92
        from pypdf import PdfReader
        reader=PdfReader(path)
        page_numbers={pg.indirect_reference.idnum:i for i,pg in enumerate(reader.pages,1)}
        links=[page_numbers[a.get_object()['/Dest'][0].idnum] for i in (0,1) for a in reader.pages[i]['/Annots']]
        link_ids=[k for b in range(9,0,-1) for k in [*(d['id'] for d in docs if d['book']==b),f'audit-{b}']]
        assert len(links)==81 and links==[starts[k] for k in link_ids]
        for n,page in enumerate(pdf):
            words = page.get_text('words')
            assert len(words)>8 and page.rect.width-1 < 595.3 < page.rect.width+1
            assert all(-.2 <= x[0]<x[2] <= page.rect.width+.2 and -.2<=x[1]<x[3]<=page.rect.height+.2 for x in words)
            pix=page.get_pixmap(matrix=fitz.Matrix(.22,.22),colorspace=fitz.csGRAY)
            assert min(pix.samples)<150, n+1
            txt=norm(page.get_text())
            assert f'第{n+1}页' in txt,n+1
            if n<2:continue
            info=pages[n-2]
            if info.get('section')=='changes':
                for key,seq in info['audit']:
                    c=by_id[key]['translation_changes'][seq]
                    for v in (key,c['location'],c['en'],c['previous_zh'],c['zh'],c['reason']):assert norm(v) in txt,(n+1,key,v)
                continue
            key=info['id']; d=by_id[key]
            checks=[d['title'],key]
            if info['question']:
                checks.extend(v for b in d['prompt_blocks'] for v in (b['en'],b['zh']))
                if d['task']==1:check_diagram(pdf,page,key)
            for ix in info['rows']:
                p=panel_list[key][ix]
                checks.extend((p['en'],p['zh']))
                checks.extend(v for term,pos,meaning in p['words'] for v in (term,pos+meaning))
            for content in checks:
                assert norm(content) in txt,(n+1,key,content)
        for key,start in starts.items():
            text=norm(pdf[start-1].get_text())
            marker='第'+key.removeprefix('audit-')+'册 · 译文修订' if key.startswith('audit-') else key
            assert norm(marker) in text
    return len(pages)+2


def print_pdf(docs,output,figures,work,chromium=None):
    import fitz
    from playwright.sync_api import sync_playwright
    highlighter = load_highlighter()
    work.mkdir(parents=True,exist_ok=True)
    all_pages=[]
    starts={}
    fragments=[]
    base=f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>{CSS}</style><body></body></html>'
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1000,'height':1260})
        page.emulate_media(media='print')
        for book in range(9,0,-1):
            page.set_content(base)
            units=[payload(d,figures,highlighter) for d in docs if d['book']==book]
            rendered=page.evaluate(PAGINATE,units)
            first=len(all_pages)+3
            for ix,item in enumerate(rendered,first):
                if item['question']:starts[item['id']]=ix
            page.evaluate("(start) => document.querySelectorAll('.folio').forEach((e,i)=>e.textContent='第 '+(i+start)+' 页')",first)
            path=work/f'book-{book}.pdf'
            page.pdf(path=str(path),print_background=True,prefer_css_page_size=True,display_header_footer=False)
            with fitz.open(path) as part: assert len(part)==len(rendered)
            all_pages.extend(rendered);fragments.append(path)
        page.set_content(base)
        audit=page.evaluate(AUDIT_PAGES,change_payload(docs))
        first=len(all_pages)+3
        for ix,item in enumerate(audit,first):
            starts.setdefault(f'audit-{item["book"]}',ix)
        page.evaluate("(start) => document.querySelectorAll('.folio').forEach((e,i)=>e.textContent='第 '+(i+start)+' 页')",first)
        revisions=work/'revisions.pdf'
        page.pdf(path=str(revisions),print_background=True,prefer_css_page_size=True)
        with fitz.open(revisions) as part: assert len(part)==len(audit)
        all_pages.extend(audit);fragments.append(revisions)
        toc_markup=''.join(toc_html({'docs':docs,'cols':cols},starts,i) for i,cols in enumerate(([[9,8,7],[6,5]],[[4,3],[2,1]]),1))
        page.set_content(base.replace('<body></body>','<body>'+toc_markup+'</body>'))
        links=page.evaluate("""() => [...document.querySelectorAll('.sheet')].map(p=>{
          const box=p.getBoundingClientRect(), end=p.querySelector('main').getBoundingClientRect().bottom;
          return [...p.querySelectorAll('.toc-item')].map(e=>{
            const r=e.getBoundingClientRect();if(r.bottom>end)throw Error('contents overflow');
            return [e.dataset.target,(r.left-box.left)*.75,(r.top-box.top)*.75,(r.right-box.left)*.75,(r.bottom-box.top)*.75]
          })})""")
        toc=work/'contents.pdf';page.pdf(path=str(toc),print_background=True,prefer_css_page_size=True)
        browser.close()
    from pypdf import PdfWriter
    from pypdf.annotations import Link
    writer=PdfWriter()
    for path in [toc,*fragments]:
        writer.append(str(path),import_outline=False)
    for number,group in enumerate(links):
        height=float(writer.pages[number].mediabox.height)
        for key,x0,y0,x1,y1 in group:
            writer.add_annotation(number,Link(rect=(x0,height-y1,x1,height-y0),target_page_index=starts[key]-1))
    writer.add_outline_item('精读译稿目录',0)
    for b in range(9,0,-1):
        group=[d for d in docs if d['book']==b]
        parent=writer.add_outline_item(f'剑桥雅思第{b}册',starts[group[0]['id']]-1)
        for d in group:
            writer.add_outline_item(f'{d["id"]}  {d["title"]}',starts[d['id']]-1,parent=parent)
    appendix=writer.add_outline_item('译文修订',starts['audit-9']-1)
    for b in range(9,0,-1):
        writer.add_outline_item(f'第{b}册 · 译文修订',starts[f'audit-{b}']-1,parent=appendix)
    writer.add_metadata({'/Title':'剑桥雅思学术写作第9至1册 · 精读译稿','/Subject':'72篇原题、逐句中英对照与语境词义','/Keywords':'IELTS, Academic Writing, Cambridge IELTS, bilingual close reading'})
    writer.write(str(output));writer.close()
    (work/'pagination.json').write_text(json.dumps({'pages':all_pages,'starts':starts}),encoding='utf-8')
    count=pdf_text_check(output,docs,all_pages,starts,figures)
    print(f'已打开并逐页核验 PDF，共{count}页，72个题目目录链接、9个修订目录链接。',flush=True)


def build_zip(out,pdf):
    charts=BASE/'高清题图'
    index=read(charts/'清单.json')['charts']
    path=out/ZIP_NAME
    items={f'精读译稿/{k}.json':HERE/f'{k}.json' for k in IDS}
    for name in ('README.md','核验与排印.py','精读清单.json','译文修订.tsv','版式复核.json','PDF分页.json'):
        items['精读译稿/'+name]=HERE/name
    items['高清题图/清单.json']=charts/'清单.json'
    for c in index.values():
        for fmt in ('svg','png'):
            items['高清题图/'+c[fmt]]=charts/c[fmt]
    items[pdf.name]=pdf
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        def store(member,data):
            info=zipfile.ZipInfo(member,date_time=(2020,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644 << 16
            archive.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
        for member in sorted(items):
            store(member,items[member].read_bytes())
        store('核验依赖/edition.py',template_code())
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None and len(archive.namelist())==len(items)+1
        for member,source in items.items():assert digest(archive.read(member))==digest(source.read_bytes()),member
        assert archive.read('核验依赖/edition.py')==template_code()
    print(f'已验证下载包，共{len(items)+1}个文件。',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf',type=Path,help='排印 PDF 的输出目录')
    parser.add_argument('--check-pdf',type=Path,help='用正式分页表逐页核验已有 PDF')
    parser.add_argument('--zip',action='store_true',help='打包已校验的 PDF、逐篇稿与高清题图；与 --pdf 同用')
    parser.add_argument('--seal',action='store_true',help='用已核验的逐篇稿与图件重建精读清单')
    parser.add_argument('--chromium',help='Chromium 可执行文件路径')
    args=parser.parse_args()
    if args.zip and not args.pdf:parser.error('--zip 需要正式题图与 --pdf')
    docs,proofs=verify()
    signed=manifest(proofs)
    manifest_file=HERE/'精读清单.json'
    if args.seal:manifest_file.write_text(json.dumps(signed,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    assert read(manifest_file)==signed
    print(f'{len(proofs)}篇，{sum(p["sentences"] for p in proofs)}句，{sum(p["screens"] for p in proofs)}屏，{sum(p["terms"] for p in proofs)}个语境词条。',flush=True)
    if args.check_pdf:
        plan=read(HERE/'PDF分页.json')
        n=pdf_text_check(args.check_pdf,docs,plan['pages'],plan['starts'],BASE/'高清题图/PNG')
        print(f'已核验{n}页、81个目录链接及36张嵌入题图。',flush=True)
    if args.pdf:
        args.pdf.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            pdf=args.pdf/PDF_NAME
            print_pdf(docs,pdf,BASE/'高清题图/PNG',Path(tmp),args.chromium)
            if args.zip:build_zip(args.pdf,pdf)


if __name__=='__main__':
    main()
