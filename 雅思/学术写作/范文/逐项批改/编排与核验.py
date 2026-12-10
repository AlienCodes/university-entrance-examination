"""Render the bilingual edition and four-criterion reports for the exact reviewed manuscripts."""

import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import fitz

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "九分标准复核"
spec = importlib.util.spec_from_file_location("ielts_bilingual", PREVIOUS / "生成与核验.py")
book = importlib.util.module_from_spec(spec)
spec.loader.exec_module(book)
escape = book.e
TAG = "ielts-writing-21-10-criterion-review-v3"
PREV_URL = "https://github.com/AlienCodes/university-entrance-examination/releases/tag/ielts-writing-21-10-band9-review-v2"
EXAMPLES = "https://ielts.org/cdn/computer-delivered-sample-tests-academic-writing/ielts-academic-writing-example-responses-to-parts-1-and-2-with-band-scores-and-examiner-comments.pdf"
REPORT = "IELTS-Writing-Marking-96.pdf"
INDEX = "IELTS-Writing-Marks-96.csv"
BUNDLE = "IELTS-Writing-Complete-Marking.zip"
NAMES = ["任务", "衔接", "词汇", "语法"]
DESC = [
    "所选特征足以完整、准确地说明题图，有清楚的全局比较。",
    "对题目每一问有直接而深入的回答，立场有展开，主要理由得到支持。",
    "信息易于跟随，衔接自然，段落安排帮助理解。",
    "在题目所需范围内灵活而准确地选词，搭配与语域自然。",
    "灵活、准确地控制多种结构与标点，轻微失误罕见且影响极小。",
]
METHOD = "主评和独立复评均由 AI 完成。主评逐项引用定稿原句。独立审阅者先看原题、题图和英文全文，首轮看不到主评意见。修订后再按定稿复评。两组定稿评分对应同一份英文稿。另抽取八篇交给此前未参与该篇的审阅者，独立判断。"
AUTHORITY = "9 表示审阅者依据 IELTS 公开描述估为九分档。8–9 表示八、九两档均有理由。两者均为教学估分。现有材料没有这些范文的官方逐篇考官成绩。"
STUDY = "第21至10册共48套题、96篇范文。PDF书签可按册和题号定位。每篇的英文原题、原题图、范文与中译均可在相应两页找到；第12册沿用Test 5–8的编号。"
CSS = book.CSS + """
.criterion{border-top:1px solid #acc1bd;margin-top:3mm;padding-top:1.5mm}
.criterion h2{margin:0 0 1.8mm}.rule{font-size:9pt;color:#416269}
.source-en{font:11.6pt/1.36 'Liberation Serif',serif;border-left:2px solid #94aca9;padding-left:3mm;margin-bottom:2mm}
.coord{font-size:8.6pt;color:#456565}.marks{background:#eef4f2;padding:2.5mm 3.2mm;font-size:10pt}
table{border-collapse:collapse;width:100%;font-size:9pt}th,td{text-align:left;border-bottom:1px solid #d8e1df;padding:1.05mm 1.3mm}th{color:#24575d}
.change-en{font:10.9pt/1.34 'Liberation Serif',serif}.change-title{font:600 9pt 'Noto Sans CJK SC';color:#435e63;margin:1mm 0}
"""


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows():
    first = book.read_rows(read_json(PREVIOUS / "交付旧稿核对.json"))
    records = read_json(HERE / "逐项批改.json")
    if [r["id"] for r in records] != [r["id"] for r in first]:
        raise ValueError("Edition coverage differs from the published 96")
    for row, rec in zip(first, records, strict=True):
        if book.digest(row["en"]) != rec["v2_sha256"]:
            raise ValueError(("Previous edition text mismatch", row["id"]))
        for edit in sorted(rec["edits"], key=lambda e: (e["p"], e["first"]), reverse=True):
            para = row["aligned"][edit["p"] - 1]
            start, end = edit["first"] - 1, edit["last"]
            if " ".join(s[0] for s in para[start:end]) != edit["before"]:
                raise ValueError(("Misplaced edit", row["id"]))
            if any(len(pair) != 2 or not all(pair) for pair in edit["after"]):
                raise ValueError(("Missing translation", row["id"]))
            para[start:end] = edit["after"]
        for para, after in rec["paragraph_breaks"]:
            group = row["aligned"][para - 1]
            if not 0 < after < len(group):
                raise ValueError(("Invalid paragraph division", row["id"]))
            row["aligned"][para - 1 : para] = [group[:after], group[after:]]
        row["en"] = book.paragraph_text(row["aligned"])
        row["zh"] = ["".join(pair[1] for pair in group) for group in row["aligned"]]
        body = "\n\n".join(row["en"])
        actual = book.digest(row["en"])
        if actual != rec["sha256"] or actual != rec["final_peer"]["sha256"]:
            raise ValueError(("Final assessment or edition out of date", row["id"]))
        if (
            rec["final_peer"]["quote"] not in body
            or len(rec["primary"]) != 4
            or len(rec["final_peer"]["bands"]) != 4
        ):
            raise ValueError(("Review scope or quote", row["id"]))
        cross = rec.get("cross")
        if cross and (cross["sha256"] != actual or cross["quote"] not in body or len(cross["bands"]) != 4):
            raise ValueError(("Cross-review is not for this final text", row["id"]))
        for label in ("blind", "cross_first"):
            earlier = rec.get(label)
            if not earlier:
                continue
            paragraphs = row["en"].copy()
            for start, end, previous in reversed(earlier["from_final"]):
                paragraphs[start:end] = previous
            if book.digest(paragraphs) != earlier["sha256"] or earlier["quote"] not in "\n\n".join(
                paragraphs
            ):
                raise ValueError(("Earlier review does not match its quoted edition", label, row["id"]))
        for criterion in rec["primary"]:
            en = row["aligned"][criterion["paragraph"] - 1][criterion["sentence"] - 1][0]
            if criterion["quote"] != en or not criterion["reason"]:
                raise ValueError(("Criterion lacks exact textual evidence", row["id"]))
        row["wordcount"] = book.wordcount(body)
        if row["wordcount"] < (150 if row["task"] == 1 else 250):
            raise ValueError(("Underlength", row["id"]))
        row["marking"] = rec
    return first


