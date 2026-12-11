"""Rebuild geometry from the original plates. No data are inferred from essay prose."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
import vtracer

HERE = Path(__file__).resolve().parent
PALETTES = {
    'navy': ['#19364a','#416776','#78a0a3','#a9c8c1','#dfebe6'],
    'teal': ['#125e66','#28818a','#67a9a7','#a2ccc0','#dcece3'],
    'jade': ['#2d6b51','#49886a','#7fa589','#b0cfb4','#dcebdc'],
    'ochre':['#88502e','#a87447','#c79768','#e2c9a9','#f1e5d0'],
    'violet':['#57496f','#7a6b94','#a79ab7','#c9c0d3','#e8e2ec'],
    'ocean':['#245d83','#477e9a','#80a7b9','#b5cfdd','#e0edf1'],
}
def rgb(hexcode):
    return tuple(bytes.fromhex(hexcode[1:]))

def gray_ink_zones(key):
    # Coordinates describe colour treatment only. No coordinate is a fabricated
    # observation: all strokes, shading, connectors and line styles come from the plate.
    if key in {'1-4-1', '5-3-1', '9-1-1'}:
        return []
    return {
      '1-2-1':[(.025,.13,.23,.94,'ocean'),(.24,.17,.47,.88,'teal'),(.49,.36,.69,.62,'violet'),(.74,.17,.99,.92,'ochre')],
      '6-3-1':[(.18,.075,.52,.29,'jade'),(.60,.11,.85,.33,'jade'),(.13,.32,.39,.49,'ochre'),(.43,.46,.58,.52,'ochre'),(.36,.60,.61,.91,'teal'),(.72,.72,.92,.93,'violet')],
      '8-3-1':[(.05,.178,.39,.376,'ochre'),(.058,.382,.415,.68,'teal'),(.087,.697,.427,.86,'ochre'),(.55,.138,.946,.382,'ocean'),(.556,.394,.899,.862,'teal')],
      '8-1-1':[(.249,.204,.405,.474,'jade'),(.451,.155,.619,.392,'teal'),(.395,.363,.599,.53,'ochre')],
    }.get(key,[])

def vector_plate(image, key):
    src=image.convert('L')
    # Keep maps, circuit paths and crowded bar groups at a higher trace scale.
    bound=2350 if key in {'1-2-1','1-4-1','5-3-1','6-3-1','8-3-1','9-1-1'} else 1900
    src.thumbnail((bound,bound),Image.Resampling.LANCZOS)
    # Remove scan grain at subpixel scale without filling in dashed lines.
    a=np.array(src.filter(ImageFilter.GaussianBlur(.36)))
    bins=np.digitize(a,[60,120,172,207,235])
    palette={k:np.array([rgb(c) for c in cs]+[(255,255,255)],np.uint8) for k,cs in PALETTES.items()}
    if key == '5-3-1':
        # Dark industry, pale housing, the white countryside and town centre,
        # in exactly the same palette as their four legend swatches.
        palette['navy']=np.array([rgb(c) for c in ('#18364a','#666486','#83a3a3','#b7cebf','#e2eee5','#ffffff')],np.uint8)
    if key == '1-4-1':
        palette['navy']=np.array([rgb(c) for c in ('#18364a','#42636d','#729594','#bad1bc','#e4eddf','#ffffff')],np.uint8)
    arr=palette['navy'][bins]
    h,w=a.shape
    for x1,y1,x2,y2,col in gray_ink_zones(key):
        ys=slice(int(h*y1),int(h*y2));xs=slice(int(w*x1),int(w*x2))
        arr[ys,xs]=palette[col][bins[ys,xs]]
    raw=Image.fromarray(arr).convert('RGBA')
    config=vtracer.Config(clustering='color-cluster',hierarchical='stacked',mode='spline',filter_speckle=1,
        color_precision=8,layer_difference=5,corner_threshold=46,length_threshold=2.6,max_iterations=9,
        splice_threshold=40,path_precision=2,optimize=1)
    svg=vtracer.convert_pixels(raw.tobytes(),raw.width,raw.height,config)
    body=svg[svg.index('>',svg.index('<svg'))+1:svg.rindex('</svg>')]
    return w,h,body

def make_svg(w,h,body,key):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
      f'<title>Cambridge IELTS {key.split("-")[0]} · Test {key.split("-")[1]} · Academic Writing Task 1</title>'
      f'<rect width="{w}" height="{h}" fill="white"/>{body}</svg>\n')

if __name__=='__main__':
    import argparse,concurrent.futures
    parser=argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('ids',nargs='*');args=parser.parse_args()
    out=HERE/'SVG';out.mkdir(exist_ok=True)
    ids=args.ids or [f'{b}-{t}-1' for b in range(9,0,-1) for t in range(1,5)]
    def build(key):
        page=Image.open(args.source/(key+'.png'));w,h,body=vector_plate(page,key)
        dst=out/(key+'.svg');dst.write_text(make_svg(w,h,body,key))
        return key,dst.stat().st_size
    # Separate processes allow the Rust tracer to release its allocations per image.
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
        for key,size in pool.map(build,ids):print(key,size,flush=True)
