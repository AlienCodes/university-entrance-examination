"""Produce a lossless 4K still of every distinct screen used in each final video."""
from hashlib import sha256
from pathlib import Path
import tempfile

import fitz
from PIL import Image
from edition import check_lesson, require
from film import paint
from ending import render_ending


def build_video_pdf(row, output, scratch):
    script, proof = check_lesson(row['id'], row)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        private = Path(temp)
        _, cards = paint(row, script, private, save=True)
        require(len(cards) == proof['parts'] + 2, row['id'] + ' missing video reading card')
        names = ['课程封面', '原题、题译及图表' if row['task'] == 1 else '英文原题与中文题译']
        names.extend('精读第' + str(c['sentence']) + '句' for c in cards[2:])
        if row['task'] == 2:
            render_ending(row, private/'stills'/f'{len(cards):03}.png')
            names.append('片尾照片')
        pngs = sorted((private/'stills').glob('*.png'))
        require(len(pngs) == len(names), row['id'] + ' inconsistent visual count')
        doc = fitz.open()
        digests = []
        for i, png in enumerate(pngs):
            require(png.stem == f'{i:03}', row['id'] + ' still sequence')
            with Image.open(png) as im:
                require(im.size == (3840, 2160), (row['id'], i, im.size))
                digests.append(sha256(im.convert('RGB').tobytes()).digest())
            page = doc.new_page(width=960, height=540)
            page.insert_image(page.rect, filename=str(png))
        doc.set_metadata({'title': row['title'] + ' · 视频同款精读', 'subject': row['id']})
        doc.set_toc([[1, label, i] for i, label in enumerate(names, 1)])
        doc.save(output, deflate=True, garbage=3)
        doc.close()
    with fitz.open(output) as saved:
        require(len(saved) == len(digests), row['id'] + ' lost PDF pages')
        for page, expected in zip(saved, digests, strict=True):
            images = page.get_images()
            require(len(images) == 1, row['id'] + ' missing full-page image')
            item = fitz.Pixmap(saved, images[0][0])
            require(item.width == 3840 and item.height == 2160 and
                    sha256(item.samples_mv).digest() == expected, row['id'] + ' screen pixels changed in PDF')
    return len(digests)
