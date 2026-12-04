"""Package the four verified PDFs and two Word editions with reproducible ZIP metadata."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
ARCHIVE = 'IELTS-Academic-Writing-21-10.zip'


def package(output):
    report = json.loads((ROOT / '交付核验.json').read_text())
    if not report['ok'] or len(report['files']) != 6:
        raise ValueError('需要六个已核验的成品')
    output.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, check in sorted(report['files'].items()):
        if name in ('IELTS-Writing-Commentary.pdf', 'IELTS-Writing-Assessment.pdf'):
            path = ROOT / '成品' / name
        else:
            edition = '21-14' if '-21-14-' in name else '13-10'
            path = ROOT.parent / edition / name
        if not check['ok'] or hashlib.sha256(path.read_bytes()).hexdigest() != check['sha256']:
            raise ValueError(f'文件与核验结果不同：{name}')
        paths.append(path)
    with ZipFile(output / ARCHIVE, 'w', ZIP_STORED) as archive:
        for path in paths:
            info = ZipInfo(path.name, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
            if path.suffix == '.pdf':
                shutil.copyfile(path, output / path.name)
    with ZipFile(output / ARCHIVE) as archive:
        if archive.testzip() or any(archive.read(p.name) != p.read_bytes() for p in paths):
            raise ValueError('压缩包内文件校验失败')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    package(parser.parse_args().output)
