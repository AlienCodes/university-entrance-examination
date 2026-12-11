"""Render and bind each video plate to its actual book, question, and vector master."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image

HERE=Path(__file__).resolve().parent
IDS=[f'{book}-{test}-1' for book in range(9,0,-1) for test in range(1,5)]
LIVE_TABLES={'2-1-1','2-3-1','4-1-1','5-4-1','6-2-1','7-1-1'}
LIVE_PIES={'1-1-1','7-4-1','8-2-1','9-3-1'}
BARS={'2-2-1','9-2-1'}
LABELLED={'1-2-1','1-3-1','1-4-1'}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def get(path):
    return json.loads(path.read_text(encoding='utf-8'))
def put(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def method(key):
    if key=='8-1-1':return '饼图保留原稿图形及图例；表格按原卷全部数值、合并标题及分隔线重新排印'
    if key in LIVE_TABLES:return '原表逐格录入，矢量文字与表格重排'
    if key in LIVE_PIES:return '按题中印出的数值重绘扇区或条形，数字与图例矢量排印'
    if key in BARS:return '按原图柱顶和基线的几何坐标重绘；保留无数值标签的柱形'
    if key in LABELLED:return '从印刷原图提取路径，关键图注重新以矢量文字排印'
    return '从原卷提取并重建矢量路径，保留图中的线型、位置及标签'
def figure(key):
    root=ET.parse(HERE/'SVG'/f'{key}.svg').getroot()
    if any(node.tag.split('}')[-1]=='image' for node in root.iter()):
        raise ValueError(f'{key}: vector master contains raster layer')
    _,_,w,h=map(float,root.attrib['viewBox'].split())
    return w,h
def render(key):
    w,h=figure(key);svg=HERE/'SVG'/f'{key}.svg';out=HERE/'PNG'/f'{key}.png'
    with tempfile.NamedTemporaryFile(prefix=key+'-',suffix='.png',dir=out.parent,delete=False) as fp: tmp=Path(fp.name)
    try:
        dim='width' if w>=h else 'height'
        result=subprocess.run(['inkscape',str(svg),f'--export-{dim}=7680','--export-background=white','--export-background-opacity=1',f'--export-filename={tmp}'],capture_output=True)
        if result.returncode:raise RuntimeError(result.stderr.decode(errors='replace')[-500:])
        with Image.open(tmp) as im:
            im.load()
            if max(im.size)!=7680 or abs(im.width/im.height-w/h)>.001:raise ValueError((key,im.size,w,h))
            im.thumbnail((255,255))
            if min(im.convert('L').getextrema())>140:raise ValueError(f'{key}: empty render')
        tmp.replace(out);return key,out.stat().st_size
    finally:tmp.unlink(missing_ok=True)
def manifest():
    idx=get(HERE/'原图坐标.json');pages=get(HERE.parent/'题号与页码.json');books=get(HERE.parent/'原卷依据.json')['books']
    if set(idx)!=set(IDS):raise ValueError('source mapping incomplete')
    charts={}
    for key in IDS:
        b,t,k=map(int,key.split('-'));src=idx[key];essay=get(HERE.parent/'范文'/(key+'.json'))
        if (b,t,k)!=(src['book'],src['test'],src['task']) or src['source_book_sha256']!=books[str(b)]['sha256'] or pages[key]!=src['pdf_page'] or essay['id']!=key or src['pdf_page'] not in essay['pdf_pages']:raise ValueError(key)
        svg=f'SVG/{key}.svg';png=f'PNG/{key}.png';w,h=figure(key)
        with Image.open(HERE/png) as im:
            im.verify()
        with Image.open(HERE/png) as im:
            if max(im.size)!=7680 or abs(im.width/im.height-w/h)>.001:raise ValueError((key,im.size))
            size=list(im.size)
        charts[key]={**src,'id':key,'title_zh':essay['title_zh'],'question_en':essay['prompt_en'],
            'question_sha256':hashlib.sha256(essay['prompt_en'].encode()).hexdigest(),
            'svg':svg,'svg_sha256':sha(HERE/svg),'png':png,'png_sha256':sha(HERE/png),
            'png_size':size,'method':method(key)}
    if len({c['svg_sha256'] for c in charts.values()})!=len(IDS) or len({c['png_sha256'] for c in charts.values()})!=len(IDS):raise ValueError('duplicate image')
    put(HERE/'清单.json',{'edition':'cambridge-9-1-task1-plates-v1','charts':charts})
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--render',action='store_true');p.add_argument('--manifest',action='store_true');p.add_argument('ids',nargs='*');a=p.parse_args()
    if a.render:
        (HERE/'PNG').mkdir(exist_ok=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for k,n in pool.map(render,a.ids or IDS):print(k,n,flush=True)
    if a.manifest:manifest()
