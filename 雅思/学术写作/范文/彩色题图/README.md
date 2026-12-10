# 剑桥雅思学术写作彩色题图

第 21 至 10 册的 48 道 Academic Writing Task 1 与既有 96 篇双语范文一一对应。文件名采用“册-Test”。第 12 册采用原书的 Test 5–8。

## 编辑源图

- `统计图` 包含 29 幅独立矢量 SVG。文字、折线、柱、扇区和表格可以直接编辑。无数字标记的折点和柱端按原题图上的位置定位。第 14 册 Test 2 的柱高和原表印出的变动百分比分别对照原题。
- `示意图` 包含 10 幅地图、9 幅流程图的套色图层。图层的坐标与 `../双语修订/题图` 中的原始线稿对齐。制图时嵌入原始字节，按原始明度生成线稿，并在原标签内重排部分模糊文字。下载包中的 SVG 已自包含。
- `核对` 保存逐题原件身份、审查要点与比对依据。`交叉复核` 保存逐题的第二次检查。`定稿.json` 和 `验收参考图.zip` 用于比较不同导出环境的结果。

## 构建与校验

使用 Python 3.12、Chromium、Inkscape、LibreOffice Writer、Noto Sans CJK SC 与 Liberation 字体。Python 依赖见 [GitHub Actions 工作流](../../../../.github/workflows/ielts-writing-colour-charts.yml)。

从本目录运行以下命令。`previous` 目录放入 v3 版的 `IELTS-Writing-Models-21-10.pdf` 与同名 Word 文件，脚本会自动核对来源散列。

```sh
python 制图.py render
python 打包.py build render previous release
python 打包.py verify release
```

经逐题审查的新设计可以用 `python 打包.py record render` 登记。打包会比对正式插图与登记时的图形、数字复核记录、字号版式和缩略图，最后核对 ZIP 的 101 个成员。统计图在 PDF 中保留原生文字与矢量图形。

[下载成品](https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-21-10-colour-charts-v1)
