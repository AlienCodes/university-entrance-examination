"""Build, index and verify the downloadable native artwork and its teaching documents."""

import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import zipfile
from xml.etree import ElementTree

import fitz
import numpy as np
from PIL import Image

from 制图 import HERE, IDS, MAP, STAT, SIZE, file_sha, load, native_art, raster_objects, record_path
from 图册 import ATLAS_FILE, CHECKS_FILE, _titles
from 放行复核 import numerical_drawing_hash, print_readback
from 范文换图 import NEW_NAME

PREVIOUS = "ielts-writing-21-10-criterion-review-v3"
PRIOR_FIGURES = "ielts-writing-21-10-hd-v3"
TAG = "ielts-writing-21-10-hd-v4"
REPO = "AlienCodes/university-entrance-examination"
BASE = f"https://github.com/{REPO}/releases/download/{TAG}"
AUDIT_NAME = "IELTS-Writing-HD-Chart-Audit.md"
AUDIT = HERE / "逐图复核.json"
FINAL_AUDIT = HERE / "放行复核.json"
PUBLIC_REVIEW = HERE / "公开版复核.json"
DOCUMENTS = [ATLAS_FILE, CHECKS_FILE, NEW_NAME + ".pdf", NEW_NAME + ".docx"]
STATIC_IMAGES = "IELTS-Writing-Task1-Charts-48.zip"
QUESTION_INDEX = "IELTS-Writing-Task1-Index.csv"
IMAGES_ZIP = "IELTS-Writing-HD-Video-Graphics.zip"
COMPLETE = "IELTS-Writing-HD-Complete.zip"
INDEX = "IELTS-Writing-HD-Index.csv"
RECEIPT = "verification.json"
DESIGN = HERE / "高清定稿.json"
PREVIEWS = HERE / "高清验收缩略图.zip"
INDEPENDENT = HERE / "高清独立核验.json"


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def asset(key, kind):
    book, test = key.split("-")
    return f"B{book}-Test{test}.{kind.lower()}"


def archive_name(key, kind):
    book, test = key.split("-")
    return f"Book{book}/Test{test}/{asset(key,kind)}"


def published_names():
    return (
        {asset(k, f) for k in IDS for f in ("SVG", "PNG")}
        | set(DOCUMENTS)
        | {INDEX, IMAGES_ZIP, COMPLETE, AUDIT_NAME}
    )


def check_set(render):
    for folder, ext in [
        ("PNG", ".png"),
        ("SVG", ".svg"),
        ("plates", ".pdf"),
        ("proof", ".json"),
        ("views", ".png"),
    ]:
        actual = {p.stem for p in (render / folder).glob("*" + ext)}
        if actual != set(IDS):
            raise ValueError((folder, "Missing or extra charts", actual ^ set(IDS)))
    if len(list(STAT.glob("*.svg"))) != 29 or len(list(MAP.glob("*.svg"))) != 19:
        raise ValueError("Expected 29 quantitative figures and 19 maps/processes")


def inspect(render, key):
    orig, rec = load(key)
    proof = json.loads((render / "proof" / (key + ".json")).read_text())
    art = native_art(key)
    for field, path in [
        ("source_sha256", orig),
        ("artwork_sha256", art),
        ("record_sha256", record_path(key)),
        ("exported_svg_sha256", render / "SVG" / (key + ".svg")),
        ("plate_sha256", render / "plates" / (key + ".pdf")),
        ("png_sha256", render / "PNG" / (key + ".png")),
    ]:
        if proof[field] != file_sha(path):
            raise ValueError((key, "File changed since checking", field))
    if (
        proof["artwork_sha256"] != proof["exported_svg_sha256"]
        or proof["raster_objects_in_plate_pdf"] != 0
        or not proof["selectable_pdf_spans"]
    ):
        raise ValueError((key, "Expected vector artwork"))
    with Image.open(render / "PNG" / (key + ".png")) as image:
        if (
            max(image.size) != SIZE
            or list(image.size) != proof["png_size"]
            or image.mode != "RGB"
            or image.info.get("srgb") != 0
            or proof["png_colour_space"] != "sRGB"
        ):
            raise ValueError((key, "Unexpected 8K dimensions"))
        image.verify()
    return proof


