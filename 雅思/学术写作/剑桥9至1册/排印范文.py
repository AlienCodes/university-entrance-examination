"""Print the first-stage manuscript and evidence-based marking booklets from the same locked essays."""
import argparse
from collections import Counter
from contextlib import ExitStack
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata
from zipfile import ZipFile, ZIP_DEFLATED

import fitz
from playwright.sync_api import sync_playwright
from 定稿核对 import BASELINE, ROOT, IDS, RUBRIC, SOURCES, answer_text, inventory, norm, quote_position, require, review

STYLE = (ROOT/'稿本排印.css').read_text()
def esc(s):
    return escape(str(s))
def page_id(key):
    b,t,k=map(int,key.split('-'))
    return f'CAMBRIDGE IELTS {b} · TEST {t} · ACADEMIC WRITING TASK {k}'
def is_small(r):
    return r['id'].endswith('-1')
def pages(r):
    return '、'.join(str(n) for n in r['pdf_pages'])
def dossier_title(r):
    return r['title_zh']
def top(r, suffix):
    return (f'<div class="tag">{esc(page_id(r["id"]))}</div><h1>{esc(dossier_title(r))}</h1>'
            f'<div class="meta">{("小作文" if is_small(r) else "大作文")}　·　{esc(suffix)}　·　原卷 PDF 第 {pages(r)} 页</div>')
def element(title,body,anchors):
    return {'title':title,'body':body,'anchors':list(anchors)}
def article_pages(r,w):
    p=('<section class="prompt"><p lang="en">'+esc(r['prompt_en'])+'</p></section>')
    original=''.join('<p lang="en">'+esc(' '.join(s['en'] for s in gp))+'</p>' for gp in r['paragraphs'])
    english=top(r,'英文范文')+p+'<article class="essay">'+original+'</article>'+f'<p class="subtle">{w} words</p>'
    chinese=top(r,'范文中译')+('<section class="prompt"><p>'+esc(r['prompt_zh'])+'</p></section>')+'<article class="zh">'+''.join('<p>'+esc(''.join(s['zh'] for s in gp))+'</p>' for gp in r['paragraphs'])+'</article>'
    seq = [element('英文范文',english,[r['prompt_en'],*[s['en'] for p in r['paragraphs'] for s in p]])]
    if is_small(r):
        label = '原题核对页'
        sheet = element(label,top(r,label),[r['title_zh']])
        sheet['paper']=(int(r['id'].split('-')[0]), r['pdf_pages'][0])
        seq.append(sheet)
    seq.append(element('范文中译',chinese,[r['prompt_zh'],*[s['zh'] for p in r['paragraphs'] for s in p]]))
    return seq

