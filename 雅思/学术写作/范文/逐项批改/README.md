# 剑桥雅思学术写作第 21 至 10 册 · 96 篇双语范文与逐篇批改报告

第 12 册沿用原书的 Test 5–8，其他各册为 Test 1–4。报告中的题号依次表示册号、Test 和 Task，例如 14-4-1 是第 14 册 Test 4 的小作文。报告记录最终英文稿的四项教学估分，以及每项估分所依据的原文。[一次下载全部材料](https://github.com/AlienCodes/university-entrance-examination/releases/download/ielts-writing-21-10-criterion-review-v3/IELTS-Writing-Complete-Marking.zip) · [发布说明和文件清单](发布说明.md)

## 评分怎么核查

主评对每篇逐项引用定稿。另一名 AI 审阅者先依据公开标准独立阅读题目、题图和英文全文，再核阅修订后的稿件。额外八篇跨组抽查使用另一位此前未接触该篇的审阅者。旧稿有保留的意见保留在相应篇目下。这里报告的是估分，雅思正式成绩由考官评定。[IELTS 官方评分描述](https://ielts.org/cdn/ielts-downloadable-assets/ielts-guidance-and-support/ielts-guides/ielts-writing-band-descriptors.pdf) · [官方样卷和考官评语](https://ielts.org/cdn/computer-delivered-sample-tests-academic-writing/ielts-academic-writing-example-responses-to-parts-1-and-2-with-band-scores-and-examiner-comments.pdf)

一篇范文的正文标识使用 UTF-8 英文段落，以两个换行符连接，不含题目、段末空格和文件末尾换行。用该标识能确定一条评语针对的是哪份稿件。[逐项评语、引文和修订数据](逐项批改.json) · [交付文件校验值](发布核验.json)

## 复现本版

需要 Python 3.11 或以上、PyMuPDF、python-docx、Pillow、Playwright、Chromium、Noto CJK 与 Liberation 字体。在本目录运行下列命令。生成器读取本仓库第 21 至 10 册的英文题目、48 幅图、双语底稿及历次编辑记录。

```sh
python 编排与核验.py ./output
```

生成器核对两版稿件的标识、384 条逐项原句及全部评阅人的真实引文，再逐篇比较 PDF、Word 与源稿的内容。两份 PDF 都设有 96 个题目书签。下载包内四个文件逐一解压回读并核验。
