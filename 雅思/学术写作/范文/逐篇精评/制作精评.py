"""Build and read back the Cambridge Academic Writing manuscripts and annotated assessments."""

import argparse
import base64
import csv
import hashlib
from html import escape as e
import io
import json
from pathlib import Path
import shutil
import tempfile
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile

import fitz
from docx import Document
from docx.shared import Cm, Pt
from lxml import html as lhtml
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
TAG = "ielts-writing-21-10-manuscript-audit-v4"
CHART_TAG = "ielts-writing-21-10-hd-v4"
REPO = "AlienCodes/university-entrance-examination"
OFFICIAL = "https://ielts.org/cdn/ielts-downloadable-assets/ielts-guidance-and-support/ielts-guides/ielts-writing-band-descriptors.pdf"
WEIGHTS = "https://ielts.org/take-a-test/your-results/ielts-scoring-in-detail"
SAMPLES = "https://ielts.org/cdn/computer-delivered-sample-tests-academic-writing/ielts-academic-writing-example-responses-to-parts-1-and-2-with-band-scores-and-examiner-comments.pdf"
VOLUMES = {
    1: "IELTS-Task1-48-Models-and-Assessments.pdf",
    2: "IELTS-Task2-48-Models-and-Assessments.pdf",
}
WORD = "IELTS-Writing-96-Bilingual-Models.docx"
INDEX = "IELTS-Writing-96-Assessments.csv"
ARCHIVE = "IELTS-Writing-96-Models-and-Assessments.zip"
RECEIPT = "verification.json"
BOOKS = range(21, 9, -1)
IDS = [f"{b}-{t}-{k}" for b in BOOKS for t in (range(5, 9) if b == 12 else range(1, 5)) for k in (1, 2)]
TASK_RULE = {
    1: "Summarise the information by selecting and reporting the main features, and make comparisons where relevant.",
    2: "Give reasons for your answer and include any relevant examples from your own knowledge or experience.",
}
CRITERIA = {
    1: ("任务完成度", "Task Achievement"),
    2: ("任务回应", "Task Response"),
    "C": ("连贯与衔接", "Coherence and Cohesion"),
    "L": ("词汇资源", "Lexical Resource"),
    "G": ("语法多样性与准确性", "Grammatical Range and Accuracy"),
}
T1 = {"T1": "完整、恰当地回应所有读图要求", "T2": "内容疏漏极为少见"}
T2 = {
    "T1": "恰当回应题意，并深入探讨",
    "T2": "立场清楚、充分展开，直接回答问题",
    "T3": "观点相关，展开充分，有足够支持",
    "T4": "内容或论据的疏漏极为少见",
}
SHARED = {
    "C1": "行文脉络易于跟随",
    "C2": "衔接自然，极少引人注意",
    "C3": "即使出现逻辑或衔接疏漏，影响也极小",
    "C4": "分段处理娴熟，有助于阅读",
    "L1": "选词灵活，意义准确",
    "L2": "用词范围广，搭配、语体的处理准确、自然且娴熟",
    "L3": "拼写和构词错误极少，对交流影响很小",
    "G1": "在题目所需的范围内，灵活、准确地运用丰富句式",
    "G2": "全篇语法和标点运用得当",
    "G3": "偶发的小错极少，对交流影响很小",
}


def rubric(task):
    return (T1 if task == 1 else T2) | SHARED


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def body_hash(paras):
    return digest("\n\n".join(paras).encode())


def wordcount(paras):
    # Count a written number such as 5,398 or 4.5, and a hyphenated compound, once.
    return sum(any(character.isalnum() for character in token) for p in paras for token in p.split())


def read(path):
    return json.loads(path.read_text("utf-8"))


def quote_location(row, phrase):
    positions = [i for i, p in enumerate(row["en"], 1) if phrase and phrase in p]
    if not positions:
        raise ValueError((row["id"], "Quoted evidence missing from final English", phrase))
    return "、".join(str(i) for i in positions)


