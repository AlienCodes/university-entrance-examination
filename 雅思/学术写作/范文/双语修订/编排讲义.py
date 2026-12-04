"""Build the bilingual writing editions, teaching commentary and scoring record from reviewed lesson data."""
import argparse
import base64
import html
import json
import re
import shutil
import tempfile
from pathlib import Path

import fitz
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
ED = ROOT.parent
RUBRIC = 'https://ielts.org/cdn/Guides/ielts-writing-band-descriptors.pdf'
STYLE = """
@page{size:A4;margin:16mm 18mm 19mm}*{box-sizing:border-box}html,body{margin:0}
body{font:10.8pt/1.54 'Noto Sans CJK SC',sans-serif;color:#1e3031}
article,.toc,.fresh{break-before:page}body>:first-child{break-before:auto}
.kicker{font:700 10pt 'Liberation Sans',sans-serif;color:#235b51;border-top:3px solid #235b51;padding-top:3mm;letter-spacing:.4pt}
h1{font-size:23pt;line-height:1.35;margin:4mm 0 3mm;letter-spacing:-.5pt}h2{font-size:14pt;color:#20574d;margin:5mm 0 2mm;line-height:1.4;break-after:avoid}
h3{font-size:11pt;color:#526153;margin:3mm 0 1.5mm;break-after:avoid}p{margin:1mm 0 2.1mm;orphans:2;widows:2}a{color:#256154;text-decoration:underline}
.en{font:12pt/1.4 'Liberation Serif',serif}.essay p{font:13pt/1.46 'Liberation Serif',serif;margin:3mm 0}.intro{color:#4f625d}.question{border-left:2px solid #93b9a8;padding-left:4mm}
.small{font-size:9.1pt;color:#506760}.figure{display:block;width:100%;height:145mm;object-fit:contain;margin:4mm auto 0}
.unit{break-inside:avoid;border-top:.24mm solid #dae3df;padding-top:2.5mm;margin-top:2mm}.unit b{display:block;font:700 8.5pt 'Liberation Sans';color:#36634f}
.unit .en{font-size:12pt;margin:1mm 0}.unit .zh{margin:.8mm 0 2mm;font-size:10.2pt}
.quote{margin:1mm 0 2mm;padding:2.3mm 4mm;background:#f0f4ed;font:italic 12pt/1.43 'Liberation Serif',serif;color:#173a36}
tr{break-inside:avoid}table{width:100%;border-collapse:collapse;font-size:9.7pt;line-height:1.4;margin:2mm 0}
th,td{vertical-align:top;text-align:left;padding:1.8mm 1.5mm;border-bottom:.22mm solid #cedbd3}
th{color:#285248}thead th{background:#edf3ee}.rub{width:100%}.rub th{width:29%}.rub td{white-space:normal}
b.score{font:700 27pt 'Liberation Sans';color:#205d4e}.crit,.pattern,.change{break-inside:avoid}
.crit h2{font-size:13pt}.toc h2{margin:3mm 0 1mm}.toc table{margin-bottom:3mm}.toc td:first-child{width:11%}
.toc td:nth-child(2),.toc td:nth-child(3){width:44.5%}.toc td a{text-decoration:none}

.assessment{font-size:10.5pt;line-height:1.48}.assessment .prompt{color:#3e544e;margin:0 0 2.5mm}
.assessment .overall{margin:1.2mm 0}.assessment b.score{font-size:20pt;vertical-align:middle}
.assessment-title{font-size:12.5pt;margin:2.5mm 0 1mm}
.assessment .crit h3{color:#20574d;margin:2.2mm 0 .8mm;font-size:11pt}
.assessment .location{display:inline;margin-left:4mm;color:#52685f;font-size:8.8pt;font-weight:400}
.assessment .quote{font:11.3pt/1.35 'Liberation Serif',serif;margin:.5mm 0 1mm;padding:1.3mm 3mm}
.assessment .crit{padding-top:.6mm;border-top:.2mm solid #d8e1db}
.assessment .crit p:last-child{margin-bottom:1.4mm}

.sentence-review{font-size:10.2pt;line-height:1.5}
.sentence-card{break-inside:avoid;padding:2.1mm 0 2mm;border-top:.3mm solid #ccdcd4}
.sentence-card h3{margin:0 0 1.1mm;color:#22594b}.sentence-card p{margin:.75mm 0}
.sentence-en{font:12.3pt/1.35 'Liberation Serif',serif}.sentence-zh{color:#445b54}
.sentence-card .marks{color:#20574d;background:#edf3ef;font-size:9pt;padding:.9mm 2mm}
"""
def esc(s):return html.escape(str(s))
def read(path):return json.loads(path.read_text())
def path_for_chart(r):return ROOT/r['chart']
def identity(r):return f"B{r['book']} / Test {r['test']} / Task {r['task']}"
def directions(r):
    if r['task']==1:
        return ('You should spend about 20 minutes on this task.','Summarise the information by selecting and reporting the main features, and make comparisons where relevant. Write at least 150 words.','建议用时20分钟，至少150词。选择并报告主要特征，在适当处作比较。')
    return ('You should spend about 40 minutes on this task.','Give reasons for your answer and include any relevant examples from your own knowledge or experience. Write at least 250 words.','建议用时40分钟，至少250词。说明理由，并结合自己的知识或经历举出相关例子。')