def grade_pages(r, peer):
    codes=['TA' if is_small(r) else 'TR','CC','LR','GRA']
    note='以下为依据 IELTS 公开评分描述作出的教学估分。正式考试由考官评分。'
    def evidence(v, label, *, repeat_quote=True):
        quote = (f'<p class="english" lang="en">“{esc(v["quote"])}” <span class="ref">〔{esc(quote_position(r,v["quote"]))}〕</span></p>'
                 if repeat_quote else '')
        return quote+f'<p class="comment"><span class="ref">{label}　</span>{esc(v["why"])}</p>'
    def two(i):
        items=[]; snippets=[]
        for j in range(i,i+2):
            c=RUBRIC['criteria'][codes[j]];a=r['primary'][j];b=peer['criteria'][j]
            passages = evidence(b,'原句依据')
            if norm(a['why']) != norm(b['why']):
                passages += evidence(a,'补充说明',repeat_quote=norm(a['quote'])!=norm(b['quote']))
            items.append(f'<div class="criteria keep"><h2>{esc(c["name"])}　{esc(b["band"])} / 9</h2>'
                         f'<p class="ref">{esc(c["en"])}　·　{esc(c["text"])}</p>'+passages+'</div>')
            snippets.extend([b['quote'],b['why']])
            if norm(a['why']) != norm(b['why']):
                snippets.extend([a['quote'],a['why']])
        return ''.join(items), snippets
    a,a_words=two(0); b,b_words=two(2)
    heading_a='任务表现与篇章组织'; heading_b='词汇与语法'
    grade_a=top(r,heading_a)+'<p class="context">'+note+'</p>'+a
    grade_b=top(r,heading_b)+b
    high='图表与原卷对照' if is_small(r) else '题意与论证复核'
    fact=top(r,high)+'<h2 class="assess">逐项核实</h2><ol class="lesson-check">'+''.join('<li>'+esc(x)+'</li>' for x in peer['fact_checks'])+'</ol>'
    primary_checks=[s for s in r['checks'] if s not in peer['fact_checks']]
    if primary_checks:
        fact+='<h2>写作时依据的材料</h2><ul class="lesson-check">'+''.join('<li>'+esc(s)+'</li>' for s in primary_checks)+'</ul>'
    url=RUBRIC['descriptors']+('#page=3' if is_small(r) else '#page=7')
    fact+=f'<p class="source">评分依据　<a href="{esc(url)}">IELTS Writing Band Descriptors，2023年5月版</a>　·　<a href="{esc(RUBRIC["scoring"])}">官方计分说明</a></p>'
    audit = peer['reassessment']
    trial = audit.get('intermediate')
    columns = [('第二版',audit['before'])]
    if trial:
        columns.append(('首次修订',trial['bands']))
    columns.append(('第三版',audit['after']))
    header=''.join('<th>'+label+'</th>' for label,_ in columns)
    comparisons=''.join('<tr><td>'+esc(RUBRIC['criteria'][code]['name'])+'</td>'
                        +''.join(f'<td>{marks[i]}</td>' for _,marks in columns)+'</tr>' for i,code in enumerate(codes))
    summary = (top(r,'本轮复评')+'<p class="context">各列均为本轮依据 IELTS 官方评分描述对相应版本所作的教学估分。</p>'
               +'<table class="bands"><thead><tr><th>评分项目</th>'+header+'</tr></thead>'
               +'<tbody>'+comparisons+'</tbody></table><h2>本题的判断依据</h2><p class="comment">'+esc(audit['note'])+'</p>')
    anchors = [audit['note']]
    if trial:
        summary += '<p class="comment"><span class="ref">首次修订　</span>'+esc(trial['note'])+'</p>'
        anchors.append(trial['note'])
    if audit['changes']:
        example = audit['changes'][audit['example']]
        old,new=example['before_en'],' '.join(example['after_en'])
        summary += ('<h2 class="assess">原句与修订句</h2><p class="ref">第二版</p><p class="english">'+esc(old)
                    +'</p><p class="ref">第三版</p><p class="english">'+esc(new)+'</p><p class="comment">'+esc(example['reason'])+'</p>')
        anchors += [old,new,example['reason']]
    else:
        quote = audit['excerpts'][0]
        summary += '<h2 class="assess">范文原句</h2><p class="english">'+esc(quote)+'</p>'
        anchors.append(quote)
    summary += ('<p class="source assess"><a href="'+esc(url)+'">IELTS Writing Band Descriptors，2023年5月版</a>'
                +'　·　<a href="'+esc(BASELINE['release'])+'">第二版原稿与评分记录</a></p>')
    return [element(heading_a,grade_a,a_words),element(heading_b,grade_b,b_words),
            element(high,fact,[*peer['fact_checks'],*primary_checks]),element('本轮复评',summary,anchors)]

def cleaned(s):
    u=unicodedata.normalize('NFKC',s).replace('\xad','').replace('\u200b','')
    return re.sub(r'\s+','',u).translate(str.maketrans({'’':"'",'‘':"'",'“':'"','”':'"','−':'-','‑':'-','‐':'-'}))

@lru_cache(maxsize=9)
def paper_path(book):
    p=Path(os.environ['IELTS_PAPER_DIR']) / f'{book}.pdf'
    require(sha256(p.read_bytes()).hexdigest()==SOURCES['books'][str(book)]['sha256'], (book,'original book checksum'))
    return p

