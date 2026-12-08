"""四六级听力原文精读「视频同款 PDF」：读清单，排出每一套的生成任务（.github/workflows/cet-listening-text-pdf.yml 的 prep）。

视频一屏 = PDF 一页。每一套都在生成视频时的那个提交上，用同一个截图程序（大字版 --stills）重画全部屏幕，
与视频生成前审过的截图登记（截图审阅通过.json）逐张逐字节比对，全部相同才做 PDF——所以 PDF 的每一页就是视频的那一屏。

四级、六级分开：各一个 Release、各一个压缩包（用户 2026-12-08）。
"""
import json
import os
from pathlib import Path

LEVELS = {
    '六': dict(
        code='cet6', proj='六级听力', dir='六级/听力/精读', entry='六级/听力/精读/tools/大字版_黑板.py', style='3',
        # Release cet6-listening-text 的 30 个视频：运行 41949442173（mode=video cet6lt-video-3）
        sha='ee8eb1fb184ad041d1b6be77a55557e40ee11e4b', screens=6267,
        ids='''201812-1 201812-2 201906-1 201906-2 201912-1 201912-2 202009-1 202012-1 202012-2 202106-1
               202106-2 202112-1 202112-2 202206-1 202212-1 202212-2 202306-1 202306-2 202312-1 202312-2
               202406-1 202406-2 202412-1 202412-2 202506-1 202506-2 202512-1 202512-2 202606-1 202606-2'''.split()),
    '四': dict(
        code='cet4', proj='四级听力', dir='四级/听力/精读', entry='四级/听力/精读/tools/大字版_紫黄.py', style='5',
        # Release cet4-listening 的 35 个“原文”视频：运行 42181784066（mode=video cet4lt-video-34，34 套）
        # + 202206-1 样片（运行 42162052592，958baaf8；两个提交里这一套的截图指纹相同 f8bebcf4f9069c67）
        sha='b0de4a5ebe6c14042d0be83a1edb6c90f8ba32b9', screens=6671,
        ids='''201806-1 201806-2 201812-1 201812-2 201906-1 201906-2 201912-1 201912-2 202007-1 202009-1
               202012-1 202012-2 202106-1 202106-2 202112-1 202112-2 202206-1 202209-1 202212-1 202212-2
               202303-1 202306-1 202306-2 202312-1 202312-2 202406-1 202406-2 202412-1 202412-2 202506-1
               202506-2 202512-1 202512-2 202606-1 202606-2'''.split()),
}
ZIP_LIMIT = 1_880_000_000          # 每一级一个压缩包，GitHub 单个附件上限 2 GiB，留余量


def pdf_name(lvl, pid):
    """文件名对应考试：2025年12月大学英语六级 第1套 Part II Listening 听力原文精读（与六级视频同名，只换扩展名）。"""
    return f'{int(pid[:4])}年{int(pid[4:6])}月大学英语{lvl}级 第{int(pid.split("-")[1])}套 Part II Listening 听力原文精读'


def video_name(lvl, pid):
    if lvl == '六':
        return pdf_name(lvl, pid) + '.mp4'
    return f'{int(pid[:4])}-{int(pid[4:6])}-{int(pid.split("-")[1])}原文.mp4'      # 四级/听力/tools/命名.label(pid, 'text')


def main():
    lines = [x.strip() for x in Path('.github/cet-listening-text-pdf.txt').read_text('utf-8').splitlines()]
    lines = [x for x in lines if x and not x.startswith('#')]
    mode = lines[0]
    assert mode in ('release', 'test') or mode.startswith('test'), f'第 1 行要写 release 或 test：{mode}'
    want = [x.split() for x in lines[1:]]
    for w in want:
        assert len(w) == 2 and w[0] in ('四级', '六级') and w[1] in LEVELS[w[0][0]]['ids'], f'清单行不合规：{w}'
    if mode == 'release':
        assert not want, '发布时必须是全部套（清单第 2 行起不写）'
    inc = []
    for lvl, L in LEVELS.items():
        assert len(L['ids']) == len(set(L['ids'])) == {'六': 30, '四': 35}[lvl]
        for pid in L['ids']:
            if want and [f'{lvl}级', pid] not in want:
                continue
            inc.append(dict(lvl=lvl, id=pid, code=L['code'], proj=L['proj'], dir=L['dir'], entry=L['entry'], style=L['style'],
                            sha=L['sha'], budget=ZIP_LIMIT // L['screens'], name=pdf_name(lvl, pid)))
    codes = sorted({x['code'] for x in inc}, reverse=True)
    print(f'{mode}：{len(inc)} 套（' + '，'.join(f'{c} {sum(x["code"] == c for x in inc)} 套' for c in codes) + '）', flush=True)
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
        f.write(f'mode={mode}\n')
        f.write('matrix=' + json.dumps(inc, ensure_ascii=False) + '\n')
        f.write('levels=' + json.dumps(codes) + '\n')


if __name__ == '__main__':
    main()
