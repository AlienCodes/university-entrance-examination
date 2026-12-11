"""Make the companion PDF and use its actual, losslessly embedded movie frames for encoding."""
import argparse
import hashlib
import io
import json
from pathlib import Path

import fitz
from PIL import Image

from course import BOOKS, delivery_id, file_sha, film, lesson, read, require
from ending import render_ending

PAGE = (960, 540)
FRAME = (3840, 2160)


def figure(row):
    if row['task'] == 2:
        art = row['generated_ending']
        return art['file'], art['sha256']
    folder = BOOKS / '高清题图'
    approved = read(folder / '清单.json')['charts'][row['id']]
    path = folder / approved['png']
    require(file_sha(path) == approved['png_sha256'] and max(approved['png_size']) == 7680, row['id']+' 8K原题图')
    return path, approved['png_sha256']


def page_labels(row):
    headings = ['视频封面', '完整中英原题', '完整高清原题图' if row['task']==1 else '全文主题图']
    headings.extend(part['en'] for group in row['paragraphs'] for sent in group for part in sent['parts'])
    if row['task'] == 2:
        headings.append('视频片尾情境图')
    return headings


def rgb_source(path):
    with Image.open(path) as img:
        if 'A' not in img.getbands() and 'transparency' not in img.info:
            return img.convert('RGB')
        rgba = img.convert('RGBA')
        paper = Image.new('RGB', rgba.size, 'white')
        paper.paste(rgba, mask=rgba.getchannel('A'))
        return paper


def bounds(width, height):
    scale = min(PAGE[0]/width, PAGE[1]/height)
    w, h = width*scale, height*scale
    return fitz.Rect((PAGE[0]-w)/2, (PAGE[1]-h)/2, (PAGE[0]+w)/2, (PAGE[1]+h)/2)


def inspect(key, folder, work=None):
    row, proof = lesson(key)
    pdf = folder/(key+'.pdf')
    record = read(folder/(key+'-pages.json'))
    require(record['id'] == key and record['pdf_sha256'] == file_sha(pdf)
            and record['content_sha256'] == delivery_id(row, proof)
            and record['question_sha256'] == proof['question_sha256'], key+' PDF归属')
    native, source_sha = figure(row)
    require(record['figure_file_sha256'] == source_sha, key+' PDF原图文件')
    labels = page_labels(row)
    cards = record['cards']
    require(len(cards) == proof['screens']+2 and [c['kind'] for c in cards] == ['cover','prompt']+['body']*proof['screens'], key+' 视频页结构')
    expected = [(n,p) for n,s in enumerate((s for g in row['paragraphs'] for s in g),1) for p in s['parts']]
    require([c['sentence'] for c in cards[2:]] == [n for n,p in expected], key+' 每页句号')
    if row['task']==1:
        from package import check_chart_layout
        check_chart_layout(row,cards[1]['prompt_layout'])
    if work:
        (work/'stills').mkdir(parents=True, exist_ok=True)
    with fitz.open(pdf) as doc:
        require(len(doc) == len(record['pages']) == len(labels) and doc.get_toc()==[[1,s,i] for i,s in enumerate(labels,1)], key+' PDF目录')
        for i,(page,item,label) in enumerate(zip(doc,record['pages'],labels)):
            index = i if i<2 else None if i==2 else i-1
            require((item['page'],item['label'],item['stills_index'])==(i+1,label,index)
                    and tuple(page.rect)==(0,0,*PAGE), key+' PDF页序/'+str(i+1))
            embeds=page.get_images(full=True)
            require(len(embeds)==1, key+' PDF图层/'+str(i+1))
            pix=fitz.Pixmap(doc,embeds[0][0])
            digest=hashlib.sha256(pix.samples_mv).hexdigest()
            require([pix.width,pix.height]==item['dimensions'] and pix.n==3 and digest==item['rgb_sha256'],key+' PDF像素/'+str(i+1))
            rect,=page.get_image_rects(embeds[0][0])
            expected_rect=bounds(pix.width,pix.height)
            require(all(abs(a-b)<.015 for a,b in zip(rect,expected_rect)),key+' 图片边缘或长宽比/'+str(i+1))
            if index is None:
                origin=rgb_source(native)
                require(origin.size==(pix.width,pix.height) and hashlib.sha256(origin.tobytes()).hexdigest()==digest, key+' 整幅原图对照')
                del origin
            else:
                require((pix.width,pix.height)==FRAME, key+' 视频画面分辨率')
                if work:
                    pix.save(str(work/'stills'/f'{index:03}.png'))
    return row,proof,record