def adjacent_paper_sheets(doc, sections, starts):
    exhibits=[]
    with ExitStack() as stack:
        books={}
        for item, start in zip(sections,starts,strict=True):
            if 'paper' not in item:
                continue
            b,n=item['paper']
            if b not in books:
                books[b]=stack.enter_context(fitz.open(paper_path(b)))
            source=books[b];original=source[n-1]
            area=fitz.Rect(original.rect)
            # Book 2 is a two-page scan. Its academic Task 1 is the right-hand printed page.
            if b==2:area.x0=area.width/2
            dest=doc[start]
            top=max(w[3] for w in dest.get_text('words') if w[1]<dest.rect.height-65)
            target=fitz.Rect(40,top+11,dest.rect.width-40,dest.rect.height-48)
            dest.show_pdf_page(target,source,n-1,clip=area,keep_proportion=True)
            reference=original.get_pixmap(matrix=fitz.Matrix(.45,.45),clip=area,colorspace=fitz.csGRAY,alpha=False)
            require(min(reference.samples)<100,(b,n,'original prompt ink'))
            printed=dest.get_pixmap(matrix=fitz.Matrix(.6,.6),clip=target,colorspace=fitz.csGRAY,alpha=False)
            require(sum(v<185 for v in printed.samples)>150 and dest.get_xobjects(),(b,n,'paper exhibit visible'))
            # A separate blank sheet at the same scale is an independent check of the exact visible source crop.
            with fitz.open() as control:
                side=control.new_page(width=dest.rect.width,height=dest.rect.height)
                side.show_pdf_page(target,source,n-1,clip=area,keep_proportion=True)
                expected=side.get_pixmap(matrix=fitz.Matrix(.6,.6),clip=target,colorspace=fitz.csGRAY,alpha=False)
                difference=sum(abs(a-b) for a,b in zip(printed.samples,expected.samples,strict=True))/len(printed.samples)
                require(difference<.12,(b,n,'paper display differs from source',difference))
            exhibits.append((start,tuple(target),sha256(printed.samples).hexdigest()))
    return exhibits

def print_bundle(page, bundles, file):
    sections=[s for _,sheets in bundles for s in sheets]
    doc='<html lang="zh-CN"><meta charset="utf-8"><style>'+STYLE+'</style><body>'+''.join('<section class="sheet">'+s['body']+'</section>' for s in sections)+'</body></html>'
    page.set_content(doc,wait_until='load');page.evaluate('document.fonts.ready')
    footer=('<div style="width:100%;margin:0 19mm;border-top:1px solid #adbfbd;display:flex;justify-content:space-between;padding-top:4px;color:#4b646a;font:8px Arial,sans-serif">'
            '<span>CAMBRIDGE IELTS · ACADEMIC WRITING</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')
    raw=page.pdf(prefer_css_page_size=True,print_background=True,display_header_footer=True,header_template='<span></span>',footer_template=footer,tagged=True)
    with fitz.open(stream=raw,filetype='pdf') as result:
        starts=[]
        texts=[]
        for i,p in enumerate(result):
            words=p.get_text('words')
            clip=fitz.Rect(0,0,p.rect.width,p.rect.height-36)
            body=p.get_text(clip=clip);texts.append(cleaned(body))
            require(len(words)>6 and all(-.7<=v[0] and -.7<=v[1] and v[2]<=p.rect.width+.7 and v[3]<=p.rect.height+.7 for v in words),(file.name,i+1,'blank or overset page'))
            if 'CAMBRIDGEIELTS' in cleaned(body[:110]):
                starts.append(i)
        require(len(starts)==len(sections),(file.name,len(sections),len(starts),'section headers'))
        for k,(sec,start) in enumerate(zip(sections,starts,strict=True)):
            end=starts[k+1] if k+1<len(starts) else len(result)
            body=''.join(texts[start:end])
            for quote in sec['anchors']:
                require(cleaned(quote) in body,(file.name,sec['title'],start+1,quote))
        toc=[]; n=0;book_n=None
        for r,sheets in bundles:
            b,t,k=r['id'].split('-')
            if b!=book_n:toc.append([1,f'剑桥雅思 {b}',starts[n]+1]);book_n=b
            toc.append([2,f'Test {t} {"小作文" if k=="1" else "大作文"}　{r["title_zh"]}',starts[n]+1])
            for i,s in enumerate(sheets):
                toc.append([3,s['title'],starts[n+i]+1])
            n+=len(sheets)
        exhibits=adjacent_paper_sheets(result,sections,starts)
        result.set_toc(toc)
        result.set_metadata({'title':file.stem,'subject':'Cambridge IELTS Academic Writing · 英文范文及教学评阅'})
        result.save(file,garbage=4,deflate=True)
        count=len(result)
    with fitz.open(file) as saved:
        require(len(saved)==count and len(saved.get_toc())==len(toc), (file.name,'PDF structure readback'))
        for idx,box,stamp in exhibits:
            im=saved[idx].get_pixmap(matrix=fitz.Matrix(.6,.6),clip=fitz.Rect(box),colorspace=fitz.csGRAY,alpha=False)
            require(sha256(im.samples).hexdigest()==stamp,(file.name,idx+1,'saved original-page pixels'))
    return count