def validate(rows):
    if [v["id"] for v in rows] != IDS:
        raise ValueError("Expected the 96 distinct book/test/task identifiers in original order")
    original = {
        f"{v['book']}-{v['test']}-{v['task']}": v for v in read(PARENT / "双语修订/原题索引.json")
    }
    charts = read(PARENT / "彩色题图/题号与原题复核.json")["charts"]
    previous = {v["id"]: v["sha256"] for v in read(PARENT / "逐项批改/逐项批改.json")}
    for r in rows:
        k = r["id"]
        q = original[k]
        expected = [q[n] for n in ("book", "test", "task", "title", "question", "source")]
        if expected != [r[n] for n in ("book", "test", "task", "title", "question", "source_url")]:
            raise ValueError((k, "Misplaced question or title"))
        if r["source_english_sha256"] != previous[k] or r["sha256"] != body_hash(r["en"]):
            raise ValueError((k, "Wrong manuscript version"))
        if (
            len(r["en"]) != len(r["zh"])
            or any(not p.strip() for p in r["en"] + r["zh"])
            or wordcount(r["en"]) < (150 if r["task"] == 1 else 250)
        ):
            raise ValueError((k, "Incomplete English or translation"))
        if r["translation_sha256"] != body_hash(r["zh"]):
            raise ValueError((k, "Translation changed"))
        if len(r["primary"]) != 4 or len(r["task_checks"]) < 2 or not r["challenge"]:
            raise ValueError((k, "Incomplete primary assessment"))
        rev = r["independent"]
        clauses = rubric(r["task"])
        if rev["sha256"] != r["sha256"] or set(rev["clauses"]) != set(clauses) or len(rev["bands"]) != 4:
            raise ValueError((k, "Independent assessment is incomplete or bound to another draft"))
        for i, crit in enumerate(r["primary"]):
            quote_location(r, crit["quote"])
            if not crit["why"].strip() or any(
                type(x) is not int or not 0 <= x <= 9 for x in (crit["band"], rev["bands"][i])
            ):
                raise ValueError((k, "Invalid assessment", i))
        for code in clauses:
            phrase, note = rev["clauses"][code]
            quote_location(r, phrase)
            if not note.strip():
                raise ValueError((k, code, "Missing descriptor-level assessment"))
        if r["task"] == 1:
            fig = k.rsplit("-", 1)[0]
            if (
                r["chart_sha256"] != charts[fig]["approved_svg_sha256"]
                or file_sha(chart_path(r)) != r["chart_sha256"]
            ):
                raise ValueError((k, "Wrong source figure"))


def chart_path(r):
    ident = f"{r['book']}-{r['test']}.svg"
    dirs = PARENT / "彩色题图"
    paths = list((dirs / "统计图").glob(ident)) + list((dirs / "高清示意图").glob(ident))
    if len(paths) != 1:
        raise ValueError((ident, "Expected a unique figure"))
    return paths[0]


def key_names(r):
    return [CRITERIA[r["task"]], CRITERIA["C"], CRITERIA["L"], CRITERIA["G"]]


def label(r):
    return f"剑桥雅思 {r['book']} · Test {r['test']} · Task {r['task']}"


def filename(r):
    return f"Book{r['book']}/Test{r['test']}/Task{r['task']}.html"


def satisfied(r):
    return (
        all(v["band"] == 9 for v in r["primary"])
        and r["independent"]["bands"] == [9] * 4
        and not r["independent"]["unresolved"]
    )


def status(r):
    return "两次评阅的四项均估 9" if satisfied(r) else "有分项保留，见逐项评语"


def para(text, cls=""):
    return f'<p class="{cls}">{e(text)}</p>'


def heading(level, text):
    return f"<h{level}>{e(text)}</h{level}>"


def citation(r, phrase):
    pos = quote_location(r, phrase)
    return f'<div class="cite"><span>英文第 {pos} 段</span><q lang="en">{e(phrase)}</q></div>'


def prompt_block(r):
    task = r["task"]
    minimum = 150 if task == 1 else 250
    note = f"{20 if task==1 else 40} 分钟左右　·　至少 {minimum} 词"
    return (
        heading(1, r["title"])
        + para(note, "meta")
        + para(r["question"], "question")
        + para(TASK_RULE[task], "directions")
    )


def chart_block(r):
    content = base64.b64encode(chart_path(r).read_bytes()).decode()
    return f'<img alt="{e(r["title"])}" class="figure" src="data:image/svg+xml;base64,{content}">'


def marks_table(r):
    cols = []
    for i, (cn, _) in enumerate(key_names(r)):
        cols.append((cn, r["primary"][i]["band"], r["independent"]["bands"][i]))
    return (
        '<table class="marks"><thead><tr><th>评分项目</th><th>编辑估分</th><th>独立估分</th></tr></thead><tbody>'
        + "".join(f"<tr><td>{cn}</td><td>{a}</td><td>{b}</td></tr>" for cn, a, b in cols)
        + "</tbody></table>"
    )


