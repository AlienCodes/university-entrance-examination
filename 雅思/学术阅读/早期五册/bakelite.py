"""Typeset the personally edited version, with the book's three original question pages."""
from proof import *
PID='C5T2P1'
def specs():
    return [(41,'第 1–3 题　摘要填空','每空从文章中抄写一个词。先判断空格前后的语法关系，再看相邻的词有没有被改写。',(9,14,236,150)),(42,'第 4–8 题　流程图填空','先看主线上两个相似的步骤，再看左侧箭头。每空从文章中抄写一个词。',(8,13,235,314)),(43,'第 9–13 题　双选与判断','双选题写两个字母，次序不限。做判断题时，先划出题干中表示时间和范围的词。',(10,13,235,244))]
def sheets():
    return [(cap,f'先独立完成　/　原卷 PDF 第 {n} 页',para(hint)) for n,cap,hint,_ in specs()]
def insert(dir_,d):
    src=Path(os.environ['SRC'])/'5.pdf'
    assert sha(src)==d['source_sha256']
    path=dir_/'02 逐题解析.pdf'
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)
        with fitz.open(src) as f,fitz.open(path) as pdf:
            for i,(n,_,_,rect) in enumerate(specs()):
                p=pdf[i]
                assert max(b[3] for b in p.get_text('blocks') if b[1]<770)<221
                ref=f[n-1]
                p.show_pdf_page(fitz.Rect(41,222,589,805),f,n-1,clip=fitz.Rect([v*ref.rect.height/333 for v in rect]))
            pdf.save(tmp/'out.pdf',garbage=2,deflate=True)
        shutil.copyfile(tmp/'out.pdf',path)
        with fitz.open(path) as result,fitz.open(src) as original:
            for i,p in enumerate(result):
                if i<3:
                    obj=[x[0] for x in p.get_xobjects() if x[1]=='fullpage']
                    assert len(obj)==1 and result.xref_stream(obj[0])==original[40+i].read_contents()
                if i!=3:
                    dest=(4,7,12)[i] if i<3 else 0 if i<=6 else 1 if i<=11 else 2
                    assert [l['page'] for l in p.get_links()]==[dest]
                assert f'{i+1:02}/17' in norm(p.get_text())
def make(dest):
    d=read(PID)
    dir_=Path(dest)/'5-2-1 电木与现代塑料的诞生'
    dir_.mkdir(parents=True,exist_ok=True)
    q,s=example(PID)
    assert len(d['rows'])==36 and len(q)==13 and len(s)==16
    assert len({a['n'] for a in s})==16
    assert all(1<=j<=36 for x in q for j in x['refs'])
    board(d,dir_/'01 视频同款精读.pdf')
    guides(d,q,s,dir_)
    insert(dir_,d)
    prove(dir_)
if __name__=='__main__':make(sys.argv[1])