def file_sha(p):
    return sha256(p.read_bytes()).hexdigest()
def build(keys, out):
    out.mkdir(parents=True,exist_ok=True)
    proof=inventory(keys)
    set_books=sorted({int(key.split('-')[0]) for key in keys},reverse=True)
    label='9-1' if len(keys)==72 else keys[0] if len(keys)==1 else f'{set_books[0]}-{set_books[-1]}-selected'
    stem='Cambridge-IELTS-'+label
    essays=[]; assessments=[]
    for key in keys:
        row,peer,n=review(key)
        essays.append((row,article_pages(row,n)));assessments.append((row,grade_pages(row,peer)))
    with sync_playwright() as api:
        exe=os.environ.get('CHROMIUM') or shutil.which('google-chrome') or shutil.which('chromium')
        browser=api.chromium.launch(executable_path=exe,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page()
        authors=out/(stem+'-Model-Answers.pdf'); grades=out/(stem+'-Marking-Reports.pdf')
        counts={p.name:print_bundle(page,data,p) for p,data in [(authors,essays),(grades,assessments)]}
        bundle=out/(stem+'-Manuscripts.zip')
        members={}
        if len(keys)==72:
            with ZipFile(bundle,'w',ZIP_DEFLATED,compresslevel=4) as z:
                with tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR')) as work:
                    for index,(essay,report) in enumerate(zip(essays,assessments,strict=True)):
                        row=essay[0];b,t,k=row['id'].split('-')
                        folder=f'{b}-{t} '+('小作文' if k=='1' else '大作文')
                        per_paper={}
                        for name,unit in [('中英范文.pdf',essay),('范文评分报告.pdf',report)]:
                            pdf=Path(work)/name
                            per_count=print_bundle(page,[unit],pdf)
                            stamp=file_sha(pdf)
                            z.write(pdf,folder+'/'+name)
                            per_paper[name]=dict(pages=per_count,sha256=stamp,bytes=pdf.stat().st_size)
                            members[folder+'/'+name]=stamp
                        proof[index]['folder']=folder
                        proof[index]['files']=per_paper
        browser.close()
    data={'scope':'Academic Writing','rating':'editorial estimate against IELTS public descriptors','rubric':RUBRIC['descriptors'],
          'compared_with':BASELINE['release'],'baseline_manifest_sha256':BASELINE['manifest_sha256'],
          'archive_reference':SOURCES['source_url'],'totals':{'essays':len(keys),'reports':len(keys),'tasks':dict(Counter(k.split('-')[-1] for k in keys))},'lessons':proof}
    record=out/(stem+'-Checks.json');record.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    with ZipFile(bundle,'a' if len(keys)==72 else 'w',ZIP_DEFLATED,compresslevel=4) as z:
        for p in (authors,grades,record):
            z.write(p,p.name);members[p.name]=file_sha(p)
    with ZipFile(bundle) as z:
        require(z.namelist()==list(members),'ZIP file inventory')
        for member, wanted in members.items():
            require(sha256(z.read(member)).hexdigest()==wanted,(member,'archive content differs'))
    sums=out/(stem+'-SHA256SUMS.txt')
    sums.write_text(''.join(file_sha(p)+'  '+p.name+'\n' for p in (authors,grades,record,bundle)))
    print(len(proof),counts,bundle.stat().st_size,bundle,flush=True)
    return bundle
if __name__=='__main__':
    arg=argparse.ArgumentParser();arg.add_argument('--id',action='append');arg.add_argument('--out',required=True,type=Path)
    opts=arg.parse_args();build(opts.id or IDS,opts.out)
