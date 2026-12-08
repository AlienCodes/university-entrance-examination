"""一套视频的逐屏截图 → 视频同款 PDF（视频一屏 = PDF 一页，顺序同视频）。

输入：<DIR>/大字版/截图/<ID>/screenN.webp|png（check_stills.py 已核：与视频审阅登记逐字节相同），check.json。
这里再独立核一遍：每一屏 sha256 前 16 位 = 登记（不经引擎代码），屏号从 1 连续到 N、N = 登记屏数。
每页 1920×1080 JPEG（4:4:4 不降色度，彩色单词边缘不糊），页面 13.33×7.5 英寸（144 dpi，标准 16:9）。
画质按预算自动挑：四级、六级各一个压缩包、都要 < 2 GB，所以每一级按总屏数分到每页的字节预算（BUDGET），
从 q=88 往下挑第一个装得下的画质（≥ 70，装不下就报错）。
输出 out/<ID>.pdf、out/<ID>.json（中文文件名在发布时用，artifact 里只用 ASCII 名）。环境变量 ID、DIR、STYLE、BUDGET、NAME、LVL。"""
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import img2pdf
from PIL import Image
from pypdf import PdfReader

pid, style, budget, name = os.environ['ID'], os.environ['STYLE'], int(os.environ['BUDGET']), os.environ['NAME']
D = Path(os.environ['DIR'])
shots = D / '大字版' / '截图' / pid
reg = json.loads((D / 'tools' / '画面核查' / '截图审阅通过.json').read_text('utf-8'))[f'{pid}@{style}']['截图']
files = [p for p in shots.iterdir() if p.name.startswith('screen') and p.suffix in ('.webp', '.png')]
files.sort(key=lambda p: int(p.stem[len('screen'):]))           # 数字排序（screen100 在 screen99 后面；按字母排会排到 screen10 前）
nums = [int(p.stem[len('screen'):]) for p in files]
assert nums == list(range(1, len(files) + 1)), f'{pid}：屏号不连续 {nums[:5]}…'
assert sorted(p.name for p in files) == sorted(reg), f'{pid}：截图文件与登记不一致'
for p in files:
    h = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    assert h == reg[p.name], f'{pid} {p.name}：{h} ≠ 登记 {reg[p.name]}'
chk = json.loads(Path('check.json').read_text('utf-8'))
assert chk['屏数'] == len(files) and not chk['不同'] and not chk['问题'] and chk['指纹'] == chk['登记指纹'], chk

imgs = []
for p in files:
    im = Image.open(p)
    im.load()
    assert im.size == (1920, 1080), f'{p.name}：{im.size}'
    imgs.append(im.convert('RGB'))


def enc(im, q):
    b = io.BytesIO()
    im.save(b, 'JPEG', quality=q, subsampling=0, optimize=True)
    return b.getvalue()


LADDER = [88, 86, 84, 82, 80, 78, 76, 74, 72, 70]
sample = imgs[::6]
start = len(LADDER) - 1
for i, q in enumerate(LADDER):                  # 先用 1/6 的屏估，再整套做；整套超了就再降一档
    if sum(len(enc(im, q)) for im in sample) / len(sample) <= budget * 0.97:
        start = i
        break
for q in LADDER[start:]:
    pages = [enc(im, q) for im in imgs]
    if sum(map(len, pages)) <= budget * len(pages):
        break
else:
    sys.exit(f'{pid}：q=70 仍超出每页预算 {budget} 字节')

out = Path('out')
out.mkdir(exist_ok=True)
pdf = out / f'{pid}.pdf'
pdf.write_bytes(img2pdf.convert(pages, layout_fun=img2pdf.get_fixed_dpi_layout_fun((144, 144)), title=name,
                                subject='视频同款：视频一屏 = PDF 一页', creator='四六级听力原文精读 视频同款PDF',
                                nodate=True))
r = PdfReader(str(pdf))
assert len(r.pages) == len(files), (len(r.pages), len(files))
for pg in r.pages:
    w, h = float(pg.mediabox.width), float(pg.mediabox.height)
    assert abs(w - 960) < 0.01 and abs(h - 540) < 0.01, (w, h)
data = pdf.read_bytes()
meta = dict(lvl=os.environ['LVL'], id=pid, name=name, pages=len(files), quality=q, bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(), budget=budget, fingerprint=chk['指纹'], browser=chk['browser'],
            screens_identical=chk['逐字节相同'])
(out / f'{pid}.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), 'utf-8')
print(f'::notice title={pid} PDF::{name}.pdf：{len(files)} 页，q={q}，{len(data) / 1e6:.1f} MB（每页 {len(data) // len(files) // 1024} KB，预算 {budget // 1024} KB）')
