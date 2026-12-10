# 第 21 至 10 册 · 范文与逐篇审校记录

本版含 48 篇小作文和 48 篇大作文，按册、Test 和 Task 排列。第 12 册保留原书的 Test 5–8。与旧合集逐篇比对，14 篇小作文、19 篇大作文有英文修订，另 63 篇沿用原文。修订后的英语均配套更新了中译。旧视频和旧版逐句点评仍对应此前的稿件。[下载范文 PDF、可编辑 Word 及审校记录 PDF](https://github.com/AlienCodes/university-entrance-examination/releases/download/ielts-writing-21-10-band9-review-v2/IELTS-Writing-Band9-Review.zip)

原下载包的评分册将 96 个总分标为“教学评分 9 / 9”。本次查阅的材料中没有这 96 篇的官方逐篇评分。审校记录给出每项判断的文本或题图依据，便于复查。[原合集](https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-complete-21-10-v1) · [较早的双语版本](https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-academic-writing-21-10-bilingual)

## 每篇如何审

- 小作文对照原题图检查概述和关键比较。数据图核对单位、分母、时间范围和估读精度，地图核对方位及改动，流程图核对步骤、方向和产物。
- 大作文逐问检查题目要求，再看全文能否支持开头的立场。要求权衡时，应写明哪一方更重要以及理由。例子需要能推导出本段的结论。
- 两类作文都检查段落能否自然推进、指代能否追溯、词汇搭配是否准确、语法变化能否服务于所表达的含义。分项记录必须能回到本篇文字或题图检查。
- 四项都以九分档为审校目标。有证据显示未满足某项要求时，修正具体语句并复核关联段落。凡正文改动，应同步核对中译及涉及该句的讲义，并标明已发布视频对应的版本。[IELTS 官方 Writing Band Descriptors](https://ielts.org/cdn/ielts-downloadable-assets/ielts-guidance-and-support/ielts-guides/ielts-writing-band-descriptors.pdf)

## 版本证据与重建

[逐篇审校.json](逐篇审校.json) 保存每篇的旧稿及新稿正文摘要、四项审校意见、具体修改和相应中译。[交付旧稿核对.json](交付旧稿核对.json) 记录两个旧下载包的摘要、两个包中完全一致的六个整册文件，以及 96 份分篇 PDF 的正文比对结果。[发布核验.json](发布核验.json) 列出交付文件的 SHA-256 摘要和页数。

生成命令需要 Python 3.11 或以上版本、PyMuPDF、python-docx、Pillow、Playwright、Chromium、Noto CJK 及 Liberation 字体。在本目录执行以下命令可读取仓库中保留的旧稿、题图和修订记录，导出可编辑 Word、带书签的两本 PDF 和下载包。程序逐篇检查输出的正文、中译和题图，并重新打开 ZIP 验证其中的文件。

```sh
python 生成与核验.py ./output
```

持有旧合集和旧双语合订本时，可重新从压缩包里的 Word 和分篇 PDF 提取正文验证底稿。

```sh
python 核对旧版下载包.py IELTS-Writing-Complete.zip IELTS-Academic-Writing-21-10.zip ./baseline.json
```