def criteria_sections(r, idx):
    prefix = ("T", "C", "L", "G")[idx]
    cn, en = key_names(r)[idx]
    primary = r["primary"][idx]
    peer = r["independent"]
    scores = f'编辑估分 {primary["band"]}　·　独立估分 {peer["bands"][idx]}'
    intro = (
        heading(3, cn)
        + f'<div class="critmeta">{en}　·　{scores}</div>'
        + citation(r, primary["quote"])
        + para(primary["why"])
    )
    result = [intro]
    for code, desc in rubric(r["task"]).items():
        if code.startswith(prefix):
            phrase, why = peer["clauses"][code]
            result.append(
                '<div class="check">' + heading(4, desc) + citation(r, phrase) + para(why) + "</div>"
            )
    return result


def sections(r):
    en = list(map(lambda p: para(p, "model"), r["en"]))
    zh = list(map(lambda p: para(p, "translation"), r["zh"]))
    model = heading(2, "英文范文") + para(f'约 {wordcount(r["en"])} 词', "meta")
    source_link = f'<p class="source"><a href="{e(r["source_url"])}">题目来源</a></p>'
    if r["task"] == 1:
        out = [
            ("原题与题图", [prompt_block(r), chart_block(r) + source_link]),
            ("英文范文与参考译文", [model + en[0], *en[1:], heading(2, "参考译文") + zh[0], *zh[1:]]),
        ]
    else:
        out = [
            ("原题与英文范文", [prompt_block(r) + source_link, model + en[0], *en[1:]]),
            ("参考译文", [heading(2, "参考译文") + zh[0], *zh[1:]]),
        ]
    notes = [
        heading(2, "四项教学估分") + marks_table(r) + para(status(r), "result"),
        heading(3, "审题核对") + para(r["task_checks"][0]),
        *[para(x) for x in r["task_checks"][1:]],
        heading(3, "最可能的扣分处") + para(r["challenge"]),
    ]
    if r.get("spot_check"):
        notes.append(heading(3, "补充核对") + para(r["spot_check"]))
    if r["independent"]["unresolved"]:
        notes.extend(
            heading(3, "独立复评的保留意见") + para(x) if i == 0 else para(x)
            for i, x in enumerate(r["independent"]["unresolved"])
        )
    if not satisfied(r) and r["independent"].get("repair_suggestion"):
        notes.append(heading(3, "独立复评的修改建议") + para(r["independent"]["repair_suggestion"]))
    if r["changes"]:
        notes.extend(
            (heading(3, "本轮校订") if i == 0 else "") + para(x) for i, x in enumerate(r["changes"])
        )
    if r.get("reassessment"):
        notes.extend(
            (heading(3, "根据复评再修订") if i == 0 else "") + para(x)
            for i, x in enumerate(r["reassessment"])
        )
    out.append(("评分与核对", notes))
    out.append(("任务与衔接", criteria_sections(r, 0) + criteria_sections(r, 1)))
    out.append(("词汇与语法", criteria_sections(r, 2) + criteria_sections(r, 3)))
    return out


