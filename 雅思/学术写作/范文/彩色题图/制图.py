"""Export all 48 reviewed native SVG drawings to vector PDF and 7680-pixel PNG."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import fitz
import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "双语修订" / "题图"
STAT = HERE / "统计图"
MAP = HERE / "高清示意图"
SIZE = 7680
IDS = [f"{b}-{t}" for b in range(21, 9, -1) for t in (range(5, 9) if b == 12 else range(1, 5))]
NS = "{http://www.w3.org/2000/svg}"
FORBIDDEN = {
    "image",
    "feImage",
    "filter",
    "foreignObject",
    "script",
    "iframe",
    "canvas",
    "video",
    "audio",
    "metadata",
}
MARKS = {"path", "rect", "circle", "ellipse", "polyline", "polygon", "line", "use"}
TEXT_FLAGS = fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalized(value):
    val = (
        unicodedata.normalize("NFKD", value)
        .casefold()
        .translate(str.maketrans({ch: "-" for ch in "–—−‑"}))
    )
    return "".join(x for x in val if x.isalnum() or x in "%$£€¥+°-→←")


def record_path(key):
    return (HERE / ("核对" if (STAT / (key + ".svg")).is_file() else "高清核对")) / (key + ".json")


def load(key):
    (original,) = SOURCE.glob(key + ".*")
    record = json.loads(record_path(key).read_text())
    if record["id"] != key or record["source_sha256"] != file_sha(original) or not record["checks"]:
        raise ValueError((key, "Source fingerprint or review data does not match"))
    return original, record


def native_art(key):
    stat = STAT / (key + ".svg")
    drawing = MAP / (key + ".svg")
    if stat.is_file() == drawing.is_file():
        raise ValueError((key, "Expected exactly one native drawing"))
    return stat if stat.is_file() else drawing


def validate_svg(svg):
    data = svg.read_bytes()
    if re.search(
        rb"<!ENTITY|<!DOCTYPE[^>]+(PUBLIC|SYSTEM)|@import|data:image|base64,|feGaussianBlur", data, re.I
    ):
        raise ValueError((svg.name, "External or raster content in SVG"))
    tree = ET.fromstring(data)
    tags = Counter(n.tag.rsplit("}", 1)[-1] for n in tree.iter())
    if (
        tree.tag != NS + "svg"
        or any(tags[k] for k in FORBIDDEN)
        or not tags["text"]
        or not sum(tags[k] for k in MARKS)
    ):
        raise ValueError((svg.name, "Expected pure vector graphics and real typeset text", tags))
    for node in tree.iter():
        for attr, v in node.attrib.items():
            if (attr.rsplit("}", 1)[-1] == "href" and not v.startswith("#")) or re.search(
                r"url\(\s*['\"]?(?:https?:|//|file:|data:)", v, re.I
            ):
                raise ValueError((svg.name, "External graphics dependency", attr))
    texts = [" ".join("".join(el.itertext()).split()) for el in tree.iter(NS + "text")]
    return texts, dict(tags)


def raster_objects(document):
    # A renderer may create temporary pixels for a vector shading. Inspect PDF
    # objects plus Poppler's inventory of painted images, including inline ones.
    stored = sum(
        document.xref_get_key(i, "Subtype") == ("name", "/Image")
        for i in range(1, document.xref_length())
    )
    backing = document.name
    args = ["pdfimages", "-list", str(backing) if backing else "-"]
    output = subprocess.run(
        args, input=None if backing else document.tobytes(), capture_output=True, check=True, timeout=90
    ).stdout
    painted = len(re.findall(rb"^\s*\d+\s+\d+\s+", output, re.MULTILINE))
    return max(stored, painted)


def bitmap(page, max_edge):
    scale = (max_edge - 0.0001) / max(page.rect.width, page.rect.height)
    return page.get_pixmap(
        matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False, annots=False
    )


def pdf_check(key, path, texts, record, diagram):
    with fitz.open(path) as doc:
        if len(doc) != 1 or raster_objects(doc):
            raise ValueError((key, "Raster object or wrong page count in PDF"))
        page = doc[0]
        spans = [
            sp
            for b in page.get_text("dict", flags=TEXT_FLAGS)["blocks"]
            for line in b.get("lines", [])
            for sp in line["spans"]
            if sp["text"].strip()
        ]
        if not spans or not page.get_drawings():
            raise ValueError((key, "Missing vector text or shapes in PDF"))
        guard = page.rect + (-1.5, -1.5, 1.5, 1.5)
        for span in spans:
            if not guard.contains(fitz.Rect(span["bbox"])):
                raise ValueError(
                    (key, "Text exceeds card", span["text"], span["bbox"], tuple(page.rect))
                )
        svg_text = normalized(" ".join(texts))
        readback = normalized(page.get_text())
        sorted_readback = normalized(page.get_text(sort=True))
        if diagram:
            for label in record["labels"]:
                text = normalized(label)
                if not text or text not in svg_text:
                    raise ValueError((key, "Chart label absent from SVG text", label))
        missing = []
        for phrase in texts:
            text = normalized(phrase)
            if text and text not in readback and text not in sorted_readback:
                missing.append(phrase)
        if missing:
            # Pdf text order can differ where a two-line table heading is split into spans.
            # Check its words separately only if they are printed and selectable.
            for phrase in missing:
                words = [normalized(s) for s in re.findall(r"[\w%]+", phrase)]
                if not words or any(w not in readback and w not in sorted_readback for w in words if w):
                    raise ValueError((key, "Missing selectable label or number in PDF", phrase))
        return {
            "raster_objects_in_plate_pdf": 0,
            "selectable_pdf_spans": len(spans),
            "svg_text_objects": len(texts),
            "recorded_labels": len(record["labels"]),
            "numeric_text_objects": sum(any(c.isdigit() for c in t) for t in texts),
            "font_size_range_in_points": [
                round(min(s["size"] for s in spans), 2),
                round(max(s["size"] for s in spans), 2),
            ],
        }


def export(key, dest):
    original, record = load(key)
    art = native_art(key)
    diagram = art.parent == MAP
    art_hash = file_sha(art)
    if diagram and (art_hash != record["artwork_sha256"] or len(record["checks"]) < 4):
        raise ValueError((key, "Drawing differs from the source-content review"))
    texts, tags = validate_svg(art)
    with TemporaryDirectory(dir=dest) as work:
        temp = Path(work)
        pdf = temp / "plate.pdf"
        subprocess.run(
            ["inkscape", str(art), "--export-filename=" + str(pdf)],
            check=True,
            capture_output=True,
            timeout=120,
        )
        proof = pdf_check(key, pdf, texts, record, diagram)
        png = temp / "plate.png"
        with fitz.open(pdf) as doc:
            pix = bitmap(doc[0], SIZE)
            dims = [pix.width, pix.height]
            if max(dims) != SIZE:
                raise ValueError((key, "Expected an 8K export", dims))
            colour_space = PngInfo()
            colour_space.add(b"sRGB", bytes([0]))
            pix.pil_save(png, format="PNG", pnginfo=colour_space, dpi=(96, 96))
            del pix
            small = bitmap(doc[0], 960)
            view = Image.frombytes("RGB", (small.width, small.height), small.samples)
        with Image.open(png) as image:
            if list(image.size) != dims or image.mode != "RGB" or image.info.get("srgb") != 0:
                raise ValueError((key, "Unexpected bitmap format"))
            image.thumbnail(view.size, Image.Resampling.LANCZOS)
            back = np.asarray(image.resize(view.size), dtype=np.float32)
        plate = np.asarray(view, dtype=np.float32)
        deviation = float(np.abs(back - plate).mean())
        colour = float((np.ptp(plate, axis=2) > 16).mean())
        if deviation > 8 or colour < 0.002:
            raise ValueError(
                (
                    key,
                    "Large bitmap differs from its vector master or contains too little colour",
                    deviation,
                    colour,
                )
            )
        proof.update(
            source_sha256=file_sha(original),
            artwork_sha256=art_hash,
            record_sha256=file_sha(record_path(key)),
            exported_svg_sha256=art_hash,
            png_sha256=file_sha(png),
            plate_sha256=file_sha(pdf),
            png_size=dims,
            png_colour_space="sRGB",
            png_from_native_pdf_mean_error=round(deviation, 4),
            colour_fraction=round(colour, 4),
            vector_shape_objects=sum(tags.get(k, 0) for k in MARKS),
            svg_raster_objects=0,
        )
        shutil.copyfile(art, dest / "SVG" / (key + ".svg"))
        pdf.replace(dest / "plates" / (key + ".pdf"))
        png.replace(dest / "PNG" / (key + ".png"))
        (dest / "proof" / (key + ".json")).write_text(
            json.dumps(proof, ensure_ascii=False, indent=2) + "\n"
        )
        view.save(dest / "views" / (key + ".png"))
    print(key, "OK", dims, flush=True)


def render(ids, dest):
    dest = dest.resolve()
    for name in ("SVG", "PNG", "plates", "proof", "views"):
        (dest / name).mkdir(parents=True, exist_ok=True)
    for key in ids:
        if key not in IDS:
            raise ValueError(key)
        export(key, dest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("dest", type=Path)
    cli.add_argument("ids", nargs="*")
    args = cli.parse_args()
    render(args.ids or IDS, args.dest)
