# 96 篇剑桥雅思学术写作范文与逐篇精评

范围为第 21 至 10 册的 48 道 Academic Task 1 和 48 道 Task 2。第 12 册沿用原书 Test 5–8，其余各册为 Test 1–4。每题均可按册、套题和任务查找。

## 评阅方法

采用 IELTS 官网 2023 年 5 月更新的《Writing Band Descriptors》。小作文评任务完成度，大作文评任务回应，两者均评连贯与衔接、词汇资源、语法多样性与准确性。每道任务的这四项等权。小作文对照原始题图和题目，大作文逐问检查立场、论证、例证与结论。 [官方评分表](https://ielts.org/cdn/ielts-downloadable-assets/ielts-guidance-and-support/ielts-guides/ielts-writing-band-descriptors.pdf) · [官方评分说明](https://ielts.org/take-a-test/your-results/ielts-scoring-in-detail)

编辑先核对上一版实际交付的英文与中文，修订后从定稿引用原句解释各项估分。另一名 AI 评阅者只收到题目、定稿英文及小作文题图，独立按同一份官方描述逐条判断。复评指出的问题若导致英文修订，须再核对修订稿，并把引文与分数绑定到该版本。报告中说明了本次修订、潜在扣分处以及仍存的分歧。两轮分数均为教学估分，正式考试的成绩由雅思考官评定。

评分表的每一项下面分别列出官方九分档各条描述的中文大意、英文证据所在段落及针对本篇的理由。小作文每篇 12 条，大作文每篇 14 条，共 1,248 条。另有 384 项编辑评语。单句引文用来定位论据，评阅对象是整篇英文。中文翻译的错误单独校订。

## 下载与使用

完整包按 Book、Test、Task 排列，包括 96 份可离线阅读的独立报告、小作文与大作文两本带书签的 PDF、中英双语 Word 及评分索引 CSV。解压后打开“目录.html”即可逐篇阅读。每份小作文报告内嵌该题已核验的矢量题图。 [本次交付与下载](https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-21-10-manuscript-audit-v4) · [48 道小作文独立高清题图](https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-21-10-hd-v4)

## 复核与重建

“评阅记录”按册保存定稿、参考译文、逐项证据和两次估分。制作脚本复核版本摘要、题号、原题、48 张图的摘要、足字数及每条引文所在段落。发布后可用同一校验命令复查完整成品目录。“verification.json”列出各文件的 SHA-256 摘要及每篇的 PDF 页码。

在具备 Chromium 或 Google Chrome、中英文字体、Playwright、PyMuPDF、lxml 与 python-docx 的 Python 3.12 环境中运行以下命令。

```console
python 制作精评.py build 成品
python 制作精评.py verify 成品
```
