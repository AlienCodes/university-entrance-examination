"""Independently reopen the five exported PDFs per lesson and compare the visible image to its approved full original."""
import argparse
import hashlib
import io
import json
import re
import unicodedata
from pathlib import Path
from zipfile import ZipFile

import fitz
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
FILES = ('01 视频同款精读.pdf','02 分步写作讲义.pdf','03 逐句语法分析.pdf','04 范文评分报告.pdf','05 构思步骤讲义.pdf')
IDS = [f'{b}-{t}-{k}' for b in range(9,0,-1) for t in range(1,5) for k in (1,2)]


def require(ok,message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def clean(text):
    flattened = unicodedata.normalize('NFKC',text).translate(str.maketrans({'‘':"'",'’':"'",'“':'"','”':'"','−':'-'}))
    return re.sub(r'[\s\u00ad\u200b]','',flattened)


def source(key):
    lesson = read(BASE/'精读译稿'/(key+'.json'))
    if lesson['task'] == 1:
        index=read(BASE/'高清题图/清单.json')['charts'][key]
        require(index['question_sha256']==lesson['question_sha256'],key+'题图所属原题')
        file=BASE/'高清题图'/index['png']
        expected=index['png_sha256']
    else:
        image=read(BASE/'精读视频/片尾图清单.json')[key]
        require(image['english_sha256']==lesson['sha256'] and
                any(s['en']==image['source_sentence'] for group in lesson['paragraphs'] for s in group),key+'主题图所属原句')
        file=BASE/'精读视频/片尾图'/(key+'.webp')
        expected=image['sha256']
    with file.open('rb') as stream:
        require(hashlib.file_digest(stream,'sha256').hexdigest()==expected,key+'原图文件')
    with Image.open(file) as original:
        rgba=original.convert('RGBA')
        canvas=Image.new('RGB',original.size,'white')
        canvas.paste(rgba,mask=rgba.getchannel('A'))
        if lesson['task']==1:
            require(max(canvas.size)==7680,key+'8K图')
        digest=hashlib.sha256(canvas.tobytes()).hexdigest()
        return lesson,canvas.size,digest


def inspect(key,title,data,lesson,dimensions,digest,video):
    tag=f'{key} {title}'
    with fitz.open(stream=data,filetype='pdf') as doc:
        figure_page=2 if video else 1
        require(len(doc)>figure_page,tag+' 页数')
        page=doc[figure_page]
        references=page.get_images(full=True)
        require(len(references)==1,tag+' 整图需为一个图像对象')
        ref=references[0][0]
        image=fitz.Pixmap(doc,ref)
        require((image.width,image.height)==dimensions and image.n==3 and
                hashlib.sha256(image.samples_mv).hexdigest()==digest,tag+' 全分辨率原图像素')
        rect,=page.get_image_rects(ref)
        require(page.rect.contains(rect) and min(rect.width,rect.height)>0 and
                abs(rect.width/rect.height*dimensions[1]/dimensions[0]-1)<.00015,tag+'图边界或长宽比')
        require(all(not fitz.Rect(*word[:4]).intersects(rect) for word in page.get_text('words')),tag+'题图被页内文字覆盖')
        # A transformed or clipped image can still have the correct embedded byte stream.
        # Check a rendered crop as drawn on the page, in addition to the native object.
        factor=min(1,460/max(rect.width,rect.height))
        raster=page.get_pixmap(matrix=fitz.Matrix(factor,factor),clip=rect,alpha=False)
        seen=Image.frombytes('RGB',(raster.width,raster.height),raster.samples)
        target=(112,112)
        src=Image.frombytes('RGB',(image.width,image.height),image.samples).resize(target,Image.Resampling.BOX)
        printed=seen.resize(target,Image.Resampling.BOX)
        from PIL import ImageChops,ImageStat
        mean=ImageStat.Stat(ImageChops.difference(src,printed)).mean
        require(max(mean)<6,tag+'实际页面显示与图源不符 '+str(mean))
        if video:
            toc=doc.get_toc()
            require([x[2] for x in toc[:3]]==[1,2,3] and toc[1][1]=='完整中英原题',tag+'题图应在正文之前')
            prompt=doc[1].get_images(full=True)
            require(len(prompt)==1 and tuple(prompt[0][2:4])==(3840,2160),tag+'完整原题画页')
        else:
            actual=clean(doc[0].get_text())
            for block in lesson['prompt_blocks']:
                for item in ('en','zh'):
                    require(clean(block[item]) in actual,tag+' 缺少原题内容 '+block[item])
        return dict(pages=len(doc),figure_page=figure_page+1,native_dimensions=dimensions,source_rgb_sha256=digest,
                    displayed_mae_rgb=[round(x,3) for x in mean],pdf_sha256=hashlib.sha256(data).hexdigest())


def audit(archive, ids):
    results={}
    with ZipFile(archive) as bundle:
        entries=[name for name in bundle.namelist() if name.casefold().endswith('.pdf')]
        require(len(entries)==5*len(ids) and len(entries)==len(set(entries)),'每题正好五份PDF')
        for key in ids:
            lesson,dimensions,digest=source(key)
            book,test,task=key.split('-')
            directory=f'{book}-{test} {"小作文" if task=="1" else "大作文"}'
            selected={Path(n).name:n for n in entries if Path(n).parent.name == directory}
            require(set(selected)==set(FILES),key+' 五类文件名')
            results[key]={name:inspect(key,name,bundle.read(selected[name]),lesson,dimensions,digest,i==0)
                          for i,name in enumerate(FILES)}
            print(directory,'5 PDFs checked',flush=True)
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('report',type=Path)
    parser.add_argument('--lesson',action='append',choices=IDS)
    args=parser.parse_args()
    result=audit(args.archive,args.lesson or IDS)
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
