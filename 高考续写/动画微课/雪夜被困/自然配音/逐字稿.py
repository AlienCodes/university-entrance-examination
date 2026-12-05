"""Export the exact spoken lesson in editable and printable form."""
from pathlib import Path
import argparse,html,re,shutil,json
from playwright.sync_api import sync_playwright
from 详讲编排 import edition
here=Path(__file__).resolve().parent
h=html.escape
def export(out):
    out.mkdir(parents=True,exist_ok=True)
    cues,lines=edition();md=['# 雪夜被困 · 中文讲解逐字稿','', '2026 新课标Ⅰ卷读后续写｜原男老师讲解，Aiden 示范英文。斜体中文供看字幕时对照。',''];blocks=[]
    previous=None
    for c,seq in zip(cues,lines,strict=True):
        chapter=c['chapter'];n=c['num'];key=(chapter,n)
        if key!=previous:
            label=chapter if not n else f'{chapter} · 第{n if n<7 else n-6}句'
            head=label+('　'+c['heading'] if n else '')
            md+=['## '+head,''];blocks.append('<h2>'+h(head)+'</h2>');previous=key
        if c['kind']=='evidence':
            md+=['> '+c['locator']+'　'+c['sourceEn'],'>','> '+c['sourceZh'],'']
            blocks.append('<div class="src"><small>'+h(c['locator'])+'</small><div lang="en">'+h(c['sourceEn'])+'</div>'+h(c['sourceZh'])+'</div>')
        elif c['kind']=='sourceOverview':
            for en,zh in c['sourcePairs']:
                md+=['> '+c['locator']+'　'+en,'>','> '+zh,'']
                blocks.append('<div class="src"><small>'+h(c['locator'])+'</small><div lang="en">'+h(en)+'</div>'+h(zh)+'</div>')
        elif c['kind']=='contrast':
            for label,(en,zh) in [('第一种写法',c['before']),('对照写法',c['after'])]:
                md+=['> '+label+'　'+en,'>','> '+zh,'']
                blocks.append('<div class="src"><small>'+h(label)+'</small><div lang="en">'+h(en)+'</div>'+h(zh)+'</div>')
        u=[c['en']] if seq=='整句' else seq
        for part in u:
            if not isinstance(part,str):continue
            if re.search('[a-zA-Z]',part):
                zh=c['zh'] if seq=='整句' else c['phraseZh'][part]
                md+=['**Aiden**　'+part,'','*'+zh+'*','']
                blocks.append('<div class="en"><small>Aiden · 英文示范</small><div lang="en">'+h(part)+'</div><div>'+h(zh)+'</div></div>')
            else:
                md+=[part,''];blocks.append('<p>'+h(part)+'</p>')
    (out/'雪夜被困-讲解逐字稿.md').write_text('\n'.join(md))
    css='''@page{size:A4;margin:18mm 19mm 17mm}body{font:11pt/1.75 "Noto Sans CJK SC",sans-serif;color:#193933}h1,h2{font-family:"Noto Serif CJK SC",serif}h1{font-size:27pt;margin:2mm 0}h2{font-size:15pt;border-top:1px solid #bac8bc;padding-top:4mm;margin:7mm 0 2mm;break-after:avoid}p{margin:2.6mm 0;orphans:2;widows:2}small{display:block;color:#7e4b2d;font:9pt "Noto Sans CJK SC"}[lang=en]{font:13pt/1.35 "Liberation Serif",serif;color:#17342e}.src,.en{padding:2.5mm 4mm;margin:2.5mm 0;break-inside:avoid;border-left:2pt solid #ab7951;background:#f8f5ed;font-size:10pt}.en{border-color:#73937d;background:#edf2ec}.sub{color:#52665a}*{print-color-adjust:exact}'''
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome') or pw.chromium.executable_path,args=['--no-sandbox'])
        page=browser.new_page();page.set_content('<html lang="zh-CN"><meta charset="utf-8"><style>'+css+'</style><h1>雪夜被困 · 讲解逐字稿</h1><p class="sub">2026 新课标Ⅰ卷读后续写　｜　中文讲解与 Aiden 英文示范</p>'+''.join(blocks)+'</html>')
        page.evaluate('()=>document.fonts.ready')
        page.pdf(path=str(out/'雪夜被困-讲解逐字稿.pdf'),print_background=True,prefer_css_page_size=True)
        browser.close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);export(p.parse_args().out)
