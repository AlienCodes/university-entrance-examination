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

import fitz
import numpy as np
from PIL import Image

from 制图 import HERE, IDS, MAP, STAT, SIZE, file_sha, load, native_art, raster_objects, record_path
from 图册 import ATLAS_FILE, CHECKS_FILE, _titles
from 放行复核 import numerical_drawing_hash, print_readback
from 范文换图 import NEW_NAME

PREVIOUS = "ielts-writing-21-10-criterion-review-v3"
TAG = "ielts-writing-21-10-hd-v3"
REPO = "AlienCodes/university-entrance-examination"
BASE = f"https://github.com/{REPO}/releases/download/{TAG}"
AUDIT_NAME = "IELTS-Writing-HD-Chart-Audit.md"
AUDIT = HERE / "逐图复核.json"
FINAL_AUDIT = HERE / "放行复核.json"
DOCUMENTS = [ATLAS_FILE, CHECKS_FILE, NEW_NAME + ".pdf", NEW_NAME + ".docx"]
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


def review_bindings():
    records = {}
    for name in ("10至18册统计题", "19至21册统计题"):
        for item in json.loads((HERE / "交叉复核" / (name + ".json")).read_text())["charts"]:
            records[item["id"]] = (
                item["source_sha256"],
                item.get("checked_svg_sha256") or item["svg_sha256"],
            )
    independent = json.loads(INDEPENDENT.read_text())
    quantitative = independent["statistical_views"]
    if len(quantitative) != len(records) or {item["id"] for item in quantitative} != set(records):
        raise ValueError("Missing statistical visual checks")
    for item in quantitative:
        key = item["id"]
        original_source, reviewed_geometry = records[key]
        artwork = native_art(key)
        final_digest = file_sha(artwork)
        if (
            numerical_drawing_hash(artwork) != reviewed_geometry
            or item["distribution_svg_sha256"] != final_digest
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
        "每一行对应一道小作文。PNG 长边为 7680 像素，适合插入视频时间线。SVG 保留可缩放的轮廓和可选文字，适合局部放大。",
        "",
        f"[全部图片 ZIP]({BASE}/{IMAGES_ZIP}) · [彩色图册]({BASE}/{ATLAS_FILE}) · [原题要点核对册]({BASE}/{CHECKS_FILE})",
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
    evidence = json.loads(AUDIT.read_text())
    rows = evidence["charts"]
    closing = json.loads(FINAL_AUDIT.read_text())
    if closing["edition"] != TAG or [row["id"] for row in closing["charts"]] != IDS:
        raise ValueError("The final print review must cover every chart in order")
    if [row["id"] for row in rows] != IDS or evidence["edition"] != TAG:
        raise ValueError("The second source audit must cover all 48 charts in book order")
    titles = _titles(previous)
    md = [
        "# 剑桥雅思学术写作 48 道题图逐题复核报告",
        "",
        "本轮从 GitHub 下载上一版的全部单图，与留存的原题逐张对照。统计题核对印出的数值、所属类别、单位和轴刻度。原题未标数值的折点、柱端按图上可辨认的位置核对。",
        "",
        "地图按时期核对设施、数量、隔墙、入口与道路。流程图逐项核对步骤、图符、文字、箭头起点及去向。下文列明本轮改动和定稿情况。每题保留原比例，PNG 长边为 7680 像素，SVG 中的文字可选。",
        "",
        "最后一轮再把每道原题、定稿单图和学生书实际页放在一起核对。下文给出实排页码、具体内容及修订结果。三份正式 PDF 的题图均逐字比对矢量母版，并在两种 PDF 阅读器中复验纹样。",
        "",
        f"[全套图片]({BASE}/{IMAGES_ZIP}) · [高清图册]({BASE}/{ATLAS_FILE})",
        "",
    ]
    last = None
    for index, (row, last_pass) in enumerate(zip(rows, closing["charts"])):
        k = row["id"]
        old_file, _ = load(k)
        final_hash = file_sha(native_art(k))
        if (
            row["source_sha256"] != file_sha(old_file)
            or row["approved_svg_sha256"] != last_pass["initial_svg_sha256"]
            or len(row["checks"]) < 3
            or (row["approved_svg_sha256"] != row["previous_svg_sha256"] and not row["corrections"])
            or (final_hash != last_pass["initial_svg_sha256"] and not last_pass["verified_repairs"])
            or not row["reviewed_final"]
            or last_pass["source_sha256"] != row["source_sha256"]
            or last_pass["approved_svg_sha256"] != final_hash
            or last_pass["book_page"] != 2 + 4 * index
            or len(last_pass["observations"]) < 2
            or last_pass["open_findings"]
            or (last_pass["findings_before_repair"] and not last_pass["verified_repairs"])
        ):
            raise ValueError((k, "Source audit is incomplete or references an earlier drawing"))
        book, test = k.split("-")
        if book != last:
            md += [f"## 第 {book} 册", ""]
            last = book
        md += [f"### Test {test} · {titles[k]}", ""]
        if row["corrections"]:
            md += ["**原题与上一版下载图的对照**", ""]
        notes = [entry for entry in row["checks"] if not entry.startswith("从远端 SVG 独立生成")]
        md += ["- " + entry for entry in notes]
        if row["previous_findings"]:
            md += ["", "**上一版成品中发现的问题**", ""]
            md += ["- " + entry for entry in row["previous_findings"]]
        if row["corrections"]:
            md += ["", "**本版修订与复验**", ""]
            md += ["- " + entry for entry in row["corrections"]]
        md += ["", f"**放行复验 · 学生书第 {last_pass['book_page']} 页**", ""]
        md += ["- " + entry for entry in last_pass["observations"]]
        if last_pass["findings_before_repair"]:
            md += ["", "**本轮发现并修正**", ""]
        md += ["- " + entry for entry in last_pass["verified_repairs"]]
        md += ["", f"[查看 PNG]({BASE}/{asset(k,'PNG')}) · [矢量母版]({BASE}/{asset(k,'SVG')})", ""]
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
    if set(placed) != set(IDS) or set(print_checks) != set(IDS):
        raise ValueError("Missing final physical-page evidence")
    with zipfile.ZipFile(dest / (NEW_NAME + ".docx")) as word:
        for key, figure in placed.items():
            checked = print_checks[key]
            if (
                checked["student_book_page"] != figure["pdf_page"]
                or set(checked["student_book_render_144dpi"]) != {"MuPDF", "Poppler"}
                or not checked["visible_nonspace_characters"]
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
