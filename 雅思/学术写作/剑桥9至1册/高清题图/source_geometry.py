"""Locate the printed figure in its authenticated book; keep one asset per real test."""
import hashlib
import json
from pathlib import Path

import fitz
from PIL import Image

HERE = Path(__file__).resolve().parent
# Coordinates on a page shown 288 units wide. Top/bottom are expressed in the
# reference contact sheet's coordinates, which include a 20-unit header.
# Book 2 is a two-page spread; use only the Task 1 (right) page.
WINDOWS = {
    1: [(18,150,225,363), (34,144,245,357), (15,134,260,358), (18,148,273,350)],
    2: [(2,153,243,308), (7,158,243,300), (10,157,258,380), (7,158,250,303)],
    3: [(42,157,183,329), (47,151,192,325), (54,156,242,332), (52,157,236,258)],
    4: [(17,159,275,279), (47,162,246,386), (5,158,279,304), (22,158,262,386)],
    5: [(52,156,239,331), (37,155,257,339), (42,161,250,366), (16,151,274,273)],
    6: [(14,173,275,390), (14,165,273,314), (49,145,246,389), (41,165,247,393)],
    7: [(11,179,271,290), (75,177,216,324), (48,186,240,356), (21,174,271,363)],
    8: [(64,191,239,376), (28,181,249,401), (34,192,260,356), (41,193,239,320)],
    9: [(23,165,262,384), (12,169,256,381), (22,166,232,385), (14,175,261,355)],
}

def hashfile(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def crop_books(papers, out):
    out.mkdir(parents=True, exist_ok=True)
    sources = json.loads((HERE.parent/'原卷依据.json').read_text())['books']
    pages = json.loads((HERE.parent/'题号与页码.json').read_text())
    inventory = {}
    for book, windows in WINDOWS.items():
        bookfile = papers/f'{book}.pdf'
        checksum = hashfile(bookfile)
        if checksum != sources[str(book)]['sha256']:
            raise ValueError(f'Unexpected original for Cambridge {book}')
        with fitz.open(bookfile) as doc:
            for test,(left,top,right,bottom) in enumerate(windows,1):
                key=f'{book}-{test}-1'
                page_no=pages[key]
                page=doc[page_no-1]
                rect=fitz.Rect(page.rect)
                if book==2: rect.x0=(rect.x0+rect.x1)/2
                # Match thumbnail layout without rounding the scientific coordinates.
                small=min(288/rect.width,415/rect.height)
                clip=fitz.Rect(rect.x0+left/small,rect.y0+(top-20)/small,
                               rect.x0+right/small,rect.y0+(bottom-20)/small) & rect
                zoom={1:3,2:3,3:4,4:4.23,5:4.23,6:4.23,7:4.23,8:5.5,9:7}.get(book)
                pix=page.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=clip,colorspace=fitz.csGRAY,alpha=False)
                im=Image.frombytes('L',(pix.width,pix.height),pix.samples)
                # Crop geometry already selected by eye. The bright safety border
                # stays in this proof, so labels at the edge can be checked.
                file=out/f'{key}.png'
                im.save(file)
                inventory[key]=dict(book=book,test=test,task=1,pdf_page=page_no,source_book_sha256=checksum,
                                    clip_pdf_points=[round(x,4) for x in clip],source_crop_sha256=hashfile(file))
    return inventory

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('papers', type=Path)
    p.add_argument('out', type=Path)
    args=p.parse_args()
    inventory=crop_books(args.papers,args.out)
    (args.out/'source-index.json').write_text(json.dumps(inventory,indent=2)+'\n')