def thumb(render, key):
    with Image.open(render / "views" / (key + ".png")) as image:
        a = image.convert("RGB")
        a.thumbnail((420, 420), Image.Resampling.LANCZOS)
        return a


def freeze(render):
    check_set(render)
    design = {}
    for key in IDS:
        proof = inspect(render, key)
        design[key] = {
            k: proof[k]
            for k in [
                "source_sha256",
                "artwork_sha256",
                "record_sha256",
                "exported_svg_sha256",
                "png_size",
            ]
        }
    with zipfile.ZipFile(PREVIEWS, "w") as out:
        for k in IDS:
            data = io.BytesIO()
            thumb(render, k).save(data, format="PNG")
            out.writestr(k + ".png", data.getvalue())
    write_json(
        DESIGN, {"source_edition": PREVIOUS, "charts": design, "previews_sha256": file_sha(PREVIEWS)}
    )


def label_inventory_sha256(artwork):
    labels = sorted(
        " ".join("".join(text.itertext()).split())
        for text in ElementTree.parse(artwork).iter("{http://www.w3.org/2000/svg}text")
    )
    return hashlib.sha256(json.dumps(labels, ensure_ascii=False).encode("utf-8")).hexdigest()


def review_bindings():
    records = {}
    for name in ("10至18册统计题", "19至21册统计题"):
        for item in json.loads((HERE / "交叉复核" / (name + ".json")).read_text())["charts"]:
            records[item["id"]] = (
                item["source_sha256"],
                item.get("checked_svg_sha256") or item["svg_sha256"],
            )
    independent = json.loads(INDEPENDENT.read_text())
    audit = {row["id"]: row for row in json.loads(PUBLIC_REVIEW.read_text())["charts"]}
    quantitative = independent["statistical_views"]
    if len(quantitative) != len(records) or {item["id"] for item in quantitative} != set(records):
        raise ValueError("Missing statistical visual checks")
    for item in quantitative:
        key = item["id"]
        original_source, reviewed_geometry = records[key]
        artwork = native_art(key)
        final_digest = file_sha(artwork)
        if not audit[key]["source_pattern_checks"] or audit[key][
            "reviewed_label_inventory_sha256"
        ] != label_inventory_sha256(artwork):
            raise ValueError((key, "Labels, printed data or their multiplicities changed"))
        geometry = numerical_drawing_hash(artwork)
        if geometry != reviewed_geometry:
            revised = audit[key].get("quantitative_layout_review", {})
            if (
                revised.get("prior_geometry_sha256") != reviewed_geometry
                or revised.get("approved_geometry_sha256") != geometry
                or audit[key]["source_sha256"] != original_source
                or audit[key]["approved_svg_sha256"] != final_digest
                or len(audit[key]["independent_measurements"]) < 2
                or audit[key]["open_findings"]
            ):
                raise ValueError(
                    (key, "Changed statistical geometry lacks independent source measurements")
                )
        if (
            item["distribution_svg_sha256"] != final_digest
            or item["reviewed_svg_sha256"] != final_digest
            or item["pdf_image_count"]
            or not item["native_pdf_words"]
        ):
            raise ValueError(
                (item["id"], "Statistical visual proof differs from its original data review")
            )
        records[key] = (original_source, final_digest)
    for item in independent["charts"]:
        if item["id"] in records or item["result"] != "通过" or len(item["checks"]) < 3:
            raise ValueError(("Missing independent diagram sign-off", item["id"]))
        records[item["id"]] = (item["source_sha256"], item["artwork_sha256"])
    return records


