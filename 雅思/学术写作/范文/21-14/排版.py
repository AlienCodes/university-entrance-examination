"""Build both editions from 范文.json using Chromium, PyMuPDF and python-docx."""
import argparse
import json
import re
import shutil
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

import fitz
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Mm, Pt, RGBColor
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--edition', choices=['21-14', '13-10'], default='21-14')
edition_name = parser.parse_args().edition if __name__ == '__main__' else '21-14'
HERE = Path(__file__).resolve().parent.parent / edition_name
STEM = f'Cambridge-IELTS-Academic-{edition_name}-Writing'
BOOK_RANGE = edition_name.replace('-', '–')
TITLE = f'剑桥雅思学术类写作范文 · 第{BOOK_RANGE}册'
DESCRIPTORS = 'https://ielts.org/cdn/Guides/ielts-writing-band-descriptors.pdf'
EDITION = json.loads((HERE / '范文.json').read_text())
NOTE = f'{len(EDITION)} 篇原创英文范文，以 IELTS Academic Writing 的 Band 9 公开标准为写作目标。每道题附中文题意，原题链接可查看英文要求及小作文原图。'
INDEX_PAGES = (len(EDITION) + 31) // 32
PAGES = INDEX_PAGES + len(EDITION)



def key(item):
    return f"B{item['book']}T{item['test']}W{item['task']}"


def words(s):
    return re.findall(r"[A-Za-zÀ-ÿ0-9]+(?:[’'.,-][A-Za-zÀ-ÿ0-9]+)*", s)


def count(item):
    return len(words(' '.join(item['paragraphs'])))


def groups():
    for start in range(0, len(EDITION), 32):
        yield EDITION[start:start+32]


def link_label(item):
    label = '查看英文原题与图表' if item['task'] == 1 else '查看英文原题'
    if 'source_pdf_page' in item:
        return f"{label} · PDF 第 {item['source_pdf_page']} 页"
    return label


def toc_rows(items):
    rows = []
    for a,b in zip(items[::2],items[1::2]):
        book = a['book']
        t = a['test']
        first_test = t == (5 if book == 12 else 1)
        cells = ''.join(f'<td><a href="#{key(x)}">{escape(x["title"])} <em>{EDITION.index(x)+INDEX_PAGES+1:02}</em></a></td>' for x in (a,b))
        rows.append(f'<tr class="{"first" if first_test else ""}"><th>{book if first_test else ""}</th><th>{t}</th>{cells}</tr>')
    return ''.join(rows)


CSS = """
@page{size:A4;margin:0}
*{box-sizing:border-box}
body{margin:0;color:#1e2f36;font-family:"Noto Sans CJK SC",sans-serif}
section{position:relative;width:210mm;height:296.7mm;break-after:page;padding:18mm 20mm 19mm}
section:last-child{break-after:auto}
header{border-top:1.8mm solid #286354;padding-top:4mm;color:#286354;display:flex;justify-content:space-between;font:600 10pt "DejaVu Sans"}
h1{font-size:25pt;line-height:1.25;letter-spacing:-.6pt;margin:9mm 0 3.5mm}
.list h1{margin:7mm 0 1.8mm}
.brief{font-size:11pt;line-height:1.65;margin:0;color:#40565c}
.list .brief{font-size:10pt}
.meta{font:600 9.2pt "DejaVu Sans";color:#286354;letter-spacing:.45pt;margin:8mm 0 4.6mm;padding-top:3.8mm;border-top:.28mm solid #a8bdb4}
.copy p{font:12.7pt/1.42 "Bitstream Charter","Liberation Serif",serif;margin:0 0 3.7mm;color:#192728;orphans:2;widows:2}
footer{position:absolute;bottom:13mm;left:20mm;right:20mm;border-top:.25mm solid #bacbc5;padding-top:3mm;color:#516861;display:flex;align-items:center;justify-content:space-between;font-size:8.7pt}
a{color:#245d50;text-decoration:none}
footer a{text-decoration:underline}
table{border-collapse:collapse;width:100%;table-layout:fixed;font-size:9.6pt;line-height:1.37;margin-top:5.8mm}
th,td{text-align:left;padding:2.55mm 1.35mm;vertical-align:middle}
thead th{font:600 9pt "DejaVu Sans";color:#45665c;border-bottom:.4mm solid #789f90}
thead th:first-child{width:12mm}
thead th:nth-child(2){width:12mm}
thead th:nth-child(3){width:69mm}
tbody tr.first{border-top:.35mm solid #95afa2}
tbody tr{border-bottom:.15mm solid #dbe3df}
em{font:9pt "DejaVu Sans";color:#516861;margin-left:1mm}
"""


