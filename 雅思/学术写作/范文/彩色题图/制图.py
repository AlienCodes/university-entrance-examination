"""Build standalone statistical plates and registered scientific diagrams."""

import argparse
import base64
import hashlib
import html
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "双语修订" / "题图"
NS = "{http://www.w3.org/2000/svg}"
ET.register_namespace("", NS[1:-1])
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
IDS = [f"{b}-{t}" for b in range(21, 9, -1) for t in (range(5, 9) if b == 12 else range(1, 5))]
STAT = HERE / "统计图"
MAP = HERE / "示意图"
N = lambda s: NS + s


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(id):
    record = json.loads((HERE / "核对" / f"{id}.json").read_text())
    (source,) = SOURCE.glob(id + ".*")
    if sha(source.read_bytes()) != record["source_sha256"]:
        raise ValueError(("original", id))
    if record["id"] != id or not record["labels"] or not record["checks"]:
        raise ValueError(("registration", id))
    return source, record


def inner(group):
    if group is None:
        return ""
    return "".join(ET.tostring(c, encoding="unicode") for c in group)


def registered(id, neutral=False):
    source, rec = load(id)
    scene = ET.parse(MAP / f"{id}.svg").getroot()
    box = scene.get("viewBox")
    x, y, w, h = map(float, box.split())
    with Image.open(source) as im:
        sw, sh = im.size
    if min(x, y) < 0 or x + w > sw + 0.001 or y + h > sh + 0.001:
        raise ValueError(("crop", id, box, sw, sh))
    paper = scene.find(".//*[@id='paper']")
    if paper is None or len(paper) == 0:
        raise ValueError(("no map colours", id))
    inks = scene.find(".//*[@id='inks']")
    masks = scene.find(".//*[@id='knockouts']")
    labels = scene.find(".//*[@id='labels']")
    if (masks is None) != (labels is None):
        raise ValueError(("unpaired text", id))
    gain = 1.0 if neutral else rec.get("ink_gain", 1)
    a, b, c = [-gain * k for k in (0.2126, 0.7152, 0.0722)]
    matrix = f"0 0 0 0 1   0 0 0 0 1   0 0 0 0 1   {a} {b} {c} 0 {gain}"
    data = base64.b64encode(source.read_bytes()).decode()
    mime = "png" if source.suffix.lower() == ".png" else "jpeg"
    field = f'x="0" y="0" width="{sw}" height="{sh}"'
    maskattr = ' mask="url(#type-window)"' if masks is not None and not neutral else ""
    clear = (
        f'<mask id="type-window" maskUnits="userSpaceOnUse" {field}><rect {field} fill="white"/>{inner(masks)}</mask>'
        if maskattr
        else ""
    )
    colour = "#000000" if neutral else "#192f39"
    cap = html.escape(" · ".join(rec["labels"]))
    return (
        f'<svg xmlns="{NS[1:-1]}" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{box}" width="{w:g}" height="{h:g}" role="img"><title>{html.escape(id)} | {html.escape(rec["labels"][0])}</title><desc>{cap}</desc><defs>'
        + ("" if neutral else inner(scene.find(N("defs"))))
        + clear
        + f'<filter id="density" filterUnits="userSpaceOnUse" {field} color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="{matrix}"/></filter>'
        f'<mask id="registered-ink" style="mask-type:alpha" maskUnits="userSpaceOnUse" {field}><g{maskattr}><image x="0" y="0" width="{sw}" height="{sh}" preserveAspectRatio="none" filter="url(#density)" xlink:href="data:image/{mime};base64,{data}"/></g></mask></defs>'
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="white"/>'
        + ("" if neutral else inner(paper))
        + f'<g mask="url(#registered-ink)"><rect {field} fill="{colour}"/>'
        + ("" if neutral else inner(inks))
        + "</g>"
        + ("" if neutral else inner(labels))
        + "</svg>"
    )


def show(page, svg, w, h):
    svg = svg[svg.index("<svg") :]
    page.set_viewport_size({"width": int(w), "height": int(h)})
    page.set_content(
        f'<html><head><meta charset="UTF-8"><style>@page{{size:{w}px {h}px;margin:0}}html,body{{margin:0;padding:0;background:white}}body>svg{{width:{w}px;height:{h}px;display:block}}</style></head><body>'
        + svg
        + "</body></html>",
        wait_until="load",
    )
    page.evaluate("document.fonts.ready")