CSS = """
*{box-sizing:border-box}
html{--ink:#182e3a;--muted:#4d646f;--teal:#185f61;--line:#c4d4d4;--pale:#edf5f2}
body{margin:0;color:var(--ink);background:white;font:10.3pt/1.48 "Noto Sans CJK SC","Microsoft YaHei",sans-serif}
h1,h2,h3,h4,p{margin:0}h1{font-size:20pt;line-height:1.22;margin:1.2mm 0 2.4mm}h2{font-size:15pt;color:var(--teal);line-height:1.3;margin:1mm 0 2mm}
h3{font-size:12pt;color:var(--teal);line-height:1.36;margin:1mm 0 1.5mm}h4{font-size:10.3pt;font-weight:650;line-height:1.4;margin:1mm 0}
p{margin-bottom:2mm}.meta,.source,.critmeta{font-size:8.4pt;color:var(--muted)}.critmeta{margin:-.4mm 0 1.4mm}
.model,.question,q,.directions{font-family:"Liberation Serif","Times New Roman","Noto Serif CJK SC",serif}
.model{font-size:11.4pt;line-height:1.42;margin:0 0 2.5mm}.question{font-size:12pt;line-height:1.39;font-weight:bold}.directions{font-size:10.5pt;color:#40545c}
.translation{line-height:1.55}.source{margin-top:1.5mm}a{color:#166570}.figure{width:100%;height:151mm;object-fit:contain;display:block;margin:3mm 0}
.marks,.index{border-collapse:collapse;width:100%;margin:1mm 0 2.5mm}.marks th,.marks td,.index th,.index td{border-bottom:1px solid var(--line);padding:1mm 2.5mm;text-align:left}
th{color:var(--teal);font-weight:bold;background:var(--pale)}td:nth-child(n+2),th:nth-child(n+2){font-variant-numeric:tabular-nums}
.result{color:var(--teal);font-weight:600}.cite{border-left:2px solid #8fb9b3;padding:0 0 0 2.5mm;margin:1mm 0}
.cite span{font:8pt "Noto Sans CJK SC",sans-serif;color:var(--muted);margin-right:2mm}
.cite q{font-size:10.5pt;line-height:1.28;color:#244952}.cite q:before,.cite q:after{content:none}
.check{border-top:1px solid #e2e9e8;padding-top:.8mm}.check p{font-size:9.8pt;line-height:1.46}
.unit{display:flow-root;margin-bottom:1.5mm}.unit:last-child{margin-bottom:0}
.page{width:210mm;height:297mm;padding:12mm 16mm 13mm;position:relative;overflow:hidden;break-after:page;background:white}
.page:last-child{break-after:auto}.running{height:10mm;border-bottom:1.5px solid var(--teal);display:flex;justify-content:space-between;align-items:flex-start;font-size:9pt;color:var(--muted)}
.content{height:252mm;margin-top:4mm;display:flow-root}.foot{height:7mm;border-top:1px solid var(--line);padding-top:1mm;position:absolute;bottom:8mm;left:16mm;right:16mm;font-size:8pt;color:var(--muted);display:flex;justify-content:space-between}
@page{size:A4;margin:0}
@media screen{body.offline{background:#ecf1f1}.reader{background:white;max-width:870px;margin:0 auto;padding:clamp(16px,5vw,50px)}.reader header{font-size:11pt;color:var(--teal);margin:0 0 12px}.reader .figure{height:auto;max-height:650px}.reader section{margin:28px 0}.reader .unit{margin:8px 0}}
@media print{.reader{padding:13mm 16mm}.reader section{break-inside:auto;margin:5mm 0}.reader .unit{break-inside:avoid}}
"""
LAYOUT = """(units) => {
  const result = [];
  let pageNo=0;
  const create = (item) => {
    const page=document.createElement("article");page.className="page";
    const head=document.createElement("header");head.className="running";
    const ident=document.createElement("b");ident.textContent=item.name;head.appendChild(ident);
    const sec=document.createElement("span");sec.textContent=item.section;head.appendChild(sec);page.appendChild(head);
    const content=document.createElement("main");content.className="content";page.appendChild(content);
    const footer=document.createElement("footer");footer.className="foot";
    const text=document.createElement("span");text.textContent="IELTS Academic Writing · 逐篇精评";footer.appendChild(text);
    const number=document.createElement("span");number.textContent=String(++pageNo);footer.appendChild(number);
    page.appendChild(footer);document.body.appendChild(page);result.push({id:item.id,section:item.section,page:pageNo});return content;
  };
  for (const group of units) {
    let content=create(group);
    const groupPages=[content];
    for (const fragment of group.blocks) {
      const block=document.createElement("div");block.className="unit";block.innerHTML=fragment;content.appendChild(block);
      if (block.getBoundingClientRect().bottom>content.getBoundingClientRect().bottom-1) {
        if (content.childElementCount===1) throw Error("Block too tall: "+group.id+" "+group.section);
        block.remove();content=create(group);groupPages.push(content);content.appendChild(block);
        if (block.getBoundingClientRect().bottom>content.getBoundingClientRect().bottom-1) throw Error("Block overflow: "+group.id);
      }
    }
    // Keep whole evidence blocks together and avoid nearly empty continuation pages.
    const occupied = el => el.lastElementChild.getBoundingClientRect().bottom-el.getBoundingClientRect().top;
    for (let pass=0;pass<groupPages.length;pass++) {
      let changed=false;
      for (let i=groupPages.length-1;i>0;i--) {
        const before=groupPages[i-1],after=groupPages[i];
        while (before.children.length>1) {
          const oldGap=occupied(before)-occupied(after);
          if (oldGap<=0) break;
          const block=before.lastElementChild;
          after.prepend(block);
          if (occupied(after)>after.getBoundingClientRect().height-1 || Math.abs(occupied(before)-occupied(after))>=oldGap) {
            before.appendChild(block);break;
          }
          changed=true;
        }
      }
      if (!changed) break;
    }
  }
  return result;
}"""