def build_pdf():
    sections = []
    for i, group in enumerate(groups()):
        n = i + 1
        other = '' if INDEX_PAGES == 1 else f'<a href="#index{3-n}">第 {17 if n==1 else 21}–{14 if n==1 else 18} 册目录</a>'
        sections.append(f'<section class="list" id="index{n}"><header><span>IELTS ACADEMIC WRITING</span><span>{BOOK_RANGE}</span></header><h1>学术类写作范文</h1><p class="brief">{NOTE}</p><div class="meta">CONTENTS &nbsp; / &nbsp; BOOKS {group[0]["book"]}–{group[-1]["book"]}</div><table><thead><tr><th>Book</th><th>Test</th><th>Task 1</th><th>Task 2</th></tr></thead><tbody>{toc_rows(group)}</tbody></table><footer><a href="{DESCRIPTORS}">IELTS 写作评分标准</a>{other}<span>{n:02} / {PAGES}</span></footer></section>')
    for i,r in enumerate(EDITION):
        k = r['task']
        paras = ''.join(f'<p>{escape(p)}</p>' for p in r['paragraphs'])
        sections.append(f'<section id="{key(r)}"><header><span>CAMBRIDGE IELTS &nbsp; {r["book"]}</span><span>TEST {r["test"]} &nbsp; / &nbsp; TASK {k}</span></header><h1>{escape(r["title"])}</h1><p class="brief">{escape(r["brief"])}</p><div class="meta">MODEL {"REPORT" if k==1 else "ESSAY"} &nbsp; / &nbsp; {count(r)} WORDS</div><div class="copy" lang="en-GB">{paras}</div><footer><a href="{escape(r["source"])}">{link_label(r)}</a><a href="#index{1+i//32}">返回本册目录</a><span>{i+INDEX_PAGES+1:02} / {PAGES}</span></footer></section>')
    html = '<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><title>'+TITLE+'</title><style>'+CSS+'</style><body>'+''.join(sections)+'</body></html>'
    with TemporaryDirectory() as tmp:
        raw = Path(tmp) / 'print.pdf'
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox'])
            page = browser.new_page()
            page.set_content(html)
            page.evaluate('document.fonts.ready')
            overflow = page.locator('section').evaluate_all("""pages => pages.filter(p => (p.querySelector('.copy') || p.querySelector('table')).getBoundingClientRect().bottom + 5 > p.querySelector('footer').getBoundingClientRect().top).map(p => p.id)""")
            if overflow:
                raise ValueError(f'Content overlaps footer on {overflow}')
            page.pdf(path=str(raw), prefer_css_page_size=True, print_background=True)
            browser.close()
        with fitz.open(raw) as doc:
            assert len(doc) == PAGES
            toc = [[1, f"目录 · 第{g[0]['book']}–{g[-1]['book']}册", n] for n, g in enumerate(groups(), 1)]
            for i,r in enumerate(EDITION,INDEX_PAGES+1):
                if r['task']==1 and r['test']==(5 if r['book']==12 else 1):
                    toc.append([1,f"第 {r['book']} 册",i])
                if r['task']==1:
                    toc.append([2,f"Test {r['test']}",i])
                toc.append([3,f"Task {r['task']}  {r['title']}",i])
            doc.set_toc(toc)
            doc.set_metadata({'title':TITLE,'subject':f'{len(EDITION)} original Academic Writing model answers','keywords':f'IELTS Academic, Cambridge {BOOK_RANGE}, writing'})
            doc.save(HERE/(STEM+'.pdf'),garbage=4,deflate=True)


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


