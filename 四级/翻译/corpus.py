"""Parse the shared source. Fail closed on partial prompts, misplaced phrases and mismatched editions."""
from pathlib import Path
import hashlib,json,re,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
RAW=HERE/'题源.json'
TEXT=HERE/'对译.txt'
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def clean(s):
    s=re.sub('（[^（）]+）','',s)
    # The intact exam prompt stays on page 2. Only restore obvious dropped characters in the study line.
    return s.replace('以惊人度','以惊人的速度').replace('经常智能手机上','经常在智能手机上').replace('尽管能手机阅读','尽管智能手机阅读').replace('要求起来越高','要求越来越高')
def lessons(full=True,verify=False):
    source=json.loads(RAW.read_text(encoding='utf8'))
    if verify:
        paths={str(p.relative_to(ROOT)) for p in (ROOT/'四级/真题').rglob('*.pdf')}
        assert paths=={x['pdf'] for x in source.values()}
        for k,r in source.items():
            assert sha(ROOT/r['pdf'])==r['sha256'], k
            assert f"{k[:4]}年{int(k[4:6])}月 英语四级真题 第{k[-1]}套.pdf"==Path(r['pdf']).name
    out=[]; err=[]
    for block in TEXT.read_text(encoding='utf8').strip().split('#')[1:]:
        name,note,*lines=block.strip().splitlines()
        key,title=name.split(' ',1)
        assert note.startswith('!')
        rec=source[key]
        rem=''.join(rec['paragraphs'])
        data=[]
        for i,l in enumerate(lines,1):
            if not l: continue
            if l.startswith('@'):
                tail,l=l[1:].split('|',1)
            else: tail='。'
            assert tail in rem, (key,i,tail,rem)
            n=rem.index(tail)+len(tail)
            zh,rem=rem[:n],rem[n:]
            en,*gl=l.split('|')
            assert en.endswith(('.','.”','?','!”')) and en[0].isupper() and len(gl)>=2 and en==en.strip(), (key,i,en)
            assert len(gl)<=5
            pairs=[]; parts=[[],[]]
            for pair in gl:
                a,b=pair.split('=')
                for j,(s,part) in enumerate(((en,a),(clean(zh),b))):
                    p=s.find(part)
                    if j==0:
                        hit=re.search(r'(?<![A-Za-z])'+re.escape(part)+r'(?![A-Za-z])',s)
                        p=hit.start() if hit else -1
                    if p<0 or not part or part!=part.strip(): err.append((key,i,part,'MISSING'))
                    if p>=0 and any(p<y and p+len(part)>x for x,y in parts[j]):err.append((key,i,part,'OVERLAP'))
                    if p>=0:parts[j].append((p,p+len(part)))
                pairs.append([a,b])
            data.append(dict(zh=zh,en=en,pairs=pairs))
        assert not rem,(key,rem)
        obj=dict(id=key,title=title,note=note[1:],lines=data,source=rec)
        obj['label']=f"{key[:4]}年{int(key[4:6])}月 · 第{key[-1]}套"
        obj['sig']=hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        out.append(obj)
    assert len({a['id'] for a in out})==len(out)
    if full: assert sorted(a['id'] for a in out)==sorted(source.keys()) and len(out)==42
    for i,r in enumerate(out,1):r['num']=i;r['name']=f"{i:02d} {r['label'].replace(' · ',' ')} {r['title']}"
    if err:
        for e in err: print(*e)
        if full:raise ValueError(f'{len(err)} alignment errors')
    return out
if __name__=='__main__':
    items=lessons('--partial' not in sys.argv,True)
    ls=[l for r in items for l in r['lines']]
    print(len(items),'lessons,',len(ls),'segments,',sum(len(l['pairs']) for l in ls),'phrase pairs')
    print('max',max(len(l['en']) for l in ls),'chars,',max(len(l['zh']) for l in ls),'CJK')