def html_page(title, body, cls=""):
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title><style>{CSS}</style></head><body class="{cls}">{body}</body></html>'


def official_links(task):
    return f'<p class="source"><a href="{OFFICIAL}#page={3 if task==1 else 7}">IELTS 官方评分描述</a>　<a href="{WEIGHTS}">四项评分与权重</a>　<a href="{SAMPLES}">官方样卷与考官评语</a></p>'


def introduction(rows, task):
    counts = sum(satisfied(r) for r in rows)
    stats = f"本册 {len(rows)} 篇，两名评阅者在四个单项均估为 9 的有 {counts} 篇。"
    if counts != len(rows):
        stats += f"另有 {len(rows)-counts} 篇仍有分项保留，对应篇目保留具体理由。"
    blocks = [
        heading(1, ("小作文" if task == 1 else "大作文") + " · 范文与逐项精评")
        + para("剑桥雅思 Academic Writing　第 21 至 10 册", "meta"),
        heading(2, "怎样读一份批改")
        + para(
            "先读英文原题和范文，再看两组独立给出的四项教学估分。报告逐条列出官方 9 分描述的中文大意，每一条都附有定稿英文、所在段落及具体判断。引文供定位，分数依据整篇表现。"
        ),
        para(
            "第 12 册采用原书的 Test 5–8。其他各册是 Test 1–4。PDF 书签可直接跳转到任意篇的原题、范文和评分。"
        ),
        heading(3, "九分的依据")
        + para(
            "本次采用 IELTS 官网现行的《Writing Band Descriptors》（2023 年 5 月更新）。四项在单项任务中等权。完整写作考试的 Task 2 权重大于 Task 1。官方 9 分档允许极罕见且对表达影响很小的语言失误。"
        ),
        para(
            (
                "小作文按图面证据评任务完成度。对没有印出数字的点，按刻度使用合理近似值。对原因的解释也必须有图面证据。"
                if task == 1
                else "大作文逐问检查立场、论证和支持。例子要说明观点成立的原因及适用条件。假设情境应读得出是假设。"
            )
        ),
        para(
            "区分 8 档与 9 档时，重点检查能否完整而恰当地回应读图任务，包括单位、比较对象及图面能支持的精度。一处误读也要看它是否改变主要特征。"
            if task == 1
            else "区分 8 档与 9 档时，重点检查每一问是否得到深入回应，以及例子和解释能否充分支持所持立场。譬如只举出一项可能的益处，还需要说明在题目所问的条件下，它为何足以支撑结论。"
        ),
        heading(3, "本轮评阅结果")
        + para(stats)
        + para(
            "编辑与独立复评均为 AI 教学评阅。独立评阅时只看题目、英文稿及小作文题图。每项给出的是本次估分，考生参加正式考试时的成绩由雅思考官评定。"
        ),
        official_links(task),
    ]
    return blocks


def offline(row, groups):
    main = (
        '<main class="reader"><header>'
        + e(label(row))
        + "</header>"
        + "".join(
            "<section>" + "".join('<div class="unit">' + x + "</div>" for x in units) + "</section>"
            for _, units in groups
        )
        + official_links(row["task"])
        + '<p><a href="../../目录.html">返回全套目录</a></p></main>'
    )
    return html_page(label(row) + " " + row["title"], main, "offline")


def make_directory(rows):
    items = []
    for book in BOOKS:
        lines = []
        for r in rows:
            if r["book"] == book:
                lines.append(
                    f'<tr><td>{r["test"]}</td><td>Task {r["task"]}</td><td><a href="{filename(r)}">{e(r["title"])}</a></td><td>{status(r)}</td></tr>'
                )
        items.append(
            heading(2, f"剑桥雅思 {book}")
            + '<table class="index"><thead><tr><th>Test</th><th>任务</th><th>题名</th><th>教学估分</th></tr></thead><tbody>'
            + "".join(lines)
            + "</tbody></table>"
        )
    title = "96 篇剑桥雅思写作范文与逐项精评"
    return html_page(
        title,
        '<main class="reader">'
        + heading(1, title)
        + para("点击题名可打开该篇的原题、定稿、参考译文和逐条评分依据。小作文题图已嵌入，可离线阅读。")
        + "".join(items)
        + official_links(1)
        + "</main>",
        "offline",
    )


