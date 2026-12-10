"""Place the 48 colour plates into the verified bilingual student book."""

import argparse
from collections import Counter
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import fitz
from lxml import etree as ET
import numpy as np
from PIL import Image, ImageFilter

from 制图 import raster_objects

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parent / "逐项批改" / "发布核验.json"
OLD_NAME = "IELTS-Writing-Models-21-10"
NEW_NAME = "IELTS-Writing-Models-HD"
CONTENT_TYPES = "[Content_Types].xml"
ASVG = "http://schemas.microsoft.com/office/drawing/2016/SVG/main"
SVG_EXT = "{96DAC541-7B7A-43D3-8B79-37D633B846F1}"
IDS = tuple(f"{b}-{t}" for b in range(21, 9, -1) for t in (range(5, 9) if b == 12 else range(1, 5)))
INDEX = {1 + 4 * i: key for i, key in enumerate(IDS)}
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "asvg": ASVG,
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
DOCUMENT = "word/document.xml"
RELATIONSHIPS = "word/_rels/document.xml.rels"
EMBED = "{" + NS["r"] + "}embed"
TEXT_FLAGS = fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def plates(render):
    result = {}
    for key in IDS:
        pdf = render / "plates" / (key + ".pdf")
        png = render / "PNG" / (key + ".png")
        record = {
            "pdf_sha256": digest(pdf),
            "png_sha256": digest(png),
            "svg_sha256": digest(render / "SVG" / (key + ".svg")),
        }
        with Image.open(png) as image:
            require(image.format == "PNG", f"{key}: invalid PNG format")
            record["png_size"] = image.size
            image.verify()
        proof = render / "proof" / (key + ".json")
        if proof.exists():
            source = json.loads(proof.read_text())
            require(source["png_sha256"] == record["png_sha256"], f"{key}: PNG differs from plate proof")
        record["vector"] = True
        require(max(record["png_size"]) == 7680, f"{key}: expected full-resolution fallback")
        result[key] = record
    return result


