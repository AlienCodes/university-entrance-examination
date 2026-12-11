"""在 GitHub 上核对精读定稿、打包、发布，并通过公开链接读回交付的字节。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
MANUSCRIPTS = ROOT / '精读译稿'
CHARTS = ROOT / '高清题图'
EDITION = runpy.run_path(str(MANUSCRIPTS / '核验与排印.py'))
PDF = EDITION['PDF_NAME']
MANUSCRIPT_ZIP = EDITION['ZIP_NAME']
CHART_ZIP = 'Cambridge-IELTS-9-1-Task1-HD-36.zip'
COVERS = ['IELTS-9-1-Task1-16x9.jpg', 'IELTS-9-1-Task1-4x3.jpg']
COVER_ZIP = 'IELTS-9-1-Bilibili-Covers.zip'
AUDIT = 'IELTS-9-1-Chart-Checks.json'
CHANGES = 'IELTS-9-1-Translation-Changes.tsv'
SUMS = 'SHA256SUMS.txt'
REPO = 'AlienCodes/university-entrance-examination'
TAG = 'ielts-writing-9-1-close-reading-kit-v1'
NAMES = {PDF, MANUSCRIPT_ZIP, CHART_ZIP, COVER_ZIP, AUDIT, CHANGES, SUMS, *COVERS}


def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def verified_archive(path, members):
    with ZipFile(path, 'w') as archive:
        for name, source in members.items():
            info = ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=6)
    with ZipFile(path) as archive:
        require(archive.testzip() is None and len(archive.infolist()) == len(members), path.name)
        for name, source in members.items():
            with archive.open(name) as content:
                require(hashlib.file_digest(content, 'sha256').hexdigest() == sha(source), name)


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    seal = read(ROOT / '精读交付签名.json')
    for name, expected in seal['files'].items():
        require(sha(ROOT / name) == expected, name)
    docs, proofs = EDITION['verify']()
    require(EDITION['manifest'](proofs) == read(MANUSCRIPTS / '精读清单.json'), '精读清单')
    charts = read(CHARTS / '清单.json')['charts']
    reports = read(CHARTS / '逐图核对.json')['charts']
    ids = [s['id'] for s in proofs if s['id'].endswith('-1')]
    require(list(reports) == ids == list(charts) and len(ids) == 36, '36 个不重复的题号')
    chart_files = {name: CHARTS / name for name in ['清单.json', '逐图核对.json', '题号索引.tsv', 'README.md']}
    for key in ids:
        graphic, audited = charts[key], reports[key]
        require(audited['id'] == key and audited['pdf_page'] == graphic['pdf_page'] and
                audited['question_sha256'] == graphic['question_sha256'] and
                audited['source_book_sha256'] == graphic['source_book_sha256'], key)
        require(audited['checks'] and not audited['findings'] and
                max(graphic['png_size']) == 7680, key)
        for fmt in ['svg', 'png']:
            file = graphic[fmt]
            require(audited[fmt + '_sha256'] == graphic[fmt + '_sha256'] == sha(CHARTS / file), file)
            chart_files[file] = CHARTS / file
    pdf = out / PDF
    shutil.copyfile(ROOT / '排印成品' / PDF, pdf)
    layout = read(MANUSCRIPTS / 'PDF分页.json')
    count = EDITION['pdf_text_check'](pdf, docs, layout['pages'], layout['starts'], CHARTS / 'PNG')
    require(count == seal['pdf_pages'], 'PDF 页数')
    print(f'已从 PDF 实际读回 {len(docs)} 道题、{count} 页、{len(ids)} 张题图。', flush=True)
    EDITION['build_zip'](out, pdf)
    verified_archive(out / CHART_ZIP, chart_files)
    cover_files = {name: ROOT / 'B站封面' / name for name in COVERS}
    verified_archive(out / COVER_ZIP, cover_files)
    for name, original in {**cover_files, AUDIT: CHARTS / '逐图核对.json', CHANGES: MANUSCRIPTS / '译文修订.tsv'}.items():
        shutil.copyfile(original, out / name)
    (out / SUMS).write_text(''.join(f'{sha(out/name)}  {name}\n' for name in sorted(NAMES - {SUMS})), encoding='utf-8')
    require({p.name for p in out.iterdir()} == NAMES, '交付附件清单')


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True).strip()


def assets(release):
    api = f'repos/{REPO}/releases/{release["id"]}/assets?per_page=100'
    return {a['name']: a for a in json.loads(gh('api', api))}


def lookup_or_draft(commit, work):
    endpoint = f'repos/{REPO}/releases'
    response = subprocess.run(['gh', 'api', f'{endpoint}/tags/{TAG}'], capture_output=True, text=True)
    if response.returncode == 0:
        return json.loads(response.stdout)
    require('404' in response.stderr + response.stdout, response.stderr)
    for release in json.loads(gh('api', endpoint + '?per_page=100')):
        if release['tag_name'] == TAG:
            return release
    notes = ('剑桥雅思学术写作第 9 至第 1 册，36 篇小作文、36 篇大作文。\n\n'
             '完整精读包 Close-Reading-Manuscripts.zip 包含中英对照 PDF、逐篇英文与中文、语境词义、分屏数据和全部高清题图。'
             '仅下载题图可选 Task1-HD-36.zip，其中有 36 张 SVG 和 36 张长边 7680 像素的 PNG、原卷对照记录及按题号索引。'
             '两种比例的 B 站封面可单独下载。附件附 SHA-256。')
    payload = dict(tag_name=TAG, target_commitish=commit, name='剑桥雅思写作 9–1 册｜36 套高清题图与 72 篇中英精读稿',
                   body=notes, draft=True, make_latest='false')
    body = work / 'release.json'
    body.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    return json.loads(gh('api', '--method', 'POST', endpoint, '--input', str(body)))


def readback(asset, expected):
    for attempt in range(5):
        try:
            request = Request(asset['browser_download_url'], headers={'User-Agent': 'IELTS-course-readback'})
            with urlopen(request, timeout=180) as response:
                received = hashlib.file_digest(response, 'sha256').hexdigest()
            require(received == expected, asset['name'])
            return
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2**attempt)


def publish(out):
    require(os.environ['GITHUB_REPOSITORY'] == REPO, 'GitHub 目标仓库')
    with tempfile.TemporaryDirectory() as work:
        release = lookup_or_draft(os.environ['GITHUB_SHA'], Path(work))
    require(release['target_commitish'] == os.environ['GITHUB_SHA'], 'Release 标签的提交')
    expected = {name: (out.joinpath(name).stat().st_size, 'sha256:' + sha(out / name)) for name in NAMES}
    remote = assets(release)
    for name in sorted(NAMES):
        item = remote.get(name)
        if item and expected[name] == (item['size'], item['digest']):
            continue
        require(release['draft'], f'已公开的 {name} 与本次交付字节不同')
        gh('release', 'upload', TAG, str(out / name), '--repo', REPO, '--clobber')
    remote = assets(release)
    require({n: (a['size'], a['digest']) for n, a in remote.items()} == expected, '远程附件尺寸及 SHA-256')
    if release['draft']:
        gh('api', '--method', 'PATCH', f'repos/{REPO}/releases/{release["id"]}', '-F', 'draft=false', '-f', 'make_latest=false')
    live = json.loads(gh('api', f'repos/{REPO}/releases/tags/{TAG}'))
    require(not live['draft'] and live['id'] == release['id'], '公开 Release')
    for name, item in assets(live).items():
        readback(item, expected[name][1].removeprefix('sha256:'))
        print('公开下载已校验', name, flush=True)
    print(live['html_url'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    build(args.out)
    if args.publish:
        publish(args.out)