def print_volume(rows, task, groups, browser, out):
    name = "Academic Writing Task " + str(task)
    items = [{"id": "intro", "name": name, "section": "评分说明", "blocks": introduction(rows, task)}]
    for r in rows:
        items.extend(
            {"id": r["id"], "name": label(r), "section": s, "blocks": b} for s, b in groups[r["id"]]
        )
    page = browser.new_page()
    page.emulate_media(media="print")
    page.set_content(html_page(name, ""))
    page.evaluate(
        """async()=>{for(const f of ['10pt "Noto Sans CJK SC"','11pt "Liberation Serif"'])await document.fonts.load(f,'原题 Example');await document.fonts.ready;}"""
    )
    placement = page.evaluate(LAYOUT, items)
    visual = page.evaluate(
        """async()=>{await Promise.all([...document.images].map(img=>img.decode()));await document.fonts.ready;return [...document.querySelectorAll('.page')].every(pg=>{const main=pg.querySelector('main').getBoundingClientRect();return [...pg.querySelectorAll('.unit')].every(el=>el.getBoundingClientRect().bottom<=main.bottom+0.2)&&[...pg.querySelectorAll('.figure')].every(el=>el.naturalWidth>0);});}"""
    )
    if not visual:
        raise ValueError("An image is unreadable or printed text exceeds its page")
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d) / "book.pdf"
        page.pdf(path=str(raw), prefer_css_page_size=True, print_background=True)
        page.close()
        by_id = {}
        toc = [[1, "评分说明", 1]]
        prev_book = None
        prev_id = None
        prev_section = None
        lookup = rows_by_id(rows)
        for item in placement:
            k = item["id"]
            n = item["page"]
            if k == "intro":
                continue
            by_id.setdefault(k, []).append(n)
            row = lookup[k]
            if row["book"] != prev_book:
                toc.append([1, f'剑桥雅思 {row["book"]}', n])
                prev_book = row["book"]
            if k != prev_id:
                toc.append([2, f'Test {row["test"]} · {row["title"]}', n])
                prev_id = k
                prev_section = None
            if item["section"] != prev_section:
                toc.append([3, item["section"], n])
                prev_section = item["section"]
        with fitz.open(raw) as pdf:
            if len(pdf) != len(placement):
                raise ValueError(
                    ("Printed pagination differs from the measured layout", len(pdf), len(placement))
                )
            pdf.set_toc(toc)
            pdf.set_metadata(
                {
                    "title": ("小作文" if task == 1 else "大作文") + " · 剑桥雅思范文与逐项精评",
                    "subject": "96 篇学术写作教学评阅",
                }
            )
            pdf.save(out / VOLUMES[task], garbage=4, deflate=True)
    return by_id


def rows_by_id(rows):
    return {r["id"]: r for r in rows}


def normal_text(s):
    return "".join(ch for ch in unicodedata.normalize("NFKC", s).casefold() if ch.isalnum())


def verify_pdf(path, rows, pages):
    with fitz.open(path) as pdf:
        marks = pdf.get_toc()
        if sum(x[0] == 2 for x in marks) != len(rows):
            raise ValueError(("PDF question bookmarks", path))
        for r in rows:
            pnums = pages[r["id"]]
            if pnums != list(range(min(pnums), max(pnums) + 1)):
                raise ValueError(("Discontinuous essay", r["id"]))
            individual = [pdf[n - 1] for n in pnums]
            if any(
                str(n) not in p.get_text() or label(r) not in p.get_text()
                for n, p in zip(pnums, individual)
            ):
                raise ValueError(("Missing printed page identifier", r["id"]))
            text = normal_text(" ".join(p.get_text() for p in individual))
            parts = [
                r["question"],
                *r["en"],
                *r["zh"],
                *r["task_checks"],
                r["challenge"],
                *r["changes"],
                *r.get("reassessment", []),
                *([r["spot_check"]] if r.get("spot_check") else []),
                *r["independent"]["unresolved"],
            ]
            if not satisfied(r) and r["independent"].get("repair_suggestion"):
                parts.append(r["independent"]["repair_suggestion"])
            for v in r["primary"]:
                parts.extend([v["quote"], v["why"]])
            for code, (q, note) in r["independent"]["clauses"].items():
                parts.extend([rubric(r["task"])[code], q, note])
            for part in parts:
                if normal_text(part) not in text:
                    raise ValueError((r["id"], path.name, "Text missing or clipped", part[:140]))
        return len(pdf)


