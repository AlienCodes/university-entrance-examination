"""List the current, word-checked 13–6 MP4 downloads from the production cache."""
import json
import sys
from pathlib import Path

from aiden_batch import BATCHES, ROOT, repair_missing
from editions import lesson_ids
from release_assets import inventory


def write_index(destination):
    ids = lesson_ids(BATCHES['13-6'])
    pending = set(repair_missing(ids))
    assets = inventory('ielts-academic-aiden-cache-13-6')
    downloads = {
        (name.split('-illustrated-', 1)[0], asset['digest']): asset['browser_download_url']
        for name, asset in assets.items() if '-illustrated-' in name and name.endswith('.mp4')
    }
    rows = []
    for pid in ids:
        if pid in pending:
            continue
        review = json.loads((ROOT / '审校/Aiden/13-6/逐词核音' / f'{pid}.json').read_bytes())
        if not all(clip['passed'] is True for clip in review['clips']):
            raise ValueError(f'{pid} has an unresolved word in its signed report')
        url = downloads[pid, 'sha256:' + review['video_sha256']]
        paper = json.loads((ROOT / '原稿' / f'{pid}.json').read_bytes())
        title = paper.get('title_zh') or json.loads((ROOT / '篇目' / pid / '篇目信息.json').read_bytes())['title_zh']
        rows.append(f"| {paper['book']} | {paper.get('printed_test', paper['test'])} | {paper['passage']} | {title} | [MP4]({url}) |")

    lines = ['# 剑桥雅思第 13 至 6 册 · 已验收精读视频', '',
             f'已通过成片终验 **{len(rows)}/{len(ids)}** 篇，剩余 {len(pending)} 篇。', '',
             '按纸本考题顺序排列。每个下载链接均对应本篇验收记录中的 4K MP4。', '',
             '| 册 | Test | Passage | 篇名 | 下载 |', '| --- | --- | --- | --- | --- |', *rows]
    destination.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return not pending


if __name__ == '__main__':
    ready = write_index(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text('true\n' if ready else 'false\n', encoding='ascii')
