"""Check textual provenance, including the three 2021.12 scans that require visual transcription."""
import re,fitz,json
from corpus import *
def norm(x):
    return re.sub(r'\s+','',x.translate(str.maketrans('(),粵','（），粤'))).replace('天津一浦口','天津—浦口').replace('上海一南京','上海—南京').replace('石狮子—数','石狮子——数')
def verify():
    data=lessons(verify=True)
    rows=[]
    for t in data:
        r=t['source'];k=t['id']
        doc=fitz.open(ROOT/r['pdf'])
        assert r['page']==len(doc)
        pg=doc[-1]
        assert 'Translation' in pg.get_text()
        zh=''.join(r['paragraphs'])
        assert zh==''.join(l['zh'] for l in t['lines'])
        manual=k.startswith('202112')
        if not manual: assert norm(zh) in norm(pg.get_text()),k
        rows.append(dict(id=k,title=t['title'],signature=t['sig'],segments=len(t['lines']),pairs=sum(len(l['pairs']) for l in t['lines']),proof='原页对录' if manual else '原页文本层比对',**{i:r[i] for i in ('pdf','page','sha256')}))
    print(len(rows),'papers verified')
    return rows
if __name__=='__main__':
    rows=verify()
    (HERE/'核验清单.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
