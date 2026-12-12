"""C3T2P1. The original tunnel diagram and table are part of the printed question set."""
from proof import *
from pairproof import prove_pairs
PID='C3T2P1'
SHEETS=[(44,(46,76,373,234),1,5,'作者观点判断','重点圈出比较对象、物种数量与时间范围。'),
        (44,(46,238,366,468),6,8,'隧道示意图','从左往右看编号，按纵轴比较深度。使用下方方框中的标签。'),
        (45,(46,76,377,255),9,13,'互补物种表','先定位行和列，再确定空格要填气候、种类、季节还是数字。')]
def exam():
    from archaeology import nav
    pages=[]
    for n,_,a,b,title,hint in SHEETS:
        links='　'.join(nav(4+t,f'第 {t} 题') for t in range(a,b+1))
        pages.append((f'第 {a}–{b} 题 · '+title,f'原题　/　试卷 PDF 第 {n} 页',para(hint)+block('作答后查解析　'+links)))
    return pages

def insert(d,folder):
    src=Path(os.environ['SRC'])/'3.pdf'
    assert sha(src)==d['source_sha256']
    f=folder/'02 逐题解析.pdf'
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)/'out.pdf'
        with fitz.open(f) as pdf,fitz.open(src) as paper:
            assert len(pdf)==17
            for i,(n,clip,*_) in enumerate(SHEETS):
                pg=pdf[i]
                bottom=max(b[3] for b in pg.get_text('blocks') if b[1]<740)
                assert bottom<260,bottom
                box=fitz.Rect(38,max(bottom+34,220),pg.rect.width-38,pg.rect.height-72)
                pg.show_pdf_page(box,paper,n-1,clip=fitz.Rect(clip))
        # Save while original page objects remain open.
            pdf.save(tmp,garbage=3,deflate=True)
        shutil.copyfile(tmp,f)
    with fitz.open(f) as pdf,fitz.open(src) as paper:
        for i,(n,clip,a,b,*_) in enumerate(SHEETS):
            pg=pdf[i]
            objects=[j[0] for j in pg.get_xobjects() if j[1]=='fullpage']
            assert len(objects)==1 and pdf.xref_stream(objects[0])==paper[n-1].read_contents()
            assert sorted({q['page'] for q in pg.get_links()})==[3+j for j in range(a,b+1)]
            for j in range(a,b+1):assert [q['page'] for q in pdf[3+j].get_links()]==[i]
        assert 'French' in pdf[1].get_text() and 'Spanish' in pdf[2].get_text()
def make(base):
    d=read(PID);q,s=example(PID)
    assert len(s)==len({k['n'] for k in s})==14
    assert [v['refs'][0] for v in q]==[3,5,5,6,9,15,12,14,18,20,20,21,21]
    assert [v for v in d['answers'].values()]==['NOT GIVEN','NO','YES','YES','NO','South African','French','Spanish','temperate','early spring','2–5','sub-tropical','South African tunnelling']
    assert len(d['rows'])==34 and all(r['en'].count(a)==r['zh'].count(b)==1 for r in d['rows'] for a,b in r['v'])
    folder=Path(base)/('3-2-1 '+d['title_zh']);folder.mkdir(parents=True,exist_ok=True)
    board(d,folder/'01 视频同款精读.pdf')
    assert not prove_pairs(d,folder/'01 视频同款精读.pdf')['疑似不同色']
    guides(d,q,s,folder)
    insert(d,folder)
    prove(folder)
if __name__=='__main__':make(sys.argv[1])