def make_word(rows, folder):
    out = Document()
    layout = out.sections[0]
    layout.page_width, layout.page_height = Cm(21), Cm(29.7)
    layout.left_margin = layout.right_margin = Cm(2.1)
    layout.top_margin = layout.bottom_margin = Cm(2.2)
    normal = out.styles["Normal"]
    normal.font.name = "Liberation Serif"
    normal.font.size = Pt(11)
    from docx.oxml.ns import qn

    normal.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Noto Sans CJK SC")
    out.add_heading("剑桥雅思学术写作 · 96 篇双语范文", 0)
    out.add_paragraph(
        "第 21 至 10 册。每篇列出原题、定稿英文及对应中文。每项估分、原句与批改说明见同版两卷 PDF 或解压后的分题讲义。"
    )
    for r in rows:
        out.add_page_break()
        out.add_heading(label(r), 1)
        out.add_heading(r["title"], 2)
        out.add_paragraph(r["question"])
        out.add_paragraph(TASK_RULE[r["task"]])
        out.add_paragraph(f"英文范文　约 {wordcount(r['en'])} 词")
        for x in r["en"]:
            out.add_paragraph(x)
        out.add_paragraph("参考译文")
        for x in r["zh"]:
            out.add_paragraph(x)
    out.save(folder / WORD)


def verify_word(rows, path):
    doc = Document(path)
    paragraphs = [p.text for p in doc.paragraphs]
    found = [i for i, t in enumerate(paragraphs) if t.startswith("剑桥雅思 ") and " · Test " in t]
    if len(found) != len(rows):
        raise ValueError("Editable manuscript has different question count")
    for i, r in enumerate(rows):
        start = found[i]
        stop = found[i + 1] if i + 1 < len(found) else len(paragraphs)
        values = [s for s in paragraphs[start:stop] if s.strip()]
        expected = [
            label(r),
            r["title"],
            r["question"],
            TASK_RULE[r["task"]],
            f"英文范文　约 {wordcount(r['en'])} 词",
            *r["en"],
            "参考译文",
            *r["zh"],
        ]
        if values != expected:
            raise ValueError((r["id"], "Editable English or Chinese failed readback"))


def index_csv(rows, pages):
    text = io.StringIO(newline="")
    w = csv.writer(text)
    w.writerow(
        [
            "剑桥雅思册号",
            "Test",
            "Task",
            "题名",
            "教学评阅结果",
            "编辑 TA/TR",
            "编辑 CC",
            "编辑 LR",
            "编辑 GRA",
            "独立 TA/TR",
            "独立 CC",
            "独立 LR",
            "独立 GRA",
            "英文约词数",
            "相较上一版的英文",
            "分卷 PDF 起页",
            "分卷 PDF 末页",
            "完整逐篇批改",
            "英文 SHA-256",
        ]
    )
    for r in rows:
        w.writerow(
            [
                r["book"],
                r["test"],
                r["task"],
                r["title"],
                status(r),
                *[x["band"] for x in r["primary"]],
                *r["independent"]["bands"],
                wordcount(r["en"]),
                "有修订" if r["source_english_sha256"] != r["sha256"] else "沿用",
                min(pages[r["id"]]),
                max(pages[r["id"]]),
                filename(r),
                r["sha256"],
            ]
        )
    return text.getvalue().encode("utf-8-sig")


def expected_files():
    return set(VOLUMES.values()) | {WORD, INDEX, ARCHIVE, RECEIPT}


def record_hashes():
    return {f.name: file_sha(f) for f in sorted((HERE / "评阅记录").glob("*.json"))}


def review_totals(rows):
    return {
        "essays": len(rows),
        "task1": sum(r["task"] == 1 for r in rows),
        "task2": sum(r["task"] == 2 for r in rows),
        "primary_criteria": sum(len(r["primary"]) for r in rows),
        "independent_descriptor_checks": sum(len(r["independent"]["clauses"]) for r in rows),
        "both_all_nine": sum(satisfied(r) for r in rows),
        "english_revised": sum(r["sha256"] != r["source_english_sha256"] for r in rows),
        "documented_earlier_lower_estimates": sum(bool(r.get("prior_independent")) for r in rows),
        "essays_with_reassessment_notes": sum(bool(r.get("reassessment")) for r in rows),
        "by_task": {
            str(task): {
                "both_all_nine": sum(satisfied(r) for r in rows if r["task"] == task),
                "english_revised": sum(
                    r["sha256"] != r["source_english_sha256"] for r in rows if r["task"] == task
                ),
            }
            for task in (1, 2)
        },
    }


