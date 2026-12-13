"""Bundle only specifically named, already published and verified MP4 versions."""
import os, re, json, hashlib, subprocess as sp
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED, ZipInfo
B=Path(__file__).resolve().parent
REPO="AlienCodes/university-entrance-examination"

def sha(f):
    with open(f,'rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def api(endpoint):
    return json.loads(sp.check_output(['gh','api',f'repos/{REPO}/'+endpoint]))
def verify(package,rows):
    with ZipFile(package) as z:
        assert z.namelist()==[r['file'] for r in rows]
        for spec in rows:
            name=spec['file']
            info=z.getinfo(name)
            assert info.file_size==spec['size'] and info.compress_type==ZIP_STORED
            with z.open(name) as f:
                assert hashlib.file_digest(f,'sha256').hexdigest()==spec['sha256'],name
def layout(spec,base):
    rows=spec['files']
    rejected=json.loads((B/'退回成片.json').read_bytes())
    for entry in rows+(base['files'] if base else []):
        if entry['sha256'] in rejected:
            raise ValueError(rejected[entry['sha256']])
    tag=spec['tag']
    if base is None:
        assert re.fullmatch('ielts-reading-5-1-first-[1-9][0-9]?-v[1-9][0-9]*',tag)
        assert 0<len(rows)==len(set(r['file'] for r in rows))==int(tag.split('-')[5])<=60
        return f'IELTS-Reading-First-{len(rows)}-4K.zip'
    assert base['tag']=='ielts-reading-5-1-first-26-v1' and len(base['files'])==26
    assert spec['base']==base['tag']
    assert all(re.fullmatch(r'[1-5]-[1-4]-[1-3]\.mp4',r['file']) and re.fullmatch(r'v[1-9][0-9]*',r['version']) and
               re.fullmatch('[a-f0-9]{64}',r['sha256']) and type(r['size']) is int and r['size']>0 for r in rows)
    total=len(base['files'])+len(rows)
    assert 26<total==len({r['file'] for r in base['files']+rows})<=60
    assert len({r['sha256'] for r in base['files']+rows})==total
    assert re.fullmatch(f'ielts-reading-5-1-plus-26-to-{total}-v[1-9][0-9]*',tag)
    return f'IELTS-Reading-Plus-{len(rows)}-4K.zip'

def after_48(spec,first,second):
    # Both earlier archives stay immutable. A new upload is limited to the remaining IDs.
    assert layout(first,None)=='IELTS-Reading-First-26-4K.zip'
    assert layout(second,first)=='IELTS-Reading-Plus-22-4K.zip'
    assert second['tag']=='ielts-reading-5-1-plus-26-to-48-v1'
    assert spec['base']==[first['tag'],second['tag']]
    rows=spec['files']
    total=48+len(rows)
    assert 48<total<=60
    assert re.fullmatch(f'ielts-reading-5-1-plus-48-to-{total}-v[1-9][0-9]*',spec['tag'])
    # Reuse all of the format, rejection and overlap checks for each extension.
    layout(dict(files=second['files']+rows,base=first['tag'],
                tag=f'ielts-reading-5-1-plus-26-to-{total}-v1'),first)
    return f'IELTS-Reading-After-48-{len(rows)}-4K.zip'

def main(supplement=False,continuation=False):
    assert os.environ['GITHUB_REPOSITORY']==REPO
    first=json.loads((B/'视频合集.json').read_text())
    spec=json.loads((B/'视频增补.json').read_text()) if supplement else first
    if continuation:
        assert not supplement
        second=json.loads((B/'视频增补.json').read_text())
        spec=json.loads((B/'视频续包.json').read_text())
        file_name=after_48(spec,first,second)
    else:
        file_name=layout(spec,first if supplement else None)
    rows=spec['files'];tag=spec['tag']
    # GitHub requires assets smaller than 2 GiB. Fixed-width ASCII names,
    # no zip64 or comments, and stored entries give 94 bytes per file.
    projected=sum(r['size'] for r in rows)+len(rows)*94+22
    assert projected < 2**31
    zipfile=Path(file_name)
    x=zipfile.with_suffix('.sha256')
    keys=[]
    with ZipFile(zipfile,'w',compression=ZIP_STORED) as z:
        for r in rows:
            f=Path(r['file'])
            assert re.fullmatch(r'[1-5]-[1-4]-[1-3]\.mp4',str(f)) and re.fullmatch(r'v\d+',r['version'])
            keys.append((-int(f.stem[0]),f.stem[2],f.stem[4]))
            expected='ielts-reading-5-1-'+f.stem+'-'+r['version']
            release=api('releases/tags/'+expected)
            assert release['tag_name']==expected and not release['draft'] and not release['prerelease']
            a,=[a for a in release['assets'] if a['name']==f.name]
            url=f'https://github.com/{REPO}/releases/download/{expected}/{f.name}'
            assert a['browser_download_url']==url and a['digest']=='sha256:'+r['sha256'] and a['size']==r['size']
            sp.run(['curl','-fsSL','--retry','4','--retry-all-errors','-o',str(f),url],check=True)
            assert sha(f)==r['sha256'] and f.stat().st_size==r['size']
            streams=json.loads(sp.check_output(['ffprobe','-loglevel','error','-show_streams','-of','json',str(f)]))['streams']
            assert len(streams)==2
            v,=[s for s in streams if s['codec_type']=='video']
            a,=[s for s in streams if s['codec_type']=='audio']
            assert (v['width'],v['height'],v['avg_frame_rate'])==(3840,2160,'30/1')
            assert a['codec_name']=='aac' and abs(float(a['duration'])-float(v['duration']))<0.1
            info=ZipInfo(f.name,(2026,12,12,0,0,0));info.external_attr=0o100644<<16
            z.writestr(info,f.read_bytes())
    assert sorted(keys)==keys
    assert zipfile.stat().st_size==projected
    verify(zipfile,rows)
    x.write_text(sha(zipfile)+'  '+zipfile.name+'\n'+''.join(r['sha256']+'  '+r['file']+'\n' for r in rows))
    notes='本包仅含已核对的 '+str(len(rows))+' 部视频。文件名依次为册号、Test、Passage。剑 5 Test 1 第一篇取 v2，剑 3 Test 1 第一篇与剑 1 Test 1 第一篇沿用历史节选。\n\n'+'　'.join(r['file'][:-4] for r in rows)
    title='剑桥雅思阅读 5–1 · 首批 '+str(len(rows))+' 部 4K 精读视频'
    if supplement:
        title=f'剑桥雅思阅读 5–1 · 4K 视频增补 {len(rows)} 部'
        notes=(f'与首批 26 部无重复。两个包合计 {26+len(rows)} 部。文件名为册号、Test、Passage。\n\n'
               +'　'.join(r['file'][:-4] for r in rows)
               +f"\n\n首批 26 部 https://github.com/{REPO}/releases/download/{first['tag']}/IELTS-Reading-First-26-4K.zip")
    if continuation:
        title=f'剑桥雅思阅读 5–1 · 首批 48 篇之后的 {len(rows)} 部 4K 精读'
        notes=(f'本包与前两包的篇号互不重复。三个压缩包共 {48+len(rows)} 个篇号。文件名依次为册号、Test、Passage。\n\n'
               +'　'.join(r['file'][:-4] for r in rows)
               +f"\n\n基础包 https://github.com/{REPO}/releases/download/{first['tag']}/IELTS-Reading-First-26-4K.zip"
               +f"\n\n增补包 https://github.com/{REPO}/releases/download/{second['tag']}/IELTS-Reading-Plus-22-4K.zip")
    target=os.environ['GITHUB_REF_NAME'] if continuation else os.environ['GITHUB_SHA']
    matches=[v for v in api('releases?per_page=100') if v['tag_name']==tag]
    if not matches:
        sp.run(['gh','release','create',tag,'--draft','--latest=false','--target',target,'--title',title,'--notes',notes,str(zipfile),str(x)],check=True)
    r,=[r for r in api('releases?per_page=100') if r['tag_name']==tag]
    def valid(item):
        assert item['tag_name']==tag and item['name']==title and item['target_commitish']==target
        assert item['body'].replace('\r\n','\n').strip()==notes
        assert len(item['assets'])==2
        assert {a['name']:(a['digest'],a['size'],a['state']) for a in item['assets']}=={p.name:('sha256:'+sha(p),p.stat().st_size,'uploaded') for p in [zipfile,x]}
    valid(r)
    if r['draft']:
        sp.run(['gh','api','-X','PATCH',f"repos/{REPO}/releases/{r['id']}",'-F','draft=false','-f','make_latest=false','--silent'],check=True)
    r=api('releases/tags/'+tag)
    valid(r);assert not r['draft']
    # Download via the public URLs, without an access token, and read back the actual archive.
    for local in (zipfile,x):
        remote=next(a for a in r['assets'] if a['name']==local.name)
        url=f'https://github.com/{REPO}/releases/download/{tag}/{local.name}'
        assert remote['browser_download_url']==url
        dest=local.with_suffix(local.suffix+'.readback')
        try:
            sp.run(['curl','-fsSL','--max-time','350','--retry','4','--retry-all-errors','-o',str(dest),url],check=True)
            assert dest.stat().st_size==remote['size']==local.stat().st_size
            checked=sha(dest)
            assert 'sha256:'+checked==remote['digest']
            if local==zipfile:
                verify(dest,rows)
            else:
                assert dest.read_bytes()==x.read_bytes()
            print('public-readback',json.dumps(dict(url=url,bytes=remote['size'],sha256=checked)))
        finally:
            dest.unlink(missing_ok=True)
    print('published',r['html_url'],x.read_text())
if __name__=='__main__':
    import sys
    assert sys.argv[1:] in ([],['--supplement'],['--continuation'])
    main('--supplement' in sys.argv,'--continuation' in sys.argv)