def word_spans(page, exclude=None):
    """Compare original text including size, position, colour and font."""
    spans = []
    for block in page.get_text("dict", flags=TEXT_FLAGS)["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                bbox = tuple(span["bbox"])
                centre = fitz.Point((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
                if exclude is not None and exclude.contains(centre):
                    continue
                spans.append(
                    (
                        span["text"],
                        span["font"],
                        span["size"],
                        span["flags"],
                        span["color"],
                        tuple(span["origin"]),
                        bbox,
                        tuple(line["dir"]),
                    )
                )
    return spans


def check_page_header(page, key):
    book, test = key.split("-")
    require(f"B{book} · Test {test} · Task 1" in page.get_text(), f"{key}: wrong Task 1 page")


def remove_old_picture(doc, page):
    images = page.get_images(full=True)
    placements = page.get_image_info(hashes=True)
    forms = page.get_xobjects()
    require(
        len(images) == 1 and len(placements) == 1 and not forms,
        f"Unexpected original art on page {page.number + 1}",
    )
    resource = images[0][7]
    xref_list = page.get_contents()
    require(
        len(xref_list) == 1 and doc.xref_get_key(page.xref, "Resources/XObject")[0] == "dict",
        f"Unexpected image resource on page {page.number + 1}",
    )
    xref = xref_list[0]
    # Skia emits a single image Do operator in its own saved graphics state.
    # Deleting only that operator preserves every original text and drawing command.
    stream, n = re.subn(
        rb"/" + re.escape(resource.encode("ascii")) + rb"\s+Do\b", b"", doc.xref_stream(xref)
    )
    require(n == 1, f"Expected one /{resource} Do operation")
    doc.update_stream(xref, stream)
    doc.xref_set_key(page.xref, "Resources/XObject", "<<>>")
    return fitz.Rect(placements[0]["bbox"]), placements[0]["digest"]


def available_box(page, plate, key):
    lines = page.get_text("blocks")
    height, width = page.rect.height, page.rect.width
    foot = [fitz.Rect(row[:4]) for row in lines if row[1] > height - 55]
    prior = [fitz.Rect(row[:4]) for row in lines if row[1] < height - 55]
    require(len(foot) == 1 and prior, f"{key}: unknown page footer")
    xleft = min(r.x0 for r in prior)
    top = max(r.y1 for r in prior) + 17
    usable = fitz.Rect(xleft, top, width - xleft, foot[0].y0 - 18)
    scale = min(usable.width / plate.width, usable.height / plate.height)
    w, h = scale * plate.width, scale * plate.height
    left = (width - w) / 2
    target = fitz.Rect(left, top, left + w, top + h)
    require(
        usable.height > 300 and all((r & target).is_empty for r in prior + foot),
        f"{key}: figure intersects original page text",
    )
    return target


def pixels(page, matrix, clip=None):
    pix = page.get_pixmap(matrix=matrix, clip=clip, colorspace=fitz.csRGB, alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def check_source_pair(key, page, png, record):
    require(page.rotation == 0, f"{key}: rotated standalone PDF")
    w, h = record["png_size"]
    ratio = (w / h) / (page.rect.width / page.rect.height)
    require(abs(ratio - 1) < 0.013, f"{key}: PNG/PDF aspect ratio mismatch")
    strokes = len(page.get_drawings())
    if record["vector"]:
        require(
            bool(page.get_text().strip()) and strokes > 0 and not raster_objects(page.parent),
            f"{key}: plate is not native vector text and artwork",
        )
    scale = 480 / max(page.rect.width, page.rect.height)
    a = pixels(page, fitz.Matrix(scale, scale))
    with Image.open(png) as image:
        b = image.convert("RGB").resize(a.size, Image.Resampling.LANCZOS)
    # The PNG uses screen antialiasing while the PDF uses print antialiasing.
    aa = np.asarray(a.filter(ImageFilter.GaussianBlur(1.25)), dtype=np.int16)
    bb = np.asarray(b.filter(ImageFilter.GaussianBlur(1.25)), dtype=np.int16)
    diff = np.abs(aa - bb)
    mean = float(diff.mean())
    large = float((diff.max(axis=2) > 45).mean())
    colour = float((np.ptp(np.asarray(a, dtype=np.int16), axis=2) > 12).mean())
    require(
        mean < 10 and large < 0.09 and colour > 0.003,
        f"{key}: standalone PDF/PNG views differ, mean={mean:.2f}, large={large:.3f}",
    )
    record.update(
        source_vector_drawings=strokes,
        pdf_png_mean_error=round(mean, 4),
        pdf_png_large_error_fraction=round(large, 6),
    )


def compare_navigation(old, new):
    def sans_ref(entries):
        return [[*entry[:3], {k: v for k, v in entry[3].items() if k != "xref"}] for entry in entries]

    require(
        sans_ref(old.get_toc(False)) == sans_ref(new.get_toc(False)),
        "PDF bookmarks or destinations changed",
    )
    require(old.get_page_labels() == new.get_page_labels(), "PDF page labels changed")
    links = 0
    for op, npg in zip(old, new):
        a = [{k: v for k, v in i.items() if k != "xref"} for i in op.get_links()]
        b = [{k: v for k, v in i.items() if k != "xref"} for i in npg.get_links()]
        require(a == b, f"PDF link changed on page {op.number + 1}")
        links += len(a)
    return links


def verify_pdf(source, target, render, records, boxes):
    total_spans = 0
    mat = fitz.Matrix(0.9, 0.9)
    with fitz.open(source) as old, fitz.open(target) as new:
        require(len(old) == len(new) == 193, "Student book must have 193 pages")
        links = compare_navigation(old, new)
        raster_count = raster_objects(new)
        require(not raster_count, "Unexpected raster object in the clean student PDF")
        for i, (prior, page) in enumerate(zip(old, new)):
            require(
                prior.rect == page.rect and prior.rotation == page.rotation,
                f"Page format changed: {i + 1}",
            )
            before = word_spans(prior)
            total_spans += len(before)
            if i not in INDEX:
                require(
                    prior.read_contents() == page.read_contents() and before == word_spans(page),
                    f"Unchanged page has different content: {i + 1}",
                )
                continue
            key = INDEX[i]
            oldbox, box, old_digest = boxes[i]
            require(
                before == word_spans(page, box + (-1, -1, 1, 1)),
                f"{key}: original text styling or content changed",
            )
            require(
                any(form[1].startswith("fzFrm") and form[2] == 0 for form in page.get_xobjects()),
                f"{key}: embedded Form XObject is absent",
            )
            require(
                old_digest not in [im["digest"] for im in page.get_image_info(hashes=True)],
                f"{key}: old source image still renders",
            )
            # A fresh reference page at exactly the same coordinates avoids alignment
            # and antialiasing drift when inspecting the 48 placed figure interiors.
            with fitz.open(render / "plates" / (key + ".pdf")) as plate, fitz.open() as probe:
                reference = probe.new_page(width=page.rect.width, height=page.rect.height)
                reference.show_pdf_page(box, plate)
                art = pixels(page, mat, box)
                # Read back the reference as well so both renderings use PDF
                # stream precision, including the serialized placement matrix.
                with fitz.open(stream=probe.tobytes(garbage=3, deflate=True)) as saved_probe:
                    wanted = pixels(saved_probe[0], mat, box)
                require(
                    art.size == wanted.size and art.tobytes() == wanted.tobytes(),
                    f"{key}: placed PDF artwork differs from its standalone plate",
                )
            # Replacing a raster ICC resource can change rounded channel values
            # by one or two levels, even for identical original text commands.
            oa = pixels(prior, mat)
            ob = pixels(page, mat)
            mask = ((oldbox | box) * mat + (-2, -2, 2, 2)).irect
            oa.paste("white", tuple(mask))
            ob.paste("white", tuple(mask))
            delta = np.abs(np.asarray(oa, dtype=np.int16) - np.asarray(ob, dtype=np.int16))
            largest = int(delta.max())
            require(largest <= 3, f"{key}: change outside figure, maximum channel difference {largest}")
            records[key]["outside_figure_max_channel_delta"] = largest
            records[key]["pdf_page"] = i + 1
            records[key]["pdf_box_pt"] = [round(x, 3) for x in box]
        return {
            "pages": len(new),
            "bookmarks": len(new.get_toc()),
            "links": links,
            "unchanged_nonfigure_pages": len(new) - len(IDS),
            "original_text_spans_checked": total_spans,
            "placed_forms_rendered_and_compared": len(IDS),
            "old_image_streams_remaining": 0,
            "native_vector_plates": sum(r["vector"] for r in records.values()),
            "raster_objects_in_book": raster_count,
        }


def build_pdf(source, target, render, records):
    boxes = {}
    with fitz.open(source) as doc:
        require(len(doc) == 193, "Source PDF has unexpected pagination")
        for i, key in INDEX.items():
            page = doc[i]
            check_page_header(page, key)
            original, old_digest = remove_old_picture(doc, page)
            with fitz.open(render / "plates" / (key + ".pdf")) as plate:
                require(len(plate) == 1, f"{key}: expected one standalone PDF page")
                check_source_pair(key, plate[0], render / "PNG" / (key + ".png"), records[key])
                box = available_box(page, plate[0].rect, key)
                page.show_pdf_page(box, plate)
            boxes[i] = (original, box, old_digest)
        doc.save(target, garbage=3, deflate=True, no_new_id=True)
    return verify_pdf(source, target, render, records, boxes)


def one(el, xpath):
    found = el.xpath(xpath, namespaces=NS)
    require(len(found) == 1, f"Expected exactly one {xpath} in a drawing")
    return found[0]


def canonical_doc_without_figures(xml):
    root = ET.fromstring(xml)
    for el in root.xpath("//w:drawing", namespaces=NS):
        el.getparent().remove(el)
    return ET.tostring(root, method="c14n")


def serialize(el):
    return ET.tostring(el, encoding="UTF-8", xml_declaration=True, standalone=True)


SVG = "{http://www.w3.org/2000/svg}"
WORD_FILL = "data-docx-text-fill"


def svg_texts(root):
    return root.findall(".//" + SVG + "text")


def normalized_text(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value) if not c.isspace() and c != "\u00ad")


def word_svg(master, key, record, work):
    """Emit a stroke-only outline behind ordinary editable text for Writer and Word."""
    blob = master.read_bytes()
    source_hash = hashlib.sha256(blob).hexdigest()
    require(source_hash == record["svg_sha256"], f"{key}: Word master SVG changed")
    original = ET.fromstring(blob)
    texts = svg_texts(original)
    record["docx_svg_sha256"] = source_hash
    record["docx_outlined_labels"] = []
    indices = [i for i, e in enumerate(texts) if e.get("stroke") not in (None, "none", "transparent")]
    if not indices:
        return blob

    # Convert a disposable copy in the original font and transform context, including tspans.
    # Only the glyph outlines at the selected text positions enter the Word derivative.
    measured = copy.deepcopy(original)
    measured_texts = svg_texts(measured)
    names = [f"docx-outline-probe-{i}" for i in indices]
    require(not any(measured.xpath("//*[@id=$n]", n=n) for n in names), f"{key}: SVG id collision")
    for i, name in zip(indices, names):
        measured_texts[i].set("id", name)
    probe, outlined = work / (key + "-measure.svg"), work / (key + "-outlines.svg")
    probe.write_bytes(ET.tostring(measured))
    subprocess.run(
        [
            "inkscape",
            str(probe),
            "--export-text-to-path",
            "--export-plain-svg",
            "--export-filename=" + str(outlined),
        ],
        check=True,
        capture_output=True,
        timeout=90,
    )
    query = subprocess.run(
        ["inkscape", str(probe), "--query-all"], check=True, capture_output=True, text=True, timeout=90
    )
    bounds = {
        row.split(",")[0]: [float(v) for v in row.split(",")[1:]]
        for row in query.stdout.splitlines()
        if row.startswith("docx-outline-probe-")
    }
    paths = ET.parse(str(outlined))
    width = float(original.get("width").removesuffix("px"))
    height = float(original.get("height").removesuffix("px"))
    labels = record["docx_outlined_labels"]
    for i, name in zip(indices, names):
        node = texts[i]
        found = paths.xpath("//*[@id=$n]", n=name)
        require(len(found) == 1 and name in bounds, f"{key}: missing glyph outline {name}")
        shape = copy.deepcopy(found[0])
        for part in shape.iter():
            require(part.tag in (SVG + "g", SVG + "path"), f"{key}: invalid outline element")
            for attr in list(part.attrib):
                if attr not in ("d", "transform", "fill-rule"):
                    del part.attrib[attr]
        holder = ET.Element(SVG + "g", fill="none", attrib={"aria-hidden": "true"})
        for attr, value in node.attrib.items():
            if attr == "stroke" or attr.startswith("stroke-"):
                holder.set(attr, value)
        holder.append(shape)
        node.addprevious(holder)
        node.set("stroke", "none")
        node.set(WORD_FILL, str(i))
        x, y, w, h = bounds[name]
        fill = next((e.get("fill") for e in (node, *node.iterancestors()) if e.get("fill")), "#000000")
        require(re.fullmatch(r"#[0-9a-fA-F]{6}", fill) is not None, f"{key}: unsupported text fill")
        labels.append(
            {
                "text": " ".join(" ".join(node.itertext()).split()),
                "fill": fill,
                "box_fraction": [x / width, y / height, (x + w) / width, (y + h) / height],
            }
        )
    require(
        ["".join(e.itertext()) for e in svg_texts(original)]
        == ["".join(e.itertext()) for e in measured_texts],
        f"{key}: SVG text differs after outlining",
    )
    derived = ET.tostring(original, encoding="UTF-8", xml_declaration=True)
    record["docx_svg_sha256"] = hashlib.sha256(derived).hexdigest()

    # Render both full SVGs using the same engine and resolution, then compare every affected
    # label locally. A page-wide mean alone can miss the loss of an entire small label.
    rewritten = work / (key + "-word.svg")
    rewritten.write_bytes(derived)
    images = []
    for svg_path, suffix in ((master, "-master.png"), (rewritten, "-word.png")):
        png = work / (key + suffix)
        subprocess.run(
            ["inkscape", str(svg_path), "--export-width=1600", "--export-filename=" + str(png)],
            check=True,
            capture_output=True,
            timeout=90,
        )
        with Image.open(png) as img:
            images.append(np.asarray(img.convert("RGB"), dtype=np.int16))
    require(images[0].shape == images[1].shape, f"{key}: Word SVG dimensions changed")
    delta = np.abs(images[0] - images[1])
    record["docx_svg_master_mean_error"] = round(float(delta.mean()), 5)
    require(delta.mean() < 0.4, f"{key}: Word SVG artwork differs from source")
    h, w = delta.shape[:2]
    for label in labels:
        left, top, right, bottom = fitz.Rect(label["box_fraction"]) * fitz.Matrix(w, h)
        crop = delta[
            max(0, int(top) - 1) : min(h, int(bottom) + 2),
            max(0, int(left) - 1) : min(w, int(right) + 2),
        ]
        err = float(crop.mean())
        require(err < 2.8, f"{key}: Word outline differs from source for {label['text']!r} ({err:.2f})")
        label["svg_crop_mean_error"] = round(err, 4)
    return derived


def probe_word_label_fills(target, probe, records):
    """Keep outlines and artwork; remove just the foreground text nodes for a physical ink proof."""
    targets = {
        "word/media/colour-" + key + ".svg": row
        for key, row in records.items()
        if row["docx_outlined_labels"]
    }
    with ZipFile(target) as source, ZipFile(probe, "w") as output:
        for entry in source.infolist():
            data = source.read(entry)
            if entry.filename in targets:
                root = ET.fromstring(data)
                marked = root.xpath("//*[@data-docx-text-fill]")
                require(
                    len(marked) == len(targets[entry.filename]["docx_outlined_labels"]),
                    f"{entry.filename}: ink-proof labels missing",
                )
                for text in marked:
                    text.getparent().remove(text)
                data = ET.tostring(root)
            output.writestr(copy.copy(entry), data)


def verify_word_text(key, page, without_fill, box, master, labels):
    """Check every native glyph and the visible dark foreground at each formerly stroked label."""
    expected = Counter(
        normalized_text("".join("".join(e.itertext()) for e in svg_texts(ET.parse(str(master)))))
    )
    chars = []
    raw = page.get_text("rawdict", flags=TEXT_FLAGS)
    for block in raw["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for char in span["chars"]:
                    r = fitz.Rect(char["bbox"])
                    centre = (r.tl + r.br) / 2
                    if box.contains(centre):
                        chars.append((char["c"], centre, span["color"]))
    actual = Counter(normalized_text("".join(ch for ch, _, _ in chars)))
    require(actual == expected, f"{key}: native Word figure glyphs differ from master")
    for label in labels:
        left, top, right, bottom = label["box_fraction"]
        rect = fitz.Rect(
            box.x0 + left * box.width,
            box.y0 + top * box.height,
            box.x0 + right * box.width,
            box.y0 + bottom * box.height,
        )
        nearby = rect + (-4, -4, 4, 4)
        fill = int(label["fill"][1:], 16)
        selected = normalized_text(
            "".join(ch for ch, pt, col in chars if col == fill and nearby.contains(pt))
        )
        require(
            normalized_text(label["text"]) in selected,
            f"{key}: missing native Word label {label['text']!r}",
        )
        matrix = fitz.Matrix(5, 5)
        ink = np.asarray(pixels(page, matrix, rect), dtype=np.int16)
        ground = np.asarray(pixels(without_fill, matrix, rect), dtype=np.int16)
        colour = np.array([(fill >> 16) & 255, (fill >> 8) & 255, fill & 255], dtype=np.int16)
        changed = np.max(np.abs(ink - ground), axis=2) > 32
        foreground = int((changed & (np.max(np.abs(ink - colour), axis=2) <= 30)).sum())
        require(
            foreground > max(12, 0.025 * changed.size),
            f"{key}: Word label {label['text']!r} lacks visible foreground",
        )
        label["word_selectable"] = True
        label["word_fill_pixels_at_360_dpi"] = foreground
    return expected.total()


def _probe_docx(target, probe, *, keep_original_png=False):
    # Omitting SVG selects the same fallback that an older Word reader would use.
    # A separate copy with a tiny marker identifies the native picture frames.
    image = Image.new("RGB", (8, 8), "white")
    image.putpixel((4, 4), (12, 34, 56))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    with ZipFile(target) as source, ZipFile(probe, "w") as output:
        for entry in source.infolist():
            if entry.filename == DOCUMENT:
                xml = ET.fromstring(source.read(entry))
                for ext in xml.xpath("//a:ext[asvg:svgBlip]", namespaces=NS):
                    ext.getparent().remove(ext)
                data = serialize(xml)
            elif (
                not keep_original_png
                and entry.filename.startswith("word/media/")
                and entry.filename.endswith(".png")
            ):
                data = buffer.getvalue()
            else:
                data = source.read(entry)
            output.writestr(copy.copy(entry), data)


def compare_word_chart(page, reference, box, key, max_region_error):
    actual = pixels(page, fitz.Matrix(2, 2), box)
    with Image.open(reference) as original:
        aspect = (original.width / original.height) / (box.width / box.height)
        require(0.995 < aspect < 1.005, f"{key}: Word picture has a different aspect ratio")
        expected = original.resize(actual.size, Image.Resampling.LANCZOS)
    aa = np.asarray(actual.filter(ImageFilter.GaussianBlur(0.9)), dtype=np.int16)
    bb = np.asarray(expected.filter(ImageFilter.GaussianBlur(0.9)), dtype=np.int16)
    difference = np.abs(aa - bb).mean(axis=2)
    mean = float(difference.mean())
    largest = max(
        float(tile.mean())
        for row in np.array_split(difference, 5)
        for tile in np.array_split(row, 5, axis=1)
    )
    require(
        mean < 7 and largest < max_region_error,
        f"{key}: printed Word figure differs from its standalone chart",
    )
    return {
        "page": page.number + 1,
        "aspect_ratio_factor": round(aspect, 6),
        "mean_rgb_error_255": round(mean, 3),
        "largest_region_mean_rgb_error_255": round(largest, 3),
    }


def check_png_fallback_page(page, reference, placement, key):
    images = page.get_image_info()
    require(len(images) == 1, f"{key}: expected a single fallback image")
    box = fitz.Rect(images[0]["bbox"])
    require(
        max(abs(a - b) for a, b in zip(box, placement)) < 0.05,
        f"{key}: PNG and native Word frames differ",
    )
    return compare_word_chart(page, reference, box, key, 15)


def word_layout(source, target, render, records):
    binary = shutil.which("soffice") or shutil.which("libreoffice")
    require(binary is not None, "LibreOffice Writer is required for the physical page proof")
    with TemporaryDirectory(dir=target.parent, prefix=".writer-proof-") as temp:
        root = Path(temp).resolve()
        probe = root / "Placement-proof.docx"
        _probe_docx(target, probe)
        fallback = root / "Full-resolution-PNG-proof.docx"
        _probe_docx(target, fallback, keep_original_png=True)
        ink_probe = root / "Label-ink-proof.docx"
        probe_word_label_fills(target, ink_probe, records)
        env = dict(os.environ, TMPDIR=str(root), XDG_CACHE_HOME=str(root / "cache"))
        command = [
            binary,
            "-env:UserInstallation=" + (root / "profile").as_uri(),
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(root),
            str(source.resolve()),
            str(probe),
            str(target.resolve()),
            str(ink_probe),
            str(fallback),
        ]
        subprocess.run(
            command, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=480
        )
        with fitz.open(root / (source.stem + ".pdf")) as old, fitz.open(
            root / (target.stem + ".pdf")
        ) as new, fitz.open(probe.with_suffix(".pdf")) as layout, fitz.open(
            ink_probe.with_suffix(".pdf")
        ) as no_ink, fitz.open(
            fallback.with_suffix(".pdf")
        ) as png_only:
            require(
                len(old) == len(new) == len(layout) == len(no_ink) == len(png_only) == 193,
                "Word pagination changed",
            )
            changes = []
            glyphs = 0
            for i, (old_page, page, probe_page) in enumerate(zip(old, new, layout)):
                require(
                    old_page.get_text() == probe_page.get_text() == png_only[i].get_text(),
                    f"Word body text moved on page {i+1}",
                )
                if i not in INDEX:
                    require(old_page.get_text() == page.get_text(), f"Word body changed on page {i+1}")
                    continue
                key = INDEX[i]
                images = probe_page.get_image_info()
                require(len(images) == 1, f"{key}: expected one inline Word picture")
                box = fitz.Rect(images[0]["bbox"])
                require(
                    page.rect.contains(box)
                    and all(
                        (box & fitz.Rect(block[:4])).is_empty for block in probe_page.get_text("blocks")
                    ),
                    f"{key}: picture overlaps Word text or margin",
                )

                reference = render / "PNG" / (key + ".png")
                records[key]["actual_word_png_fallback"] = check_png_fallback_page(
                    png_only[i], reference, box, key
                )
                # Native Word reshapes the editable text. Its local colour error can be higher at letter edges.
                records[key]["actual_word_native_144dpi"] = compare_word_chart(
                    page, reference, box, key, 27
                )

                def body_tokens(pg):
                    return [
                        w[4]
                        for w in pg.get_text("words")
                        if not box.contains(fitz.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2))
                    ]

                require(
                    body_tokens(page) == body_tokens(old_page),
                    f"{key}: text outside the Word image differs",
                )
                glyphs += verify_word_text(
                    key,
                    page,
                    no_ink[i],
                    box,
                    render / "SVG" / (key + ".svg"),
                    records[key]["docx_outlined_labels"],
                )
                with fitz.open(render / "plates" / (key + ".pdf")) as plate:
                    actual = pixels(page, fitz.Matrix(0.9, 0.9), box).resize(
                        (180, 180), Image.Resampling.LANCZOS
                    )
                    expected = pixels(plate[0], fitz.Matrix(0.7, 0.7)).resize(
                        actual.size, Image.Resampling.LANCZOS
                    )
                aa = np.asarray(actual.filter(ImageFilter.GaussianBlur(0.9)), dtype=np.int16)
                bb = np.asarray(expected.filter(ImageFilter.GaussianBlur(0.9)), dtype=np.int16)
                mean = float(np.abs(aa - bb).mean())
                signal = float(np.mean(255 - bb))
                require(
                    mean / max(signal, 1) < 0.32,
                    f"{key}: rendered Word artwork differs ({mean:.3f}/{signal:.3f})",
                )
                changes.append(mean)
            return {
                "writer_layout_checked": True,
                "writer_pages": len(new),
                "writer_pages_with_identical_body": len(new),
                "writer_figures_without_overlap": len(IDS),
                "writer_png_fallback_pages_compared": len(IDS),
                "writer_native_pages_compared_at_144dpi": len(IDS),
                "writer_selectable_figure_glyphs": glyphs,
                "writer_outline_labels_with_visible_fill": sum(
                    len(v["docx_outlined_labels"]) for v in records.values()
                ),
                "maximum_figure_mean_channel_error": round(max(changes), 3),
            }


def build_docx(source, target, render, records):
    with ZipFile(source) as old:
        doc = ET.fromstring(old.read(DOCUMENT))
        rels = ET.fromstring(old.read(RELATIONSHIPS))
        original_rels = {r.get("Id"): r for r in rels}
        drawings = doc.xpath("//w:drawing", namespaces=NS)
        require(len(drawings) == len(IDS), "DOCX must contain 48 original figures")
        media = {}
        svg_parts = {}
        content_types = ET.fromstring(old.read(CONTENT_TYPES))
        ct_ns = ET.QName(content_types.tag).namespace
        if not any(n.get("Extension") == "svg" for n in content_types):
            ET.SubElement(
                content_types, "{" + ct_ns + "}Default", Extension="svg", ContentType="image/svg+xml"
            )
        rel_ns = ET.QName(rels.tag).namespace
        next_rid = max(int(x[3:]) for x in original_rels if re.fullmatch(r"rId[0-9]+", x)) + 1
        for key, drawing in zip(IDS, drawings):
            image_name = one(drawing, ".//pic:cNvPr")
            require(Path(image_name.get("name")).stem == key, f"{key}: unexpected Word figure identity")
            image_name.set("name", key + ".png")
            rid = one(drawing, ".//a:blip").get(EMBED)
            rel = original_rels[rid]
            require(rel.get("Type").endswith("/image"), f"{key}: missing Word image relationship")
            previous_media = "word/" + rel.get("Target")
            filename = f"media/colour-{key}.png"
            require(previous_media not in media, f"{key}: duplicated original media")
            media[previous_media] = (key, "word/" + filename)
            rel.set("Target", filename)
            svg_name = f"media/colour-{key}.svg"
            svg_id = f"rId{next_rid}"
            next_rid += 1
            ET.SubElement(
                rels, "{" + rel_ns + "}Relationship", Id=svg_id, Type=rel.get("Type"), Target=svg_name
            )
            svg_parts["word/" + svg_name] = key
            blip = one(drawing, ".//a:blip")
            ext_list = blip.find("a:extLst", namespaces=NS)
            if ext_list is None:
                ext_list = ET.SubElement(blip, "{" + NS["a"] + "}extLst")
            ext = ET.SubElement(ext_list, "{" + NS["a"] + "}ext", uri=SVG_EXT)
            svg_blip = ET.SubElement(ext, "{" + ASVG + "}svgBlip", nsmap={"asvg": ASVG})
            svg_blip.set(EMBED, svg_id)
            w, h = records[key]["png_size"]
            # The fixed template's text area is 487.6 pt wide, with the first-line
            # indent used by inline pictures. Reserve space for this and the page break.
            scale = min(473.38 / w, 535.0 / h)
            extent = (round(w * scale * 12700), round(h * scale * 12700))
            for node in [one(drawing, ".//wp:extent"), one(drawing, ".//pic:spPr/a:xfrm/a:ext")]:
                for coord, length in zip(("cx", "cy"), extent):
                    node.set(coord, str(length))
            records[key]["docx_extent_emu"] = list(extent)
        old_media = {n for n in old.namelist() if n.startswith("word/media/")}
        require(set(media) == old_media, "Unexpected orphan or reused original Word media")
        changed = {
            DOCUMENT: serialize(doc),
            RELATIONSHIPS: serialize(rels),
            CONTENT_TYPES: serialize(content_types),
        }
        with ZipFile(target, "w") as new, TemporaryDirectory(
            dir=target.parent, prefix=".word-svg-"
        ) as work:
            new.comment = old.comment
            for original in old.infolist():
                info = copy.copy(original)
                if original.filename in media:
                    key, info.filename = media[original.filename]
                    data = (render / "PNG" / (key + ".png")).read_bytes()
                else:
                    data = changed[info.filename] if info.filename in changed else old.read(original)
                new.writestr(info, data)
            for name, key in svg_parts.items():
                info = ZipInfo(name, date_time=old.getinfo(DOCUMENT).date_time)
                new.writestr(
                    info,
                    word_svg(render / "SVG" / (key + ".svg"), key, records[key], Path(work)),
                    compress_type=ZIP_DEFLATED,
                )
    with ZipFile(source) as old, ZipFile(target) as new:
        require(new.testzip() is None, "Damaged DOCX ZIP")
        new_names = set(new.namelist())
        expected = (
            (set(old.namelist()) - set(media))
            | {newname for _, newname in media.values()}
            | set(svg_parts)
        )
        require(new_names == expected, "DOCX package contains missing parts or old images")
        for name in set(old.namelist()) - set(media) - set(changed):
            require(old.read(name) == new.read(name), f"Unexpected Word part change: {name}")
        new_xml = new.read(DOCUMENT)
        require(
            canonical_doc_without_figures(old.read(DOCUMENT)) == canonical_doc_without_figures(new_xml),
            "Word text, paragraph/table structure, styles or manual page breaks changed",
        )
        body = ET.fromstring(new_xml)
        final_rels = {r.get("Id"): r for r in ET.fromstring(new.read(RELATIONSHIPS))}
        require(
            ET.tostring(ET.fromstring(new.read(RELATIONSHIPS)), method="c14n")
            == ET.tostring(rels, method="c14n"),
            "Word relationships changed after writing",
        )
        for key, drawing in zip(IDS, body.xpath("//w:drawing", namespaces=NS)):
            svg_id = one(drawing, ".//a:blip/a:extLst/a:ext/asvg:svgBlip").get(EMBED)
            svg_name = final_rels[svg_id].get("Target")
            require(
                svg_name == f"media/colour-{key}.svg"
                and hashlib.sha256(new.read("word/" + svg_name)).hexdigest()
                == records[key]["docx_svg_sha256"],
                f"{key}: native SVG not embedded correctly",
            )
            ref = one(drawing, ".//a:blip").get(EMBED)
            actual_name = final_rels[ref].get("Target")
            require(actual_name == f"media/colour-{key}.png", f"{key}: wrong final Word image mapping")
            require(
                hashlib.sha256(new.read("word/" + actual_name)).hexdigest()
                == records[key]["png_sha256"],
                f"{key}: embedded PNG checksum mismatch",
            )
            for node in [one(drawing, ".//wp:extent"), one(drawing, ".//pic:spPr/a:xfrm/a:ext")]:
                require(
                    [int(node.get(k)) for k in ("cx", "cy")] == records[key]["docx_extent_emu"],
                    f"{key}: final Word image bounds mismatch",
                )
        return {
            "unchanged_paragraphs": len(body.xpath("//w:p", namespaces=NS)),
            "unchanged_tables": len(body.xpath("//w:tbl", namespaces=NS)),
            "manual_page_breaks": len(body.xpath('//w:br[@w:type="page"]', namespaces=NS)),
            "matching_embedded_pngs": len(media),
            "matching_native_svgs": len(svg_parts),
            "old_media_parts_remaining": 0,
            **word_layout(source, target, render, records),
        }


def build_models(render: Path, previous: Path, dest: Path) -> dict:
    """Build and verify both colour books before replacing published local files."""
    render, previous, dest = map(Path, (render, previous, dest))
    digests = json.loads(MANIFEST.read_text())["sha256"]
    for ext in ("docx", "pdf"):
        name = f"{OLD_NAME}.{ext}"
        require(digest(previous / name) == digests[name], f"Original v3 checksum mismatch: {name}")
    records = plates(render)
    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest, prefix=".models-") as tmp:
        stage = Path(tmp)
        pdf_name = NEW_NAME + ".pdf"
        docx_name = NEW_NAME + ".docx"
        pdf = build_pdf(previous / (OLD_NAME + ".pdf"), stage / pdf_name, render, records)
        docx = build_docx(previous / (OLD_NAME + ".docx"), stage / docx_name, render, records)
        for key in IDS:
            require(
                digest(render / "plates" / (key + ".pdf")) == records[key]["pdf_sha256"]
                and digest(render / "PNG" / (key + ".png")) == records[key]["png_sha256"]
                and digest(render / "SVG" / (key + ".svg")) == records[key]["svg_sha256"],
                f"{key}: inputs changed during build",
            )
        hashes = {name: digest(stage / name) for name in (pdf_name, docx_name)}
        for name in (pdf_name, docx_name):
            os.replace(stage / name, dest / name)
    base_hashes = {f"{OLD_NAME}.{ext}": digests[f"{OLD_NAME}.{ext}"] for ext in ("pdf", "docx")}
    return {"pdf": pdf, "docx": docx, "source_sha256": base_hashes, "sha256": hashes, "figures": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("render", type=Path)
    parser.add_argument("previous", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    print(json.dumps(build_models(args.render, args.previous, args.dest), ensure_ascii=False, indent=2))
