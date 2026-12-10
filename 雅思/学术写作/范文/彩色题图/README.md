# 剑桥雅思学术写作高清题图

第 21 至 10 册的 48 道 Academic Writing Task 1 各有一份 SVG 和一张 PNG。第 12 册沿用原书的 Test 5–8。剪辑视频时可以单独下载一道题，也可以下载按册和 Test 分文件夹整理的整套素材。[逐题下载](逐题下载.md) · [GitHub Release](https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-21-10-hd-v4)

本次从 GitHub 取回 V3 的全部单图和学生书，逐题对回原题。修订覆盖统计图的边框、柱宽、刻度、表头以及扇面和图例的纹样，还有港口图南岸的英文标注。每题都检查了整幅放进 1080p 视频画面时的文字可见性，并在两种 PDF 阅读器和 Word 的矢量、PNG 两种显示方式下核对实排。题号、页码与实际修订见报告。[逐图复核报告](逐图复核报告.md)

## 图像与原题核对

- 29 幅统计图的母版在 [统计图](统计图)。表格数字、轴、图例及单位按原题核对。原题没有印出具体数值的柱端和折点按原图位置绘制。[原题记录](核对) · [独立复核](交叉复核)
- 10 幅地图和 9 幅流程图的母版在 [高清示意图](高清示意图)。文字、图标、门洞、设施、道路和箭头均用矢量重画。逐题记录列出核对过的内容，独立复核与最终文件的 SHA-256 对应。[逐题记录](高清核对) · [独立复核](高清独立核验.json)
- PNG 直接从母版按原比例导出，长边 7680 像素，并标记 sRGB 色彩空间。三份 PDF 保留矢量和可选文字。配套范文 Word 同时内嵌矢量图与高清 PNG。七张图的描边标签在 Word 内以矢量轮廓和实心文字分层绘制，可逐字选取。

## 复现发行版

在本目录运行以下命令。将已发行的双语范文 PDF 和 Word 放在 `previous`，文件名分别为 `IELTS-Writing-Models-21-10.pdf` 和 `IELTS-Writing-Models-21-10.docx`。打包时按原发行版散列验证。[原范文发行版](https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-21-10-criterion-review-v3) · [环境与依赖](../../../../.github/workflows/ielts-writing-hd-charts.yml)

```sh
python 制图.py render
python 打包.py build render previous release
python 打包.py verify release
```

核验包括母版与核对记录匹配、PDF 矢量和标签、7680 像素 PNG、范文实排页数，以及两份 ZIP 与独立发布文件逐件一致。确认新的原图核对记录和画稿后可用 `python 打包.py record render` 更新定稿参照。[逐项发布说明](发布说明.md)
