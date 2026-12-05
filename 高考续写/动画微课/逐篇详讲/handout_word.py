"""Editable, reproducible Word lessons assembled from the exact released narration and original paper."""

from io import BytesIO
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def lesson_content(d):
    rows = []
    for row in d["rows"]:
        source = d["refs"][row["source"]]
        rows.append(
            dict(
                row,
                source="原文第{}段 · 第{}句".format(*row["source"].split(".")),
                source_en=source["en"],
                source_zh=source["zh"],
                expressions=[dict(en=row["phrase"], zh=row["phrase_zh"])],
            )
        )
    return dict(
        overview=d["story"]["intro"],
        problems=[d["story"]["first"], d["story"]["second"]],
        starts=d["starts"],
        rows=rows,
        ending=[d["ending"][x] for x in ("problem", "action", "echo", "question")],
    )


def setup(document, title, stamp):
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.3)
    section.right_margin = Cm(2.2)
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "等线")
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.32
    for name, size, color in [
        ("Title", 25, "174E54"),
        ("Heading 1", 17, "174E54"),
        ("Heading 2", 13, "23545D"),
    ]:
        style = document.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "等线")
        style.paragraph_format.keep_with_next = True
    for name, size, color, italic in [
        ("题目英文", 11, "182C36", False),
        ("对照译文", 10.5, "495767", False),
        ("例句依据", 10, "37565A", False),
        ("讲义提示", 9, "516669", False),
    ]:
        style = document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = normal
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.italic = italic
    header = section.header.paragraphs[0]
    header.style = "讲义提示"
    header.add_run("高考英语读后续写　/　" + title)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.style = "讲义提示"
    footer.add_run("第 ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    footer.add_run(" 页")
    props = document.core_properties
    props.author = "高考英语读后续写"
    props.title = title
    props.subject = "视频配套可编辑讲义"
    props.created = stamp
    props.modified = stamp
    props.comments = ""


def add(d, text, style=None):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("讲义段落缺少正文")
    d.add_paragraph(text, style=style)


def pair(d, en, zh):
    add(d, en, "题目英文")
    add(d, zh, "对照译文")


def original_pattern(pid, paragraphs):
    examples = json.loads(Path(__file__).with_name("讲义原题句型.json").read_text(encoding="utf-8"))
    selected = examples[pid]
    matches = [
        sentence
        for paragraph in paragraphs
        for sentence in paragraph["sentences"]
        if selected["anchor"] in sentence["en"]
    ]
    if len(matches) != 1:
        raise ValueError(f"{pid} 讲义句型与真实原句未对齐")
    return dict(matches[0], hint=selected["hint"])


def write_document(pid, title, paper_label, paper, content, stamp):
    d = Document()
    setup(d, title, stamp)
    d.add_heading(title, 0)
    add(d, paper_label + "　·　读后续写配套讲义", "讲义提示")
    d.add_heading("原题与译文", 1)
    if paper.get("instructions"):
        add(d, paper["instructions"], "讲义提示")
    for i, paragraph in enumerate(paper["paragraphs"], 1):
        d.add_heading("原题标题" if paragraph.get("is_heading") else f"原文第{i}段", 2)
        pair(d, paragraph["en"], paragraph["zh"])
    d.add_heading("题给段首", 2)
    if [r["en"] for r in content["starts"]] != [r["en"] for r in paper["starts"]]:
        raise ValueError(f"{pid} 视频段首与原题不同")
    for name, opener in zip(("第一段", "第二段"), paper["starts"], strict=True):
        add(d, name, "讲义提示")
        pair(d, opener["en"], opener["zh"])
    d.add_heading("剧情与写作难点", 1)
    add(d, content["overview"])
    for thought in content["problems"]:
        add(d, thought)
    pattern = original_pattern(pid, paper["paragraphs"])
    d.add_heading("原题句型", 2)
    pair(d, pattern["en"], pattern["zh"])
    add(d, pattern["hint"])
    groups = [[r for r in content["rows"] if r["paragraph"] == p] for p in (1, 2)]
    if len(content["rows"]) != sum(map(len, groups)) or any(
        not rows or [r["number"] for r in rows] != list(range(1, len(rows) + 1)) for rows in groups
    ):
        raise ValueError(f"{pid} 逐句讲解缺失或顺序不符")
    d.add_heading("完整续写", 1)
    for name, start, rows in zip(("第一段", "第二段"), content["starts"], groups, strict=True):
        d.add_heading(name, 2)
        pair(
            d,
            " ".join([start["en"]] + [r["en"] for r in rows]),
            "".join([start["zh"]] + [r["zh"] for r in rows]),
        )
    for name, rows, start in zip(("第一段", "第二段"), groups, content["starts"], strict=True):
        d.add_heading(name + "逐句解析", 1)
        if start.get("lead"):
            add(d, start["lead"])
        for row in rows:
            d.add_heading(f"第{row['number']}句　{row.get('question', '')}", 2)
            if row.get("source_en"):
                add(d, row.get("source") or "原文依据", "讲义提示")
                pair(d, row["source_en"], row["source_zh"])
            add(d, row["why"])
            if row.get("lead"):
                add(d, row["lead"])
            pair(d, row["en"], row["zh"])
            if pid == "x01" and row.get("craft"):
                add(d, row["craft"])
            for e in row.get("expressions", []):
                pair(d, e["en"], e["zh"])
                if e.get("note"):
                    add(d, e["note"])
            for key in ("craft", "credit"):
                if row.get(key) and (key != "craft" or pid != "x01"):
                    add(d, row[key])
    d.add_heading("收笔自查", 1)
    for item in content["ending"]:
        add(d, item)
    buf = BytesIO()
    d.save(buf)
    saved = BytesIO()
    with ZipFile(buf) as source, ZipFile(saved, "w", compression=ZIP_DEFLATED) as zipdoc:
        for name in sorted(source.namelist()):
            info = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            zipdoc.writestr(info, source.read(name))
    blob = saved.getvalue()
    opened = Document(BytesIO(blob))
    paras = [p.text for p in opened.paragraphs]
    anchors = [text for part in paper["paragraphs"] + paper["starts"] for text in (part["en"], part["zh"])]
    for r in content["rows"]:
        anchors.extend([r["en"], r["zh"], r["why"]])
    anchors.extend([content["overview"], *content["ending"]])
    if (
        not all(text in paras for text in anchors)
        or opened.settings.element.find(qn("w:documentProtection")) is not None
    ):
        raise ValueError(f"{pid} Word 中缺少可编辑的原题、译文或视频讲解")
    return blob
