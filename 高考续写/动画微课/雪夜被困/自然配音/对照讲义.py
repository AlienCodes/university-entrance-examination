"""Print the bilingual evidence and the teaching notes used on screen, grouped by paragraph."""
from pathlib import Path
from html import escape as h
import json
import shutil
import sys
from playwright.sync_api import sync_playwright
from 详讲编排 import evidence,edition

STYLE = """
@page { size:A4; margin:0; }
* { box-sizing:border-box; } body { margin:0; color:#173934; -webkit-print-color-adjust:exact; print-color-adjust:exact; font:10pt/1.47 "Noto Sans CJK SC",sans-serif; }
section { height:297mm; padding:15mm 18mm 15mm; position:relative; break-after:page; }
section:last-child { break-after:auto; }
header { font-size:9pt; letter-spacing:.05em; color:#45645e; padding-bottom:3mm; border-bottom:1px solid #c7d2c7; }
h1 { margin:5mm 0 1mm; font: bold 22pt "Noto Serif CJK SC",serif; } h2 {font: bold 14.3pt/1.4 "Noto Serif CJK SC",serif; margin:1.7mm 0 3mm;}
p {margin:0;} article { margin-top:5mm; } .card {background:#f6f1e6;padding:2.7mm 3.5mm;border-left:2pt solid #ac6335;}
.model { background:#ebf1e9; border-color:#537768; margin-top:2mm; }
.loc { font-weight:650;font-size:8.2pt;color:#526c63; } .en {font:12.2pt/1.26 "Liberation Serif",serif;color:#1b312e;margin:1mm 0;}
.cn {font-size:9.2pt;line-height:1.36;} .reason {margin:2mm 0 0; line-height:1.52;} .sub {color:#566d64;}
footer {position:absolute;bottom:9mm;left:18mm;right:18mm;border-top:1px solid #d3dcd3;padding-top:1.6mm;font-size:8pt;color:#566e63;}
.group + .group {border-top:1px solid #cbd6ca;padding-top:3mm;margin-top:4mm}
.wrapup {margin:6mm 0 0; padding:4mm 5mm; border:1pt solid #d5dccc;}
"""
def bilingual(label,english,chinese,model=False):
    return f'<div class="card {"model" if model else ""}"><div class="loc">{h(label)}</div><p class="en" lang="en">{h(english)}</p><p class="cn">{h(chinese)}</p></div>'

def render(path):
    notes,source=evidence()
    q,_=edition()
    applied={c['num']:c for c in q if c['kind']=='evidence'}
    def page(title,body,pg):
        return f'<section><header>高考英语　/　读后续写　　　2026 新课标Ⅰ卷</header><h1>{h(title)}</h1>{body}<footer>雪夜被困　·　原文与续写逐句对照　　　　　　　　　　{pg} / 7</footer></section>'
    body='<p class="sub">读完原文，先在草稿纸上留下三个问题：人怎么走？车怎么办？圣诞计划最终怎样？</p>'
    for n,r in enumerate(notes['overview'],1):
        body+=f'<article><h2>{h(r["question"])}</h2>'
        if r.get('given'):
            for ix,(en,zh) in enumerate(zip(source['开头语'],source['开头语译文'],strict=True),1):
                body+=bilingual(f'题给第{ix}段段首',en,zh,ix==2)
        else: body+=bilingual('原文第4段同一个完整长句 · '+('冒号前' if n==1 else '冒号后'),r['quote'],r['zh'])
        body+=f'<p class="reason">{h(r["answer"])}</p></article>'
    pages=[page('先找出原文留下的问题',body,1)]
    for pg,start in enumerate(range(1,12,2),2):
        body=''
        for n in range(start,min(start+2,12)):
            c=applied[n];r=notes['sentences'][n-1]
            paragraph=1 if n<=6 else 2; index=n if n<=6 else n-6
            body+=f'<article class="group"><div class="loc">续写第{paragraph}段 · 段内第{index}句</div><h2>{h(r["q"])}</h2>'
            body+=bilingual(c['locator'],c['sourceEn'],c['sourceZh'])
            body+=bilingual('范文接写',c['en'],''.join(z for _,z in c['pairs']),True)
            body+=f'<p class="reason">{h(r["spoken"])}</p></article>'
        if start==11:
            body+='<div class="wrapup"><h2>收笔，再检查这三件事</h2><p>人是否到了多伦多、见到了男友？车是否从雪沟转移到了三天后能取回的地方？热饮和耐心倾听，是否在回礼和告别中得到了回应？</p><p class="reason">试着换一个细节：如果你安排的是修车店，先找出后面哪一句也必须改。能说清这一点，就掌握了这篇续写的前后照应。</p></div>'
        title=f'把第{start}、{start+1}句对回原文' if start<11 else '把最后一句对回原文'
        pages.append(page(title,body,pg))
    html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>雪夜被困 · 原文与续写逐句对照</title><style>'+STYLE+'</style><body>'+''.join(pages)+'</body></html>'
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome') or p.chromium.executable_path,args=['--no-sandbox'])
        page_=b.new_page();page_.set_content(html);page_.emulate_media(media='print')
        page_.evaluate('()=>document.fonts.ready')
        overlap=page_.evaluate("()=>[...document.querySelectorAll('section')].filter(s=>s.querySelector('footer').getBoundingClientRect().top<s.querySelector('footer').previousElementSibling.getBoundingClientRect().bottom+4).map(s=>s.querySelector('h1').innerText)")
        assert not overlap,overlap
        page_.pdf(path=str(path),print_background=True,prefer_css_page_size=True);b.close()

if __name__=='__main__':
    render(Path(sys.argv[1]))
