# 大学英语六级翻译真题

[整套下载](https://github.com/AlienCodes/university-entrance-examination/releases/download/cet6-translation-4k-2021-2026/CET6-Translation-2021-2026-4K.zip) · [视频同款 PDF](board.pdf) · [逐句拆解讲义](guide.pdf) · [分套目录](CET6-Translation-Index.csv)

本册按仓库中 2021 年 6 月至 2026 年 6 月的 31 份六级原卷编排。2021 年 6 月、2022 年 6 月各两套，其他场次各三套。中文取自各卷 Part IV，英文为教学参考译文。题目里的时间、数据和预测按原卷表述保留。标题用于检索。

## 使用方法

先看完整的中文原题，遮住译文尝试汉译英。逐句页中，英文、下方中文和右栏的同色部分相互对应。中文长句按意思分开呈现，有些单元会跨两句英文。原题页保留括号里的英文提示，逐句页只显示中文正文。右栏给出语境下的对应说法。中文和英文的自然语序有时不同，不能把这些词组当成脱离上下文的唯一译法。

250 页视频同款 PDF 和 136 页讲义都有书签。详解先给出完整原题、整篇译文及动笔前要解决的问题，再按视频序号逐项分析中文逻辑、英文主干、修饰成分、时态和选词。讲义目录可点击跳题。

## 数据和生成

1. [题源](题源.json)记录来源路径、页码、原卷 SHA-256 和段落。[核验清单](核验清单.json)逐卷标明复核方法。2021 年 12 月的三份文字层损坏，按原页对录。其余 28 份核对文本层和标点。统一了括号、提示词内空格、数字与汉字间距、路线连接号及粤字字形。
2. [对译](对译.txt)按题号编排，@ 标记长句切分处。每个词组必须出自当句译文，对应中文必须出自当句原文。每一侧的标记都不能重叠。[逐句讲法](逐句讲法.txt)按相同顺序给出两步分析。
3. 在仓库根目录用 Python 3、PyMuPDF 1.26.6、Playwright、Chromium、Noto CJK 和 Liberation 字体执行 `python3 六级/翻译/proof.py`、`python3 六级/翻译/board.py`、`python3 六级/翻译/guide.py`。已有制版 PDF 应原样使用，重新制版会产生新的文件摘要。
4. [GitHub 工作流](../../.github/workflows/cet6-translation-4k.yml)使用仓库六级系列的英文男声。指定题号的重试只处理指定题，矩阵上限 18。每个视频由定稿同款 PDF 逐页渲染。片头 1.5 秒，中文原题 6 秒，英文单元间隔 0.8 秒，读完停留 2 秒。最终 MP4 逐页比对换页后的画面与换页前的画面，再解码 AAC 核对逐句波形、响度、呼吸声检测和语音识别。
5. 将验收后的分题产物放到同一输入目录，每题一个题号子目录。运行 `python3 六级/翻译/pack.py 输入目录 输出目录`。打包时逐项检查题号、成片与音频摘要、课件摘要、译文、词组、页数、视频帧数和时间轴。公开发布后用 `python3 六级/翻译/public_check.py 输出目录` 无登录下载比对。

## 成片复核

[首批运行](https://github.com/AlienCodes/university-entrance-examination/actions/runs/48909687785)覆盖全套。[第二次](https://github.com/AlienCodes/university-entrance-examination/actions/runs/48910955227)采用 01、04 的新录音。[第三次](https://github.com/AlienCodes/university-entrance-examination/actions/runs/48911246915)采用 03、05、07、13 的复录。其他 25 部使用首批成片。

[成片检查记录](video-audit.json)包含原始机器转写及差异。它用于定位疑点，字幕和讲义以定稿为准。第 01 题 AI 改为字母音，复录后识别与原句相符。第 04 题第一版在 17.31 秒检出呼吸声，换用 0.965 倍基准语速重录后通过同样的检查。第 13 题将短引导语与主语连读，避免 wedding 尾部被识别成复数。

第 03、05、07 题整段识别曾分别报出 assistance、aering 和 in orbits。复录后按短语切段并用第二种识别器复核，均有对应 intelligent assistants、aerospace engineering 和 and orbits 的转写。第 23 题 Loess 按英语词典读音 /ˈloʊəs/ 处理，无词尾 /t/。自动转写仍可能显示 lowest，文稿与词表均为 Loess。英语语音识别器对中文人名和地名可能采用近音拼写。检查记录保留这些差异，机器识别不等同于人工听评。

[转写差异复核](转写差异复核.json)列出首轮自动识别出现差异的 27 个单元、对应成片摘要、第二套识别输出和复核说明。[公开下载校验](公开下载校验.json)列出五个正式附件的公开地址、大小与 SHA-256。

## 单独下载

- [31 部 4K 视频](https://github.com/AlienCodes/university-entrance-examination/releases/download/cet6-translation-videos-only-2021-2026/CET6-Translation-31-Videos-4K.zip)　ZIP 根目录只有 31 个 MP4，按序号排列。
- [31 套同款课件和逐句讲义](https://github.com/AlienCodes/university-entrance-examination/releases/download/cet6-translation-pdfs-only-2021-2026/CET6-Translation-31-Handouts.zip)　按视频同名文件夹分类，每套两份 PDF，共 62 份。
- [B 站双比例封面与投稿标题](B站投稿)　16:9 和 4:3 的 JPG 可直接用于投稿。

分包的 SHA-256 见[分包清单](分包清单.json)。运行 `python3 六级/翻译/split.py verify 目录` 会重新下载两个正式文件，对照原始资产记录验证全部 93 个文件。