def quoted(s):return '<p class="quote" lang="en">'+esc(s)+'</p>'
def h2(s):return '<h2>'+esc(s)+'</h2>'
def h3(s):return "<h3>"+esc(s)+"</h3>"
def para(s):return '<p>'+esc(s)+'</p>'
def open_article(r,title=None):
    return f'<article id="s{r["id"]}"><div class="kicker">{identity(r)}</div><h1>{esc(title or r["title"])}</h1>'
def sectiontitle(r,s):return '<div class="fresh"><div class="kicker">'+identity(r)+'</div><h2>'+esc(s)+'</h2></div>'
def group_rows(books,rows,mode):
    chunks=[]
    for i in range(0,len(books),4):
        tb=[]
        for b in books[i:i+4]:
            ls=[r for r in rows if r['book']==b]
            tb.append(h2(f'第 {b} 册')+'<table><thead><tr><th>Test</th><th>Task 1 · 小作文</th><th>Task 2 · 大作文</th></tr></thead><tbody>')
            for a,z in zip(ls[::2],ls[1::2],strict=True):
                tb.append(f'<tr><td>{a["test"]}</td>'+''.join(f'<td><a href="#s{v["id"]}">{esc(v["title"])}</a></td>' for v in (a,z))+'</tr>')
            tb.append('</tbody></table>')
        idx=i//4+1
        chunks.append(f'<section class="toc"><div class="kicker">IELTS ACADEMIC WRITING &nbsp; / &nbsp; CONTENTS {idx}</div><h1>{mode}</h1><p class="intro">{descriptions[mode]}</p>'+''.join(tb)+'</section>')
    return ''.join(chunks)
def paragraph_texts(r):return [' '.join(pair[0] for pair in group) for group in r['aligned']]
def criteria_names(r):
    return ['任务完成度（TA）' if r['task']==1 else '任务回应（TR）','连贯与衔接（CC）','词汇运用（LR）','语法多样性与准确性（GRA）']
def case(r):
    time,instructions,zh=directions(r);body=[open_article(r),h2('英文原题'),'<div class="question"><p class="small">'+esc(time)+'</p><p class="en">'+esc(r['question'])+'</p><p class="en">'+esc(instructions)+'</p></div>',h2('题目中译'),para(r['question_zh']),'<p class="small">'+esc(zh)+'</p>']
    if r['task']==1:
        f=path_for_chart(r);mime='image/png' if f.suffix=='.png' else 'image/jpeg'
        body+=['<img class="figure" alt="小作文题图" src="data:'+mime+';base64,'+base64.b64encode(f.read_bytes()).decode()+'">',sectiontitle(r,'英文范文')]
    else:body+=[h2('英文范文')]
    body+=['<div class="essay" lang="en">'+''.join(para(x) for x in paragraph_texts(r))+'</div><p class="small">正文 '+str(r['words'])+' 词</p>',sectiontitle(r,'范文逐句英汉对照')]
    for i,group in enumerate(r['aligned'],1):
        body.append(h3(f'第 {i} 段'))
        for j,(en,cn) in enumerate(group,1):
            body.append(f'<div class="unit"><b>{i}.{j}</b><p class="en">{esc(en)}</p><p class="zh">{esc(cn)}</p></div>')
    body.append('<p class="small"><a href="'+esc(r['source'])+'">核对题目来源</a></p></article>')
    return ''.join(body)
