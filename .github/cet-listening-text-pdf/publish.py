"""一级（四级或六级）的视频同款 PDF：核对 → 按中文文件名打成一个压缩包 → 发这一级自己的 Release → 下载回来核对。
四级、六级分开（用户 2026-12-08：两个 Release、两个压缩包，不放在一起）。

输入 pdfs/<套>.pdf + <套>.json（render 任务的 artifact）。环境变量 CODE（cet4|cet6）、MODE（release|test…）、GH_REPO、GITHUB_REF_NAME、GITHUB_RUN_ID。
打包用 Python zipfile（不压缩 ZIP_STORED；非 ASCII 文件名自动打 UTF-8 标记，中文 Windows / 手机解压不乱码，踩坑 43）；
资产名只用 ASCII（GitHub 会去掉资产名里的中文，踩坑 123），中文名放在资产的标签里。"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import LEVELS, ZIP_LIMIT, pdf_name, video_name  # noqa: E402

CODE, MODE = os.environ['CODE'], os.environ['MODE']
lvl = next(k for k, v in LEVELS.items() if v['code'] == CODE)
L = LEVELS[lvl]
N = len(L['ids'])
TAG = f'{CODE}-listening-text-pdf'
TITLE = f'{lvl}级听力原文精读 视频同款PDF（{N}套）'
ASSET = f'{CODE.upper()}-listening-text-PDF.zip'
RUN = os.environ.get('RENDER_RUN') or os.environ.get('GITHUB_RUN_ID', '')      # 做 PDF 的那次运行（单独发布时由发布工作流传入）
STAMP = (2026, 12, 8, 0, 0, 0)                    # 压缩包里每个文件的时间固定：同样的 PDF 打出来的包逐字节相同，重跑发布时能认出“已经发过、不用再换”
REPO = os.environ['GH_REPO']


def sha(f):
    h = hashlib.sha256()
    with open(f, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


P = Path('pdfs')
metas = {m['id']: m for m in (json.loads(f.read_text('utf-8')) for f in P.glob('*.json'))}
ids = [i for i in L['ids'] if i in metas]
if MODE == 'release':
    assert sorted(metas) == sorted(L['ids']), f'{lvl}级 PDF 不全：缺 {sorted(set(L["ids"]) - set(metas))}'
from pypdf import PdfReader  # noqa: E402

rows, total_pages = [], 0
for i in ids:
    m, f = metas[i], P / f'{i}.pdf'
    assert m['lvl'] == lvl and m['name'] == pdf_name(lvl, i), m
    assert f.stat().st_size == m['bytes'] and sha(f) == m['sha256'], f'{i}：PDF 与 render 时记录的不同'
    assert len(PdfReader(str(f)).pages) == m['pages'] == m['screens_identical'], f'{i}：页数不对'
    total_pages += m['pages']
    rows.append(m)

folder = TITLE
z = Path(ASSET)
def entry(name, size=0):
    i = zipfile.ZipInfo(name, STAMP)
    i.file_size = size                            # 先给大小：每个 PDF < 4 GB，不写 Zip64 扩展，老解压软件也能打开
    i.compress_type = zipfile.ZIP_STORED
    i.external_attr = 0o644 << 16
    return i


with zipfile.ZipFile(z, 'w', zipfile.ZIP_STORED) as zf:
    for m in rows:
        with open(P / f'{m["id"]}.pdf', 'rb') as src, zf.open(entry(f'{folder}/{m["name"]}.pdf', m['bytes']), 'w') as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
    zf.writestr(entry(f'{folder}/文件清单.txt'), '\n'.join(
        [f'{TITLE}：视频一屏 = PDF 一页（{total_pages} 页）', '', 'PDF 文件名\t页数\t对应视频'] +
        [f'{m["name"]}.pdf\t{m["pages"]}\t{video_name(lvl, m["id"])}' for m in rows]) + '\n')
with zipfile.ZipFile(z) as zf:                   # 打完逐个核对（踩坑 43）
    assert zf.testzip() is None
    infos = zf.infolist()
    want = [f'{folder}/{m["name"]}.pdf' for m in rows] + [f'{folder}/文件清单.txt']
    assert [x.filename for x in infos] == want, '压缩包里的文件名或顺序不对'
    assert all(x.compress_type == zipfile.ZIP_STORED and x.flag_bits & 0x800 for x in infos), '没有 UTF-8 标记或被压缩了'
    for x, m in zip(infos, rows):
        assert x.file_size == m['bytes'], x.filename
size = z.stat().st_size
assert size < ZIP_LIMIT + 50_000_000 and size < 2_000_000_000, f'{ASSET} {size / 1e9:.2f} GB，超过单个附件上限'
zsha = sha(z)
print(f'{ASSET}：{len(rows)} 个 PDF，共 {total_pages} 页，{size / 1e9:.2f} GB，sha256 {zsha}')
for f in P.glob('*.pdf'):
    f.unlink()                                    # 腾磁盘（下载回来核对还要一份）

first, last = rows[0]['id'], rows[-1]['id']
span = f'{int(first[:4])}年{int(first[4:6])}月—{int(last[:4])}年{int(last[4:6])}月'
notes = [
    f'大学英语{lvl}级 听力（Part II Listening）原文逐句精读视频的**视频同款 PDF**：{N} 套（{span}），共 {total_pages} 页。'
    f'**视频一屏 = PDF 一页**，顺序与视频相同：片头，逐句英文、中文翻译、生词短语。',
    '',
    f'**下载 `{ASSET}`**（标签“{TITLE}.zip”），解压后是文件夹“{folder}”，里面 {N} 个 PDF，文件名对应考试（年月 + 第几套），另附“文件清单.txt”。',
    '',
    f'怎么做的：每一套都在生成视频的那个提交（{L["sha"][:7]}）上，用生成视频的同一个截图程序重画全部屏幕，'
    f'与视频生成前审过的截图登记逐张比对，**每一屏都逐字节相同**才做成 PDF。每页 1920×1080（16:9），'
    f'为了让{lvl}级全部 {N} 套放进一个压缩包（GitHub 单个附件 < 2 GB），每套自动挑装得下的最高画质（JPEG 4:4:4）。',
    '',
    f'对应视频：Release `{"cet6-listening-text" if lvl == "六" else "cet4-listening"}`。生成运行：{RUN}。',
    '',
    '| # | PDF 文件名 | 页数 | 画质 | 大小 | 对应视频 |',
    '|---|---|---|---|---|---|',
] + [f'| {k} | {m["name"]}.pdf | {m["pages"]} | q{m["quality"]} | {m["bytes"] / 1e6:.0f} MB | {video_name(lvl, m["id"])} |'
     for k, m in enumerate(rows, 1)] + ['', f'`{ASSET}` sha256：`{zsha}`']
Path('notes.md').write_text('\n'.join(notes) + '\n', 'utf-8')
if MODE != 'release':
    print(f'试跑（{MODE}）：打包、核对都过了，不发布')
    sys.exit(0)


def gh(*a, check=True):
    return subprocess.run(['gh', *a], check=check, capture_output=True, text=True)


label = f'{TITLE}.zip'
old = gh('api', f'repos/{REPO}/releases/tags/{TAG}', check=False)
if old.returncode == 0:
    rel = json.loads(old.stdout)
    same = [x for x in rel['assets'] if x['name'] == ASSET and x['size'] == size and x['label'] == label]
    if same and zsha in (rel.get('body') or ''):  # 已经发过同一个包（逐字节相同）：不动附件，免得正在下载的人断掉
        print(f'Release {TAG} 已有同一个压缩包（sha256 {zsha}），不重复上传：https://github.com/{REPO}/releases/tag/{TAG}')
        sys.exit(0)
    # 重跑：只换附件和说明（铁律 26：发布出错只改发布）
    gh('release', 'upload', TAG, f'{ASSET}#{label}', '--clobber')
    gh('release', 'edit', TAG, '--title', TITLE, '--notes-file', 'notes.md')
else:
    gh('release', 'create', TAG, f'{ASSET}#{label}', '--title', TITLE, '--notes-file', 'notes.md',
       '--target', os.environ['GITHUB_REF_NAME'])
z.unlink()
Path('dl').mkdir(exist_ok=True)
gh('release', 'download', TAG, '-p', ASSET, '-D', 'dl', '--clobber')
assert sha(f'dl/{ASSET}') == zsha, '下载回来的压缩包与本地不同'
assets = json.loads(gh('api', f'repos/{REPO}/releases/tags/{TAG}').stdout)['assets']
a = next(x for x in assets if x['name'] == ASSET)
assert a['label'] == label and a['size'] == size, (a['label'], a['size'])
print(f'Release {TAG}：https://github.com/{REPO}/releases/tag/{TAG}（{ASSET}，标签 {label}；下载回来 sha256 相同）')
