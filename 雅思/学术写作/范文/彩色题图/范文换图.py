"""Place the 48 colour plates into the verified bilingual student book."""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import fitz
from lxml import etree as ET
import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parent / "逐项批改" / "发布核验.json"
OLD_NAME = "IELTS-Writing-Models-21-10"
NEW_NAME = "IELTS-Writing-Models-Colour"
IDS = tuple(f"{b}-{t}" for b in range(21, 9, -1) for t in (range(5, 9) if b == 12 else range(1, 5)))
INDEX = {1 + 4 * i: key for i, key in enumerate(IDS)}
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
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
        record = {"pdf_sha256": digest(pdf), "png_sha256": digest(png)}
        with Image.open(png) as image:
            require(image.format == "PNG", f"{key}: invalid PNG format")
            record["png_size"] = image.size
            image.verify()
        proof = render / "proof" / (key + ".json")
        if proof.exists():
            source = json.loads(proof.read_text())
            require(source["png_sha256"] == record["png_sha256"], f"{key}: PNG differs from plate proof")
        record["vector"] = (HERE / "统计图" / (key + ".svg")).is_file()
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
        doc = page.parent
        has_image_object = any(
            doc.xref_get_key(i, "Subtype")[1] == "/Image" for i in range(1, doc.xref_length())
        )
        require(
            bool(page.get_text().strip())
            and strokes > 0
            and not has_image_object
            and not page.get_image_info(),
            f"{key}: statistical plate is not editable vector text and artwork",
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
        original_images = {old[i].get_images()[0][0] for i in INDEX}
        retained_images = {
            n for n in range(1, new.xref_length()) if new.xref_get_key(n, "Subtype")[1] == "/Image"
        }
        old_streams = {hashlib.sha256(old.xref_stream(n)).digest() for n in original_images}
        require(
            not any(hashlib.sha256(new.xref_stream(n)).digest() in old_streams for n in retained_images),
            "Old illustration data remains in the saved PDF",
        )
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
            "statistical_vector_plates": sum(r["vector"] for r in records.values()),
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


def word_layout(source, target):
    binary = shutil.which("soffice") or shutil.which("libreoffice")
    if binary is None:
        return {"writer_layout_checked": False}
    with TemporaryDirectory(dir=target.parent, prefix=".writer-proof-") as temp:
        root = Path(temp).resolve()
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
            str(target.resolve()),
        ]
        subprocess.run(command, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        with fitz.open(root / (source.stem + ".pdf")) as prior, fitz.open(
            root / (target.stem + ".pdf")
        ) as new:
            require(len(prior) == len(new) == 193, "Word rendering introduced a physical page break")
            for i, (old_page, page) in enumerate(zip(prior, new)):
                require(
                    old_page.get_text() == page.get_text(), f"Rendered Word text changed on page {i + 1}"
                )
                if i in INDEX:
                    images = page.get_image_info()
                    require(len(images) == 1, f"{INDEX[i]}: missing or extra visible Word illustration")
                    frame = fitz.Rect(images[0]["bbox"])
                    require(
                        page.rect.contains(frame)
                        and all((frame & fitz.Rect(b[:4])).is_empty for b in page.get_text("blocks")),
                        f"{INDEX[i]}: Word figure overlaps text or runs off the page",
                    )
            return {
                "writer_layout_checked": True,
                "writer_pages": len(new),
                "writer_pages_with_identical_text": len(new),
                "writer_figures_without_overlap": len(IDS),
            }


def build_docx(source, target, render, records):
    with ZipFile(source) as old:
        doc = ET.fromstring(old.read(DOCUMENT))
        rels = ET.fromstring(old.read(RELATIONSHIPS))
        original_rels = {r.get("Id"): r for r in rels}
        drawings = doc.xpath("//w:drawing", namespaces=NS)
        require(len(drawings) == len(IDS), "DOCX must contain 48 original figures")
        media = {}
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
        changed = {DOCUMENT: serialize(doc), RELATIONSHIPS: serialize(rels)}
        with ZipFile(target, "w") as new:
            new.comment = old.comment
            for original in old.infolist():
                info = copy.copy(original)
                if original.filename in media:
                    key, info.filename = media[original.filename]
                    data = (render / "PNG" / (key + ".png")).read_bytes()
                else:
                    data = changed[info.filename] if info.filename in changed else old.read(original)
                new.writestr(info, data)
    with ZipFile(source) as old, ZipFile(target) as new:
        require(new.testzip() is None, "Damaged DOCX ZIP")
        new_names = set(new.namelist())
        expected = (set(old.namelist()) - set(media)) | {newname for _, newname in media.values()}
        require(new_names == expected, "DOCX package contains missing parts or old images")
        for name in set(old.namelist()) - set(media) - {DOCUMENT, RELATIONSHIPS}:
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
            "old_media_parts_remaining": 0,
            **word_layout(source, target),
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
                and digest(render / "PNG" / (key + ".png")) == records[key]["png_sha256"],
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
