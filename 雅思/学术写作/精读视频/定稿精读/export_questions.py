"""Export the exact 48 film question pages, with the original charts and prompts bound by ID."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from PIL import Image
from playwright.sync_api import sync_playwright

import chart_page
from edition import IDS, check_lesson, require, verify
from film import ROOT, local_assets, screens
from package import check_chart_layout


def export(target):
    rows,_ = verify()
    target.parent.mkdir(parents=True,exist_ok=True)
    entries = []
    with ZipFile(target,'w',ZIP_STORED) as bundle, local_assets() as base, sync_playwright() as api:
        browser=api.chromium.launch(executable_path=os.environ.get('CHROMIUM') or shutil.which('google-chrome') or shutil.which('chromium'),
                                    args=['--no-sandbox','--disable-dev-shm-usage'])
        tab=browser.new_page(viewport={'width':1920,'height':1080},device_scale_factor=2)
        tab.goto(base+'/')
        for key in IDS:
            row=rows[key]
            if row['task']!=1:
                continue
            script,_=check_lesson(key,row)
            _,cards=screens(row,script)
            tab.set_content(cards[1][1].replace(ROOT.as_uri(),base),wait_until='load')
            tab.evaluate('document.fonts.ready')
            layout=chart_page.check(tab,row,script)
            check_chart_layout(row,layout)
            require(not tab.evaluate("() => [...document.fonts].filter(f=>f.status==='error').map(f=>f.family)"),key+' font')
            png=tab.screenshot(animations='disabled')
            from io import BytesIO
            with Image.open(BytesIO(png)) as img:
                require(img.size==(3840,2160),key+' 4K output')
                img.verify()
            name=f"剑桥雅思{row['book']}/Test {row['test']}/Writing Task 1 {row['title']}.png"
            bundle.writestr(name,png)
            entries.append(dict(id=key,book=row['book'],test=row['test'],question=row['question'],question_zh=script['question_zh'],
                                file=name,layout=layout,png_sha256=hashlib.sha256(png).hexdigest()))
        browser.close()
        bundle.writestr('题目与题图核验.json',json.dumps(entries,ensure_ascii=False,indent=2)+'\n',compress_type=ZIP_DEFLATED)
    with ZipFile(target) as bundle:
        require(len(entries)==48 and len(bundle.namelist())==49 and bundle.testzip() is None,'Incomplete 4K questions')
        for item in entries:
            require(hashlib.sha256(bundle.read(item['file'])).hexdigest()==item['png_sha256'],item['file'])


if __name__=='__main__':
    export(Path(sys.argv[1]))
