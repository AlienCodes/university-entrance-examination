"""Verified photograph and on-screen attribution for each Task 2 ending."""
import re
from urllib.parse import urlsplit

from edition import HERE, read, require, sha


# Each duration is measured in the same 30 fps frames as the reading cards.
END_FRAMES = {1: (45, 0), 2: (15, 60)}
SIZE = (3840, 2160)


def verified_art(row):
    """Check the stored pixels, provenance and binding to this exact essay."""
    from PIL import Image

    if source := row.get('generated_ending'):
        require(row['task'] == 2 and source['id'] == row['id']
                and source['english_sha256'] == row['sha256'], row['id'] + ': generated scene belongs to a different essay')
        data = source['file'].read_bytes()
        require(sha(data) == source['sha256'], row['id'] + ': generated ending changed')
        with Image.open(source['file']) as image:
            require(image.format == 'WEBP' and list(image.size) == source['native_dimensions']
                    and image.width > image.height, row['id'] + ': generated ending dimensions')
            image.verify()
        return source
    key = row['id']
    require(row['task'] == 2, key + ': Task 1 ends on its reading card')
    folder = HERE / '片尾照片'
    metadata = read(folder / f'{key}.json')
    path = folder / f'{key}.webp'
    require(metadata['id'] == key and metadata['english_sha256'] == row['sha256']
            and metadata['sha256'] == sha(path.read_bytes()), key + ': photograph or essay differs')
    require(all(isinstance(metadata.get(k), str) and metadata[k].strip()
                for k in ('title', 'scene', 'artist', 'credit', 'license')),
            key + ': incomplete photographic attribution')
    for field in ('source', 'original_url', 'license_url'):
        url = urlsplit(metadata[field])
        require(url.scheme in ('https', 'http') and url.netloc, key + ': invalid ' + field)
    require(re.fullmatch(r'[0-9a-f]{64}', metadata['original_sha256'])
            and metadata['original_width'] > 0 and metadata['original_height'] > 0
            and metadata['crop'], key + ': incomplete original photograph record')
    with Image.open(path) as picture:
        require(picture.format == 'WEBP' and not getattr(picture, 'is_animated', False)
                and picture.size == (metadata['width'], metadata['height'])
                and picture.width > picture.height, key + ': photograph dimensions or format differ')
        picture.load()
    return metadata


def render_ending(row, output):
    """Render the licensed photograph full-screen with its supplied credit."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    meta = verified_art(row)
    if 'generated_ending' in row:
        with Image.open(meta['file']) as original:
            frame = ImageOps.fit(original.convert('RGB'), SIZE, method=Image.Resampling.LANCZOS)
        frame.save(output, format='PNG')
        return meta
    with Image.open(HERE / '片尾照片' / (row['id'] + '.webp')) as source:
        photo = ImageOps.fit(source.convert('RGB'), SIZE, method=Image.Resampling.LANCZOS)
    font = ImageFont.truetype('NotoSansCJK-Regular.ttc', 43, index=2)
    credit = ' '.join(meta['credit'].split())
    if meta.get('attribution_statement'):
        credit += ' · ' + ' '.join(meta['attribution_statement'].split())
    if meta['license'].casefold() not in credit.casefold():
        credit += ' · ' + meta['license']
    margin, padding, line_height = 65, 25, 58
    max_width = SIZE[0] - 2 * (margin + padding)
    lines = []
    while font.getlength(credit) > max_width:
        cut = next(i for i in range(1, len(credit) + 1) if font.getlength(credit[:i]) > max_width) - 1
        space = credit.rfind(' ', 0, cut + 1)
        cut = space if space > 0 else cut
        lines.append(credit[:cut].rstrip())
        credit = credit[cut:].lstrip()
    lines.append(credit)
    right, bottom = SIZE[0] - margin, SIZE[1] - margin
    left = right - round(max(font.getlength(line) for line in lines)) - 2 * padding
    top = bottom - len(lines) * line_height - padding
    require(top >= margin, row['id'] + ': photograph credit exceeds the frame')
    draw = ImageDraw.Draw(photo, 'RGBA')
    draw.rounded_rectangle((left, top, right, bottom), radius=15, fill=(0, 0, 0, 185))
    for index, line in enumerate(lines):
        draw.text((right - padding, top + padding // 2 + index * line_height),
                  line, font=font, anchor='rt', fill='white')
    photo.save(output, format='PNG')
    return meta
