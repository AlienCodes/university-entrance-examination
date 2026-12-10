"""Build the reviewed student book and evidence ledger from the actual bilingual edition."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import html
import json
import re
import shutil
import unicodedata
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import fitz
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "双语修订"
OFFICIAL = "https://ielts.org/cdn/ielts-downloadable-assets/ielts-guidance-and-support/ielts-guides/ielts-writing-band-descriptors.pdf"
OLD = "https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-complete-21-10-v1"
MODELS = "IELTS-Writing-Models-21-10"
REPORT = "IELTS-Writing-Review-96.pdf"
BUNDLE = "IELTS-Writing-Band9-Review.zip"
READINGS = ["连贯与衔接", "词汇", "语法多样性与准确性"]


def e(s):
    return html.escape(str(s))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s).casefold() if c.isalnum())


def digest(paras):
    return sha("\n\n".join(paras).encode())


def paragraph_text(groups):
    return [" ".join(s[0] for s in group) for group in groups]


def names(task):
    return [("任务完成度" if task == 1 else "任务回应"), *READINGS]


def wordcount(s):
    return len(re.findall(r"[A-Za-z0-9]+(?:[’'.-][A-Za-z0-9]+)*", s))


def read_rows(publication):
    old = {r["id"]: r for p in (BASE / "审校数据").glob("*.json") for r in json.loads(p.read_text())}
    reviews = json.loads((HERE / "逐篇审校.json").read_text())
    expected = [
        f"{b}-{t}-{k}"
        for b in range(21, 9, -1)
        for t in (range(5, 9) if b == 12 else range(1, 5))
        for k in (1, 2)
    ]
    if [r["id"] for r in reviews] != expected:
        raise ValueError("Missing or misordered tasks")
    if set(publication["articles"]) != set(expected):
        raise ValueError("Published comparison does not cover this edition")
    result = []
    for n in reviews:
        r = copy.deepcopy(old[n["id"]])
        r["review"] = n
        baseline = paragraph_text(r["aligned"])
        published = publication["articles"][r["id"]]
        if (
            not published["all_english_paragraphs_found_in_pdf"]
            or published["published_word_english_sha256"] != n["source_sha256"]
        ):
            raise ValueError(("Published Word or PDF disagrees with the source", r["id"]))
        if r["task"] == 1 and published["chart_sha256"] != [n["chart_sha256"]]:
            raise ValueError(("Published Word used a different chart", r["id"]))
        if digest(baseline) != n["source_sha256"]:
            raise ValueError(("Wrong delivered essay", r["id"]))
        if r["task"] == 1 and sha((BASE / r["chart"]).read_bytes()) != n["chart_sha256"]:
            raise ValueError(("Chart mismatch", r["id"]))
        if len(n["criteria"]) != 4 or not all(n["criteria"]):
            raise ValueError(("Missing editorial evidence", r["id"]))
        for h in sorted(n["revisions"], key=lambda x: (x["p"], x["first"]), reverse=True):
            group = r["aligned"][h["p"] - 1]
            old_slice = group[h["first"] - 1 : h["last"]]
            if " ".join(x[0] for x in old_slice) != h["before"] or not all(
                len(v) == 2 and all(v) for v in h["after"]
            ):
                raise ValueError(("Stale revision or missing translation", r["id"], h))
            group[h["first"] - 1 : h["last"]] = h["after"]
        r["en"] = paragraph_text(r["aligned"])
        r["zh"] = ["".join(s[1] for s in group) for group in r["aligned"]]
        r["wordcount"] = wordcount(" ".join(r["en"]))
        if digest(r["en"]) != n["reviewed_sha256"] or r["wordcount"] < (150 if r["task"] == 1 else 250):
            raise ValueError(("Essay check", r["id"]))
        result.append(r)
    return result


METHOD = "这套资料按 IELTS 公开的 Band 9 描述进行教学审校。小作文核对原图、概述和关键比较，大作文核对每一问、立场和论证。两类文章都核对连贯、用词与语法。逐篇证据见随附审校记录。"
AUTHORITY = "旧版评分册中的 96 个总分均标为教学评分 9/9。现有材料没有附雅思官方对这 96 篇的逐篇评分。"
CSS = """
@page{size:A4;margin:15mm 18mm 16mm}
*{box-sizing:border-box}
body{margin:0;color:#182c31;font:10.4pt/1.55 'Noto Sans CJK SC',sans-serif}
.sheet{break-after:page;display:flow-root}.sheet:last-child{break-after:auto}
.eyebrow{color:#315d61;font:600 9.5pt/1.4 'Noto Sans CJK SC';letter-spacing:.5px;border-bottom:1px solid #a0b6b2;padding-bottom:2.4mm;margin-bottom:3.2mm}
h1{font:700 21pt/1.24 'Noto Serif CJK SC',serif;margin:0 0 4mm;color:#153d43}
h2{font:600 12.2pt/1.4 'Noto Sans CJK SC',sans-serif;color:#25575d;margin:4mm 0 1.6mm}
p{margin:0 0 2.4mm;orphans:2;widows:2}
.en{font:12.35pt/1.38 'Liberation Serif',serif;color:#182528}
.q{font:italic 11.7pt/1.35 'Liberation Serif',serif;color:#29464b;border-left:2px solid #85a4a0;padding-left:3mm}
.cn{font:10.4pt/1.58 'Noto Sans CJK SC',sans-serif}
.caption{font:9pt/1.48 'Noto Sans CJK SC';color:#486064}
figure{margin:5mm 0 0;text-align:center}img{max-width:174mm;max-height:154mm;width:auto;height:auto}
.note{border-top:1px solid #d5dedd;margin-top:2.5mm;padding-top:2.5mm}
.criteria{display:grid;grid-template-columns:32mm auto;column-gap:4mm;margin-top:1.7mm}
.key{font-weight:650;color:#235459}.chip{font-size:9.2pt;color:#6f492e}
.books{columns:2;column-gap:10mm}.bookline{margin:0 0 2mm}
.before,.after{font:11.1pt/1.35 'Liberation Serif',serif}
a{color:#24575d;text-decoration:underline}.guide p{margin:0 0 4mm}
"""


def heading(r, section):
    return f'<div class="eyebrow">剑桥雅思学术写作　/　B{r["book"]} · Test {r["test"]} · Task {r["task"]}　/　{section}</div><h1>{e(r["title"])}</h1>'


def pp(texts, cls):
    return "".join(f'<p class="{cls}">{e(t)}</p>' for t in texts)


def sheet(body, label):
    return f'<article class="sheet" data-label="{e(label)}">{body}</article>'


def cnlabel(r):
    return f'第{r["book"]}册 · Test {r["test"]} · Task {r["task"]}　{r["title"]}'


def intro(rows, report=False):
    edited = sum(bool(r["review"]["revisions"]) for r in rows)
    counts = f"共 96 篇，48 篇小作文，48 篇大作文。与原交付文件对照，{edited} 篇有英文修订，{len(rows)-edited} 篇保留原有英文。"
    label = "逐篇审校记录" if report else "写作范文与中文对照"
    s = f'<div class="eyebrow">剑桥雅思学术写作　/　第21至10册</div><h1>{label}</h1><div class="guide"><p>{counts}</p><p>{METHOD}</p><p>{AUTHORITY}</p>'
    if report:
        s += "<h2>怎样读每篇记录</h2><p>先看题号和英文题目。四项审校意见分别列出可以回到图表或正文检查的依据。有英文修订的篇目同时列出交付旧句和本版新句，便于核对手中的讲义或视频。</p>"
    else:
        s += "<h2>怎样查到一道题</h2><p>PDF 书签按册和题号排列。小作文先看原题图，再翻页读英文范文和中文对照。大作文先读英文题目及全文，再翻页对照中文。第12册沿用纸本 Test 5–8 的编号。</p>"
    s += f'<p>评分依据　<a href="{OFFICIAL}">IELTS Writing Band Descriptors</a>　｜　<a href="{OLD}">原交付版本</a></p></div>'
    s += (
        '<h2>按册查找</h2><div class="books">'
        + "".join(
            f'<p class="bookline">剑桥雅思 {b}　·　Test {"5–8" if b==12 else "1–4"}　·　8篇</p>'
            for b in range(21, 9, -1)
        )
        + "</div>"
    )
    return sheet(s, label)


def model_sheets(r):
    q = f'<p class="q">{e(r["question"])}</p>'
    english = pp(r["en"], "en")
    chinese = pp(r["zh"], "cn")
    key = cnlabel(r)
    if r["task"] == 1:
        image_path = BASE / r["chart"]
        mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
        embedded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        diagram = f'<figure><img src="data:{mime};base64,{embedded}" alt="小作文原题图"/></figure>'
        first = (
            heading(r, "原题与题图")
            + q
            + '<p class="en">Summarise the information by selecting and reporting the main features, and make comparisons where relevant.</p>'
            + f'<p class="cn">{e(r["question_zh"])}</p>'
            + diagram
        )
        second = heading(r, "范文与中译") + f"<h2>英文范文</h2>{english}<h2>中文对照</h2>{chinese}"
    else:
        first = heading(r, "原题与范文") + q + "<h2>英文范文</h2>" + english
        second = (
            heading(r, "题目与范文中译")
            + f'<h2>题目</h2><p class="cn">{e(r["question_zh"])}</p><h2>中文对照</h2>'
            + chinese
        )
    return [sheet(first, key), sheet(second, key + " · 对照")]


def audit_sheet(r):
    data = r["review"]
    status = "英文已修订" if data["revisions"] else "本次复核保留原有英文"
    s = heading(r, "逐篇审校") + f'<p class="q">{e(r["question"])}</p><p class="chip">{status}</p>'
    s += "".join(
        f'<div class="criteria"><div class="key">{name}</div><p>{e(note)}</p></div>'
        for name, note in zip(names(r["task"]), data["criteria"], strict=True)
    )
    for change in data["revisions"]:
        s += f'<div class="note"><h2>第{change["p"]}段 · 英文修订</h2><p class="caption">交付旧句</p><p class="before">{e(change["before"])}</p><p class="caption">本版新句</p><p class="after">{e(" ".join(x[0] for x in change["after"]))}</p></div>'
    return sheet(s, cnlabel(r))


def print_sheets(pieces, out, stem, css=CSS):
    source = out / ".proof" / (stem + ".html")
    source.parent.mkdir(exist_ok=True)
    source.write_text(
        '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>'
        + css
        + "</style><body>"
        + "".join(pieces)
        + "</body></html>"
    )
    raw = source.with_suffix(".pdf")
    with sync_playwright() as pw:
        br = pw.chromium.launch(
            executable_path=shutil.which("chromium") or shutil.which("google-chrome"),
            args=["--no-sandbox", "--disable-gpu"],
        )
        pg = br.new_page()
        pg.set_content(source.read_text(), wait_until="load")
        pg.emulate_media(media="print")
        pg.add_style_tag(content="body{width:174mm}")
        pg.evaluate("document.fonts.ready")
        if not pg.evaluate("Array.from(document.images).every(i=>i.complete&&i.naturalWidth>0)"):
            raise ValueError("Unloaded question chart")
        overflow = pg.locator("article").evaluate_all(
            "(xs)=>xs.map(x=>[x.dataset.label,x.getBoundingClientRect().height]).filter(x=>x[1]>994)"
        )
        if overflow:
            raise ValueError(("Article exceeds printable height", overflow))
        pg.pdf(
            path=str(raw),
            prefer_css_page_size=True,
            print_background=True,
            display_header_footer=True,
            header_template="<span></span>",
            footer_template='<div style="width:100%;text-align:right;padding-right:18mm;font:9px Arial;color:#526969"><span class="pageNumber"></span> / <span class="totalPages"></span></div>',
        )
        br.close()
    return raw


def pdf(rows, out, review=False, *, cover=None):
    pieces = [cover if cover is not None else intro(rows, review)]
    for r in rows:
        pieces.extend([audit_sheet(r)] if review else model_sheets(r))
    basename = REPORT if review else MODELS + ".pdf"
    raw = print_sheets(pieces, out, "review" if review else "models")
    with fitz.open(raw) as d:
        if len(d) != len(pieces):
            raise ValueError(("Unexpected page count", basename, len(d), len(pieces)))
        toc = [[1, "使用说明", 1]]
        current = None
        for i, r in enumerate(rows):
            page = 2 + i * (1 if review else 2)
            if r["book"] != current:
                toc.append([1, f'剑桥雅思 {r["book"]}', page])
                current = r["book"]
            toc.append([2, f'Test {r["test"]} · Task {r["task"]}　{r["title"]}', page])
            text = norm(" ".join(d[j].get_text() for j in range(page - 1, page + (0 if review else 1))))
            must = [r["title"], r["question"], *(r["review"]["criteria"] if review else r["en"] + r["zh"])]
            if review:
                for ch in r["review"]["revisions"]:
                    must.extend((ch["before"], " ".join(s[0] for s in ch["after"])))
            if any(norm(x) not in text for x in must):
                raise ValueError(
                    ("PDF text mismatch", r["id"], [x[:70] for x in must if norm(x) not in text])
                )
            if not review and r["task"] == 1 and not d[page - 1].get_images():
                raise ValueError(("Missing printed diagram", r["id"]))
        d.set_toc(toc)
        d.set_metadata(
            {
                "title": "剑桥雅思学术写作 · " + ("逐篇审校记录" if review else "写作范文与中文对照"),
                "subject": "第21至10册，依据 IELTS Writing Band Descriptors 审校",
            }
        )
        d.save(out / basename, garbage=3, deflate=True)


def word(rows, out, *, preface=None):
    d = Document()
    sec = d.sections[0]
    sec.page_width = Mm(210)
    sec.page_height = Mm(297)
    sec.left_margin = sec.right_margin = Mm(19)
    sec.top_margin = sec.bottom_margin = Mm(17)
    normal = d.styles["Normal"]
    normal.font.name = "Liberation Serif"
    normal.font.size = Pt(11.5)
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Noto Sans CJK SC")
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.23
    d.core_properties.title = "剑桥雅思学术写作 第21至10册 · 写作范文与中文对照"
    d.add_heading("剑桥雅思学术写作 · 第21至10册", 0)
    d.add_heading("写作范文与中文对照", 1)
    if preface is None:
        preface = [
            METHOD,
            AUTHORITY,
            "共48篇小作文及48篇大作文。Word 导航窗格按题号定位。第12册保留纸本 Test 5–8。",
            "官方评分依据 " + OFFICIAL,
        ]
    for t in preface:
        d.add_paragraph(t)
    for r in rows:
        d.add_page_break()
        d.add_heading(cnlabel(r), 1)
        d.add_paragraph(r["question"])
        if r["task"] == 1:
            d.add_paragraph(
                "Summarise the information by selecting and reporting the main features, and make comparisons where relevant."
            )
        d.add_paragraph(r["question_zh"])
        if r["task"] == 1:
            src = BASE / r["chart"]
            with Image.open(src) as im:
                w, h = im.size
            width = min(167, 150 * w / h)
            d.add_picture(str(src), width=Mm(width))
            d.add_page_break()
        d.add_heading("英文范文", 2)
        for en in r["en"]:
            d.add_paragraph(en)
        if r["task"] == 2:
            d.add_page_break()
        d.add_heading("中文对照", 2)
        for zh in r["zh"]:
            d.add_paragraph(zh)
    path = out / (MODELS + ".docx")
    d.save(path)
    check = Document(path)
    text = norm(" ".join(p.text for p in check.paragraphs))
    if len(check.inline_shapes) != 48:
        raise ValueError("DOCX illustration count")
    for r in rows:
        if any(norm(s) not in text for s in r["en"] + r["zh"]):
            raise ValueError(("DOCX text", r["id"]))


def len_pdf(path):
    with fitz.open(path) as document:
        return len(document)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("output", type=Path)
    args = a.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    publication = json.loads((HERE / "交付旧稿核对.json").read_text())
    rows = read_rows(publication)
    word(rows, out)
    pdf(rows, out)
    pdf(rows, out, True)
    files = [MODELS + ".pdf", MODELS + ".docx", REPORT]
    with ZipFile(out / BUNDLE, "w", compression=ZIP_DEFLATED, compresslevel=4) as z:
        for f in files:
            z.write(out / f, f)
    with ZipFile(out / BUNDLE) as z:
        if z.testzip() or any(z.read(f) != (out / f).read_bytes() for f in files):
            raise ValueError("Download ZIP mismatch")
    receipt = {
        "source_release": OLD,
        "rubric": OFFICIAL,
        "articles": len(rows),
        "charts": sum(r["task"] == 1 for r in rows),
        "changed_ids": [r["id"] for r in rows if r["review"]["revisions"]],
        "published_source_matches": {
            "word_essays": len(publication["articles"]),
            "individual_pdf_essays": sum(
                p["all_english_paragraphs_found_in_pdf"] for p in publication["articles"].values()
            ),
            "old_pdf_totals_labelled_teaching_9_of_9": publication["old_pdf_totals_labelled_teaching_9_of_9"],
        },
        "output_pdf_pages": {f: len_pdf(out / f) for f in files if f.endswith(".pdf")},
        "words_for_length_check": {r["id"]: r["wordcount"] for r in rows},
        "sha256": {f: sha((out / f).read_bytes()) for f in [*files, BUNDLE]},
    }
    (out / "verification.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print("Checked", len(rows), "essays,", len(receipt["changed_ids"]), "revised.", flush=True)


if __name__ == "__main__":
    main()
