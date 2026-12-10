"""Typeset the clean chart collection and its source-content review companion."""

from dataclasses import dataclass
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import fitz
import numpy as np
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont
from PIL import Image, ImageFilter

from 制图 import file_sha, raster_objects

HERE = Path(__file__).resolve().parent
MODEL_FILE = "IELTS-Writing-Models-21-10.pdf"
ATLAS_FILE = "IELTS-Writing-HD-Charts-48.pdf"
CHECKS_FILE = "IELTS-Writing-HD-Source-Checks.pdf"
IDS = [
    f"{book}-{test}"
    for book in range(21, 9, -1)
    for test in (range(5, 9) if book == 12 else range(1, 5))
]

A4 = (595.28, 841.89)
MARGIN = 26
HEADER_BOTTOM = 73
INK = (23 / 255, 47 / 255, 59 / 255)
TEAL = (19 / 255, 108 / 255, 104 / 255)
GRAY = (76 / 255, 93 / 255, 102 / 255)
HAIRLINE = (0.80, 0.85, 0.85)


@dataclass
class Item:
    ident: str
    book: int
    test: int
    title: str
    plate: Path
    notes: list[str]


@dataclass
class Face:
    name: str
    data: bytes
    metrics: fitz.Font


def _titles(previous):
    source = previous / MODEL_FILE
    titles = {}
    book = None
    with fitz.open(source) as document:
        for level, title, _ in document.get_toc():
            if level == 1:
                match = re.fullmatch(r"剑桥雅思\s*(\d+)", title.strip())
                book = int(match[1]) if match else None
            elif level == 2 and book is not None:
                match = re.fullmatch(r"Test\s+(\d+)\s*·\s*Task\s+1\s+(.+)", title.strip())
                if match:
                    key = f"{book}-{int(match[1])}"
                    if key in titles:
                        raise ValueError(f"Duplicate Task 1 bookmark in {source.name}: {key}")
                    titles[key] = match[2].strip()
    if list(titles) != IDS:
        raise ValueError(f"Task 1 bookmarks do not match the 48 expected tests in {source}")
    return titles


def _font_file(bold):
    env = os.getenv("IELTS_ATLAS_FONT_BOLD" if bold else "IELTS_ATLAS_FONT_REGULAR")
    if env:
        return Path(env)
    style = "Bold" if bold else "Regular"
    standard = Path(f"/usr/share/fonts/opentype/noto/NotoSansCJK-{style}.ttc")
    if standard.is_file():
        return standard
    result = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Noto Sans CJK SC:style=" + style], text=True
    ).strip()
    if not result or not Path(result).is_file():
        raise FileNotFoundError("Install Noto Sans CJK SC or set the IELTS_ATLAS_FONT paths")
    return Path(result)


def _font_bytes(tt):
    output = BytesIO()
    if "glyf" in tt:
        tt.recalcTimestamp = False
        tt.save(output)
        return output.getvalue()
    # Noto SC is distributed as CID-keyed CFF. Some PDF renderers use the
    # original CFF character IDs after subsetting even when the PDF has an
    # Identity-H glyph map. Embed a TrueType subset to keep the two maps equal.
    order = tt.getGlyphOrder()
    glyphset = tt.getGlyphSet()
    glyphs = {}
    for key in order:
        pen = TTGlyphPen(glyphset)
        glyphset[key].draw(Cu2QuPen(pen, max_err=0.6, reverse_direction=True))
        glyphs[key] = pen.glyph()
    builder = FontBuilder(tt["head"].unitsPerEm, isTTF=True)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap(tt.getBestCmap())
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics({k: tt["hmtx"].metrics[k] for k in order})
    hhea, os2 = tt["hhea"], tt["OS/2"]
    builder.setupHorizontalHeader(ascent=hhea.ascent, descent=hhea.descent, lineGap=hhea.lineGap)
    names = {i: tt["name"].getDebugName(i) for i in (0, 1, 2, 3, 4, 5, 6, 13, 14)}
    builder.setupNameTable({i: s for i, s in names.items() if s})
    builder.setupOS2(
        sTypoAscender=os2.sTypoAscender,
        sTypoDescender=os2.sTypoDescender,
        sTypoLineGap=os2.sTypoLineGap,
        usWinAscent=os2.usWinAscent,
        usWinDescent=os2.usWinDescent,
        usWeightClass=os2.usWeightClass,
    )
    builder.setupPost(keepGlyphNames=False)
    builder.font.recalcTimestamp = False
    builder.font["head"].created = tt["head"].created
    builder.font["head"].modified = tt["head"].modified
    builder.save(output)
    return output.getvalue()


