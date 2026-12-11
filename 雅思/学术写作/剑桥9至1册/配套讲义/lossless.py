"""Store photographic pages using the standard lossless PDF PNG predictor."""
import argparse
import hashlib
import io
from pathlib import Path
import struct

import fitz
from PIL import Image


def png_idat(png, width, height):
    if not png.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Expected a PNG')
    offset = 8
    compressed = bytearray()
    header_ok = False
    while offset + 12 <= len(png):
        size, tag = struct.unpack_from('>I4s', png, offset)
        data = png[offset + 8:offset + 8 + size]
        if offset + size + 12 > len(png):
            raise ValueError('Truncated PNG chunk')
        if tag == b'IHDR':
            header_ok = struct.unpack('>IIBBBBB', data) == (width, height, 8, 2, 0, 0, 0)
        elif tag == b'IDAT':
            compressed.extend(data)
        elif tag == b'IEND':
            if header_ok and compressed:
                return bytes(compressed)
            break
        offset += size + 12
    raise ValueError('Expected a complete opaque 8-bit RGB PNG with the original dimensions')


def compact_xref(book, ref, width, height, encoded):
    if len(encoded) >= len(book.xref_stream_raw(ref)):
        return False
    book.update_stream(ref, encoded, compress=False)
    book.xref_set_key(ref, 'Filter', '/FlateDecode')
    book.xref_set_key(ref, 'DecodeParms',
                      f'<< /Predictor 15 /Colors 3 /BitsPerComponent 8 /Columns {width} >>')
    return True


def pix_sha(pixmap):
    return hashlib.sha256(pixmap.samples_mv).hexdigest()


def image_hashes(doc):
    return [[(image[2:4], pix_sha(fitz.Pixmap(doc, image[0])))
             for image in page.get_images(full=True)] for page in doc]


def file_sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def compact_companion(source, output):
    with fitz.open(source) as pdf:
        # The standalone illustration and the closing 4K frame contain the photographs.
        refs = {pdf[i].get_images(full=True)[0][0] for i in (2, len(pdf) - 1)}
        original_hashes = image_hashes(pdf)
        pages = len(pdf)
        outlines = pdf.get_toc()
        for ref in refs:
            pix = fitz.Pixmap(pdf, ref)
            if pix.n != 3:
                raise ValueError('Unexpected color model')
            with Image.frombytes('RGB', (pix.width, pix.height), pix.samples) as image:
                buffer = io.BytesIO()
                image.save(buffer, format='PNG', compress_level=7)
            encoded = png_idat(buffer.getvalue(), pix.width, pix.height)
            compact_xref(pdf, ref, pix.width, pix.height, encoded)
        pdf.save(output, garbage=4, deflate=True, no_new_id=True)
    with fitz.open(output) as check:
        if len(check) != pages or check.get_toc() != outlines or image_hashes(check) != original_hashes:
            raise ValueError('Page count, bookmarks or original image pixels changed')
    # Decoding an image first primes MuPDF's downsampling cache. Start both renders alike.
    with fitz.open(source) as before, fitz.open(output) as after:
        for number, (a, b) in enumerate(zip(before, after, strict=True), 1):
            first = a.get_pixmap(matrix=fitz.Matrix(.5, .5), alpha=False)
            second = b.get_pixmap(matrix=fitz.Matrix(.5, .5), alpha=False)
            if pix_sha(first) != pix_sha(second):
                raise ValueError(f'Rendered page {number} changed')
    return dict(official_frame_pdf_sha256=file_sha(source), delivered_pdf_sha256=file_sha(output),
                bytes_before=Path(source).stat().st_size, bytes_after=Path(output).stat().st_size,
                pages_verified=pages, lossless_pixels_and_placement=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(compact_companion(args.source, args.output))
