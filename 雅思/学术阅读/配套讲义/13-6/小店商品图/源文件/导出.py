"""Render the shop gallery with the actual C12T1P1 review PDFs and certified video slides."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import fitz
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parent
STAGE = OUTPUT.parent
LESSON = 'C12T1P1'
FOLDER = '12-5-1 软木'
SLIDES_SHA256 = '1ee5eb434405fcc0537581f59d642bead4f4547a36e511d9a768765abe66c05a'
NAMES = ['01-全套文件总览.jpg', '02-视频逐屏讲义.jpg', '03-逐题解析.jpg',
         '04-长难句与写作句式.jpg', '05-跟着视频找讲义.jpg']
ZIP_NAME = 'IELTS-13-6-Shop-Images.zip'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def excerpt(doc, number, dest, bounds=None):
    page = doc[number - 1]
    clip = fitz.Rect(bounds) if bounds else page.rect
    assert page.rect.contains(clip)
    page.get_pixmap(matrix=fitz.Matrix(3, 3), clip=clip, alpha=False).save(dest)

def extracts(slides, work):
    assert sha(slides) == SLIDES_SHA256
    slide_info = json.loads(slides.with_suffix('.slides.json').read_text())
    assert slide_info['pages'] == 41 and slide_info['frames'][6]['screen'] == '第 5 句'
    with fitz.open(slides) as doc:
        for number, name in [(7, 'board'), (2, 'plate')]:
            ref, = doc[number-1].get_images()
            data = doc.extract_image(ref[0])
            assert data['ext'] == 'jpeg'
            assert hashlib.sha256(data['image']).hexdigest() == slide_info['frames'][number-1]['jpeg_sha256']
            (work / (name+'.jpg')).write_bytes(data['image'])
    proof = json.loads((STAGE/'版式核验'/f'{LESSON}-定稿.json').read_text())
    for kind, count, page, clip, snippet, cover, anchor in [
        ('逐题解析', 11, 1, (40, 698, 552, 793), 'proof.png', 'a-cover.jpg', 'NOT GIVEN'),
        ('长难句与写作句式', 3, 3, (45, 380, 546, 454), 'writing.png', 's-cover.jpg', 'The glass is sorted by colour')]:
        path = STAGE/'已排版'/FOLDER/(kind+'.pdf')
        assert sha(path) == proof['files'][path.name]['sha256']
        with fitz.open(path) as doc:
            assert len(doc) == count and anchor in doc[page-1].get_text()
            excerpt(doc, page, work/snippet, clip)
            excerpt(doc, 1, work/cover)

def render(work):
    layout = (HERE/'商品图.html').read_text()
    for path in work.iterdir():
        mime = 'image/png' if path.suffix == '.png' else 'image/jpeg'
        data = base64.b64encode(path.read_bytes()).decode('ascii')
        layout = layout.replace('src="'+path.name+'"', 'src="data:'+mime+';base64,'+data+'"')
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=shutil.which('chromium'), args=['--no-sandbox'])
        page = browser.new_page(viewport={'width':1000, 'height':1000}, device_scale_factor=1.6)
        page.set_content(layout, wait_until='load')
        page.evaluate('document.fonts.ready')
        for index, key in enumerate(('screen', 'answer', 'syntax', 'folder'), 1):
            page.evaluate("""key => {
                for (const m of document.querySelectorAll('main')) m.hidden = m.id !== key;
            }""", key)
            card = page.locator('#'+key)
            geometry = card.evaluate("""m => {
                const active = [...m.children].filter(e => getComputedStyle(e).display !== 'none');
                const edges = e => e.getBoundingClientRect();
                const issues = [...m.querySelectorAll('img')].filter(e=>!e.complete || !e.naturalWidth).map(e=>e.src);
                const content = m.querySelector('.board,.answer-body,.synbody,.folder');
                const foot = m.querySelector('.wordstrip,.answerend,.synfooter,footer');
                const within = [...m.querySelectorAll('p,h1,h2,strong,.cap,.top')].filter(e => e.scrollWidth > e.clientWidth+1 && getComputedStyle(e).display!=='inline');
                return {gap:edges(foot).top-edges(content).bottom, issues, overflow:within.map(e=>e.textContent),
                        outside:active.filter(e=>edges(e).bottom>edges(m).bottom+1).map(e=>e.className)};
            }""")
            print(key, geometry, flush=True)
            assert geometry['gap'] >= 9 and not any(geometry[k] for k in ('issues','overflow','outside'))
            card.screenshot(path=str(OUTPUT/NAMES[index]), type='jpeg', quality=95)
        browser.close()

def main(slides):
    subprocess.run(['magick', str(HERE/'主图原稿.png'), '-colorspace', 'sRGB', '-resize', '1600x1600!',
                    '-strip', '-sampling-factor','4:4:4','-quality','94',str(OUTPUT/NAMES[0])], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        extracts(slides, work)
        render(work)
    with ZipFile(OUTPUT/ZIP_NAME, 'w', ZIP_STORED) as z:
        for name in NAMES:
            path = OUTPUT/name
            with Image.open(path) as im:
                im.load()
                assert im.format == 'JPEG' and im.size == (1600, 1600)
            z.writestr(ZipInfo(name), path.read_bytes())
    with ZipFile(OUTPUT/ZIP_NAME) as z:
        assert z.namelist() == NAMES and z.testzip() is None
        assert all(z.read(n) == (OUTPUT/n).read_bytes() for n in NAMES)

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('slides', type=Path, help='Certified C12T1P1 slide PDF, alongside its .slides.json')
    main(p.parse_args().slides)
