import base64
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

here = Path(__file__).parent
(here/'final').mkdir(exist_ok=True)
(here/'tmp').mkdir(exist_ok=True)
spec = [('overview','01 讲义总览'),('video','02 视频同款PDF'),('writing','03 构思步骤与分步写作'),('grammar','04 逐句语法分析'),('scoring','05 范文评分报告')]
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--disk-cache-dir='+str(here/'tmp')])
    page = browser.new_page(viewport=dict(width=1000,height=1000),device_scale_factor=1.6)
    html=(here/'posters.html').read_text().replace('<link rel="stylesheet" href="posters.css">','<style>'+(here/'posters.css').read_text()+'</style>')
    html=re.sub(r'src="([^"]+\.png)"',lambda m:'src="data:image/png;base64,'+base64.b64encode((here/m.group(1)).read_bytes()).decode()+'"',html)
    page.set_content(html,wait_until='load')
    page.evaluate('document.fonts.ready')
    assert page.locator('img').evaluate_all('(xs)=>xs.every(x=>x.complete && x.naturalWidth>0)')
    for pid,name in spec:
        card = page.locator('#'+pid)
        metrics = card.evaluate("""c=>{
          const p=c.getBoundingClientRect(), f=c.querySelector('footer')?.getBoundingClientRect();
          const last=c.querySelector('.video-body,.write-body,.pair-body,.grammar-body,.score-body')?.getBoundingClientRect().bottom;
          const beyond=[...c.querySelectorAll('p,h1,h2,.file-no,.series,footer')].filter(el=>{const r=el.getBoundingClientRect();return r.left<p.left||r.right>p.right+1||r.bottom>p.bottom+.5||el.scrollWidth>el.clientWidth+2}).map(el=>el.textContent);
          return {footerGap:f?Math.round(f.top-last):0,beyond};
        }""")
        print(pid,metrics,flush=True)
        assert not metrics['beyond'] and metrics['footerGap']>=0, (pid,metrics)
        card.screenshot(path=str(here/'final'/(name+'.jpg')),type='jpeg',quality=96,animations='disabled')
    browser.close()