def verify_artwork(render):
    check_set(render)
    design = json.loads(DESIGN.read_text())
    bindings = review_bindings()
    if (
        set(design["charts"]) != set(IDS)
        or set(bindings) != set(IDS)
        or file_sha(PREVIEWS) != design["previews_sha256"]
    ):
        raise ValueError("The approved chart set does not match its references")
    checked = {}
    with zipfile.ZipFile(PREVIEWS) as ref:
        if sorted(ref.namelist()) != sorted(k + ".png" for k in IDS):
            raise ValueError("Reference images incomplete")
        for k in IDS:
            proof = inspect(render, k)
            if any(proof[f] != v for f, v in design["charts"][k].items()) or bindings[k] != (
                proof["source_sha256"],
                proof["artwork_sha256"],
            ):
                raise ValueError((k, "Independent content review does not match the final artwork"))
            with Image.open(io.BytesIO(ref.read(k + ".png"))) as reference:
                before = np.asarray(reference.convert("RGB"), dtype=np.float32)
            after = np.asarray(thumb(render, k), dtype=np.float32)
            if before.shape != after.shape:
                raise ValueError((k, "Reference crop differs"))
            delta = np.abs(before - after).mean(axis=2)
            if delta.mean() > 3.6 or (delta > 45).mean() > 0.018:
                raise ValueError(
                    (k, "The published rendering differs from the signed-off proof", delta.mean())
                )
            proof["reference_mean_channel_error_255"] = round(float(delta.mean()), 4)
            checked[k] = proof
    return checked


def kind_of(key):
    return json.loads((HERE / "核对" / (key + ".json")).read_text())["type"]


def catalog(previous):
    titles = _titles(previous)
    md = [
        "# 剑桥雅思学术写作高清题图下载",
        "",
        "每行对应一册的一个 Academic Writing Task 1。第 12 册使用 Test 5–8。PNG 长边为 7680 像素，SVG 可放大查看。索引列有每道题的完整英文题干和作答要求。",
        "",
        f"[全部题图 ZIP]({BASE}/{STATIC_IMAGES}) · [册号、Test 和英文原题索引]({BASE}/{QUESTION_INDEX})",
        "",
        "| 册 | Test | 题目 | 8K 图片 | 矢量母版 |",
        "| --- | --- | --- | --- | --- |",
    ]
    stream = io.StringIO(newline="")
    w = csv.writer(stream)
    w.writerow(["册", "Test", "题名", "题型", "PNG 文件", "SVG 文件", "PNG 单张下载", "SVG 单张下载"])
    for k in IDS:
        book, test = k.split("-")
        png = BASE + "/" + asset(k, "PNG")
        svg = BASE + "/" + asset(k, "SVG")
        w.writerow(
            [book, test, titles[k], kind_of(k), archive_name(k, "PNG"), archive_name(k, "SVG"), png, svg]
        )
        md.append(f"| {book} | {test} | {titles[k]} | [下载 PNG]({png}) | [下载 SVG]({svg}) |")
    return stream.getvalue().encode("utf-8-sig"), "\n".join(md) + "\n"


