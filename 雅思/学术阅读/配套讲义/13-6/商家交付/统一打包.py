"""Wrap the verified student ZIP with the Bilibili listing kit and 96-row index."""
import argparse
import csv
import hashlib
import io
import json
import tempfile
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
GUIDES = {'逐题解析.pdf', '长难句与写作句式.pdf', '视频逐屏讲义.pdf'}
LISTING = HERE / 'IELTS-13-6-Bilibili-Listing-Kit.zip'
STUDENT_NAME = '买家讲义/剑桥雅思13–6册阅读讲义（96套288份PDF）.zip'


def sha(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_member(archive, name, data):
    info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    archive.writestr(info, data)


def build(student, receipt_path, destination):
    receipt = json.loads(receipt_path.read_text())
    if (receipt['books'] != list(range(13, 5, -1)) or
            (receipt['passages'], receipt['questions'], receipt['files']) != (96, 1280, 288)):
        raise ValueError('全96篇、1280题、288份PDF尚未通过')
    with student.open('rb') as stream:
        if student.stat().st_size != receipt['zip_bytes'] or sha(stream) != receipt['zip_sha256']:
            raise ValueError('买家包与整包终验记录不一致')
    lines = io.StringIO(newline='')
    index = csv.writer(lines)
    index.writerow(['册号', '原书Test', 'Reading Passage', '文章标题', '买家包内路径', '篇目编号', '题数', '视频逐屏讲义页数', '逐题解析页数', '长难句与写作句式页数'])
    lessons = [f'C{b}T{t}P{p}' for b in range(13,5,-1) for t in range(1,5) for p in range(1,4)]
    if [r['lesson'] for r in receipt['contents']] != lessons or sum(r['numbers'] for r in receipt['contents']) != 1280:
        raise ValueError('册序、篇序或题数不匹配')
    with ZipFile(student) as source:
        expected_files = []
        for row in receipt['contents']:
            book, test, passage, title = (row[k] for k in ('book','printed_test','passage','article'))
            if row['folder'] != f'第{book}册/Test {test}/{book}-{test}-{passage} {title}':
                raise ValueError('题册、考试或文章与文件夹不符：' + row['lesson'])
            pages = {f['name']: f['pages'] for f in row['files']}
            if set(pages) != GUIDES or len(row['files']) != 3 or any(n <= 0 for n in pages.values()):
                raise ValueError('篇内文件不齐：' + row['lesson'])
            for file in row['files']:
                name = row['folder'] + '/' + file['name']
                with source.open(name) as stream:
                    if sha(stream) != file['sha256']:
                        raise ValueError('PDF校验失败：' + name)
                expected_files.append(name)
            index.writerow([book, test, passage, title, row['folder'], row['lesson'], row['numbers'], pages['视频逐屏讲义.pdf'],
                            pages['逐题解析.pdf'], pages['长难句与写作句式.pdf']])
        if len(set(expected_files)) != 288 or expected_files != source.namelist():
            raise ValueError('整包篇目与文件清单不一致')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        candidate = Path(temp) / 'shop.zip'
        with ZipFile(candidate, 'w', ZIP_STORED) as archive, ZipFile(LISTING) as kit:
            if kit.testzip() or len(kit.namelist()) != 7:
                raise ValueError('上架素材包损坏')
            info = ZipInfo(STUDENT_NAME, (2026,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            with student.open('rb') as source, archive.open(info,'w',force_zip64=True) as target:
                for block in iter(lambda:source.read(1<<20),b''):
                    target.write(block)
            write_member(archive,'篇目与文件清单.csv',lines.getvalue().encode('utf-8-sig'))
            for name in kit.namelist():
                write_member(archive,'商家上架素材/'+name,kit.read(name))
        with ZipFile(candidate) as archive, archive.open(STUDENT_NAME) as contents:
            if len(archive.namelist()) != 9 or archive.testzip() or sha(contents) != receipt['zip_sha256']:
                raise ValueError('商家整包回读不一致')
        candidate.replace(destination)
    with destination.open('rb') as stream:
        return {'name':destination.name,'bytes':destination.stat().st_size,'sha256':sha(stream),
                'lessons':96,'student_pdfs':288,'pictures':5}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('student','receipt','destination'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.student,args.receipt,args.destination),ensure_ascii=False))