def style_setup(style, size, family, rgb):
    style.font.name=family
    style.font.size=Pt(size)
    style.font.color.rgb=RGBColor.from_string(rgb)
    style._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')


def build_word():
    doc=Document()
    doc.core_properties.title=TITLE
    doc.core_properties.author='Academic Writing'
    section=doc.sections[0]
    section.page_width,section.page_height=Mm(210),Mm(297)
    section.top_margin,section.bottom_margin=Mm(19),Mm(18)
    section.left_margin=section.right_margin=Mm(21)
    normal=doc.styles['Normal']
    style_setup(normal,12,'Georgia','192728')
    normal.paragraph_format.space_after=Pt(8)
    normal.paragraph_format.line_spacing=1.18
    for style,size in [('Title',26),('Heading 1',20),('Heading 2',15)]:
        style_setup(doc.styles[style],size,'Calibri','245D50')
    foot=section.footer.paragraphs[0]
    foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    foot.add_run(f'Cambridge IELTS Academic Writing  ·  {BOOK_RANGE}     /     ').font.size=Pt(9)
    num=OxmlElement('w:fldSimple')
    num.set(qn('w:instr'),'PAGE')
    foot._p.append(num)
    for j,group in enumerate(groups()):
        p=doc.add_heading(f"学术类写作范文 · 第 {group[0]['book']}–{group[-1]['book']} 册",level=1)
        p.paragraph_format.page_break_before=bool(j)
        bookmark(p,'Index'+str(j+1),100+j)
        doc.add_paragraph(NOTE)
        table=doc.add_table(rows=0,cols=3)
        table.alignment=WD_TABLE_ALIGNMENT.CENTER
        table.style='Light Shading Accent 1'
        table.autofit=False
        widths=[23,65,78]
        for col,w in zip(table.columns,widths):col.width=Mm(w)
        for rowno in range(-1,len(group)//2):
            cells=table.add_row().cells
            for cell,w in zip(cells,widths):cell.width=Mm(w)
            if rowno==-1:
                for c,s in zip(cells,['册 / Test','Task 1','Task 2']):c.text=s
            else:
                a,b=group[rowno*2:rowno*2+2]
                cells[0].text=f"{a['book']} / {a['test']}"
                for c,x in zip(cells[1:],(a,b)):
                    wlink(c.paragraphs[0],x['title'],key(x),True)
            for c in cells:
                for cp in c.paragraphs:
                    cp.paragraph_format.space_after=Pt(1.5)
                    cp.paragraph_format.line_spacing=1.05
        wlink(doc.add_paragraph(),'IELTS 写作评分标准',DESCRIPTORS)
    for i,r in enumerate(EDITION):
        p=doc.add_heading(f"Book {r['book']}   /   Test {r['test']}   /   Task {r['task']}",level=1)
        p.paragraph_format.page_break_before=True
        bookmark(p,key(r),i+1)
        doc.add_heading(r['title'],level=2)
        doc.add_paragraph(r['brief'])
        doc.add_paragraph(f"Model {'report' if r['task']==1 else 'essay'}  ·  {count(r)} words")
        for body in r['paragraphs']:
            doc.add_paragraph(body)
        p=doc.add_paragraph()
        wlink(p,link_label(r),r['source'])
        p.add_run('     ·     ')
        wlink(p,'返回本册目录','Index'+str(1+i//32),True)
    doc.save(HERE/(STEM+'.docx'))


if __name__=='__main__':
    first, last = map(int, edition_name.split('-'))
    assert [(r['book'],r['test'],r['task']) for r in EDITION] == [
        (b,t,k) for b in range(first,last-1,-1) for t in (range(5,9) if b==12 else range(1,5)) for k in (1,2)]
    for r in EDITION:
        assert count(r) >= (150 if r['task']==1 else 250) and len(r['paragraphs'])>=3
    build_pdf()
    build_word()