def audit_report(previous):
    edition = json.loads(PUBLIC_REVIEW.read_text())
    historic = json.loads(FINAL_AUDIT.read_text())
    if (
        edition["edition"] != TAG
        or edition["statistical_pattern_reviews"] != 29
        or edition["previous_public_release"] != PRIOR_FIGURES
        or historic["edition"] != PRIOR_FIGURES
        or [row["id"] for row in edition["charts"]] != IDS
        or [row["id"] for row in historic["charts"]] != IDS
    ):
        raise ValueError("Public and revised charts must include all 48 questions in book order")
    titles = _titles(previous)
    changed = sum(row["previous_svg_sha256"] != row["approved_svg_sha256"] for row in edition["charts"])
    md = [
        "# 剑桥雅思学术写作 48 道题图逐题复核报告",
        "",
        f"本次从 GitHub 重新下载 V3 的 48 张独立题图和学生书，将原题、下载图和学生书实页逐题对照。有 {changed} 道题据此改图，下面列出问题、修正结果和对应的学生书页码。",
        "",
        "统计题逐项核对印出的数值、系列、单位和刻度。原题没有逐点印数时，用刻度和原图像素位置衡量。有坐标轴的题另按横、纵轴各自的比例复量刻线、图区端点和相邻标签的间隔。地图逐期核对设施、隔墙、门洞、道路和图例。流程图逐步核对符号、材料和箭头去向。",
        "",
        "V4 的 48 张图均在整幅适配 1920 × 1080 时检查文字笔画遮挡。学生书的题图页另外按实排尺寸在 MuPDF 和 Poppler 中渲染，Word 的嵌入矢量图和兼容 PNG 也分别实排。各题 PNG 长边为 7680 像素。48 份 SVG 使用原生线条和文字，三份 PDF 中的题图也保持矢量。逐图查看未发现水印。",
        "",
        f"[下载本版题图]({BASE}/{STATIC_IMAGES}) · [册号、Test 和英文原题索引]({BASE}/{QUESTION_INDEX}) · [V3 历次修订记录](https://github.com/{REPO}/releases/download/{PRIOR_FIGURES}/{AUDIT_NAME})",
        "",
    ]
    last_book = None
    for i, (row, old) in enumerate(zip(edition["charts"], historic["charts"])):
        k = row["id"]
        revised = row["approved_svg_sha256"] != row["previous_svg_sha256"]
        source, _ = load(k)
        if (
            row["source_sha256"] != file_sha(source)
            or row["source_sha256"] != old["source_sha256"]
            or row["previous_svg_sha256"] != old["approved_svg_sha256"]
            or row["approved_svg_sha256"] != file_sha(native_art(k))
            or row["book_page"] != 2 + 4 * i
            or len(row["observations"]) < 2
            or bool(row["verified_repairs"]) != revised
            or bool(row["findings_before_repair"]) != revised
            or (revised and len(row["independent_measurements"]) < 2)
            or row["open_findings"]
        ):
            raise ValueError((k, "The independent source comparison is incomplete or has changed"))
        book, test = k.split("-")
        if book != last_book:
            md += [f"## 第 {book} 册", ""]
            last_book = book
        md += [f"### Test {test} · {titles[k]} · 学生书第 {row['book_page']} 页", ""]
        if revised:
            md += ["**原题与 V3 公开版的逐项对照**", ""]
        md.extend("- " + entry for entry in row["observations"])
        if row.get("source_pattern_checks"):
            md += ["", "**符号、纹样与图例**", ""]
            md.extend("- " + entry for entry in row["source_pattern_checks"])
        if revised:
            md += ["", "**V3 下载图中发现的问题**", ""]
            md.extend("- " + entry for entry in row["findings_before_repair"])
            md += ["", "**V4 修订和独立复验**", ""]
            md.extend(
                "- " + entry for entry in row["verified_repairs"] + row["independent_measurements"]
            )
        if illustration := row.get("comparison_image_sha256"):
            proof_path = HERE / "修订对照" / (k + ".webp")
            if file_sha(proof_path) != illustration:
                raise ValueError((k, "The published before-and-after detail has changed"))
            md += [
                "",
                f"[原题、V3、V4 局部并排查看](https://github.com/{REPO}/blob/{TAG}/雅思/学术写作/范文/彩色题图/修订对照/{k}.webp)",
            ]
        original_url = (
            f"https://github.com/{REPO}/blob/{TAG}/雅思/学术写作/范文/双语修订/题图/{source.name}"
        )
        md += [
            "",
            f"[查看原题]({original_url}) · [本题 PNG]({BASE}/{asset(k,'PNG')}) · [矢量母版]({BASE}/{asset(k,'SVG')})",
            "",
        ]
    return "\n".join(md).rstrip() + "\n"


def copy_individual(src, dest):
    stage = dest.with_name("." + dest.name + ".new")
    if stage.exists():
        stage.unlink()
    try:
        os.link(src, stage)
    except OSError:
        shutil.copyfile(src, stage)
    stage.replace(dest)


def zip_members(assets, entries, file):
    with zipfile.ZipFile(file, "w", allowZip64=True) as out:
        for path, name in entries:
            method = (
                zipfile.ZIP_STORED if path.suffix in (".png", ".pdf", ".docx") else zipfile.ZIP_DEFLATED
            )
            out.write(path, arcname=name, compress_type=method, compresslevel=6)
            if name not in assets:
                assets[name] = file_sha(path)