def grade(band):
    return str(band).replace("-", "–")


def all_nines(row):
    record = row["marking"]
    return all(c["band"] == "9" for c in record["primary"]) and all(
        b == "9" for b in record["final_peer"]["bands"]
    )


def every_review_nine(row):
    cross = row["marking"].get("cross")
    return all_nines(row) and (cross is None or all(b == "9" for b in cross["bands"]))


def vector(bands):
    return " / ".join(grade(b) for b in bands)


def cover(rows, models=False):
    changed = sum(bool(r["marking"]["edits"]) for r in rows)
    both = sum(all_nines(r) for r in rows)
    label = "双语范文 · 逐项批改版" if models else "逐篇写作批改报告"
    body = f'<div class="eyebrow">剑桥雅思学术写作　/　第21至10册</div><h1>{label}</h1>'
    if models:
        body += f"<p>{STUDY}</p><p>本版从上一版96篇双语范文继续修订，其中{changed}篇的英文有改动。引用或录音时，请按随附评分索引中的正文指纹核对版本。</p>"
    else:
        cross = [r for r in rows if r["marking"].get("cross")]
        body += f"<p>48篇小作文对照原题图，48篇大作文对照题干。主评与独立复评均将{both}篇定稿的四项估为9。跨组抽查{len(cross)}篇，其中{sum(every_review_nine(r) for r in cross)}篇的各轮判断一致估为四项9。</p>"
    body += f"<p>{METHOD}</p><p>{AUTHORITY}</p>"
    if not models:
        body += "<h2>如何阅读单篇报告</h2><p>每篇先看任务和组织，再看词汇和语法。四项均有定稿逐字引文与段句位置。送审后有修订的篇目附首次盲评。与上一版不同的篇目逐处并列旧句和定稿，便于核对讲义及视频。抽查的八篇另附跨组意见。</p>"
        body += "<h2>两种常见的评分误判</h2><p>官方公开评语中，一篇小作文虽有概述，考官仍指出其部分描述缺数据、叙述机械。另一篇大作文立场清晰、组织合理，考官仍指出连接语堆叠和句式问题。这两份公开答卷分别获6分和7.5分。本报告据此逐项检查，不能凭某一句写得好就推断全篇满分。</p>"
        body += "<p>此处对每项单列估分，不把两位审阅者的分数平均成官方成绩。索引和书签都能按题定位。下文列出的首评原句可能与定稿不同。</p>"
    body += f'<p><a href="{book.OFFICIAL}">IELTS官方分项评分描述</a>　·　<a href="{EXAMPLES}">官方考生答卷与考官评语</a>　·　<a href="{PREV_URL}">上一版双语范文</a></p>'
    return book.sheet(body, label)