def tutorial(r):
    a,b,c=r['outline'];out=[open_article(r),h2('审题与取舍'),para(a),h2('全文怎么展开'),para(b),h2('一个容易失分的地方'),para(c)]
    out.append(h2('从原句学写法'))
    for i,v in enumerate(r['syntax'],1):
        cn=next((cn for group in r['aligned'] for en,cn in group if en==v['sentence']),None)
        if not cn:
            pairs=[(en,cn) for g in r['aligned'] for en,cn in g if v['sentence'] in en]
            if len(pairs)==1:cn=pairs[0][1]
        assert cn,(r['id'],'syntax missing translation',v['sentence'])
        out+=['<div class="pattern">',h3(f'句式 {i}'),quoted(v['sentence']),para(cn),'<p><strong>主干与修饰</strong>　'+esc(v['breakdown'])+'</p><p><strong>什么时候用</strong>　'+esc(v['use'])+'</p><p><strong>换题仿写</strong></p>',quoted(v['example']),para(v['zh']),'</div>']
    out+=['</article>']
    return ''.join(out)
def rubric_page():
    criteria = [
        ('小作文 · 任务完成度（TA）', '看概述是否抓住最重要的特征，再核对用来支撑概述的趋势、数字、方位或步骤。比较须忠实于题图的对象、单位和时间。'),
        ('大作文 · 任务回应（TR）', '先看题目的每一问是否得到充分回应，再看作者的立场是否清楚、论点是否展开。一个例子能支持哪一步推论，要能从前后文中读出来。'),
        ('连贯与衔接（CC）', '看论述是否容易跟随。段落的先后、段内的信息顺序和代词的指向共同起作用，衔接自然到几乎不引人注意。'),
        ('词汇运用（LR）', '看作者能否灵活而精确地表达题意，包括词义、搭配、语域以及相近概念之间的区别。极少量的小失误对交流的影响应当很小。'),
        ('语法多样性与准确性（GRA）', '看结构能否随表达需要灵活变化，例如用让步从句限制结论，用时态交代先后，或用从句限定比较对象。语法和标点须运用自如，极小的偏误应当罕见。'),
    ]
    parts = ['<section class="fresh"><div class="kicker">IELTS ACADEMIC WRITING</div>',
             '<h1>四项评分怎么看</h1>',
             para('每份记录评的是同册、同一 Test 与 Task 的英文范文。每篇先给四项全文评分和代表性证据，再按段落逐句评析。每句话都附原文、中译和四项证据强度，并解释它在全文中的作用以及措辞、句法如何影响意思。编号与双语范文一致。')]
    for name, explanation in criteria:
        parts.extend([h2(name), para(explanation)])
    parts.extend([h2('逐句记录怎么读'), para('任务、衔接、词汇、语法四栏分别记录本句对各项的支撑强度。2 表示有明确、突出的证据，1 表示恰当完成常规功能，0 表示有影响表达的具体问题，— 表示这一句难以单独判断。'), para('例如，交代图表单位的短句可以准确完成任务，同时对复杂语法的展示有限。雅思的九分量表评整篇。句级标记用于找证据，不用于加总或换算整篇分数。'),
                  '<p><a href="' + RUBRIC + '">IELTS Writing 公开分项评分标准（英文）</a></p></section>'])
    return ''.join(parts)


def sentence_reviews(r):
    out = ['<section class="fresh sentence-review"><div class="kicker">' + identity(r) + '</div>',
           '<h2>逐句评分记录</h2>', para(r['title'])]
    for i, group in enumerate(r['aligned'], 1):
        for j, (en, zh) in enumerate(group, 1):
            key = f"{r['id']}.{i}.{j}"
            note = r['sentence_reviews'][key]
            before, _, after = en.partition(note['anchor'])
            out.extend(['<section class="sentence-card">',
                        '<h3>' + f'第{i}段第{j}句' + '</h3>',
                        '<p class="sentence-en" lang="en">' + esc(before) + '<strong>' +
                        esc(note['anchor']) + '</strong>' + esc(after) + '</p>',
                        '<p class="sentence-zh">' + esc(zh) + '</p>'])
            marks = [f'{name} {score.replace("-", "—")}' for name,score in
                     zip(('任务','衔接','词汇','语法'),note['code'],strict=True)]
            out.extend(['<p class="marks">证据强度　' + '　·　'.join(marks) + '</p>',
                        '<p><b>篇章作用</b>　' + esc(note['role']) + '</p>',
                        '<p><b>表达评析</b>　' + esc(note['analysis']) + '</p></section>'])
    out.append('</section>')
    return ''.join(out)


