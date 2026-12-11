"""Typeset five square shop images using pages from the published course ZIP."""
import argparse
import base64
import hashlib
from io import BytesIO
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile

import fitz
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ZIP_SHA256 = '5bd4aa7be033f9fd7eb58fce85aee4b3b18b8c9a659aebeec2dedcd2e40e8d1f'
SMALL = '9-1 小作文/01 视频同款精读.pdf'
LARGE = '9-1 大作文/'
PAGES = {
    'map': (SMALL, 3, None),
    'screen': (SMALL, 5, None),
    'plan': (LARGE + '05 构思步骤讲义.pdf', 4, (44, 137, 550, 246)),
    'step': (LARGE + '02 分步写作讲义.pdf', 4, (47, 207, 550, 349)),
    'syntax': (LARGE + '03 逐句语法分析.pdf', 5, (46, 185, 551, 300)),
    'score': (LARGE + '04 范文评分报告.pdf', 3, (47, 535, 551, 615)),
}
POSTERS = {
    'cover': '01-Overview.jpg',
    'reader': '02-Reading-PDF.jpg',
    'write': '03-Planning-and-Writing.jpg',
    'syntax': '04-Sentence-Grammar.jpg',
    'score': '05-Scoring-Report.jpg',
}


def extract_pages(archive, folder):
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != ZIP_SHA256:
            raise ValueError('Expected the published 72-lesson five-PDF edition')
    with ZipFile(archive) as package:
        for name, (member, number, crop) in PAGES.items():
            with fitz.open(stream=package.read(member), filetype='pdf') as pdf:
                page = pdf[number-1]
                rect = fitz.Rect(crop) if crop else page.rect
                if name == 'map':
                    source, = page.get_image_info()
                    assert max(source['width'], source['height']) == 7680
                    rect = fitz.Rect(source['bbox'])
                scale = min(2400/rect.width, 1800/rect.height)
                page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=rect, alpha=False).save(folder/(name+'.png'))


LAYOUT = """() => {
  const poster = document.querySelector('article.show');
  const box = poster.getBoundingClientRect();
  const walker = document.createTreeWalker(poster, NodeFilter.SHOW_TEXT);
  const outside = [];
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (!node.nodeValue.trim()) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const rect of range.getClientRects()) {
      if (rect.left < box.left-1 || rect.right > box.right+1 ||
          rect.top < box.top-1 || rect.bottom > box.bottom+1) {
        outside.push(node.nodeValue.trim());
      }
    }
  }
  return {width:box.width, height:box.height, outside,
          loaded:[...poster.querySelectorAll('img')].every(im => im.complete && im.naturalWidth>0)};
}"""


def export(archive, output, chromium):
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
        folder = Path(tmp)
        extract_pages(archive, folder)
        html = (HERE/'商品图.html').read_text(encoding='utf-8')
        assets = {'hero': HERE/'纸雕猛犸象.png', **{key:folder/(key+'.png') for key in PAGES}}
        for key, path in assets.items():
            data = base64.b64encode(path.read_bytes()).decode('ascii')
            html = html.replace('src="'+key+'.png"', 'src="data:image/png;base64,'+data+'"')
        browser = playwright.chromium.launch(executable_path=chromium, headless=True,
                                              args=['--no-sandbox', '--disable-dev-shm-usage', '--force-color-profile=srgb'])
        page = browser.new_page(viewport={'width':900, 'height':900}, device_scale_factor=2)
        page.set_content(html, wait_until='load')
        for poster, filename in POSTERS.items():
            page.evaluate("key => document.querySelectorAll('article').forEach(el=>el.classList.toggle('show',el.id===key))", poster)
            page.evaluate("() => Promise.all([document.fonts.ready,...Array.from(document.querySelectorAll('article.show img'), im=>im.decode())])")
            layout = page.evaluate(LAYOUT)
            if (layout['width'],layout['height']) != (900,900) or layout['outside'] or not layout['loaded']:
                raise ValueError((filename,layout))
            content = page.screenshot(type='jpeg', quality=95, scale='device', animations='disabled')
            with Image.open(BytesIO(content)) as im:
                assert im.size == (1800,1800) and im.mode=='RGB'
            (output/filename).write_bytes(content)
            print(filename, '1800x1800', len(content), flush=True)
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    args = parser.parse_args()
    export(args.archive, args.output, args.chromium)