def make_index_pages(rows):
    pages = []
    for start in range(0, 96, 24):
        group = rows[start : start + 24]
        header = f'评分索引 · 第{group[0]["book"]}至{group[-1]["book"]}册'
        body = f'<div class="eyebrow">第21至10册　/　定稿的两组教学估分</div><h1>{header}</h1><p class="caption">四项顺序为任务、连贯与衔接、词汇、语法。每篇的详细依据见相应书签。</p><table><tr><th>题号</th><th>题目</th><th>主评</th><th>独立复评</th></tr>'
        for r in group:
            rec = r["marking"]
            body += f'<tr><td>{r["id"]}</td><td>{escape(r["title"])}</td><td>{vector([c["band"] for c in rec["primary"]])}</td><td>{vector(rec["final_peer"]["bands"])}</td></tr>'
        pages.append((header, book.sheet(body + "</table>", header)))
    return pages


def criterion_block(r, i):
    rec = r["marking"]
    c = rec["primary"][i]
    peer = rec["final_peer"]["bands"][i]
    name = book.names(r["task"])[i]
    rule = DESC[(r["task"] - 1) if i == 0 else i + 1]
    return f'<div class="criterion"><h2>{name}　主评 {grade(c["band"])}　｜　独立复评 {grade(peer)}</h2><p class="rule">九分档关注　{rule}</p><p class="coord">定稿第{c["paragraph"]}段第{c["sentence"]}句</p><p class="source-en">{escape(c["quote"])}</p><p>{escape(c["reason"])}</p></div>'