def _face(text, bold=False):
    path = _font_file(bold)
    face_index = 0
    if path.suffix.lower() in (".ttc", ".otc"):
        with TTCollection(path, lazy=True) as collection:
            for i, face in enumerate(collection.fonts):
                name = (face["name"].getDebugName(6) or "").lower()
                if "cjksc" in name or "hansanssc" in name:
                    face_index = i
                    break
    with TTFont(path, fontNumber=face_index) as tt:
        cmap = tt.getBestCmap()
        missing = {ch for ch in text if ord(ch) not in cmap}
        if missing:
            raise ValueError(f"Font {path} lacks atlas glyphs: {sorted(missing)}")
        sub = subset.Subsetter()
        sub.populate(text=text)
        sub.subset(tt)
        data = _font_bytes(tt)
    return Face("ChartHeading" if bold else "ChartLabel", data, fitz.Font(fontbuffer=data))


def _write(page, text, x, y, face, size, color, max_width, align_right=False):
    natural = face.metrics.text_length(text, fontsize=size)
    if natural > max_width:
        size *= max_width / natural
    if size < 8:
        raise ValueError(f"Text would be too small: {text}")
    width = face.metrics.text_length(text, fontsize=size)
    if align_right:
        x -= width
    page.insert_font(fontname=face.name, fontbuffer=face.data)
    page.insert_text((x, y), text, fontname=face.name, fontsize=size, color=color)
    return fitz.Rect(x, y - size * face.metrics.ascender, x + width, y - size * face.metrics.descender)


def _content(w, h):
    return fitz.Rect(MARGIN, HEADER_BOTTOM + 10, w - MARGIN, h - 24)


def _center(cell, w, h):
    x = (cell.x0 + cell.x1 - w) / 2
    y = (cell.y0 + cell.y1 - h) / 2
    return fitz.Rect(x, y, x + w, y + h)


def _header(page, item, n, total, regular, bold):
    w = page.rect.width
    context = f"剑桥雅思 {item.book}  ·  Test {item.test}  ·  Writing Task 1"
    _write(page, context, MARGIN, 28, regular, 10.2, TEAL, w - 135)
    _write(page, f"{n} / {total}", w - MARGIN, 28, regular, 10, GRAY, 65, True)
    _write(page, item.title, MARGIN, 57, bold, 21.2, INK, w - 2 * MARGIN)
    page.draw_line((MARGIN, HEADER_BOTTOM), (w - MARGIN, HEADER_BOTTOM), color=HAIRLINE, width=0.65)


def _pil(pix):
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _snapshot(page, region):
    matrix = fitz.Matrix(420 / max(region.width, region.height), 420 / max(region.width, region.height))
    pix = page.get_pixmap(matrix=matrix, clip=region, colorspace=fitz.csRGB, alpha=False, annots=False)
    return _pil(pix).resize((128, 128), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))


def _check_ink(actual, reference, identifier):
    a = np.asarray(actual, dtype=np.float32)
    b = np.asarray(reference, dtype=np.float32)
    denominator = float(np.mean(255 - b))
    error = float(np.mean(np.abs(a - b))) / max(denominator, 1)
    if denominator < 0.8 or error > 0.30:
        raise ValueError(
            f"{identifier}: artwork mismatches its source (ink {denominator:.2f}, error {error:.3f})"
        )
    return round(error, 4)


