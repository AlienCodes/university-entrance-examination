"""将48幅制版PDF编入独立图册，并生成同页原图对照册。"""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
from xml.etree import ElementTree

import fitz
import numpy as np
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
SOURCES = HERE.parent / "双语修订" / "题图"
MODEL_FILE = "IELTS-Writing-Models-21-10.pdf"
ATLAS_FILE = "IELTS-Writing-Colour-Charts-48.pdf"
COMPARISON_FILE = "IELTS-Writing-Colour-Charts-Comparison.pdf"
IDS = [
    f"{book}-{test}"
    for book in range(21, 9, -1)
    for test in (range(5, 9) if book == 12 else range(1, 5))
]

A4 = (595.28, 841.89)
MARGIN = 26
HEADER_BOTTOM = 73
GUTTER = 22
PANEL_LABEL = 20
INK = (23 / 255, 47 / 255, 59 / 255)
TEAL = (19 / 255, 108 / 255, 104 / 255)
GRAY = (76 / 255, 93 / 255, 102 / 255)
HAIRLINE = (0.80, 0.85, 0.85)

# Editor-checked windows on photographed pages. Each window contains the entire
# chart, including its title, labels, legend and notes. Interior white margins
# are trimmed separately. Coordinates are on the unchanged source pixel grid.
SCAN_WINDOWS = {
    "13-2": (30, 70, 840, 728),
    "13-3": (30, 70, 840, 728),
    "12-5": (35, 88, 854, 726),
    "12-7": (35, 87, 855, 724),
    "11-1": (30, 64, 968, 861),
    "11-2": (40, 102, 933, 878),
    "11-3": (43, 61, 933, 620),
    "11-4": (56, 130, 977, 711),
    "10-1": (300, 167, 1360, 1449),
    "10-2": (57, 116, 1600, 1397),
    "10-3": (171, 103, 1369, 1328),
}


@dataclass
class Item:
    ident: str
    book: int
    test: int
    title: str
    original: Path
    plate: Path
    source_crop: tuple
    is_map: bool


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


def _extent(image, inset=0.019):
    """Dark content and modest breathing room, with thin labels kept intact."""
    gray = np.asarray(image.convert("L"))
    ink = gray < 213
    x_lines = np.flatnonzero(ink.sum(axis=0) >= 2)
    y_lines = np.flatnonzero(ink.sum(axis=1) >= 2)
    if len(x_lines) < 2 or len(y_lines) < 2:
        raise ValueError("No chart information detected in the source bounds")
    x0, x1 = int(x_lines[0]), int(x_lines[-1]) + 1
    y0, y1 = int(y_lines[0]), int(y_lines[-1]) + 1
    # A margin compensates for anti-aliased strokes and preserves faint framing.
    padding = max(6, round(min(x1 - x0, y1 - y0) * inset))
    return (
        max(0, x0 - padding),
        max(0, y0 - padding),
        min(image.width, x1 + padding),
        min(image.height, y1 + padding),
    )


def _source_crop(ident, source, rendered_svg):
    registered = HERE / "示意图" / f"{ident}.svg"
    with Image.open(source) as image:
        if registered.exists():
            # The delivered map and its source use the same original-pixel viewBox.
            view = ElementTree.parse(rendered_svg).getroot().attrib["viewBox"]
            x, y, w, h = map(float, view.replace(",", " ").split())
            box = (x, y, x + w, y + h)
            if any(abs(v - round(v)) > 0.001 for v in box):
                raise ValueError(f"{ident}: registered crop is not on source pixels")
            box = tuple(round(v) for v in box)
            is_map = True
        else:
            if not (HERE / "统计图" / f"{ident}.svg").is_file():
                raise FileNotFoundError(f"{ident}: neither map nor statistical source plate")
            if ident in SCAN_WINDOWS:
                window = SCAN_WINDOWS[ident]
            else:
                if source.suffix.lower() in (".jpg", ".jpeg"):
                    raise ValueError(f"{ident}: photographed source has no reviewed chart-only bounds")
                window = (0, 0, image.width, image.height)
            x0, y0, x1, y1 = _extent(image.crop(window))
            box = (window[0] + x0, window[1] + y0, window[0] + x1, window[1] + y1)
            is_map = False
        x0, y0, x1, y1 = box
        if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
            raise ValueError(f"{ident}: invalid source bounds {box} for {image.size}")
    return box, is_map


def _item(ident, title, render):
    matches = list(SOURCES.glob(ident + ".*"))
    if len(matches) != 1:
        raise ValueError(f"{ident}: expected one original, found {len(matches)}")
    plate = render / "plates" / (ident + ".pdf")
    svg = render / "SVG" / (ident + ".svg")
    if not plate.is_file() or not svg.is_file():
        raise FileNotFoundError(f"{ident}: missing plate or standalone SVG in {render}")
    crop, is_map = _source_crop(ident, matches[0], svg)
    book, test = map(int, ident.split("-"))
    return Item(ident, book, test, title, matches[0], plate, crop, is_map)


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