def report_sheets(r):
    rec = r["marking"]
    peer = rec["final_peer"]
    blind = rec["blind"]
    name = book.cnlabel(r)

    def top(section):
        return book.heading(r, section)

    verdict = (
        "两次教学评阅的四项均估为9。" if all_nines(r) else "至少一项有分界或分歧，不能据此断言四项均为9。"
    )
    a = (
        top("任务与组织")
        + f'<p class="q">{escape(r["question"])}</p><p class="marks">{verdict}　定稿约{r["wordcount"]}词。</p>'
        + criterion_block(r, 0)
        + criterion_block(r, 1)
    )
    b = top("语言与独立复评") + criterion_block(r, 2) + criterion_block(r, 3)
    b += f'<h2>独立复评的整体意见</h2><p>{escape(peer["reason"])}</p><p class="source-en">{escape(peer["quote"])}</p>'
    if blind["sha256"] != peer["sha256"]:
        b += f'<p class="caption">首次盲评 {vector(blind["bands"])}　｜　定稿复评 {vector(peer["bands"])}。首次盲评针对改前的送审稿。</p>'
    b += f'<p class="caption">英文定稿 SHA-256　{rec["sha256"][:16]}…　完整值见 CSV 索引。</p>'
    pages = [
        (name, book.sheet(a, name + " · 任务与组织")),
        (name + " · 语言", book.sheet(b, name + " · 语言")),
    ]
    check = [
        [
            r["question"],
            rec["primary"][0]["quote"],
            rec["primary"][0]["reason"],
            rec["primary"][1]["quote"],
            rec["primary"][1]["reason"],
        ],
        [
            rec["primary"][2]["quote"],
            rec["primary"][2]["reason"],
            rec["primary"][3]["quote"],
            rec["primary"][3]["reason"],
            peer["quote"],
            peer["reason"],
        ],
    ]
    if blind["sha256"] != peer["sha256"]:
        c = (
            top("首次盲评与定稿复核")
            + f'<p>首次盲评估分　{vector(blind["bands"])}</p><p>{escape(blind["reason"])}</p><p class="change-title">当时审阅的送审稿原句</p><p class="source-en">{escape(blind["quote"])}</p><h2>复核定稿后</h2><p>独立复评估分　{vector(peer["bands"])}</p><p>{escape(peer["reason"])}</p><p class="change-title">定稿中的复评引文</p><p class="source-en">{escape(peer["quote"])}</p>'
        )
        pages.append((name + " · 盲评复核", book.sheet(c, name + " · 盲评复核")))
        check.append([blind["reason"], blind["quote"], peer["reason"], peer["quote"]])
    cross = rec.get("cross")
    if cross:
        c = (
            top("跨组抽查")
            + f'<p class="marks">定稿抽查估分　{vector(cross["bands"])}　（任务、衔接、词汇、语法）</p><p>由首次接手该篇的另一名 AI 依据原题独立审阅。</p>'
        )
        must = [cross["reason"], cross["quote"]]
        if "cross_first" in rec:
            prior = rec["cross_first"]
            c += f'<h2>改前抽查　{vector(prior["bands"])}</h2><p>{escape(prior["reason"])}</p><p class="change-title">改前抽查所引原句</p><p class="source-en">{escape(prior["quote"])}</p>'
            must.extend((prior["reason"], prior["quote"]))
        c += f'<h2>定稿判断依据</h2><p>{escape(cross["reason"])}</p><p class="change-title">定稿抽查所引原句</p><p class="source-en">{escape(cross["quote"])}</p>'
        pages.append((name + " · 跨组抽查", book.sheet(c, name + " · 跨组抽查")))
        check.append(must)
    edits = sorted(rec["edits"], key=lambda e: (e["p"], e["first"]))
    groups = []
    word_total = 0
    for edit in edits:
        revised = " ".join(s[0] for s in edit["after"])
        words = len(edit["before"].split()) + len(revised.split())
        if not groups or word_total + words > 205:
            groups.append([])
            word_total = 0
        groups[-1].append((edit, revised))
        word_total += words
    for n, group in enumerate(groups, 1):
        c = (
            top("和上一版逐处对照")
            + f'<p class="caption">第{n}张，共{len(groups)}张。段句编号指向上一版 v2。替换后的英文和中译见本版范文。</p>'
        )
        must = []
        for edit, revised in group:
            span = str(edit["first"]) if edit["first"] == edit["last"] else f'{edit["first"]}–{edit["last"]}'
            c += f'<div class="criterion"><h2>原第{edit["p"]}段 · 第{span}句</h2><p class="change-title">上一版</p><p class="change-en">{escape(edit["before"])}</p><p class="change-title">本次定稿</p><p class="source-en">{escape(revised)}</p></div>'
            must.extend((edit["before"], revised))
        if n == len(groups):
            for para, after in rec["paragraph_breaks"]:
                c += f"<p>分段调整　按替换后的句序，原第{para}段在第{after}句后另起一段。</p>"
        pages.append((name + " · 修订对照", book.sheet(c, name + " · 修订对照")))
        check.append(must)
    return pages, check


def make_report(rows, out):
    intro = cover(rows)
    indices = make_index_pages(rows)
    pieces = [intro] + [html for _, html in indices]
    toc = [[1, "评分说明", 1]] + [[1, label, i + 2] for i, (label, _) in enumerate(indices)]
    validations = {}
    current = None
    for r in rows:
        n = len(pieces) + 1
        if r["book"] != current:
            toc.append([1, f'剑桥雅思 {r["book"]}', n])
            current = r["book"]
        toc.append([2, f'Test {r["test"]} · Task {r["task"]}　{r["title"]}', n])
        pages, checks = report_sheets(r)
        for i, ((_, sheet), must) in enumerate(zip(pages, checks, strict=True)):
            pieces.append(sheet)
            validations[n + i - 1] = must
    raw = book.print_sheets(pieces, out, "criterion-review", CSS)
    with fitz.open(raw) as pdf:
        if len(pdf) != len(pieces):
            raise ValueError(("Report pagination", len(pdf), len(pieces)))
        for number, must in validations.items():
            actual = book.norm(pdf[number].get_text())
            for s in must:
                if book.norm(s) not in actual:
                    raise ValueError(("Missing PDF evidence", number + 1, s[:50]))
        pdf.set_toc(toc)
        pdf.set_metadata(
            {"title": "剑桥雅思学术写作96篇 · 逐篇批改报告", "subject": "两轮独立教学估分与逐项定稿引文"}
        )
        pdf.save(out / REPORT, garbage=3, deflate=True)


