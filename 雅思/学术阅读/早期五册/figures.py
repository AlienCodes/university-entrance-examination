"""Reading visual questions, preserving the original graph and its axes from the book PDF."""
from practice import *
from contextlib import ExitStack
def prepare():
    titles,groups=catalog()
    picked={g['pid'][1::2]+c:{**g,'name':titles[c]['name']} for c in 'DLT' for g in groups[c]}
    items={}
    for s in (B/'读图路径.txt').read_text().splitlines():
        if not s:continue
        key,*fields=s.split('|')
        if key in picked:
            assert key not in items
            coords,ask,plan,review=fields
            info=picked[key]
            g=items[key]=dict(**info,crops=[],ask=ask,plan=plan,review=review,explain={})
            d=paper(g['pid'])
            src=json.loads((B.parent/'原稿'/(g['pid']+'.json')).read_text())
            t=sum(src['paragraphs'],[])
            assert src['id']==d['pid']
            g['text_pages']=d['text_pages']
            g['key_page']=d['key_page']
            for a in coords.split(';'):
                parts=list(map(int,a.split()))
                if len(parts)==4:parts.insert(0,g['pg'])
                assert len(parts)==5
                g['crops'].append(parts)
            assert g['crops'][-1][0]==g['pg']
        else:
            hint,body=fields
            assert key.isdigit() and key not in g['explain'] and len(body)>27
            nums=[]
            for k in hint.split(' … '):
                ix=[i for i,v in enumerate(t,1) if k.lower() in v.lower()]
                assert len(ix)==1,(key,hint,ix)
                nums+=ix
            ans=d['answers'][key]
            g['explain'][key]=dict(answer=ans,hint=hint,body=body,source=nums)
    assert len(items)==20 and set(items)==set(picked)
    for g in items.values():
        a,b=map(int,g['q'].split('–'))
        assert list(map(int,g['explain']))==list(range(a,b+1))
    assert sum(len(g['explain']) for g in items.values())==86
    return items
def section(id_,index,header,body,nav):
    return f'<section id="{id_}"><header><strong>IELTS　/　阅读图表专项</strong><span>{header}</span></header><main>{body}</main><footer><a href="#toc">题组目录</a>{nav}<b>{index:02}　/　41</b></footer></section>'
def pages(items):
    first='<div class="kicker">ACADEMIC READING　 /　 剑桥雅思 5–1</div><h1>学会读图，再回原文找依据</h1><p class="hint">20 组 · 86 题　　9 组图示标注　 /　 2 组流程图　 /　 9 组表格题</p>'
    first+='<div class="heads"><span>册 · T · P</span><span>篇名</span><span>题号</span><span>先做</span><span>再核对</span></div>'
    Q=[];A=[];qt=[];at=[]
    for i,(k,g) in enumerate(items.items(),1):
        qid='q'+k;aid='a'+k
        a=i+21;q=i+1
        loc=g['loc'].replace(' – ',' · ')
        name=g['title'];numbers=g['q']
        t=loc+'　'+name+'　'+numbers
        qt.append('练习　'+t);at.append('订正　'+t)
        first+=f'<div class="item"><span>{loc}</span><b>{name}</b><span>{numbers}</span><a href="#{qid}">{q:02}</a><a class="c" href="#{aid}">{a:02}</a></div>'
        head=f'剑桥雅思 {k[0]}　 /　 Test {k[1]}　 /　 Passage {k[2]}'
        intro=f'<h1>{esc(name)}<em>第 {numbers} 题</em></h1>'
        pgs='、'.join(str(x[0]) for x in g['crops'])
        ref='、'.join(map(str,g['text_pages']))
        task=f'<div class="kicker">{i:02}　 /　 {g["name"]}　 ·　 {g["hint"]}</div>'+intro+f'<p class="hint">{esc(g["ask"])}</p><div class="box"></div>'
        lines=''.join('<span>'+j+'</span>' for j in g['explain'])
        task+=f'<div class="record"><div>{lines}</div><div class="thin">原卷 PDF　 /　 文章第 {ref} 页　　 题图与题干第 {pgs} 页</div></div>'
        Q.append(section(qid,q,head,task,f'<a href="#{aid}">完成后核对　第 {a} 页　→</a>'))
        text=f'<div class="kicker">{i:02}　 /　 对照原文　 ·　 参考答案与推导</div>'+intro+f'<div class="tip">{esc(g["plan"])}</div>'
        for num,row in g['explain'].items():
            s='、'.join(str(j) for j in row['source'])
            answer=esc(row['answer']).replace(' + ','　/　')
            if ' + ' in row['answer']:answer='、'.join(row['answer'].split(' + '))+' （两项）'
            text+=f'<div class="key"><i>{num}</i><div><strong>{answer}</strong><span class="where">第 {s} 句　 <em>{esc(row["hint"])}</em></span><p>{esc(row["body"])}</p></div></div>'
        text+=f'<div class="recall"><b>遮住答案再试　</b>{esc(g["review"])}</div>'
        A.append(section(aid,a,head,text,f'<a href="#{qid}">←　返回第 {q} 页原题</a><span>原卷 PDF 答案第 {g["key_page"]} 页</span>'))
    first+='<div class="tip">选一行，点击页码。对照原卷文章作答，完成后再翻到订正页。英文定位词和句序编号指向精读稿。答案列出一种认可写法，双空请分别填入。原卷页码从 PDF 首页算起。</div>'
    return ''.join([section('toc',1,'剑桥雅思 5–1　 /　 使用目录',first,'<span>Test 为套次，Passage 为篇次</span>')]+Q+A),['题组目录']+qt+at