def build(render, previous, dest):
    from 图册 import build_atlases
    from 画面复核 import check_graphics
    from 范文换图 import build_models

    dest.mkdir(parents=True, exist_ok=True)
    checked = verify_artwork(render)
    prior = json.loads((HERE.parent / "逐项批改" / "发布核验.json").read_text())["sha256"]
    originals = {
        f"IELTS-Writing-Models-21-10.{ext}": file_sha(previous / f"IELTS-Writing-Models-21-10.{ext}")
        for ext in ("pdf", "docx")
    }
    if any(prior[n] != s for n, s in originals.items()):
        raise ValueError("Wrong source teaching documents")
    output_index, md = catalog(previous)
    if (HERE / "逐题下载.md").read_text() != md:
        raise ValueError("Published download index differs from the 48 verified questions")
    report = audit_report(previous)
    if (HERE / "逐图复核报告.md").read_text() != report:
        raise ValueError("Published review differs from the checked source records")
    (dest / AUDIT_NAME).write_text(report)
    (dest / INDEX).write_bytes(output_index)
    contents = [(dest / INDEX, INDEX)]
    for k in IDS:
        for kind in ("SVG", "PNG"):
            name = asset(k, kind)
            copy_individual(render / kind / (k + "." + kind.lower()), dest / name)
            contents.append((dest / name, archive_name(k, kind)))
    screen = check_graphics(dest)
    atlases = build_atlases(render, previous, dest)
    models = build_models(render, previous, dest)
    printed = print_readback(dest, atlases, models, DOCUMENTS[:3], asset)
    image_hashes = {}
    zip_members(image_hashes, contents, dest / IMAGES_ZIP)
    all_hashes = dict(image_hashes)
    zip_members(
        all_hashes, contents + [(dest / n, n) for n in [*DOCUMENTS, AUDIT_NAME]], dest / COMPLETE
    )
    receipt = {
        "release": TAG,
        "source_edition": PREVIOUS,
        "source_docs_sha256": originals,
        "manifest_sha256": file_sha(DESIGN),
        "diagram_review_sha256": file_sha(INDEPENDENT),
        "second_source_audit_sha256": file_sha(AUDIT),
        "final_source_and_page_review_sha256": file_sha(FINAL_AUDIT),
        "public_release_review_sha256": file_sha(PUBLIC_REVIEW),
        "reading_notes_sha256": file_sha(HERE / "读图要点.json"),
        "charts": len(IDS),
        "statistical": 29,
        "maps": 10,
        "processes": 9,
        "png_long_edge_pixels": SIZE,
        "plates": checked,
        "qa": {
            "atlas": atlases,
            "student_book": models,
            "browser_readback": screen,
            "printed_characters": printed,
        },
        "images_zip_members": image_hashes,
        "complete_zip_members": all_hashes,
        "assets_sha256": {name: file_sha(dest / name) for name in sorted(published_names())},
    }
    write_json(dest / RECEIPT, receipt)
    verify_release(dest)


def verify_zip(path, expected, individual):
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist()) != sorted(expected):
            raise ValueError((path.name, "Archive incomplete"))
        for member in z.namelist():
            with z.open(member) as f:
                actual = hashlib.file_digest(f, "sha256").hexdigest()
            if actual != expected[member] or actual != individual[Path(member).name]:
                raise ValueError(
                    (path.name, member, "Archived and individually published versions differ")
                )


