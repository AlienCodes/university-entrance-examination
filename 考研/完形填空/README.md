# 考研英语完形填空

2021–2026 年英语一、英语二，按本仓库的 12 份卷子逐空讲解。每套 20 空，片头介绍这一篇的阅读问题，片尾按列回看全篇答案。中文讲解配 Aiden 英文短语回读。每套大约五分钟，做题时间不够时可以在提示阶段暂停。

[下载 12 部 4K 视频](https://github.com/AlienCodes/university-entrance-examination/releases/download/kaoyan-cloze-aiden-4k-2021-2026/Kaoyan-Cloze-2021-2026-4K.zip) · [分集简介](考研完形视频简介.txt) · [逐片验收记录](成片验收.csv)

## 从第 16 空看做题方法

2026 年英语一，先看空格左侧的滤镜和编辑工具，再看右侧对身体的不满。作者列的是使用滤镜可能带来的影响。contribute to 表示促成或加剧这种不满，result from 会把因果方向倒过来。听回读时，留意动词与介词怎样连成一组。

[看线索](hint.png) · [看答案代回原文](answer.png)

## 核对依据

- [原卷和选项](原卷.json) 记录了源文件名、SHA-256、参考答案来源以及原卷选项顺序。答案以本仓库卷面字母为准。例如 2021 年英语二第 5 空以 ignored 对回 A，不能直接套用其他排版中的字母。
- [每空的判断依据](讲解.txt) 按原文证据、易混选项字母与答案语境义、提示、解释记录。[回读文本](回读.txt) 逐词核对原句，其他空在轮到前保持题号。
- 2022 年英语二练习画面统一了两处句中首字母大小写和末段 our 的排印，原卷记录保留原样。
- 每部核对 62 个画面状态、对应的语音位置、解码后响度、停顿和 20 段英文回读。两处识别差异保留在[复听记录](复听.json)中，按成片 SHA-256 绑定。检查记录区分机器转写和人工复听，未将全部时长标作逐字人工听审。
- [四六级题型盘点](四六级题型盘点.csv) 按场次、套号和原卷列出 73 篇段落匹配主题、选词填空新增空数。六级 2021 年 12 月第 3 套与第 2 套共用选词填空。优先讲段落匹配的定位和同义改写，其次讲选词填空的词性、句法与搭配。已有仔细阅读精读可补做四选一排除依据。

## 制作与复核

[首批](https://github.com/AlienCodes/university-entrance-examination/actions/runs/48935611991) · [另两套](https://github.com/AlienCodes/university-entrance-examination/actions/runs/48935906739) · [打包与公开链接复测](https://github.com/AlienCodes/university-entrance-examination/actions/runs/48936582670)

先运行 `python3 course.py` 和 `python3 screen.py` 复核 12 套题号、选项、回读原文、提示及排版。正式视频的音源和工作流附件记录在制作与交付清单。GitHub Actions 附件有保留期限，长期取用成片和核验资料请使用 [Release](https://github.com/AlienCodes/university-entrance-examination/releases/tag/kaoyan-cloze-aiden-4k-2021-2026)。