def make(dest):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    items=prepare();content,toc=pages(items)
    out=dest/'IELTS-5-1-Figures.pdf'
    css=(B/'practice.css').read_text()+(B/'figures.css').read_text()
    check="""() => [...document.querySelectorAll('main')].map((m,i)=>{
        let h=()=>m.getBoundingClientRect().bottom-m.parentElement.getBoundingClientRect().top;
        if(h()>1105)m.classList.add('tight')
        if(h()>1105)m.classList.add('tight2')
        if(h()>1105||m.scrollWidth>743)throw Error('page '+(i+1)+' '+h()+' '+m.scrollWidth)
        if(i>0&&i<=20 && h()>239)throw Error('Question '+i+' header '+h())
        return Math.round(h())
    })"""
    with ExitStack() as stack:
        tmp=Path(stack.enter_context(tempfile.TemporaryDirectory()))/'original.pdf'
        sizes=printout(content,css,check,tmp,'剑桥雅思学术阅读 5–1　图表专项逐题精析',toc)
        print('Layout',sizes)
        doc=stack.enter_context(fitz.open(tmp))
        sources={b:Path(os.environ['SRC'])/f'{b}.pdf' for b in range(1,6)}
        hashes={b:sha(f) for b,f in sources.items()}
        files={b:stack.enter_context(fitz.open(f)) for b,f in sources.items()}
        checks=[]
        for index,(k,g) in enumerate(items.items(),1):
            b=int(k[0]);source=files[b]
            assert hashes[b]==paper(g['pid'])['source_sha256']
            dst=doc[index]
            assert abs(dst.rect.width-630)<1
            boxes=[(54,255,786,973)] if len(g['crops'])==1 else [(54,251,786,452),(54,458,786,662),(54,668,786,974)]
            for (n,*coords),box in zip(g['crops'],boxes,strict=True):
                pg=source[n-1];factor=pg.rect.height/333
                clip=fitz.Rect([x*factor for x in coords])
                target=fitz.Rect([c*.75 for c in box])
                assert pg.rotation==0 and pg.rect.contains(clip)
                dst.show_pdf_page(target,source,n-1,clip=clip,keep_proportion=True)
                scale=min(target.width/clip.width,target.height/clip.height)
                final=fitz.Rect((target.x0+target.x1-clip.width*scale)/2,(target.y0+target.y1-clip.height*scale)/2,(target.x0+target.x1+clip.width*scale)/2,(target.y0+target.y1+clip.height*scale)/2)
                checks.append((index,b,n,clip,final,scale))
        doc.save(out,garbage=4,deflate=True)
        import numpy as np
        with fitz.open(out) as pdf:
            assert pdf.page_count==len(pdf.get_toc())==41
            assert len(checks)==22
            for i,page in enumerate(pdf):
                links={l.get('page') for l in page.get_links() if 'page' in l}
                want=set(range(1,41)) if not i else {0,i+20 if i<21 else i-20}
                assert links==want|{0} and len(page.get_links())==(41 if not i else 2),(i,links,want)
                if i>20:
                    txt=norm(page.get_text());g=list(items.values())[i-21]
                    for j,row in g['explain'].items():
                        for s in [row['body'],row['hint'],*row['answer'].split(' + ')]:
                            assert norm(s) in txt,(i,j,s)
            scores=[]
            for i,b,n,clip,final,s in checks:
                ref=files[b][n-1]
                xo=pdf[i].get_xobjects()
                forms=[(j,r) for j,_,parent,r in xo if parent==0]
                hits=[j for j,r in forms if max(abs(v) for v in (fitz.Rect(r)*pdf[i].transformation_matrix-final))<.015]
                assert len(hits)==1,(i,hits)
                children=[j for j,_,parent,_ in xo if parent==hits[0]]
                assert len(children)==1 and pdf.xref_stream(children[0])==ref.read_contents(),(i,b,n,'page stream')
                raw=pdf.xref_get_key(hits[0],'BBox')[1]
                orig=fitz.Rect(list(map(float,raw.strip('[]').split())))*ref.transformation_matrix
                assert max(abs(v) for v in (orig-clip))<.001,(i,orig,clip)
                # Match the same origin on the full PDF canvas to avoid subpixel text jitter.
                def arr(pm):
                    return np.frombuffer(pm.samples,dtype=np.uint8).reshape(pm.height,pm.width)
                z=arr(pdf[i].get_pixmap(matrix=fitz.Matrix(2,2),colorspace=fitz.csGRAY,clip=final))
                transform=fitz.Matrix(list(map(float,pdf.xref_get_key(hits[0],'Matrix')[1].strip('[]').split())))
                rel=(~ref.transformation_matrix)*transform*pdf[i].transformation_matrix*fitz.Matrix(2,2)
                a=arr(ref.get_pixmap(matrix=rel,colorspace=fitz.csGRAY,clip=clip))
                h,w=min(a.shape[0],z.shape[0]),min(a.shape[1],z.shape[1])
                assert abs(a.shape[0]-z.shape[0])+abs(a.shape[1]-z.shape[1])<=2
                af=a[3:h-3,3:w-3].astype('float32')
                diff=min(np.abs(af-z[3+y:h-3+y,3+x:w-3+x]).mean() for y in range(-1,2) for x in range(-1,2))
                score=float(diff/max(.1,255-af.mean()))
                assert (af<140).sum()>500 and score<.05,(i,b,n,score)
                scores.append(round(score,5))
            print('Verified',len(scores),'panels, max relative pixel difference',max(scores),'bytes',out.stat().st_size,sha(out))
        save(dict(file=out.name,sha256=sha(out),bytes=out.stat().st_size,pages=len(toc),panels=len(checks),groups=len(items),questions=86,source=hashes,cross_links=80,all_links=121),dest/'图表核查.json')
if __name__=='__main__':make(B/'已排版'/'题型专项')
