# 剑桥雅思学术写作高清题图

第 21 至 10 册共 48 道 Academic Writing Task 1。每道题各有一张长边为 7680 像素的 sRGB PNG 和一份可放大、可编辑的 SVG。压缩包按册号和原书 Test 编号分目录。第 12 册沿用 Test 5–8。[下载全部题图](https://github.com/AlienCodes/university-entrance-examination/releases/download/ielts-writing-21-10-hd-v4/IELTS-Writing-Task1-Charts-48.zip) · [按题下载](逐题下载.md)

索引列出每道题的英文题干、作答要求、建议用时、最低字数、来源页和图像路径。逐题核对了来源页的题干及题图，并比对了归档原题页内嵌图片的像素。第 10 册 Test 2 的 Fairtrade 定义也列在索引中。[下载题目对应表](https://github.com/AlienCodes/university-entrance-examination/releases/download/ielts-writing-21-10-hd-v4/IELTS-Writing-Task1-Index.csv) · [逐题对应记录](题号与原题复核.json)

29 幅统计图逐项核过已印数值、单位、系列、刻度与图例。原题没有印出数值的柱端和折点按原图的位置复量。10 幅地图与 9 幅流程图分别核对了设施、方位、门洞、阶段和箭头去向。48 个画稿中有 24 个经过本轮修订。[逐图复核报告](逐图复核报告.md)

## 导出与校验

在本目录运行以下命令。它们生成静态图片，并检查图稿、原题页、册号、Test、归档位置与单张下载文件的对应关系。[制图环境](../../../../.github/workflows/ielts-writing-hd-charts.yml)

```sh
python 制图.py render
python 题图交付.py build render images
python 题图交付.py verify images
```
