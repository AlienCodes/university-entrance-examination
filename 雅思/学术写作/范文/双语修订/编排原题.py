"""Lay out the 96 writing questions in print order, with an embedded visual for each report."""
import base64
import json
import shutil
import tempfile
from html import escape
from pathlib import Path
import fitz
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
ROWS = json.loads((ROOT / '原题索引.json').read_text())
STYLE = """
@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;color:#213632;font:11pt 'Noto Sans CJK SC',sans-serif}
section{position:relative;width:210mm;height:296.8mm;padding:12mm 17mm 15mm;break-after:page}
section:last-child{break-after:auto}header{display:flex;justify-content:space-between;border-top:4px solid #1e5b50;padding:3mm 0 1mm;color:#256450;font-size:10pt}
h1{font-size:20pt;line-height:1.25;margin:2mm 0 4mm}.en{font:13pt/1.42 'Liberation Serif',serif;margin:0 0 2mm}
.rule{font:10.5pt/1.4 'Liberation Serif',serif;color:#3f5550;margin:2mm 0}.hint{font:10pt/1.5 'Noto Sans CJK SC';background:#edf3ee;padding:2.5mm 4mm;margin:4mm 0 2mm}
figure{margin:2mm auto 0;height:153mm;text-align:center}figure img{height:100%;width:100%;object-fit:contain}
footer{position:absolute;bottom:9mm;left:17mm;right:17mm;display:flex;justify-content:space-between;border-top:1px solid #bac9be;padding-top:2mm;font-size:9pt}a{color:#265d50}
"""
def make():
    sections = []
    toc = []
    for index, item in enumerate(ROWS, 1):
        b,t,k = (item[key] for key in ('book','test','task'))
        title = escape(item['title'])
        ident = f'剑桥雅思 {b} · Test {t} · Task {k}'
        if k==1 and t==(5 if b==12 else 1):
            toc.append([1,f'第 {b} 册',index])
        if k==1:
            toc.append([2,f'Test {t}',index])
        toc.append([3,f'Task {k}  {item["title"]}',index])
        chart = ''
        if k==1:
            path=ROOT/item['chart']
            kind='image/png' if path.suffix=='.png' else 'image/jpeg'
            data=base64.b64encode(path.read_bytes()).decode()
            chart=f'<figure><img alt="{title}" src="data:{kind};base64,{data}"></figure>'
        directions = ('Summarise the information by selecting and reporting the main features, and make comparisons where relevant.'
                      if k==1 else 'Give reasons for your answer and include any relevant examples from your own knowledge or experience.')
        word_limit = 150 if k==1 else 250
        minutes = 20 if k==1 else 40
        sections.append(f'<section><header><b>{ident}</b><span>IELTS Academic Writing</span></header>'
                        f'<h1>{title}</h1><p class="rule">You should spend about {minutes} minutes on this task.</p>'
                        f'<p class="en">{escape(item["question"])}</p><p class="rule">{directions} Write at least {word_limit} words.</p>'
                        f'<div class="hint"><b>中文审题</b>　{escape(item["brief"])}</div>{chart}'
                        f'<footer><a href="{escape(item["source"])}">题目来源</a><span>{index} / {len(ROWS)}</span></footer></section>')
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
        page=browser.new_page()
        page.set_content('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>'+STYLE+'</style>'+''.join(sections)+'</html>',timeout=120000)
        page.evaluate('document.fonts.ready')
        assert page.locator('img').count()==48
        assert page.evaluate("""() => [...document.querySelectorAll('img')].every(i=>i.complete && i.naturalWidth>0) && [...document.querySelectorAll('section')].every(s=>(s.querySelector('figure') || s.querySelector('.hint')).getBoundingClientRect().bottom<s.querySelector('footer').getBoundingClientRect().top)""")
        raw=Path(tmp)/'pages.pdf'
        page.pdf(path=str(raw),prefer_css_page_size=True,print_background=True)
        browser.close()
        with fitz.open(raw) as doc:
            assert len(doc)==96 and len(toc)==156
            doc.set_toc(toc);doc.set_metadata({'title':'剑桥雅思 Academic Writing 第21至10册 · 96道写作原题与48幅题图'})
            doc.save(ROOT/'IELTS-21-10-Writing-Questions.pdf',garbage=4,deflate=True)
    for i,r in enumerate(ROWS):
        assert bool(r.get('chart'))==(r['task']==1)
if __name__=='__main__': make()