def _capacity(cell, ratio):
    w = min(cell.width, cell.height * ratio)
    return w * w / ratio


def _page_layout(ratios):
    best = None
    for w, h in (A4, A4[::-1]):
        area = _content(w, h)
        if len(ratios) == 1:
            variants = [("single", [area])]
        else:
            mx = (area.x0 + area.x1) / 2
            my = (area.y0 + area.y1) / 2
            variants = [
                (
                    "side",
                    [
                        fitz.Rect(area.x0, area.y0, mx - GUTTER / 2, area.y1),
                        fitz.Rect(mx + GUTTER / 2, area.y0, area.x1, area.y1),
                    ],
                ),
                (
                    "stack",
                    [
                        fitz.Rect(area.x0, area.y0, area.x1, my - GUTTER / 2),
                        fitz.Rect(area.x0, my + GUTTER / 2, area.x1, area.y1),
                    ],
                ),
            ]
        for mode, cells in variants:
            image_cells = [
                fitz.Rect(c.x0, c.y0 + (PANEL_LABEL if mode != "single" else 0), c.x1, c.y1)
                for c in cells
            ]
            common_area = min(_capacity(c, r) for c, r in zip(image_cells, ratios))
            rects = [
                _center(c, math.sqrt(common_area * r), math.sqrt(common_area / r))
                for c, r in zip(image_cells, ratios)
            ]
            if best is None or common_area > best[0]:
                best = (common_area, w, h, mode, rects)
    return best[1:]


def _header(page, item, n, total, regular, bold):
    w = page.rect.width
    context = f"剑桥雅思 {item.book}  ·  Test {item.test}  ·  Writing Task 1"
    _write(page, context, MARGIN, 28, regular, 10.2, TEAL, w - 135)
    _write(page, f"{n} / {total}", w - MARGIN, 28, regular, 10, GRAY, 65, True)
    _write(page, item.title, MARGIN, 57, bold, 21.2, INK, w - 2 * MARGIN)
    page.draw_line((MARGIN, HEADER_BOTTOM), (w - MARGIN, HEADER_BOTTOM), color=HAIRLINE, width=0.65)


def _comparison_labels(page, mode, rects, regular):
    for title, rect, color in zip(("原题图", "彩色题图"), rects, (GRAY, TEAL)):
        _write(page, title, rect.x0, rect.y0 - 7, regular, 10, color, rect.width)
    area = _content(page.rect.width, page.rect.height)
    if mode == "side":
        x = (area.x0 + area.x1) / 2
        page.draw_line((x, area.y0 + 2), (x, area.y1), color=HAIRLINE, width=0.5)
    else:
        y = (area.y0 + area.y1) / 2
        page.draw_line((area.x0, y), (area.x1, y), color=HAIRLINE, width=0.5)


def _pil(pix):
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _plate_clip(page, registered):
    full = page.rect
    if registered:
        return full
    scale = min(1.5, 920 / max(full.width, full.height))
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
    x0, y0, x1, y1 = _extent(_pil(pix))
    return fitz.Rect(
        full.x0 + x0 * full.width / pix.width,
        full.y0 + y0 * full.height / pix.height,
        full.x0 + x1 * full.width / pix.width,
        full.y0 + y1 * full.height / pix.height,
    )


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


def _original_document(item):
    # Keep the original JPEG/PNG available to the PDF renderer at native resolution.
    # The placement clips this exact page without resampling or re-encoding the scan.
    source = fitz.open()
    with Image.open(item.original) as im:
        w, h = im.size
    pg = source.new_page(width=w, height=h)
    pg.insert_image(pg.rect, filename=str(item.original), keep_proportion=False)
    return source


