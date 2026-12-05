"""Rebuild the signed recording scripts and audit their actual playback order."""
import argparse
import tempfile
from pathlib import Path

from lesson import HERE, apply_review, load, verify
from lesson_storyboard import lines, storyboard

REPORT = HERE / '逐篇核稿记录.md'


def review():
    sections = []
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for number in range(2, 29):
            pid = f'x{number:02}'
            stage = Path(tmp) / pid
            apply_review(pid, stage)
            verify(pid, stage)
            script = load(stage / 'lesson.json')
            pages = storyboard(script)
            if not script['story']['intro'].startswith('我们先来回顾一下原题的剧情。'):
                raise ValueError(f'{pid} 须直接从原题剧情开始')
            models = [(i, page) for i, page in enumerate(pages) if page['label'] == '我们写的这句话']
            for row, (i, page) in zip(script['rows'], models, strict=True):
                lead = [('zh', line) for line in lines(row['lead'])]
                if (not lead or pages[i-1]['talk'][-len(lead):] != lead
                        or page['talk'] != [('en', row['en'])]
                        or page['zh'] != row['zh']
                        or pages[i-1]['en'] != script['refs'][row['source']]['en']):
                    raise ValueError(f"{pid} 第{row['paragraph']}段第{row['number']}句的原文、落笔提示或展示顺序有误")
            links = script['editorial']['reports']
            sections.extend([f"## {pid[1:]}　{script['title']}", '',
                             script['paper'], '', f"逐句核对 {len(models)} 句。", '',
                             links[0]['link'], '', links[1]['link'], '',
                             f'[查看逐句依据](人工复核/{pid}.json) · [查看口播措辞修订](录音措辞/{pid}.json)', ''])
            total += len(models)
    return '\n'.join(['# 读后续写讲解逐字稿核稿记录', '',
            f'《雪夜被困》是这一组视频的讲解样章。下列27篇共{total}句续写示例，依照实际播放顺序核对了原文依据、落笔前的中文过渡、英文句和句意。每篇保留两段怎样衔接、伏笔怎样收束的审读意见。', '',
            *sections])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    summary = review()
    if args.write:
        REPORT.write_text(summary, encoding='utf-8')
    elif REPORT.read_text(encoding='utf-8') != summary:
        raise SystemExit('录制稿与整批核稿记录不符，请核对两者。')
    print(summary.splitlines()[2])