def report(r):
    final = r['final']
    sentences = [(i, j, en) for i, group in enumerate(r['aligned'], 1)
                 for j, (en, _) in enumerate(group, 1)]
    criteria = final['criteria']
    mean = sum(item['band'] for item in criteria) / len(criteria)
    out = [open_article(r), '<div class="assessment">',
           '<p class="prompt"><strong>题目要求</strong>　' + esc(r['question_zh']) + '</p>',
           '<p class="overall"><strong>教学评分</strong>　<b class="score">' + f'{mean:g} / 9' + '</b></p>',
           para(final['judgement']), '<h2 class="assessment-title">分项依据</h2>']
    for name, item in zip(criteria_names(r), criteria, strict=True):
        quote = item['quote']
        matches = [(i, j, en) for i, j, en in sentences if quote in en]
        if len(matches) != 1 or not quote.strip():
            raise ValueError(f"{r['id']} {name} 的引文无法唯一定位")
        i, j, sentence = matches[0]
        before, _, after = sentence.partition(quote)
        marked = esc(before) + '<strong>' + esc(quote) + '</strong>' + esc(after)
        out.extend(['<section class="crit"><h3>' + esc(name) + '　' + str(item['band']) + ' / 9'
                    + f'<span class="location">第{i}段第{j}句</span></h3>',
                    '<p class="quote" lang="en">' + marked + '</p>', para(item['reason']), '</section>'])
    out.extend(['</div>', sentence_reviews(r), '</article>'])
    return ''.join(out)

descriptions={
 '写作范文与逐句中译':'每篇按原题、英文范文、逐句英汉对照排列。小作文附题图，可先独立作答，再按每句前的编号核对译文。',
 '写作范文逐篇精讲':'每篇从题目限制和材料取舍出发，拆解两句定稿原文，并在不同语境中示范如何迁移。第12册按纸本 Test 5–8 编排。',
 '雅思写作逐篇评分记录':'全篇分项评分与逐句评析。按册、Test 和 Task 查到一篇范文，先读整篇判断，再查每句话的表达与篇章作用。'}
def pdf(rows,mode,path):
    which={'写作范文与逐句中译':case,'写作范文逐篇精讲':tutorial,'雅思写作逐篇评分记录':report}[mode]
    books=list(dict.fromkeys(r['book'] for r in rows))
    contents=group_rows(books,rows,mode)
    if which==report:
        contents += rubric_page()
    content=contents+''.join(which(r) for r in rows)
    with tempfile.TemporaryDirectory() as b, sync_playwright() as pw:
        br=pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox','--disable-dev-shm-usage'])
        pg=br.new_page(); pg.set_content('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>'+mode+'</title><style>'+STYLE+'</style>'+content+'</html>',timeout=120000)
        pg.evaluate('document.fonts.ready')
        assert pg.evaluate('Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)')
        tmp=Path(b)/'raw.pdf';pg.pdf(path=str(tmp),prefer_css_page_size=True,print_background=True);br.close()
        with fitz.open(tmp) as d:
            starts={};toc=[[1,'目录',1]]
            for i,page in enumerate(d):
                txt=' '.join(page.get_text().split())
                match=re.search(r'B(\d+) / Test (\d+) / Task (\d+)',txt)
                if which == report and '四项评分怎么看' in txt:
                    toc.append([1,'四项评分怎么看',i+1])
                if match:starts.setdefault('-'.join(match.groups()),i+1)
                page.insert_text((518,821),f'{i+1} / {len(d)}',fontsize=8,fontname='helv',color=(.29,.37,.33))
            assert list(starts)==[r['id'] for r in rows],(mode,len(starts))
            for r in rows:
                n=starts[r['id']]
                if r['task']==1 and r['test']==(5 if r['book']==12 else 1):toc.append([1,f"第{r['book']}册",n])
                if r['task']==1:toc.append([2,'Test '+str(r['test']),n])
                toc.append([3,'Task '+str(r['task'])+'　'+r['title'],n])
            d.set_toc(toc);d.set_metadata({'title':mode+' · 剑桥雅思'+str(books[0])+'–'+str(books[-1]),'subject':'IELTS Academic Writing','author':'Academic Writing'})
            d.save(path,garbage=4,deflate=True)
    return starts
def wlink(p, label, target, internal=False):
    node = OxmlElement('w:hyperlink')
    if internal:
        node.set(qn('w:anchor'),target)
    else:
        node.set(qn('r:id'),p.part.relate_to(target,RT.HYPERLINK,is_external=True))
    run=OxmlElement('w:r')
    props=OxmlElement('w:rPr')
    col=OxmlElement('w:color')
    col.set(qn('w:val'),'245D50')
    props.append(col)
    run.append(props)
    value=OxmlElement('w:t')
    value.text=label
    run.append(value)
    node.append(run)
    p._p.append(node)


