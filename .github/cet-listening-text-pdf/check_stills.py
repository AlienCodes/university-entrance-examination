"""截图画完之后：程序检查 0 处、截图指纹 = 审阅登记、每一屏与审阅登记逐字节相同（视频生成时逐屏比对的就是这份登记）。
有一项不对就退出码 1，不做 PDF。与 render-cet6-listening-text.yml / render-cet4-listening-text.yml 的 mode=video 关卡相同。
在生成视频的那个提交的检出目录里、用 /opt/ttsenv/bin/python 运行；环境变量 ID、PROJ、DIR、STYLE。写 check.json。"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, '专八/tools')
import make_video as M  # noqa: E402

M.set_project(os.environ['PROJ'])
pid, style = os.environ['ID'], os.environ['STYLE']
d = Path(os.environ['DIR']) / '大字版' / '截图'
rep = json.loads((d / '汇总.json').read_text('utf-8'))
probs = rep['_共同']['问题'] + rep[pid]['问题']
got = {x.name: M.file_hash(x) for x in M.still_files(d / pid)}
fp = M.fingerprint(pid, style)
assert rep[pid]['指纹'] == fp and rep[pid]['截图'] == got, '汇总.json 与截图目录不一致'
assert M.SAMPLE_REG.resolve() == (Path(os.environ['DIR']) / 'tools' / '画面核查' / '截图审阅通过.json').resolve(), M.SAMPLE_REG
reg = json.loads(M.SAMPLE_REG.read_text('utf-8')).get(f'{pid}@{style}') or {'截图': {}, '指纹': None}
bad = [k for k in sorted(set(reg['截图']) | set(got)) if reg['截图'].get(k) != got.get(k)]
same = len(got) - len([k for k in bad if k in got])
browser = os.popen('/opt/pw-browsers/chromium --version').read().strip()
json.dump({'id': pid, '屏数': len(got), '指纹': fp, '登记指纹': reg['指纹'], '逐字节相同': same, '不同': bad, '问题': probs,
           'browser': browser}, open('check.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
ok = not probs and not bad and reg['指纹'] == fp
print(f'::{"notice" if ok else "error"} title={pid} 截图::{len(got)} 屏，程序检查问题 {len(probs)} 处；与视频审阅登记逐字节相同 '
      f'{same} 屏、不同 {len(bad)} 屏 {bad[:10]}；指纹{"相同" if reg["指纹"] == fp else "不同"}（{browser}）')
if not ok:
    sys.exit('截图与视频审阅登记不一致，不做 PDF')
