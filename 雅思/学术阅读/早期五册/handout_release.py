"""Assemble the preflighted student PDFs for GitHub without fetching unrelated recordings."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib, json, os, re, subprocess as sp
B=Path(__file__).resolve().parent
REPO='AlienCodes/university-entrance-examination'
def digest(data):
    return hashlib.sha256(data).hexdigest()
def load():
    d=json.loads((B/'讲义合集.json').read_bytes())
    ids=d['ids']
    assert len(ids)==len(set(ids))<=60 and all(re.fullmatch('C[1-5]T[1-4]P[1-3]',p) for p in ids)
    assert d['tag']==f'ielts-reading-5-1-handouts-{len(ids)}-v1'
    listings=d['files']
    assert len(listings)==len(set(x['name'] for x in listings))==d['pdf']+3
    assert len(set(x['source'] for x in listings))==len(listings)
    assert d['pdf']==len(ids)*4+4==sum(e['name'].endswith('.pdf') for e in listings)
    assert sum(e['name'].endswith('.html') for e in listings)==3
    pages=0
    for pid in ids:
        code='-'.join(pid[1::2])
        report=json.loads((B/'已排版'/(pid+'-check.json')).read_bytes())
        rows=[e for e in listings if e['source'].startswith('已排版/'+code+' ')]
        assert report['id']==pid and len(rows)==len(report['files'])==4
        for row,check in zip(rows,report['files'],strict=True):
            assert row['name']=='剑 '+pid[1]+' · Test '+pid[3]+'/'+row['source'].split('/',1)[1]
            assert Path(row['name']).name==check['file']
            assert row['size']==check['size'] and row['sha256']==check['sha256']
            pages+=check['pages']
    front,=[e for e in listings if e['name']=='00 从这里开始.html']
    info=json.loads((B/front['source']).with_name('内容核对.json').read_bytes())
    assert info['ids']==ids and info['page_total']==d['pages'] and info['body']['pages']==pages
    return d
def verify(f,d):
    with ZipFile(f) as z:
        assert z.namelist()==[e['name'] for e in d['files']]
        for e in d['files']:
            assert z.getinfo(e['name']).file_size==e['size']
            assert digest(z.read(e['name']))==e['sha256']
def build(f,d):
    with ZipFile(f,'w',compression=ZIP_DEFLATED) as z:
        for e in d['files']:
            for part in ('source','name'):
                p=PurePosixPath(e[part])
                assert not p.is_absolute() and '..' not in p.parts and '\\' not in e[part]
            path=B/e['source']
            assert path.resolve().is_relative_to(B/'已排版') and path.suffix in ('.pdf','.html')
            raw=path.read_bytes()
            assert len(raw)==e['size'] and digest(raw)==e['sha256']
            info=ZipInfo(e['name'],(2026,12,13,0,0,0))
            info.external_attr=0o100644<<16
            z.writestr(info,raw,compress_type=ZIP_DEFLATED,compresslevel=6)
    verify(f,d)
def api(ep):
    return json.loads(sp.check_output(['gh','api','repos/'+REPO+'/'+ep]))
def main():
    assert os.environ['GITHUB_REPOSITORY']==REPO
    d=load()
    n=len(d['ids'])
    z=Path(f'IELTS-Reading-First-{n}.zip')
    build(z,d)
    f=z.with_suffix('.sha256')
    f.write_text(digest(z.read_bytes())+'  '+z.name+'\n'+''.join(e['sha256']+'  '+e['name']+'\n' for e in d['files']))
    tag=d['tag']
    title=f'剑桥雅思学术阅读 5–1 · 首批 {n} 篇讲义'
    if n==60:title='剑桥雅思学术阅读 5–1 · 60 篇讲义与跨册专项'
    body=f"共 {d['pdf']} 份 PDF，{d['pages']} 页。解压后打开「00 从这里开始.html」。每篇含同色精读、逐题解析、长难句与写作句式、同义替换与错题复练，另含整套复习与跨册专项。剑 1 Test 1 第一篇、剑 3 Test 1 第一篇保留原节选范围。"
    target=os.environ['GITHUB_REF_NAME'] if n>=50 else os.environ['GITHUB_SHA']
    def check(r):
        assert r['target_commitish']==target and r['tag_name']==tag and r['name']==title
        assert r['body'].strip()==body and not r['prerelease']
        assert len(r['assets'])==2 and {a['name']:(a['digest'],a['size'],a['state']) for a in r['assets']}=={p.name:('sha256:'+digest(p.read_bytes()),p.stat().st_size,'uploaded') for p in [z,f]}
    matches=[q for q in api('releases?per_page=100') if q['tag_name']==tag]
    if not matches:
        sp.run(['gh','release','create',tag,'--draft','--latest=false','--target',target,'--title',title,'--notes',body,str(z),str(f)],check=True)
    r,=[q for q in api('releases?per_page=100') if q['tag_name']==tag]
    check(r)
    if r['draft']:
        sp.run(['gh','api','-X','PATCH',f"repos/{REPO}/releases/{r['id']}",'-F','draft=false','-f','make_latest=false','--silent'],check=True)
    r=api('releases/tags/'+tag)
    assert not r['draft']
    check(r)
    print('Verified',r['html_url'],f.read_text().splitlines()[0])
if __name__=='__main__':main()
