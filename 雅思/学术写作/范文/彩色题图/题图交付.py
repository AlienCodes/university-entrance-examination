"""Package only the 48 static figures, each bound to its question, original and Test."""

import argparse
import csv
import io
import json
import os
import re
from pathlib import Path
import shutil
import unicodedata
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import fitz
from PIL import Image

from 制图 import HERE, IDS, SIZE, file_sha, load, native_art
from 打包 import (
    RECEIPT,
    TAG,
    STATIC_IMAGES as ARCHIVE,
    QUESTION_INDEX as INDEX,
    archive_name,
    asset,
    verify_artwork,
    verify_zip,
    write_json,
)
from 画面复核 import check_graphics

QUESTIONS = HERE.parent / "双语修订"
SOURCES = QUESTIONS / "原题索引.json"
BOOK = QUESTIONS / "IELTS-21-10-Writing-Questions.pdf"
MATCHES = HERE / "题号与原题复核.json"
DIRECTIONS = "Summarise the information by selecting and reporting the main features, and make comparisons where relevant."
LIMIT = "Write at least 150 words."
TIME = "You should spend about 20 minutes on this task."
FIELDS = [
    "剑桥雅思册号",
    "Test",
    "任务",
    "中文题名",
    "英文题干",
    "英文作答要求",
    "建议用时（分钟）",
    "最低字数",
    "题面脚注",
    "PNG 文件",
    "SVG 文件",
    "来源题页",
]
FAIRTRADE = "* Fairtrade: a category of products for which farmers from developing countries have been paid an officially agreed fair price."


def normalized(text):
    text = re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", "-", text)
    return " ".join(unicodedata.normalize("NFKC", text).split())


def picture_names():
    return {asset(k, ext) for k in IDS for ext in ("png", "svg")}


def release_names():
    return picture_names() | {INDEX, ARCHIVE, RECEIPT}


def checked_index():
    source = {f"{r['book']}-{r['test']}": r for r in json.loads(SOURCES.read_text()) if r["task"] == 1}
    matches = json.loads(MATCHES.read_text())
    if (
        list(source) != IDS
        or list(matches["charts"]) != IDS
        or file_sha(BOOK) != matches["question_book_sha256"]
    ):
        raise ValueError("Question inventory or original page set changed")
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(FIELDS)
    with fitz.open(BOOK) as book:
        if len(book) != 96:
            raise ValueError("The reference question book must have 96 task pages")
        bookmarks = [
            p for depth, title, p in book.get_toc() if depth == 3 and title.startswith("Task 1 ")
        ]
        if bookmarks != list(range(1, 96, 2)):
            raise ValueError("Question pages and task bookmarks disagree")
        for i, key in enumerate(IDS):
            row = source[key]
            checked = matches["charts"][key]
            original, _ = load(key)
            page = book[bookmarks[i] - 1]
            text = normalized(page.get_text())
            heading = f"剑桥雅思 {row['book']} · Test {row['test']} · Task 1"
            if not text.startswith(heading) or not all(
                normalized(v) in text for v in (row["title"], TIME, row["question"], DIRECTIONS, LIMIT)
            ):
                raise ValueError(
                    (key, "Question header, prompt or requirements do not match the original page")
                )
            if (
                (checked["book"], checked["test"], checked["task"]) != (row["book"], row["test"], 1)
                or checked["open_findings"]
                or QUESTIONS / row["chart"] != original
                or file_sha(original) != checked["source_image_sha256"]
                or file_sha(native_art(key)) != checked["approved_svg_sha256"]
                or row["source"] != checked["source_url"]
                or row["question"] != checked["question"]
                or checked["page"] != page.number + 1
            ):
                raise ValueError(
                    (key, "Book/Test, source image, source wording or approved drawing changed")
                )
            images = page.get_image_info(xrefs=True)
            if len(images) != 1:
                raise ValueError((key, "Expected one figure on the matching question page"))
            pix = fitz.Pixmap(book, images[0]["xref"])
            if pix.colorspace is None or pix.colorspace.n != 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            with Image.open(original) as im:
                if (pix.width, pix.height) != im.size or pix.samples != im.convert("RGB").tobytes():
                    raise ValueError(
                        (key, "The archived question page contains a different original image")
                    )
            writer.writerow(
                [
                    row["book"],
                    row["test"],
                    "Academic Writing Task 1",
                    row["title"],
                    row["question"],
                    DIRECTIONS,
                    20,
                    150,
                    FAIRTRADE if key == "10-2" else "",
                    archive_name(key, "png"),
                    archive_name(key, "svg"),
                    row["source"],
                ]
            )
    return buf.getvalue().encode("utf-8-sig")