def verify_package(rows, folder):
    info = read(folder / RECEIPT)
    if (
        set(p.name for p in folder.iterdir() if p.is_file()) != expected_files()
        or info["release"] != TAG
        or info["review_data_sha256"] != record_hashes()
        or any(info.get(k) != v for k, v in review_totals(rows).items())
        or set(info["pages"]) != set(IDS)
    ):
        raise ValueError("Unexpected edition or incomplete inventory")
    if (folder / INDEX).read_bytes() != index_csv(rows, info["pages"]):
        raise ValueError("Released scoring index differs from the assessed manuscripts")
    for name in expected_files() - {RECEIPT}:
        if info["sha256"].get(name) != file_sha(folder / name):
            raise ValueError(("Asset digest", name))
    groups = {r["id"]: sections(r) for r in rows}
    with ZipFile(folder / ARCHIVE) as z:
        signatures = {filename(r): digest(offline(r, groups[r["id"]]).encode()) for r in rows}
        signatures["目录.html"] = digest(make_directory(rows).encode())
        signatures.update({n: info["sha256"][n] for n in [INDEX, WORD, *VOLUMES.values()]})
        if sorted(z.namelist()) != sorted(signatures):
            raise ValueError("ZIP members or question folders differ")
        for name, wanted in signatures.items():
            with z.open(name) as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != wanted:
                    raise ValueError(("Archived file differs", name))
        index = lhtml.fromstring(z.read("目录.html").decode())
        local = [link for link in index.xpath("//a/@href") if not link.startswith("https://")]
        if local != [filename(r) for r in rows]:
            raise ValueError("Offline index links differ")
    verify_word(rows, folder / WORD)
    for task in (1, 2):
        items = [r for r in rows if r["task"] == task]
        page_count = verify_pdf(folder / VOLUMES[task], items, info["pages"])
        if page_count != info["volume_pages"][str(task)]:
            raise ValueError("Wrong PDF page count")


def build(rows, folder):
    folder.mkdir(parents=True, exist_ok=True)
    groups = {r["id"]: sections(r) for r in rows}
    pages = {}
    chrome = shutil.which("chromium") or shutil.which("google-chrome")
    if chrome is None:
        raise RuntimeError("Install Chromium to print the two report volumes")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=chrome, args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        for task in (1, 2):
            items = [r for r in rows if r["task"] == task]
            pages.update(print_volume(items, task, groups, browser, folder))
        browser.close()
    make_word(rows, folder)
    (folder / INDEX).write_bytes(index_csv(rows, pages))
    with ZipFile(folder / ARCHIVE, "w", ZIP_DEFLATED) as z:
        z.writestr("目录.html", make_directory(rows))
        for r in rows:
            z.writestr(filename(r), offline(r, groups[r["id"]]))
        for name in [*VOLUMES.values(), WORD, INDEX]:
            z.write(folder / name, name)
    document_pages = {}
    for k, name in VOLUMES.items():
        with fitz.open(folder / name) as pdf:
            document_pages[str(k)] = len(pdf)
    out = {
        "release": TAG,
        "charts_edition": CHART_TAG,
        "official_descriptors": OFFICIAL,
        "official_descriptor_version": "May 2023",
        **review_totals(rows),
        "review_data_sha256": record_hashes(),
        "pages": pages,
        "volume_pages": document_pages,
        "sha256": {n: file_sha(folder / n) for n in sorted(expected_files() - {RECEIPT})},
    }
    (folder / RECEIPT).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    verify_package(rows, folder)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["build", "verify"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    for book in BOOKS:
        rows.extend(read(HERE / "评阅记录" / f"{book}.json"))
    validate(rows)
    if args.operation == "build":
        build(rows, args.output)
    else:
        verify_package(rows, args.output)
    print(
        f"Verified {len(rows)} essays, {len(rows)*4} primary criteria, {sum(len(r['independent']['clauses']) for r in rows)} evidence-based descriptor checks, two PDFs, editable manuscripts and individual offline reports.",
        flush=True,
    )


if __name__ == "__main__":
    main()