def bookmark(p, name, n):
    first=OxmlElement('w:bookmarkStart')
    first.set(qn('w:id'),str(n))
    first.set(qn('w:name'),name)
    last=OxmlElement('w:bookmarkEnd')
    last.set(qn('w:id'),str(n))
    p._p.insert(1 if p._p.pPr is not None else 0,first)
    p._p.append(last)


def word(rows,path):
    doc=Document();sec=doc.sections[0];sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.left_margin=sec.right_margin=Cm(2.05)
    sec.top_margin=Cm(1.65);sec.bottom_margin=Cm(1.75)
    normal=doc.styles['Normal'];normal.font.size=Pt(10.5);normal.font.name='Liberation Serif'
    normal._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    normal.paragraph_format.space_after=Pt(4);normal.paragraph_format.line_spacing=1.22
    for name in ('Title','Heading 1','Heading 2','Heading 3'):
        style=doc.styles[name];style.font.name='Liberation Sans';style.font.color.rgb=RGBColor.from_string('215649');style._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    doc.core_properties.title='雅思学术写作范文与逐句中译';doc.core_properties.author='Academic Writing';doc.core_properties.comments=''
    doc.add_heading('写作范文与逐句中译',0);doc.add_paragraph(descriptions['写作范文与逐句中译'])
    for b in dict.fromkeys(r['book'] for r in rows):
        heading=doc.add_heading(f'第 {b} 册',2);bookmark(heading,f'Index{b}',b)
        group=[r for r in rows if r['book']==b]
        for a,z in zip(group[::2],group[1::2],strict=True):
            line=doc.add_paragraph(f"Test {a['test']}　")
            wlink(line,a['title'],'Q'+a['id'].replace('-','_'),True)
            line.add_run('　／　')
            wlink(line,z['title'],'Q'+z['id'].replace('-','_'),True)
    for index,r in enumerate(rows,100):
        doc.add_page_break();heading=doc.add_heading(identity(r)+'　'+r['title'],1)
        bookmark(heading,'Q'+r['id'].replace('-','_'),index)
        t,ins,cn=directions(r)
        doc.add_heading('英文原题',2);doc.add_paragraph(t);doc.add_paragraph(r['question']);doc.add_paragraph(ins)
        doc.add_heading('题目中译',2);doc.add_paragraph(r['question_zh']);doc.add_paragraph(cn)
        if r['task']==1:
            f=path_for_chart(r)
            with Image.open(f) as im:w,h=im.size
            doc.add_picture(str(f),width=Cm(min(16.2,13.3*w/h)))
            doc.add_page_break()
        doc.add_heading('英文范文',2)
        for p in paragraph_texts(r):doc.add_paragraph(p)
        doc.add_paragraph('正文 '+str(r['words'])+' 词')
        doc.add_page_break();doc.add_heading(identity(r)+'　逐句英汉对照',2)
        for i,group in enumerate(r['aligned'],1):
            doc.add_heading(f'第 {i} 段',3)
            for j,(en,zh) in enumerate(group,1):
                p=doc.add_paragraph(f'{i}.{j}  '+en);p.paragraph_format.keep_with_next=True;doc.add_paragraph(zh)
        nav=doc.add_paragraph();wlink(nav,'核对题目来源',r['source']);nav.add_run('　·　');wlink(nav,'返回本册目录',f"Index{r['book']}",True)
    doc.save(path)
def model_editions(rows,out):
    for g in ([r for r in rows if r['book']>=14],[r for r in rows if r['book']<14]):
        if not g:continue
        stem=f"Cambridge-IELTS-Academic-{g[0]['book']}-{g[-1]['book']}-Writing"
        pdf(g,'写作范文与逐句中译',out/(stem+'.pdf'));word(g,out/(stem+'.docx'))

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=ROOT/'审校数据');p.add_argument('--output',type=Path,default=ROOT/'成品');p.add_argument('--books',type=int,nargs='+',default=list(range(21,9,-1)));p.add_argument('--only',choices=['models','guide','scores','all'],default='all');args=p.parse_args()
    rows=[r for b in args.books for r in read(args.data/f'{b}.json')];out=args.output;out.mkdir(parents=True,exist_ok=True)
    if args.only in ('models','all'):
        model_editions(rows,out)
    if args.only in ('guide','all'):pdf(rows,'写作范文逐篇精讲',out/'IELTS-Writing-Commentary.pdf')
    if args.only in ('scores','all'):
        from sentence_reviews import attach_reviews
        attach_reviews(rows, ROOT/'逐句评析')
        pdf(rows,'雅思写作逐篇评分记录',out/'IELTS-Writing-Assessment.pdf')
if __name__=='__main__':main()