def _visible_heading(page, title, face):
    # Text extraction alone does not detect a font with an incorrect CID map.
    scale = 2
    left, top, baseline, size = MARGIN, 33, 57, 21.2
    width = face.metrics.text_length(title, fontsize=size)
    clip = fitz.Rect(left, top, left + width, baseline + 4)
    pix = page.get_pixmap(clip=clip, matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY)
    ink = np.asarray(Image.frombytes("L", (pix.width, pix.height), pix.samples)) < 185
    cursor = 0.0
    for ch in title:
        advance = face.metrics.text_length(ch, fontsize=size)
        if "\u3400" <= ch <= "\u9fff":
            a = max(0, round(cursor * scale) + 1)
            b = min(pix.width, round((cursor + advance) * scale) - 1)
            if b <= a or float(np.mean(ink[:, a:b])) < 0.012:
                raise ValueError(f"{title}: missing visible Chinese glyph {ch!r}")
        cursor += advance


def _round_box(box):
    return [round(float(v), 3) for v in box]


def _outline(items):
    toc = []
    labels = []
    previous = None
    for page, item in enumerate(items, 1):
        new_book = previous is None or item.book != previous.book
        if new_book:
            toc.append([1, f"剑桥雅思 {item.book}", page])
        if new_book or item.test != previous.test + 1:
            labels.append(
                {
                    "startpage": page - 1,
                    "prefix": f"{item.book}-T",
                    "style": "D",
                    "firstpagenum": item.test,
                }
            )
        toc.append([2, f"Test {item.test} · {item.title}", page])
        previous = item
    return toc, labels


def _fit(cell, art):
    scale = min(cell.width / art.width, cell.height / art.height)
    return _center(cell, art.width * scale, art.height * scale)


def _wrap(note, metrics, sz, width):
    words = re.findall(r"[A-Za-z0-9]+(?:[.,'%–/-][A-Za-z0-9]+)*| +|.", note)
    lines = []
    line = ""
    for word in words:
        if metrics.text_length(line + word, fontsize=sz) > width and line.strip():
            lines.append(line.strip())
            line = ""
        line += word
    if line.strip():
        lines.append(line.strip())
    return lines


def _notes(page, cell, notes, face):
    _write(page, "原题核对要点", cell.x0, cell.y0 + 13, face, 12, TEAL, cell.width)
    cursor = cell.y0 + 38
    for sz in (11.5, 10.8, 10.2, 9.8):
        wrapped = [_wrap(n, face.metrics, sz, cell.width - 13) for n in notes]
        if cursor + sum(len(lines) * sz * 1.53 + 10 for lines in wrapped) <= cell.y1 + 3:
            break
    else:
        raise ValueError("Review notes exceed the page")
    for lines in wrapped:
        page.draw_circle((cell.x0 + 2, cursor - sz * 0.3), 1.7, color=TEAL, fill=TEAL)
        for line in lines:
            _write(page, line, cell.x0 + 12, cursor, face, sz, INK, cell.width - 12)
            cursor += sz * 1.53
        cursor += 10


def _layout(plate, with_notes):
    if not with_notes:
        options = []
        for w, h in (A4, A4[::-1]):
            art = _fit(_content(w, h), plate)
            options.append((art.width * art.height, w, h, art))
        _, w, h, art = max(options, key=lambda candidate: candidate[0])
        return w, h, art, None
    if plate.width / plate.height > 1.53:
        w, h = A4
        art_cell = fitz.Rect(MARGIN, HEADER_BOTTOM + 15, w - MARGIN, h * 0.55)
        text_cell = fitz.Rect(MARGIN, h * 0.57, w - MARGIN, h - MARGIN)
    else:
        w, h = A4[::-1]
        art_cell = fitz.Rect(MARGIN, HEADER_BOTTOM + 15, w * 0.591, h - MARGIN)
        text_cell = fitz.Rect(w * 0.625, HEADER_BOTTOM + 24, w - MARGIN, h - MARGIN)
    return w, h, _fit(art_cell, plate), text_cell