def write_index(rows, out):
    with (out / INDEX).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "题号",
                "题目",
                "主评与独立复评四项均估9",
                *["主评" + n for n in NAMES],
                *["独立复评" + n for n in NAMES],
                "跨组抽查四项（如有）",
                "对上一版英文有修订",
                "与原视频范文相同",
                "定稿约词数",
                "定稿SHA256",
            ]
        )
        for r in rows:
            a = r["marking"]
            writer.writerow(
                [
                    r["id"],
                    r["title"],
                    "是" if all_nines(r) else "仍有保留",
                    *[grade(c["band"]) for c in a["primary"]],
                    *[grade(s) for s in a["final_peer"]["bands"]],
                    vector(a["cross"]["bands"]) if a.get("cross") else "",
                    "是" if a["edits"] else "否",
                    "是" if a["sha256"] == r["review"]["source_sha256"] else "否",
                    r["wordcount"],
                    a["sha256"],
                ]
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows = read_rows()
    book.word(rows, out, preface=[STUDY, METHOD, AUTHORITY, "官方评分依据 " + book.OFFICIAL])
    book.pdf(rows, out, cover=cover(rows, True))
    make_report(rows, out)
    write_index(rows, out)
    files = [book.MODELS + ".docx", book.MODELS + ".pdf", REPORT, INDEX]
    with ZipFile(out / BUNDLE, "w", compression=ZIP_DEFLATED, compresslevel=4) as z:
        for x in files:
            z.write(out / x, x)
    with ZipFile(out / BUNDLE) as z:
        if (
            z.testzip()
            or sorted(z.namelist()) != sorted(files)
            or any(z.read(f) != (out / f).read_bytes() for f in files)
        ):
            raise ValueError("ZIP validation")
    receipt = {
        "series": TAG,
        "rubric": book.OFFICIAL,
        "official_examples": EXAMPLES,
        "essays": len(rows),
        "criteria_with_quotes": sum(len(r["marking"]["primary"]) for r in rows),
        "independent_final_assessments": len(rows),
        "both_marked_four_9": [r["id"] for r in rows if all_nines(r)],
        "remaining_boundary": [r["id"] for r in rows if not all_nines(r)],
        "changed_from_v2": [r["id"] for r in rows if r["marking"]["edits"]],
        "new_text_compared_to_original_videos": [
            r["id"] for r in rows if r["marking"]["sha256"] != r["review"]["source_sha256"]
        ],
        "pdf_pages": {n: book.len_pdf(out / n) for n in files if n.endswith(".pdf")},
        "sha256": {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in [*files, BUNDLE]},
    }
    receipt["cross_reviews"] = {
        r["id"]: r["marking"]["cross"]["bands"] for r in rows if r["marking"].get("cross")
    }
    receipt["remaining_boundary"] = [r["id"] for r in rows if not every_review_nine(r)]
    receipt["revised_after_first_blind"] = [
        r["id"] for r in rows if r["marking"]["blind"]["sha256"] != r["marking"]["sha256"]
    ]
    receipt["blind_first_with_reservation"] = [
        r["id"] for r in rows if any(b != "9" for b in r["marking"]["blind"]["bands"])
    ]
    (out / "verification.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(
        "Verified",
        receipt["essays"],
        "manuscripts.",
        receipt["pdf_pages"],
        "borderlines:",
        receipt["remaining_boundary"],
    )


if __name__ == "__main__":
    main()
