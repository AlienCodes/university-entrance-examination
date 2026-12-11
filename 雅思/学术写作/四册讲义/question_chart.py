"""Put the approved, complete Task 1 SVG on the first page of the writing guide."""
import base64
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

import fitz
from PIL import Image, ImageChops, ImageStat


def embed(page, path, row, next_heading='从审题到落笔'):
    svg = row['chart'].read_bytes()
    source_digest = sha256(svg).hexdigest()
    if source_digest != row['chart_sha256']:
        raise ValueError((row['id'], 'wrong approved chart'))
    _, _, w, h = map(float, ElementTree.fromstring(svg).attrib['viewBox'].split())
    width = 960
    height = round(width * h / w)
    data = base64.b64encode(svg).decode('ascii')
    page.set_content(f'<style>@page{{size:{width}px {height}px;margin:0}}*{{margin:0;padding:0}}'
                     f'html,body{{width:{width}px;height:{height}px;background:white}}'
                     f'img{{display:block;width:100%;height:100%;object-fit:contain}}</style>'
                     f'<img src="data:image/svg+xml;base64,{data}">', wait_until='load')
    page.locator('img').evaluate('async im => {await im.decode(); if (!im.naturalWidth) throw Error("invalid SVG")}')
    reference_image = page.locator('img').screenshot(animations='disabled')
    single = page.pdf(prefer_css_page_size=True,print_background=True,display_header_footer=False)
    temp = path.with_suffix('.verified.pdf')
    try:
        with fitz.open(stream=single,filetype='pdf') as chart, fitz.open(path) as guide, fitz.open() as control:
            if len(chart)!=1 or min(chart[0].rect.width,chart[0].rect.height)<=0:
                raise ValueError((row['id'],'incomplete chart PDF'))
            original = Image.open(BytesIO(reference_image)).convert('RGB')
            raster = chart[0].get_pixmap(matrix=fitz.Matrix(1,1),alpha=False)
            size = (280,max(1,round(280*h/w)))
            expected = original.resize(size,Image.Resampling.LANCZOS)
            printed = Image.frombytes('RGB',(raster.width,raster.height),raster.samples).resize(size,Image.Resampling.LANCZOS)
            error = max(ImageStat.Stat(ImageChops.difference(expected,printed)).mean)
            if error>9 or max(ImageStat.Stat(printed).stddev)<8:
                raise ValueError((row['id'],'SVG and printed chart differ',error))
            first = guide[0]
            page_rect = first.rect
            body = fitz.Rect(35, 38, page_rect.width-35, page_rect.height-55)
            if '原题图' not in ''.join(first.get_text(clip=body).split()):
                raise ValueError((row['id'],'missing first-page chart caption'))
            # The final printed body line is the caption. A tagged PDF can return
            # a search rectangle that reaches the running footer even when the
            # caption itself is at the top of the page. Measure the actual ink.
            scale = 2
            ink = first.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=body,
                                  colorspace=fitz.csGRAY,alpha=False)
            mask = Image.frombytes('L',(ink.width,ink.height),ink.samples).point(
                [255 if v<205 else 0 for v in range(256)])
            bounds = mask.getbbox()
            if bounds is None:
                raise ValueError((row['id'],'empty printed question area'))
            last_ink = (ink.y+bounds[3])/scale
            space = fitz.Rect(48,last_ink+11,page_rect.width-48,page_rect.height-52)
            ratio = chart[0].rect.width/chart[0].rect.height
            placed_w = min(space.width,space.height*ratio)
            placed_h = placed_w/ratio
            left = space.x0+(space.width-placed_w)/2
            rect = fitz.Rect(left,space.y0,left+placed_w,space.y0+placed_h)
            if rect.is_empty or min(rect.width,rect.height)<170 or not space.contains(rect + (0.01,0.01,-0.01,-0.01)):
                raise ValueError((row['id'],'chart outside page or too small',rect))
            first.show_pdf_page(rect,chart,0,keep_proportion=True)
            control_page = control.new_page(width=page_rect.width,height=page_rect.height)
            control_page.show_pdf_page(rect,chart,0,keep_proportion=True)
            matrix = fitz.Matrix(1.6,1.6)
            target = control_page.get_pixmap(matrix=matrix,clip=rect,alpha=False)
            target_rgb = Image.frombytes('RGB',(target.width,target.height),target.samples)
            guide.embfile_add('approved-source.svg',svg,filename=f'{row["id"]}.svg',desc='Original approved Task 1 chart')
            guide.save(temp,garbage=4,deflate=True)
        with fitz.open(temp) as saved:
            actual = saved[0].get_pixmap(matrix=matrix,clip=rect,alpha=False)
            actual_rgb = Image.frombytes('RGB',(actual.width,actual.height),actual.samples)
            delta = ImageChops.difference(target_rgb,actual_rgb)
            # MuPDF can round a channel at an antialiased vector edge by one level on a Chromium page.
            if (sha256(saved.embfile_get('approved-source.svg')).hexdigest()!=source_digest
                    or max(high for _,high in delta.getextrema())>1 or max(ImageStat.Stat(delta).mean)>.03):
                raise ValueError((row['id'],'final PDF chart differs from approved full figure'))
            pixel_hash = sha256(actual.samples_mv).hexdigest()
            if len(saved)<2 or next_heading not in saved[1].get_text():
                raise ValueError((row['id'],'review appears before the question chart'))
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return dict(page=1,approved_svg_sha256=source_digest,pdf_region_sha256=pixel_hash,
                box=list(rect),source_viewbox=[w,h])
