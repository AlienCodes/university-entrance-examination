"""Publish only material which matches the current reviewed teaching units."""
from corpus import *
import io, zipfile, subprocess, csv
def digest(s):
    return hashlib.sha256(s).hexdigest()
def store(path,rows):
    if path.exists():path.unlink()
    with zipfile.ZipFile(path,'w',zipfile.ZIP_STORED) as z:
        for name,b in rows:
            if isinstance(b,Path):z.write(b,name)
            else:z.writestr(name,b)
    with zipfile.ZipFile(path) as z:
        assert z.testzip()==None
        assert z.namelist()==[name for name,b in rows]
        manifest=[]
        for name,b in rows:
            hh=sha(b) if isinstance(b,Path) else digest(b)
            assert digest(z.read(name))==hh
            manifest.append(hh+'  '+name)
    path.with_suffix('.sha256').write_text(sha(path)+'  '+path.name+'\n')
    path.with_suffix('.files.sha256').write_text('\n'.join(manifest)+'\n')
    print(path.name,len(rows),path.stat().st_size,sha(path),flush=True)
def handouts(d):
    from guide import fitz,readnotes,verify_slides,norm,paren
    ts=lessons(verify=True);readnotes(ts)
    board,study=[HERE/f for f in ('board.pdf','guide.pdf')]
    i=json.loads((HERE/'board.json').read_text())
    assert sha(board)==i['sha'] and verify_slides(board,ts)==i['list']
    a=fitz.open(board);b=fitz.open(study)
    starts=[(name,page-1) for level,name,page in b.get_toc() if level==1 and page>=5]
    assert [x for x,y in starts]==[t['name'] for t in ts]
    idx=[y for x,y in starts]+[len(b)]
    rows=[];n=0;check=[]
    for j,t in enumerate(ts):
        rec=t['source'];doc=fitz.open(ROOT/rec['pdf'])
        if rec['method']=='文本核对':
            bare=lambda s:re.sub('[^一-龥A-Za-z0-9]+','',s)
            assert bare(''.join(rec['paragraphs'])) in bare(''.join(doc[p-1].get_text() for p in rec['pages'])),t['id']
        doc.close()
        m=i['list'][j];count=len(t['lines'])
        assert idx[j+1]-idx[j]==1+(count+1)//2
        assert m['pages']==count+2 and m['id']==t['id']
        for pdf,first,pages,label in [(a,m['first'],m['pages'],'视频同款'),(b,idx[j],idx[j+1]-idx[j],'逐句拆解讲义')]:
            out=fitz.open();name=t['name']+' · '+label
            out.insert_pdf(pdf,from_page=first,to_page=first+pages-1,links=False)
            toc=[[1,name,1]]
            if pdf==a:toc.append([2,'中文原题',2])
            for h in range(count):
                if pdf==b and h%2:continue
                title=f'{h+1:02d}　'+clean(t['lines'][h]['zh'])[:24]
                toc.append([2,title,h+3 if pdf==a else h//2+2])
            out.set_toc(toc);out.set_metadata(dict(title=name))
            data=out.tobytes(garbage=4,deflate=True,no_new_id=True)
            clone=fitz.open(stream=data,filetype='pdf')
            assert len(clone)==pages and not clone.is_repaired and clone[-1].get_text()
            for h,page in enumerate(clone):
                assert norm(page.get_text())==norm(pdf[first+h].get_text())
                assert norm(t['label']) in norm(page.get_text())
                # Independent visual check at every page after extraction
                assert page.get_pixmap(matrix=fitz.Matrix(.5,.5)).samples==pdf[first+h].get_pixmap(matrix=fitz.Matrix(.5,.5)).samples
            raw=norm(clone[1 if pdf==a else 0].get_text())
            assert norm(''.join(rec['paragraphs'])) in raw
            if pdf==b:
                for para in paren(t):assert norm(para) in raw
            for h,line in enumerate(t['lines']):
                page=norm(clone[h+2 if pdf==a else 1+h//2].get_text())
                for s in [line['en'],clean(line['zh']),*(''.join(pair) for pair in line['pairs']),*(t['notes'][h] if pdf==b else [])]:
                    assert norm(s) in page,(name,h,s)
            rows.append((t['name']+'/'+name+'.pdf',data))
            n+=pages;out.close();clone.close()
        check.append([t['name'],t['id'],rec['pdf'],','.join(map(str,rec['pages'])),rec['method'],count,sum(len(l['pairs']) for l in t['lines']),m['pages'],idx[j+1]-idx[j],rec['sha256'],t['sig']])
    assert len(rows)==84 and n==477
    with (HERE/'题目索引.csv').open('w',encoding='utf-8-sig') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['文件夹','套次','题源','原卷页码','来源核验','对译单元','右栏词组','同款页','讲义页','原卷SHA256','内容签名']);w.writerows(check)
    store(d/'CET4-Translation-PDF-201806-202606.zip',rows)
def posters(d):
    z=HERE/'B站'
    files=['CET4-16x9.jpg','CET4-4x3.jpg']+[f'{i:02d}.jpg' for i in range(1,6)]
    items=[]
    for i,f in enumerate(files):
        dim=list(map(int,subprocess.check_output(['identify','-ping','-format','%w %h',z/f]).split()))
        assert dim==[[1664,936],[1448,1086]][i] if i<2 else dim==[1254,1254]
        items.append((('视频封面/' if i<2 else '商品图/')+f,z/f))
    for title in ('视频投稿','小店商品'):items.append((title+'.txt',z/(title+'.txt')))
    store(d/'CET4-Bilibili.zip',items)
if __name__=='__main__':
    d=Path(sys.argv[2]);d.mkdir(parents=True,exist_ok=True)
    if sys.argv[1]=='pdf':handouts(d)
    elif sys.argv[1]=='art':posters(d)
    elif sys.argv[1]!='video':raise SystemExit('Use pdf, art or video')