def verify_release(dest):
    receipt = json.loads((dest / RECEIPT).read_text())
    assets = receipt["assets_sha256"]
    if (
        receipt["release"] != TAG
        or set(assets) != published_names()
        or receipt["manifest_sha256"] != file_sha(DESIGN)
        or receipt["diagram_review_sha256"] != file_sha(INDEPENDENT)
        or receipt["second_source_audit_sha256"] != file_sha(AUDIT)
        or receipt["final_source_and_page_review_sha256"] != file_sha(FINAL_AUDIT)
        or file_sha(dest / AUDIT_NAME) != file_sha(HERE / "逐图复核报告.md")
        or receipt["public_release_review_sha256"] != file_sha(PUBLIC_REVIEW)
        or receipt["reading_notes_sha256"] != file_sha(HERE / "读图要点.json")
    ):
        raise ValueError("Release differs from the approved source or published inventory")
    design = json.loads(DESIGN.read_text())["charts"]
    if set(receipt["plates"]) != set(IDS):
        raise ValueError("Missing chart receipt")
    for k in IDS:
        proof = receipt["plates"][k]
        if (
            any(proof[f] != v for f, v in design[k].items())
            or proof["png_sha256"] != assets[asset(k, "PNG")]
            or proof["exported_svg_sha256"] != assets[asset(k, "SVG")]
        ):
            raise ValueError((k, "Published chart differs from the signed drawing"))
    print_checks = receipt["qa"]["printed_characters"]["charts"]
    placed = receipt["qa"]["student_book"]["figures"]
    screen = {row["id"]: row for row in receipt["qa"]["browser_readback"]["charts"]}
    if (
        set(placed) != set(IDS)
        or set(print_checks) != set(IDS)
        or set(screen) != set(IDS)
        or receipt["qa"]["student_book"]["docx"]["writer_png_fallback_pages_compared"] != len(IDS)
        or receipt["qa"]["student_book"]["docx"]["writer_native_pages_compared_at_144dpi"] != len(IDS)
    ):
        raise ValueError("Missing final physical-page evidence")
    with zipfile.ZipFile(dest / (NEW_NAME + ".docx")) as word:
        for key, figure in placed.items():
            checked = print_checks[key]
            if (
                checked["student_book_page"] != figure["pdf_page"]
                or set(checked["student_book_render_144dpi"]) != {"MuPDF", "Poppler"}
                or not checked["visible_nonspace_characters"]
                or figure["actual_word_png_fallback"]["page"] != checked["student_book_page"]
                or figure["actual_word_native_144dpi"]["page"] != checked["student_book_page"]
                or screen[key]["full_hd_text"]["labels_checked"]
                != screen[key]["visible_uncropped_text_objects"]
                or not screen[key]["full_hd_text"]["opaque_glyph_pixels_sampled"]
                or screen[key]["svg_sha256"] != assets[asset(key, "SVG")]
                or screen[key]["png_sha256"] != assets[asset(key, "PNG")]
                or figure["svg_sha256"] != assets[asset(key, "SVG")]
                or figure["png_sha256"] != assets[asset(key, "PNG")]
            ):
                raise ValueError((key, "Edition and final page evidence disagree"))
            for ext, expected in [("svg", figure["docx_svg_sha256"]), ("png", figure["png_sha256"])]:
                with word.open(f"word/media/colour-{key}.{ext}") as part:
                    if hashlib.file_digest(part, "sha256").hexdigest() != expected:
                        raise ValueError(
                            (key, "Incorrect artwork embedded in the distributed Word file", ext)
                        )
    for name, h in assets.items():
        if file_sha(dest / name) != h:
            raise ValueError((name, "Public file checksum differs"))
    names = {archive_name(k, f) for k in IDS for f in ("SVG", "PNG")} | {INDEX}
    for name, expected, entries in [
        (IMAGES_ZIP, names, receipt["images_zip_members"]),
        (COMPLETE, names | set(DOCUMENTS) | {AUDIT_NAME}, receipt["complete_zip_members"]),
    ]:
        if set(entries) != expected:
            raise ValueError((name, "Incomplete manifest"))
        verify_zip(dest / name, entries, assets)
    for name in [ATLAS_FILE, CHECKS_FILE, NEW_NAME + ".pdf"]:
        with fitz.open(dest / name) as pdf:
            if raster_objects(pdf):
                raise ValueError((name, "Raster content in finished PDF"))
    print(
        "Verified 48 native SVGs, 48 individual 7680px PNGs, both archives, four teaching documents and the 48-chart source audit.",
        flush=True,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    subs = cli.add_subparsers(required=True, dest="command")
    p = subs.add_parser("record")
    p.add_argument("render", type=Path)
    p = subs.add_parser("catalog")
    p.add_argument("previous", type=Path)
    p = subs.add_parser("build")
    for n in ["render", "previous", "dest"]:
        p.add_argument(n, type=Path)
    p = subs.add_parser("verify")
    p.add_argument("dest", type=Path)
    args = cli.parse_args()
    if args.command == "record":
        freeze(args.render)
    elif args.command == "catalog":
        (HERE / "逐题下载.md").write_text(catalog(args.previous)[1])
        (HERE / "逐图复核报告.md").write_text(audit_report(args.previous))
    elif args.command == "build":
        build(args.render, args.previous, args.dest)
    else:
        verify_release(args.dest)
