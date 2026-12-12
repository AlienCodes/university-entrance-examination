#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp 内页.html 细节插画.png "$work"
# 课件整页。2026 年 6 月第 1 套开篇谚语。
pdftocairo -png -singlefile -scale-to-x 1174 -scale-to-y 660 -f 3 -l 3 ../../board.pdf "$work/p14"
# 讲义原文的完整第 2 单元，去除同页不相关的第 1 单元和页眉页脚。
pdftocairo -png -singlefile -r 216 -f 6 -l 6 -x 75 -y 1392 -W 1635 -H 780 ../../guide.pdf "$work/p01"
python3 - "$work" <<'PY'
from playwright.sync_api import sync_playwright
from pathlib import Path
from sys import argv
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage','--no-zygote','--disable-gpu'])
    page=b.new_page(viewport={'width':1254,'height':1254},device_scale_factor=1)
    import base64
    w=Path(argv[1])
    html=(w/'内页.html').read_text()
    for name in ('p14.png','p01.png','细节插画.png'):
        html=html.replace(name,'data:image/png;base64,'+base64.b64encode((w/name).read_bytes()).decode('ascii'))
    page.set_content(html,wait_until='load')
    page.evaluate('document.fonts.ready')
    assert page.evaluate('[...document.images].every(i=>i.complete&&i.naturalWidth>0)')
    for id,n in (('board',2),('guide',3)):
        article=page.locator('#'+id)
        bad=article.evaluate("""m=>Array.from(m.querySelectorAll('.head,.tag,.date,.pic,.band,p,h3,footer')).filter(a=>{
          const r=a.getBoundingClientRect(),b=m.getBoundingClientRect()
          return r.left< -10||r.right>b.right+10||r.top<b.top||r.bottom>b.bottom+1||a.scrollWidth>a.clientWidth+3
        }).map(a=>[a.tagName,a.className,a.scrollWidth,a.clientWidth,Math.round(a.getBoundingClientRect().bottom-m.getBoundingClientRect().top)])""")
        assert not bad, (id,bad)
        article.screenshot(path='0%d.png'%n)
    b.close()
PY
for n in 02 03; do
  magick "$n.png" -colorspace sRGB -strip -sampling-factor 4:4:4 -quality 96 -interlace Plane "../$n.jpg"
done