def _draw(items, target, regular, bold, with_notes):
    toc, labels = _outline(items)
    rows = []
    with fitz.open() as document:
        for n, item in enumerate(items, 1):
            with fitz.open(item.plate) as source:
                page0 = source[0]
                if len(source) != 1 or raster_objects(source):
                    raise ValueError(item.ident)
                w, h, art, notes_cell = _layout(page0.rect, with_notes)
                page = document.new_page(width=w, height=h)
                _header(page, item, n, len(items), regular, bold)
                page.show_pdf_page(art, source, 0)
                if notes_cell is not None:
                    _notes(page, notes_cell, item.notes, regular)
                rows.append(
                    dict(
                        id=item.ident,
                        page=n,
                        title=item.title,
                        plate_sha256=file_sha(item.plate),
                        box=_round_box(art),
                        words=len(page0.get_text("words")),
                    )
                )
        document.set_toc(toc, collapse=1)
        document.set_page_labels(labels)
        document.set_metadata(
            {
                "title": (
                    "剑桥雅思学术写作 · 原题要点核对"
                    if with_notes
                    else "剑桥雅思学术写作 · 高清彩色题图"
                ),
                "subject": "Cambridge IELTS Academic Writing Task 1, Books 21–10",
            }
        )
        document.save(target, garbage=3, deflate=True)
    with fitz.open(target) as document:
        if len(document) != len(items) or document.get_toc() != toc or raster_objects(document):
            raise ValueError((target.name, "Raster imagery or inconsistent pagination"))
        for item, row, page in zip(items, rows, document):
            if item.title not in page.get_text() or page.get_label() != f"{item.book}-T{item.test}":
                raise ValueError((item.ident, "Missing title or page label"))
            _visible_heading(page, item.title, bold)
            art = fitz.Rect(row["box"])
            words = page.get_text("words", clip=art + (-0.12, -0.12, 0.12, 0.12))
            if len(words) != row["words"]:
                raise ValueError(
                    (item.ident, "Chart text lost during placement", len(words), row["words"])
                )
            with fitz.open(item.plate) as source:
                row["ink_difference"] = _check_ink(
                    _snapshot(page, art), _snapshot(source[0], source[0].rect), item.ident
                )
                if with_notes:
                    _, _, _, notes_cell = _layout(source[0].rect, True)
                    saved_notes = "".join(page.get_text(clip=notes_cell + (-1, -1, 1, 1)).split())
                    expected = ["原题核对要点", *item.notes]
                    if any("".join(note.split()) not in saved_notes for note in expected):
                        raise ValueError((item.ident, "Stored reading notes differ from the reviewed text"))
                    row["verified_reading_notes"] = len(item.notes)
    return {"pages": len(items), "bookmarks": len(toc), "raster_objects": 0, "items": rows}


def build_atlases(render, previous, dest):
    titles = _titles(previous)
    notes = json.loads((HERE / "读图要点.json").read_text())
    if list(notes) != IDS or any(not 2 <= len(lines) <= 3 for lines in notes.values()):
        raise ValueError("Missing source reading notes")
    items = []
    for key in IDS:
        book, test = map(int, key.split("-"))
        items.append(Item(key, book, test, titles[key], render / "plates" / (key + ".pdf"), notes[key]))
    regular_text = "0123456789 /原题核对要点" + "".join(
        f"剑桥雅思 {i.book}  ·  Test {i.test}  ·  Writing Task 1" + "".join(i.notes) for i in items
    )
    regular = _face(regular_text)
    bold = _face("".join(i.title for i in items), True)
    dest.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix=".atlas-", dir=dest) as scratch:
        stage = Path(scratch)
        stats = {}
        for k, name, notes in [("atlas", ATLAS_FILE, False), ("source_checks", CHECKS_FILE, True)]:
            stats[k] = _draw(items, stage / name, regular, bold, notes)
        for name in (ATLAS_FILE, CHECKS_FILE):
            (stage / name).replace(dest / name)
    return stats
