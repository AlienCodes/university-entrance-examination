"""Check the signed numerical drawing and read every figure's printed glyphs in three PDFs."""

from collections import Counter
from contextlib import ExitStack
from io import BytesIO
import hashlib
import subprocess
import unicodedata

import fitz
import numpy as np
from PIL import Image, ImageFilter
from lxml import etree

from 制图 import IDS

UNDERLAY = "data-pattern-underlay"


def numerical_drawing_hash(svg):
    """Remove only verified, solid underpainting of the same original patterned shape."""
    data = svg.read_bytes()
    root = etree.fromstring(data)
    layers = root.xpath("//*[@data-pattern-underlay]")
    lines = data.splitlines(keepends=True)
    marked = [line for line in lines if b"data-pattern-underlay=" in line]
    if len(marked) != len(layers):
        raise ValueError((svg.name, "Unexpected underlay serialization"))
    for elem in layers:
        pattern_id = elem.get(UNDERLAY)
        sibling = elem.getnext()
        patterns = root.xpath('//*[local-name()="pattern" and @id=$p]', p=pattern_id)
        if len(patterns) != 1 or len(patterns[0]) == 0 or sibling is None:
            raise ValueError((svg.name, "Missing original patterned shape", pattern_id))
        base = patterns[0][0]
        geometry = {"d", "x", "y", "width", "height", "points", "rx", "ry", "transform"}
        if not (
            elem.tag == sibling.tag
            and etree.QName(base).localname == "rect"
            and elem.get("fill") == base.get("fill")
            and elem.get("stroke") == "none"
            and set(elem.attrib) <= geometry | {"fill", "stroke", UNDERLAY}
            and sibling.get("fill") == f"url(#{pattern_id})"
            and all(elem.get(k) == sibling.get(k) for k in geometry)
            and not len(elem)
        ):
            raise ValueError((svg.name, "Underpainting changes the approved drawing", pattern_id))
    original = b"".join(line for line in lines if b"data-pattern-underlay=" not in line)
    return hashlib.sha256(original).hexdigest()


def visible_characters(strings):
    normalized = unicodedata.normalize("NFKC", "".join(strings))
    return Counter(ch for ch in normalized if not ch.isspace() and ch != "\u00ad")


def printed_characters(page, box):
    region = fitz.Rect(box) + (-0.05, -0.05, 0.05, 0.05)
    characters = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for glyph in span["chars"]:
                    x1, y1, x2, y2 = glyph["bbox"]
                    if region.contains(fitz.Point((x1 + x2) / 2, (y1 + y2) / 2)):
                        characters.append(glyph["c"])
    return visible_characters(characters)


def check_reader_images(page, area, standalone):
    # Crop in page coordinates so both readers see the same printed size and position.
    crop = fitz.Rect(area)
    pixels = (crop * fitz.Matrix(2, 2)).irect
    image = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=crop, alpha=False)
    mupdf = Image.frombytes("RGB", (image.width, image.height), image.samples)
    cmd = [
        "pdftoppm",
        "-f",
        str(page.number + 1),
        "-l",
        str(page.number + 1),
        "-r",
        "144",
        "-x",
        str(pixels.x0),
        "-y",
        str(pixels.y0),
        "-W",
        str(pixels.width),
        "-H",
        str(pixels.height),
        "-singlefile",
        "-png",
        page.parent.name,
    ]
    poppler_bytes = subprocess.run(cmd, capture_output=True, check=True, timeout=90).stdout
    with Image.open(BytesIO(poppler_bytes)) as png:
        poppler = png.convert("RGB")
    with Image.open(standalone) as png:
        reference = png.resize(mupdf.size, Image.Resampling.LANCZOS)
    if mupdf.size != poppler.size:
        raise ValueError((standalone.name, "PDF readers disagree on the crop dimensions"))

    def rgb(image):
        return np.asarray(image.filter(ImageFilter.GaussianBlur(1.0)), dtype=np.int16)

    expected = rgb(reference)
    results = {}
    for name, variant in [("MuPDF", mupdf), ("Poppler", poppler)]:
        difference = np.abs(rgb(variant) - expected).mean(axis=2)
        average = float(difference.mean())
        tiles = [
            tile for row in np.array_split(difference, 6) for tile in np.array_split(row, 6, axis=1)
        ]
        worst = max(float(tile.mean()) for tile in tiles)
        if average > 5.5 or worst > 14:
            raise ValueError((standalone.name, name, "Different content when printed", average, worst))
        results[name] = {
            "mean_rgb_error_255": round(average, 3),
            "largest_region_mean_rgb_error_255": round(worst, 3),
        }
    return results


def print_readback(dest, atlases, book, filenames, svg_asset):
    charts = {}
    with ExitStack() as resources:
        pages = [resources.enter_context(fitz.open(dest / name)) for name in filenames]
        for i, key in enumerate(IDS):
            root = etree.parse(str(dest / svg_asset(key, "svg")))
            words = root.xpath('//*[local-name()="text"]')
            original = visible_characters("".join(node.itertext()) for node in words)
            inputs = []
            for group, pdf in zip(("atlas", "source_checks"), pages[:2]):
                item = atlases[group]["items"][i]
                if item["id"] != key or item["page"] != i + 1:
                    raise ValueError((key, group, "Wrong figure page"))
                inputs.append((pdf[i], item["box"]))
            placement = book["figures"][key]
            page = placement["pdf_page"]
            inputs.append((pages[2][page - 1], placement["pdf_box_pt"]))
            for pdf_page, box in inputs:
                if printed_characters(pdf_page, box) != original:
                    raise ValueError((key, pdf_page.number + 1, "Printed characters differ from SVG"))
            charts[key] = {
                "student_book_page": page,
                "visible_nonspace_characters": original.total(),
                "student_book_render_144dpi": check_reader_images(
                    inputs[-1][0], inputs[-1][1], dest / svg_asset(key, "png")
                ),
            }
    return {"pdf_editions_checked": 3, "charts": charts}
