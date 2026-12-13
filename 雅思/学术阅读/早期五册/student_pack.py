"""Bundle only checked lesson PDFs and study aids. The index lists exactly what is present."""
import collections
from proof import *
from urllib.parse import quote,unquote
def make(with_museum=False,with_archaeology=False,with_ai=False,with_beetles=False,with_next=False,with_more=False,with_credit=False,with_zoo_nursing=False,with_airport=False,with_visual=False,with_children=False,with_health=False,with_tourism=False,with_fire=False,with_green=False,additional=()):
    if additional:
        with_green=True
        assert all(re.fullmatch('C[1-5]T[1-4]P[1-3]',pid) for pid in additional)
    if with_green:with_fire=True
    if with_fire:with_tourism=True
    if with_tourism:with_health=True
    if with_health:with_children=True
    if with_children:with_visual=True
    if with_visual:with_airport=True
    if with_airport:with_zoo_nursing=True
    if with_zoo_nursing:with_credit=True
    if with_credit:with_more=True
    if with_more:with_next=True
    if with_next:with_beetles=True
    if with_beetles:with_ai=True
    if with_ai:with_archaeology=True
    if with_archaeology:with_museum=True
    base=B/'已排版'
    ids=['C5T1P1','C5T1P2','C5T1P3','C5T2P1','C3T1P1']
    if with_museum:ids.append('C3T3P1')
    if with_archaeology:ids.append('C4T4P2')
    if with_ai:ids.append('C5T3P3')
    if with_beetles:ids.append('C3T2P1')
    new=['C5T4P2','C3T2P3','C2T2P1','C1T2P2']
    if with_more:new+=['C4T2P1','C3T1P2']
    if with_credit:new.append('C4T3P1')
    if with_zoo_nursing:new+=['C1T1P2','C2T3P1']
    if with_airport:new+=['C2T1P1']
    if with_visual:new+=['C4T1P3']
    if with_children:new+=['C2T1P3']
    if with_health:new+=['C2T1P2']
    if with_tourism:new+=['C1T2P3']
    if with_fire:new+=['C1T1P1']
    if with_green:new+=['C2T4P1']
    if with_next:ids.extend(new)
    if additional:
        ids.extend(additional)
        new.extend(additional)
        assert len(set(ids))==len(ids)<=60
        ids.sort(key=lambda p:(-int(p[1]),p[3],p[5]))
    root=base/(f'首批{len(ids)}篇' if additional else '首批二十五篇' if with_green else '首批二十四篇' if with_fire else '首批二十三篇' if with_tourism else '首批二十二篇' if with_health else '首批二十一篇' if with_children else '首批二十篇' if with_visual else '首批十九篇' if with_airport else '首批十八篇' if with_zoo_nursing else '首批十六篇' if with_credit else '首批十五篇' if with_more else '首批十三篇' if with_next else '首批九篇' if with_beetles else '首批八篇' if with_ai else '首批七篇' if with_archaeology else '首批六篇' if with_museum else '首批五篇');root.mkdir(exist_ok=True)
    entries={};book='';stats=collections.Counter()
    def add(name,f):
        assert name not in entries
        entries[name]=f
        return '<a href="'+quote(name)+'">'+esc(f.stem)+'</a>'
    for pid in ids:
        d=read(pid);q,s=example(pid);name='-'.join(pid[1::2])+' '+d['title_zh']
        basefolder='剑 '+pid[1]+' · Test '+pid[3]+'/'
        check=json.loads((base/(pid+'-check.json')).read_text())
        assert check['id']==pid and check['source_sha256']==d['source_sha256']
        detail=''
        for r,doc in zip(check['files'],sorted((base/name).glob('*.pdf')),strict=True):
            assert doc.name==r['file'] and sha(doc)==r['sha256']
            with fitz.open(doc) as f:
                assert len(f)==r['pages']==len(f.get_toc())
                for p in f:
                    t=p.get_text()
                    assert norm(label(d)) in norm(t) and not re.search(r'[\x00-\x08\x0e-\x1f\ufffd]',t),(pid,doc.name,p.number)
            stats['pages']+=r['pages']
            detail+='<li>'+add(basefolder+name+'/'+doc.name,doc)+f'<small>{r["pages"]} 页</small></li>'
        n=len(d['rows']);v=sum(len(r['v']) for r in d['rows'])
        stats.update(screens=n,terms=v,items=len(q),syntax=len(s))
        caption=f"第 {q[0]['i']}–{q[-1]['i']} 题　·　{n} 屏正文　·　{len(s)} 个长难句"
        if pid=='C1T1P1':caption+='　·　历史节选，题解另补原卷依据'
        if pid=='C3T1P1':caption+='　·　历史节选，不含第 11–14 题'
        if pid=='C5T2P1':caption+='　·　逐题解析前 3 页附原题'
        if pid in ('C3T3P1','C4T4P2','C5T3P3','C3T2P1') or pid in new:caption+='　·　可从题干跳到解析并返回'
        book+=f'<section><h2>{esc(name)}</h2><p>{caption}</p><ul>{detail}</ul></section>'
    for f in sorted((base/'整套复习').glob('00 *')):
        add('剑 5 · Test 1/'+f.name,f)
    home='<section><h2>先选题，再核对</h2><p>剑 5 · Test 1 的 40 题还可以按题号定位。</p>'
    for name,f in list(entries.items()):
        if '/00 ' in name:home+='<a href="'+quote(name)+'">'+esc(f.stem[3:])+'</a>'
    home+='<h2>剑 5–1 跨册专项</h2><p>索引供选题。图表专项收录 20 组原题图、86 道题的参考答案和推导。</p>'
    for new,old in [('图表题逐题精析.pdf','Figures.pdf'),('按题型选练习.pdf','Practice.pdf'),('按题型选练习.html','Practice.html')]:
        f=base/'题型专项'/('IELTS-5-1-'+old)
        add('跨册专项/'+new,f)
        home+='<a href="'+quote('跨册专项/'+new)+'">'+new+'</a>'
    if with_ai:
        name='跨册专项/长难句精讲13讲.pdf'
        add(name,base/'题型专项/IELTS-Reading-13-Sentences.pdf')
        home+='<a href="'+quote(name)+'">长难句精讲 13 讲</a>'
    html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>剑桥雅思阅读 · 首批五篇</title><style>body{margin:auto;padding:25px;max-width:830px;background:#f2f5f0;color:#183d3b;font:17px/1.65 system-ui}header{padding:15px 0 22px}h1{font-size:clamp(25px,4vw,35px);margin:0}section{background:white;border-left:4px solid #286959;padding:17px 24px;margin:0 0 17px}p{margin:4px 0 10px;color:#485d59}h2{margin:0;font-size:21px}ul{list-style:none;padding:0;margin:0}li{display:flex;justify-content:space-between;align-items:center;border-top:1px solid #e6efea}small{color:#895321}a{display:inline-block;padding:7px 0;margin-right:19px;color:#076254;text-underline-offset:4px}a:hover{color:#96391b}a+h2{margin-top:19px}</style><header><h1>剑桥雅思阅读　首批五篇</h1><p>每篇四份 PDF。先完整解压，再点文件名。也可直接按文件夹查找。</p>先做题，标出原文依据。对照第 02 本检查思路，再从第 03 本找句子结构。隔天用第 04 本重做，最后对照第 01 本检查译文和对应词义。</header>'''+book+home+'</section></html>'
    if with_museum:html=html.replace('首批五篇','首批六篇')
    if with_archaeology:html=html.replace('首批六篇','首批七篇')
    if with_ai:html=html.replace('首批七篇','首批八篇')
    if with_beetles:html=html.replace('首批八篇','首批九篇')
    if with_next:html=html.replace('首批九篇','首批十三篇')
    if with_more:html=html.replace('首批十三篇','首批十五篇')
    if with_credit:html=html.replace('首批十五篇','首批十六篇')
    if with_zoo_nursing:html=html.replace('首批十六篇','首批十八篇')
    if with_airport:html=html.replace('首批十八篇','首批十九篇')
    if with_visual:html=html.replace('首批十九篇','首批二十篇')
    if with_children:html=html.replace('首批二十篇','首批二十一篇')
    if with_health:html=html.replace('首批二十一篇','首批二十二篇')
    if with_tourism:html=html.replace('首批二十二篇','首批二十三篇')
    if with_fire:html=html.replace('首批二十三篇','首批二十四篇')
    if with_green:html=html.replace('首批二十四篇','首批二十五篇')
    if additional:html=html.replace('首批二十五篇',f'首批 {len(ids)} 篇')
    if len(ids)==60:html=html.replace('首批 60 篇','5–1 册 · 60 个篇号').replace('每篇四份 PDF。','每篇四份 PDF，另附 4 份专项。3-1-1 和 1-1-1 沿用原有节选。')
    main=root/'00 从这里开始.html';main.write_text(html)
    add(main.name,main)
    pdf_count=4*len(ids)+3+int(with_ai)
    target=root/f'IELTS-Reading-First-{len(ids)}.zip'
    with ZipFile(target,'w',ZIP_DEFLATED) as z:
        for name,f in entries.items():
            if with_green:
                from zipfile import ZipInfo
                info=ZipInfo(name,(2026,12,13,0,0,0))
                info.external_attr=0o100644<<16
                z.writestr(info,f.read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=6)
            else:z.write(f,name)
    with ZipFile(target) as z:
        assert z.testzip() is None and len(z.namelist())==len(entries)==pdf_count+3
        assert sum(n.endswith('.pdf') for n in z.namelist())==pdf_count
        linkcount=0;total=0
        import posixpath
        for name,f in entries.items():
            assert z.read(name)==f.read_bytes()
            if name.endswith('.pdf'):
                with fitz.open(f) as doc:total+=len(doc)
            if name.endswith('.html'):
                for href in re.findall(r'href="([^"]+)"',f.read_text()):
                    if href.startswith('#'):continue
                    u,_,part=href.partition('#')
                    dest=posixpath.join(posixpath.dirname(name),unquote(u))
                    assert dest in entries and '..' not in dest
                    if part:
                        with fitz.open(entries[dest]) as doc:assert part.startswith('page=') and 0<int(part[5:])<=len(doc)
                    linkcount+=1
    report=dict(ids=ids,body=stats,pdf_total=pdf_count,page_total=total,html=3,local_links=linkcount,bytes=target.stat().st_size,sha256=sha(target))
    if with_green:
        # In Actions, package those same bytes only, in this order, from the pinned commit.
        rows=[dict(name=n,source=f.relative_to(B).as_posix(),size=f.stat().st_size,sha256=sha(f)) for n,f in entries.items()]
        save(dict(ids=ids,tag=f'ielts-reading-5-1-handouts-{len(ids)}-v1',pdf=pdf_count,pages=total,files=rows),B/'讲义合集.json')
    print(report)
    save(report,root/'内容核对.json')
if __name__=='__main__':
    make('--include-museum' in sys.argv,'--include-archaeology' in sys.argv,'--include-ai' in sys.argv,'--include-beetles' in sys.argv,'--include-next' in sys.argv,'--include-more' in sys.argv,'--include-credit' in sys.argv,'--include-zoo-nursing' in sys.argv,'--include-airport' in sys.argv,'--include-visual' in sys.argv,'--include-children' in sys.argv,'--include-health' in sys.argv,'--include-tourism' in sys.argv,'--include-fire' in sys.argv,'--include-green' in sys.argv,additional=[a.split('=',1)[1] for a in sys.argv if a.startswith('--add=')])