def archive_members(hashes):
    members = {archive_name(k, ext): hashes[asset(k, ext)] for k in IDS for ext in ("svg", "png")}
    members[INDEX] = hashes[INDEX]
    return members


def verify(folder):
    receipt = json.loads((folder / RECEIPT).read_text())
    items = {p.name for p in folder.iterdir() if p.is_file()}
    if (
        items != release_names()
        or receipt["release"] != TAG
        or receipt["question_match_sha256"] != file_sha(MATCHES)
        or receipt["chart_review_sha256"] != file_sha(HERE / "公开版复核.json")
        or receipt["charts"] != len(IDS)
        or receipt["png_long_edge"] != SIZE
    ):
        raise ValueError("Unexpected chart release inventory or question bindings")
    digests = {name: file_sha(folder / name) for name in items - {RECEIPT}}
    if digests != receipt["assets_sha256"] or (folder / INDEX).read_bytes() != checked_index():
        raise ValueError("The downloaded files or question index differ from the reviewed edition")
    for k in IDS:
        png = folder / asset(k, "png")
        if file_sha(native_art(k)) != digests[asset(k, "svg")]:
            raise ValueError((k, "SVG differs from its approved source"))
        with Image.open(png) as im:
            if max(im.size) != SIZE or im.mode != "RGB" or im.info.get("srgb") != 0:
                raise ValueError((k, "PNG dimensions or colour space changed"))
            im.verify()
    verify_zip(folder / ARCHIVE, archive_members(digests), digests)
    print("Verified 48 Book/Test/prompt pairs, 48 SVGs, 48 7680px PNGs and 97 ZIP members.", flush=True)


def build(render, folder):
    verify_artwork(render)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / INDEX).write_bytes(checked_index())
    for k in IDS:
        for ext in ("svg", "png"):
            src = render / ext.upper() / (k + "." + ext)
            dst = folder / asset(k, ext)
            if not dst.exists():
                try:
                    os.link(src, dst)
                except OSError:
                    shutil.copyfile(src, dst)
            elif file_sha(src) != file_sha(dst):
                with TemporaryDirectory(dir=folder) as temp_dir:
                    temporary = Path(temp_dir) / dst.name
                    shutil.copyfile(src, temporary)
                    temporary.replace(dst)
    screen = check_graphics(folder)
    digests = {name: file_sha(folder / name) for name in picture_names() | {INDEX}}
    with ZipFile(folder / ARCHIVE, "w", ZIP_DEFLATED) as z:
        for member in sorted(archive_members(digests)):
            z.write(folder / Path(member).name, member)
    digests[ARCHIVE] = file_sha(folder / ARCHIVE)
    write_json(
        folder / RECEIPT,
        {
            "release": TAG,
            "charts": len(IDS),
            "png_long_edge": SIZE,
            "question_match_sha256": file_sha(MATCHES),
            "chart_review_sha256": file_sha(HERE / "公开版复核.json"),
            "browser_readback": screen,
            "assets_sha256": digests,
        },
    )
    verify(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    cmds = parser.add_subparsers(dest="command", required=True)
    new = cmds.add_parser("build")
    new.add_argument("render", type=Path)
    new.add_argument("folder", type=Path)
    single = cmds.add_parser("verify")
    single.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        build(args.render, args.folder)
    else:
        verify(args.folder)
