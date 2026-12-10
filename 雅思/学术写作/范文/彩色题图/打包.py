"""Build the chart edition and validate the contents of a downloaded release."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path

import fitz
import numpy as np
from PIL import Image

from 制图 import HERE, IDS, MAP, STAT, load, sha

PREVIOUS = "ielts-writing-21-10-criterion-review-v3"
TAG = "ielts-writing-21-10-colour-charts-v1"
ATLAS = "IELTS-Writing-Colour-Charts-48.pdf"
COMPARISON = "IELTS-Writing-Colour-Charts-Comparison.pdf"
MODELS = "IELTS-Writing-Models-Colour.pdf"
WORD = "IELTS-Writing-Models-Colour.docx"
BUNDLE = "IELTS-Writing-Colour-Charts.zip"
DOCUMENTS = [ATLAS, COMPARISON, MODELS, WORD]
RECEIPT = "verification.json"
INDEX = "题图索引.csv"
DESIGN = HERE / "定稿.json"
PREVIEWS = HERE / "验收参考图.zip"
PREVIOUS_CHECKS = HERE.parent / "逐项批改" / "发布核验.json"


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_output(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ids_in(path, extension):
    return {p.stem for p in path.glob("*" + extension)}


def check_set(render):
    for folder, ext in [("SVG", ".svg"), ("PNG", ".png"), ("plates", ".pdf"), ("proof", ".json")]:
        if ids_in(render / folder, ext) != set(IDS):
            raise ValueError(
                ("Missing or unexpected plate", folder, ids_in(render / folder, ext) ^ set(IDS))
            )
    stat = ids_in(STAT, ".svg")
    maps = ids_in(MAP, ".svg")
    if stat & maps or (stat | maps) != set(IDS) or (len(stat), len(maps)) != (29, 19):
        raise ValueError("Expected 29 statistical drawings and 19 registered maps / processes")


def thumbnail(path):
    with Image.open(path) as im:
        result = im.convert("RGB")
        result.thumbnail((360, 360), Image.Resampling.LANCZOS)
        return result


def member_zip(archive, name, data, stored=False):
    entry = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
    entry.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    entry.external_attr = 0o100644 << 16
    archive.writestr(entry, data, compresslevel=6)


def inspect_plate(render, key):
    src, record = load(key)
    native = (STAT / (key + ".svg")).is_file()
    proof = json.loads((render / "proof" / (key + ".json")).read_text())
    artwork = (STAT if native else MAP) / (key + ".svg")
    svg, png, plate = (
        render / folder / (key + ext)
        for folder, ext in [("SVG", ".svg"), ("PNG", ".png"), ("plates", ".pdf")]
    )
    for path, field in [
        (src, "source_sha256"),
        (artwork, "artwork_sha256"),
        (HERE / "核对" / (key + ".json"), "record_sha256"),
        (svg, "exported_svg_sha256"),
        (png, "png_sha256"),
        (plate, "plate_sha256"),
    ]:
        if file_sha(path) != proof[field]:
            raise ValueError((key, "Changed since rendering", field))
    if native and file_sha(artwork) != file_sha(svg):
        raise ValueError((key, "The statistical SVG must remain natively editable"))
    if max(proof["png_size"]) != 2560:
        raise ValueError((key, "Expected 2560-pixel long edge"))
    with fitz.open(plate) as book, Image.open(png) as bitmap:
        if len(book) != 1 or list(bitmap.size) != proof["png_size"]:
            raise ValueError((key, "Unexpected physical dimensions"))
        pg = book[0]
        if native:
            proof["raster_objects_in_statistical_pdf"] = sum(
                book.xref_get_key(n, "Subtype") == ("name", "/Image")
                for n in range(1, book.xref_length())
            )
        if native and (
            not pg.get_text().strip()
            or not pg.get_drawings()
            or proof["raster_objects_in_statistical_pdf"]
        ):
            raise ValueError((key, "Missing vector text or marks in plate PDF"))
        sc = 480 / max(pg.rect.width, pg.rect.height)
        pm = pg.get_pixmap(matrix=fitz.Matrix(sc, sc), alpha=False)
        actual = np.asarray(Image.frombytes("RGB", (pm.width, pm.height), pm.samples), dtype=np.float32)
        expected = np.asarray(
            bitmap.convert("RGB").resize((pm.width, pm.height), Image.Resampling.LANCZOS),
            dtype=np.float32,
        )
        delta = np.abs(actual - expected).mean(axis=2)
        proof["pdf_png_mean_difference_of_255"] = round(float(delta.mean()), 3)
        proof["pdf_png_difference_over_55_fraction"] = round(float((delta > 55).mean()), 4)
        if delta.mean() > 12 or (delta > 55).mean() > 0.10:
            raise ValueError((key, "PDF and PNG disagree", delta.mean(), (delta > 55).mean()))
    return proof


def freeze(render):
    check_set(render)
    records = {}
    with zipfile.ZipFile(PREVIEWS, "w") as out:
        for key in IDS:
            proof = inspect_plate(render, key)
            records[key] = {
                f: proof[f]
                for f in (
                    "source_sha256",
                    "artwork_sha256",
                    "record_sha256",
                    "exported_svg_sha256",
                    "png_size",
                )
            }
            preview = io.BytesIO()
            thumbnail(render / "PNG" / (key + ".png")).save(preview, format="PNG")
            member_zip(out, key + ".png", preview.getvalue(), stored=True)
    json_output(
        DESIGN, {"source_edition": PREVIOUS, "charts": records, "previews_sha256": file_sha(PREVIEWS)}
    )


def verify_artwork(render):
    check_set(render)
    design = json.loads(DESIGN.read_text())
    if set(design["charts"]) != set(IDS) or file_sha(PREVIEWS) != design["previews_sha256"]:
        raise ValueError("Reference set changed")
    checked = {}
    marked = {}
    for review_file in sorted((HERE / "交叉复核").glob("*.json")):
        reviewed = json.loads(review_file.read_text())
        for item in reviewed["charts"]:
            key = item["id"]
            if key in marked or item["source_sha256"] != design["charts"][key]["source_sha256"]:
                raise ValueError((key, "Independent source review differs"))
            marked[key] = (
                item.get("artwork_sha256") or item.get("checked_svg_sha256") or item["svg_sha256"]
            )
    if marked != {key: item["artwork_sha256"] for key, item in design["charts"].items()}:
        raise ValueError("One or more charts differ from their independent final review")
    with zipfile.ZipFile(PREVIEWS) as ref:
        if sorted(ref.namelist()) != sorted(k + ".png" for k in IDS):
            raise ValueError("Missing design reference")
        for key in IDS:
            proof = inspect_plate(render, key)
            if any(proof[f] != v for f, v in design["charts"][key].items()):
                raise ValueError((key, "Does not match the reviewed artwork"))
            exported = np.asarray(thumbnail(render / "PNG" / (key + ".png")), dtype=np.float32)
            with Image.open(io.BytesIO(ref.read(key + ".png"))) as original:
                reference = np.asarray(original, dtype=np.float32)
            if exported.shape != reference.shape:
                raise ValueError((key, "Changed dimensions"))
            delta = np.abs(exported - reference).mean(axis=2)
            if delta.mean() > 3.5 or (delta > 40).mean() > 0.016:
                raise ValueError((key, "Visual reproduction drift", delta.mean(), (delta > 40).mean()))
            proof["proof_reference_mean_difference_of_255"] = round(float(delta.mean()), 4)
            checked[key] = proof
    return checked


def index(previous):
    previous_pdf = previous / "IELTS-Writing-Models-21-10.pdf"
    with fitz.open(previous_pdf) as book:
        entries = [
            s.split("\u3000", 1)[-1] for level, s, n in book.get_toc() if level == 2 and "Task 1" in s
        ]
    if len(entries) != len(IDS):
        raise ValueError("Student book has unexpected navigation")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["册", "Test", "题名", "题型", "PNG", "SVG"])
    for key, title in zip(IDS, entries):
        book, test = key.split("-")
        writer.writerow(
            [book, test, title, load(key)[1]["type"], f"PNG/{book}/{key}.png", f"SVG/{book}/{key}.svg"]
        )
    return stream.getvalue().encode("utf-8-sig")


def build(render, previous, dest):
    from 图册 import build_atlases
    from 范文换图 import build_models

    dest.mkdir(parents=True, exist_ok=True)
    checked = verify_artwork(render)
    old = json.loads(PREVIOUS_CHECKS.read_text())["sha256"]
    inputs = {
        "IELTS-Writing-Models-21-10" + s: file_sha(previous / ("IELTS-Writing-Models-21-10" + s))
        for s in [".pdf", ".docx"]
    }
    if any(old[k] != v for k, v in inputs.items()):
        raise ValueError("Original course files do not match v3")
    atlas_results = build_atlases(render, previous, dest)
    model_results = build_models(render, previous, dest)
    bundle = dest / BUNDLE
    members = {}
    with zipfile.ZipFile(bundle, "w", allowZip64=True) as out:

        def add(name, data, stored=False):
            members[name] = sha(data)
            member_zip(out, name, data, stored)

        for name in DOCUMENTS:
            add(name, (dest / name).read_bytes(), True)
        add(INDEX, index(previous))
        for key in IDS:
            book = key.split("-")[0]
            for kind in ("SVG", "PNG"):
                name = key + "." + kind.lower()
                add(f"{kind}/{book}/{name}", (render / kind / name).read_bytes(), kind == "PNG")
    receipt = {
        "release": TAG,
        "source_edition": PREVIOUS,
        "source_docs_sha256": inputs,
        "reviewed_artwork_manifest_sha256": file_sha(DESIGN),
        "charts": len(checked),
        "statistical": 29,
        "maps": 10,
        "processes": 9,
        "png_long_edge_pixels": 2560,
        "qa": {"atlas": atlas_results, "student_book": model_results},
        "plates": checked,
        "zip_members_sha256": members,
        "assets_sha256": {**{k: members[k] for k in DOCUMENTS}, BUNDLE: file_sha(bundle)},
    }
    json_output(dest / RECEIPT, receipt)
    verify_release(dest)


def verify_release(dest):
    receipt = json.loads((dest / RECEIPT).read_text())
    assets = receipt["assets_sha256"]
    expected = set(DOCUMENTS) | {BUNDLE}
    if (
        set(assets) != expected
        or receipt["reviewed_artwork_manifest_sha256"] != file_sha(DESIGN)
        or receipt["release"] != TAG
        or set(receipt["plates"]) != set(IDS)
    ):
        raise ValueError("Release manifest differs from the reviewed edition")
    design = json.loads(DESIGN.read_text())["charts"]
    for key, expected_chart in design.items():
        if any(receipt["plates"][key][k] != v for k, v in expected_chart.items()):
            raise ValueError((key, "Wrong published edition"))
    for name, checksum in assets.items():
        if file_sha(dest / name) != checksum:
            raise ValueError(("Published asset differs", name))
    chart_names = {
        f'{kind}/{key.split("-")[0]}/{key}.{kind.lower()}' for key in IDS for kind in ("PNG", "SVG")
    }
    expected_members = chart_names | set(DOCUMENTS) | {INDEX}
    if set(receipt["zip_members_sha256"]) != expected_members:
        raise ValueError("Incomplete archive manifest")
    with zipfile.ZipFile(dest / BUNDLE) as arc:
        if sorted(arc.namelist()) != sorted(expected_members):
            raise ValueError("Wrong archived files")
        for name in arc.namelist():
            with arc.open(name) as inp:
                code = hashlib.file_digest(inp, "sha256").hexdigest()
            if code != receipt["zip_members_sha256"][name] or (
                name in DOCUMENTS and code != assets[name]
            ):
                raise ValueError(("Archived file differs", name))
    print("Verified 48 standalone PNGs, 48 SVGs, the index and four documents.", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    actions = cli.add_subparsers(required=True, dest="command")
    record = actions.add_parser("record")
    record.add_argument("render", type=Path)
    pack = actions.add_parser("build")
    for name in ("render", "previous", "dest"):
        pack.add_argument(name, type=Path)
    check = actions.add_parser("verify")
    check.add_argument("dest", type=Path)
    args = cli.parse_args()
    if args.command == "record":
        freeze(args.render)
    elif args.command == "build":
        build(args.render, args.previous, args.dest)
    else:
        verify_release(args.dest)
