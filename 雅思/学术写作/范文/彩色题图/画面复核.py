"""Check independent browser rendering, visible text and label contrast on the actual files."""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageColor, ImageFilter
from playwright.sync_api import sync_playwright

from 制图 import IDS, SIZE, file_sha, validate_svg

TEXT_BOXES = """() => [...document.querySelectorAll("svg text")].map(element => {
    const box = element.getBoundingClientRect()
    const paint = getComputedStyle(element)
    const transform = element.getScreenCTM()
    return {
        text: element.textContent.trim().replace(/\\s+/g, " "),
        box: [box.left, box.top, box.right, box.bottom],
        fill: paint.fill, stroke: paint.stroke,
        strokeWidth: parseFloat(paint.strokeWidth) * Math.hypot(transform.a, transform.b)
    }
})"""
SCREEN_CSS = "<style>html,body{margin:0;padding:0;background:white}svg{display:block;width:100vw;height:100vh}</style>"


def luminance(rgb):
    channels = np.asarray(rgb) / 255.0
    linear = np.where(channels <= 0.04045, channels / 12.92, ((channels + 0.055) / 1.055) ** 2.4)
    return linear @ np.array([0.2126, 0.7152, 0.0722])


def contrast(a, b):
    return (np.maximum(a, b) + 0.05) / (np.minimum(a, b) + 0.05)


def capture(page):
    with Image.open(BytesIO(page.screenshot(animations="disabled"))) as image:
        return image.convert("RGB")


def blurred_rgb(image):
    return np.asarray(image.filter(ImageFilter.GaussianBlur(1.15)), dtype=np.float32)


def text_contrast(label, visible, bare, width, height):
    left, top, right, bottom = label["box"]
    if min(left, top) < -2 or right > width + 2 or bottom > height + 2:
        raise ValueError(("Clipped text", label["text"], label["box"]))
    left, top = max(int(left), 0), max(int(top), 0)
    right, bottom = min(int(right) + 1, width), min(int(bottom) + 1, height)
    ink = visible[top:bottom, left:right]
    paper = bare[top:bottom, left:right]
    changed = np.max(np.abs(ink - paper), axis=2) > 10
    if not changed.any():
        raise ValueError(("Text paints no visible pixels", label["text"]))
    fill = np.asarray(ImageColor.getrgb(label["fill"]))
    sampled = (np.max(np.abs(ink - fill), axis=2) <= 24) & changed
    if not sampled.any():
        raise ValueError(("Glyph fill cannot be sampled", label["text"]))
    fg = luminance(fill)
    ratio = float(np.median(contrast(fg, luminance(paper[sampled]))))
    # The printed edge of outlined lettering meets its halo rather than the body fill.
    # Count a halo only when the designated stroke is present in the rendered pixels.
    if label["stroke"].startswith("rgb(") and label["strokeWidth"] >= 2:
        outline = np.asarray(ImageColor.getrgb(label["stroke"]))
        halo = (np.max(np.abs(ink - outline), axis=2) <= 24) & changed
        if halo.sum() >= max(4, int(sampled.sum() * 0.06)):
            ratio = max(ratio, float(contrast(fg, luminance(outline))))
    return ratio


def check_chart(page, key, svg, png):
    strings, _ = validate_svg(svg)
    with Image.open(png) as source:
        if source.info.get("srgb") != 0 or source.mode != "RGB" or max(source.size) != SIZE:
            raise ValueError((key, "Unexpected PNG profile or dimensions"))
        size = tuple(round(extent / max(source.size) * 1600) for extent in source.size)
        portable = source.resize(size, Image.Resampling.LANCZOS)
    width, height = size
    page.set_viewport_size({"width": width, "height": height})
    page.set_content(SCREEN_CSS + svg.read_text(), wait_until="load")
    page.evaluate("document.fonts.ready")
    labels = page.evaluate(TEXT_BOXES)
    screen = capture(page)
    page.add_style_tag(content="svg text{visibility:hidden !important}")
    background = capture(page)
    if len(labels) != len(strings) or screen.size != size or background.size != size:
        raise ValueError((key, "The browser changed the chart size or label count"))
    visible = np.asarray(screen, dtype=np.int16)
    bare = np.asarray(background, dtype=np.int16)
    ratios = [text_contrast(label, visible, bare, width, height) for label in labels]
    worst = int(np.argmin(ratios))
    if ratios[worst] < 4.45:
        raise ValueError((key, "Low label contrast", labels[worst]["text"], round(ratios[worst], 2)))
    diff = np.abs(blurred_rgb(screen) - blurred_rgb(portable))
    mean = float(diff.mean())
    large = float((diff.max(axis=2) > 38).mean())
    if mean > 5 or large > 0.035:
        raise ValueError((key, "Browser and exported PNG diverge", mean, large))
    return {
        "id": key,
        "svg_sha256": file_sha(svg),
        "png_sha256": file_sha(png),
        "visible_uncropped_text_objects": len(labels),
        "screen_size": size,
        "minimum_estimated_text_contrast": round(ratios[worst], 2),
        "label_with_lowest_estimated_contrast": labels[worst]["text"],
        "browser_png_mean_error_out_of_255": round(mean, 3),
        "pixels_with_channel_error_over_38_percent": round(large * 100, 3),
    }


def check_graphics(folder, ids=IDS):
    from 打包 import asset

    chrome = os.getenv("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        raise FileNotFoundError("Install Chromium or set CHROME_BIN")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=chrome, headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        page = browser.new_page(device_scale_factor=1)
        results = []
        for key in ids:
            try:
                results.append(
                    check_chart(page, key, folder / asset(key, "svg"), folder / asset(key, "png"))
                )
            except ValueError as error:
                raise ValueError(f"{key}: {error}") from error
        version = browser.version
        browser.close()
    return {
        "engine": "Chromium " + version,
        "charts": results,
        "visible_uncropped_text_objects": sum(
            chart["visible_uncropped_text_objects"] for chart in results
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    checked = check_graphics(args.directory, args.ids or IDS)
    args.result.write_text(json.dumps(checked, ensure_ascii=False, indent=2) + "\n")
    print(
        "Verified",
        len(checked["charts"]),
        "charts and",
        checked["visible_uncropped_text_objects"],
        "visible text objects.",
    )