def _draw(items, target, regular, bold):
    comparison = target.name == COMPARISON_FILE
    toc, labels = _outline(items)
    report = []
    references = []
    with fitz.open() as document:
        for n, item in enumerate(items, 1):
            with fitz.open(item.plate) as colour:
                if colour.page_count != 1 or colour[0].rotation != 0:
                    raise ValueError(f"{item.ident}: expected a single unrotated production plate")
                clip = _plate_clip(colour[0], item.is_map)
                source_crop = fitz.Rect(item.source_crop)
                color_ratio = clip.width / clip.height
                source_ratio = source_crop.width / source_crop.height
                if item.is_map and abs(source_ratio / color_ratio - 1) > 0.007:
                    raise ValueError(f"{item.ident}: production and source registration aspect differ")
                ratios = [source_ratio, color_ratio] if comparison else [color_ratio]
                w, h, mode, rects = _page_layout(ratios)
                page = document.new_page(width=w, height=h)
                _header(page, item, n, len(items), regular, bold)
                refs = []
                if comparison:
                    _comparison_labels(page, mode, rects, regular)
                    with _original_document(item) as original:
                        page.show_pdf_page(rects[0], original, 0, clip=source_crop)
                        refs.append(_snapshot(original[0], source_crop))
                page.show_pdf_page(rects[-1], colour, 0, clip=clip)
                refs.append(_snapshot(colour[0], clip))
                references.append(refs)
                report.append(
                    {
                        "id": item.ident,
                        "page": n,
                        "title": item.title,
                        "layout": mode,
                        "page_pt": [round(w, 2), round(h, 2)],
                        "source_crop_px": list(item.source_crop),
                        "plate_sha256": sha256(item.plate.read_bytes()).hexdigest(),
                        "native_colour_words": len(colour[0].get_text("words", clip=clip)),
                        "colour_clip_pt": _round_box(clip),
                        "placements_pt": [_round_box(r) for r in rects],
                    }
                )
        document.set_toc(toc, collapse=1)
        document.set_page_labels(labels)
        document.set_metadata(
            {
                "title": (
                    "剑桥雅思学术写作原图与彩色题图对照" if comparison else "剑桥雅思学术写作彩色题图"
                ),
                "subject": "Cambridge IELTS Academic Writing Task 1, Books 21–10",
                "creator": "PyMuPDF",
                "keywords": "IELTS, Academic Writing, Task 1",
            }
        )
        document.save(target, garbage=3, deflate=True, no_new_id=True)
    with fitz.open(target) as document:
        if document.page_count != len(items) or document.get_toc() != toc:
            raise ValueError(f"{target.name}: invalid navigation or page count")
        embedded = set()
        for index, (page, row, refs, item) in enumerate(zip(document, report, references, items)):
            visible = page.get_text("text")
            if item.title not in visible or page.get_label() != f"{item.book}-T{item.test}":
                raise ValueError(
                    f"{target.name}/{item.ident}: missing title or incorrect logical page label"
                )
            if comparison and any(s not in visible for s in ("原题图", "彩色题图")):
                raise ValueError(f"{target.name}/{item.ident}: missing panel label")
            _visible_heading(page, item.title, bold)
            gfx = [x for x in page.get_xobjects() if x[2] == 0]
            if len(gfx) != len(refs):
                raise ValueError(f"{target.name}/{item.ident}: missing native PDF form")
            colour_words = page.get_text("words", clip=fitz.Rect(row["placements_pt"][-1]))
            if len(colour_words) != row["native_colour_words"]:
                raise ValueError(f"{target.name}/{item.ident}: text inside the colour plate changed")
            row["native_pdf_forms"] = len(gfx)
            if not set(("ChartLabel", "ChartHeading")) <= {x[4] for x in page.get_fonts()}:
                raise ValueError(f"{target.name}/{item.ident}: heading font missing")
            for x, _, _, _, name, _ in page.get_fonts():
                if name in ("ChartLabel", "ChartHeading") and x not in embedded:
                    if not document.extract_font(x)[-1]:
                        raise ValueError(f"{target.name}: heading font is not embedded")
                    embedded.add(x)
            errors = []
            for pos, reference in zip(row["placements_pt"], refs):
                rect = fitz.Rect(pos)
                if not page.rect.contains(rect):
                    raise ValueError(f"{target.name}/{item.ident}: artwork exceeds page bounds")
                errors.append(
                    _check_ink(_snapshot(page, rect), reference, f"{target.name}/{item.ident}")
                )
            if comparison:
                sizes = [fitz.Rect(p).get_area() for p in row["placements_pt"]]
                if abs(sizes[0] / sizes[1] - 1) > 0.0001:
                    raise ValueError(f"{item.ident}: comparison panels have unequal displayed area")
            row["render_error_relative_to_ink"] = errors
    return {
        "file": target.name,
        "pages": len(items),
        "bookmarks": len(toc),
        "embedded_heading_fonts": len(embedded),
        "sha256": sha256(target.read_bytes()).hexdigest(),
        "items": report,
    }


def _build(items, dest):
    if not items:
        raise ValueError("No atlas items selected")
    meta = "".join(f"剑桥雅思 {i.book}  ·  Test {i.test}  ·  Writing Task 1" for i in items)
    regular = _face(meta + "0123456789 /原题图彩色题图")
    bold = _face("".join(i.title for i in items), True)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".atlas-", dir=dest) as tmp:
        root = Path(tmp)
        records = {
            key: _draw(items, root / name, regular, bold)
            for key, name in (("atlas", ATLAS_FILE), ("comparison", COMPARISON_FILE))
        }
        for name in (ATLAS_FILE, COMPARISON_FILE):
            (root / name).replace(dest / name)
    return records


def build_atlases(render: Path, previous: Path, dest: Path) -> dict:
    """Build and validate both 48-page documents before replacing the outputs."""
    titles = _titles(Path(previous))
    return _build([_item(ident, titles[ident], Path(render)) for ident in IDS], Path(dest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("render", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    summary = build_atlases(args.render, args.previous, args.dest)
    print(
        json.dumps(
            {k: {a: v for a, v in r.items() if a != "items"} for k, r in summary.items()},
            ensure_ascii=False,
            indent=2,
        )
    )