def prepare(key, work, out):
    row,proof=lesson(key)
    _,cards=film.paint(row,row,work,save=True)
    stills=work/'stills'
    if row['task']==2:
        render_ending(row,stills/f'{len(cards):03}.png')
    original,figure_sha=figure(row)
    entries=[(path,i) for i,path in enumerate(sorted(stills.glob('[0-9][0-9][0-9].png')))]
    entries.insert(2,(original,None))
    labels=page_labels(row)
    require(len(entries)==len(labels),key+' 视频画面数')
    out.mkdir(parents=True,exist_ok=True)
    pdf=out/(key+'.pdf')
    pages=[]
    with fitz.open() as book:
        for number,((path,index),label) in enumerate(zip(entries,labels),1):
            page=book.new_page(width=PAGE[0],height=PAGE[1])
            rgb=rgb_source(path)
            w,h=rgb.size
            if index is not None:
                require((w,h)==FRAME,str(path))
            data=io.BytesIO()
            rgb.save(data,format='PNG',compress_level=1)
            page.insert_image(bounds(w,h),stream=data.getvalue())
            pages.append(dict(page=number,label=label,stills_index=index,dimensions=[w,h],
                              rgb_sha256=hashlib.sha256(rgb.tobytes()).hexdigest()))
            del rgb,data
        book.set_toc([[1,title,i] for i,title in enumerate(labels,1)])
        book.set_metadata({'title':f"剑桥雅思 {row['book']} Test {row['test']} · {'小作文' if row['task']==1 else '大作文'}｜视频同款PDF",'subject':row['title']})
        book.save(pdf,garbage=4,deflate=True,no_new_id=True)
    record=dict(id=key,pdf_sha256=file_sha(pdf),content_sha256=delivery_id(row,proof),question_sha256=proof['question_sha256'],
                figure_file_sha256=figure_sha,cards=cards,pages=pages)
    (out/(key+'-pages.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    inspect(key,out)
    print(f'{key}: {len(pages)} PDF pages, full original figure and all 4K film stills read back.',flush=True)


def encode(key, folder, work, out):
    from course import configured,check_file,record_proof
    row,proof,rec=inspect(key,folder,work)
    work=configured(row,work)
    theme,_=film.screens(row,row)
    metadata=record_proof(row,proof)
    metadata['companion_pdf_sha256']=rec['pdf_sha256']
    film.make(row,row,metadata,work,out,prepared=(theme,rec['cards']))
    check_file(out,row,proof)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    sp=ap.add_subparsers(dest='mode',required=True)
    new=sp.add_parser('prepare')
    new.add_argument('id');new.add_argument('work',type=Path);new.add_argument('folder',type=Path)
    check=sp.add_parser('check');check.add_argument('id');check.add_argument('folder',type=Path)
    movie=sp.add_parser('film')
    movie.add_argument('id');movie.add_argument('folder',type=Path);movie.add_argument('work',type=Path);movie.add_argument('out',type=Path)
    a=ap.parse_args()
    if a.mode=='prepare':prepare(a.id,a.work,a.folder)
    elif a.mode=='check':inspect(a.id,a.folder)
    else:encode(a.id,a.folder,a.work,a.out)