def raster_proof(page, id):
    svg = registered(id, True)
    view = ET.fromstring(svg).get("viewBox")
    x, y, w, h = map(float, view.split())
    if any(abs(a - round(a)) > 1e-5 for a in (x, y, w, h)):
        raise ValueError(("Use integral source crop for registration proof", id, view))
    x, y, w, h = map(round, (x, y, w, h))
    show(page, svg, w, h)
    restored = np.asarray(
        Image.open(io.BytesIO(page.screenshot(animations="disabled"))).convert("RGB"), dtype=np.float32
    ).mean(axis=2)
    with Image.open(load(id)[0]) as im:
        source = np.asarray(im.convert("RGB").crop((x, y, x + w, y + h)), dtype=np.float32)
    lum = source[..., 0] * 0.2126 + source[..., 1] * 0.7152 + source[..., 2] * 0.0722
    delta = np.abs(restored - lum)
    mean = float(delta.mean())
    large = float((delta > 12).mean())
    if mean > 1.2 or large > 0.005:
        raise ValueError(("Neutral print does not match original pixels", id, mean, large))
    return {
        "source_crop": [x, y, w, h],
        "mean_error_of_255": round(mean, 4),
        "pixels_with_error_over_12_fraction": round(large, 6),
    }


def render(ids, dest, longest):
    dest = dest.resolve()
    for n in ("SVG", "PNG", "plates", "proof"):
        (dest / n).mkdir(parents=True, exist_ok=True)
    binary = os.environ.get("CHROME_BIN") or shutil.which("chromium") or shutil.which("google-chrome")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=binary, args=["--no-sandbox", "--disable-gpu", "--force-color-profile=srgb"]
        )
        page = browser.new_page(device_scale_factor=1)
        for id in ids:
            source, record = load(id)
            art = STAT / (id + ".svg")
            if art.exists() == (MAP / (id + ".svg")).exists():
                raise ValueError(("one plate required", id))
            if art.exists():
                svg = art.read_text()
                tree = ET.fromstring(svg)
                if list(tree.iter(N("image"))) or not list(tree.iter(N("text"))):
                    raise ValueError(("Statistical plate must be native vector text and data marks", id))
                source_hash = sha(art.read_bytes())
                if record.get("svg_sha256", source_hash) != source_hash:
                    raise ValueError(("Statistical artwork no longer matches its checked copy", id))
                proof = {"native_text_objects": len(list(tree.iter(N("text"))))}
            else:
                svg = registered(id)
                tree = ET.fromstring(svg)
                proof = {"neutral_registration": raster_proof(page, id)}
            _, _, w, h = map(float, tree.attrib["viewBox"].replace(",", " ").split())
            scale = longest / max(w, h)
            rw, rh = round(w * scale), round(h * scale)
            (dest / "SVG" / (id + ".svg")).write_text(svg)
            show(page, svg, rw, rh)
            svgbox = page.locator("body > svg").bounding_box()
            if abs(svgbox["width"] - rw) > 1 or abs(svgbox["height"] - rh) > 1:
                raise ValueError(("SVG frame", id))
            png = dest / "PNG" / (id + ".png")
            page.screenshot(path=str(png), animations="disabled")
            with Image.open(png) as im:
                arr = np.asarray(im.convert("RGB"))
                sat = arr.max(axis=2).astype(int) - arr.min(axis=2)
                proof["colour_fraction"] = round(float((sat > 12).mean()), 4)
                if im.size != (rw, rh) or proof["colour_fraction"] < 0.009:
                    raise ValueError(("Colour/dimensions", id, im.size, proof))
            # Physical dimensions here are for the vector plate which is placed into the books.
            plate = dest / "plates" / (id + ".pdf")
            if art.exists():
                subprocess.run(
                    ["inkscape", str(dest / "SVG" / (id + ".svg")), "--export-filename=" + str(plate)],
                    check=True,
                    capture_output=True,
                    timeout=90,
                )
            else:
                show(page, svg, round(w), round(h))
                page.pdf(path=str(plate), prefer_css_page_size=True, print_background=True, tagged=False)
            proof["artwork_sha256"] = sha((art if art.exists() else MAP / (id + ".svg")).read_bytes())
            proof["record_sha256"] = sha((HERE / "核对" / (id + ".json")).read_bytes())
            proof["plate_sha256"] = sha((dest / "plates" / (id + ".pdf")).read_bytes())
            proof.update(
                source_sha256=record["source_sha256"],
                exported_svg_sha256=sha(svg.encode()),
                png_sha256=sha(png.read_bytes()),
                png_size=[rw, rh],
            )
            (dest / "proof" / (id + ".json")).write_text(
                json.dumps(proof, ensure_ascii=False, indent=2) + "\n"
            )
            print(id, "OK", flush=True)
        browser.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("ids", nargs="*")
    p.add_argument("--longest", type=int, default=2560)
    a = p.parse_args()
    render(a.ids or IDS, a.dest, a.longest)
