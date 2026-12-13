"""Package the approved 5–1 MP4 files verbatim, using the bilingual lesson directory."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, json, os, re, shutil, subprocess as sp, sys, time
from zipfile import ZipFile, ZipInfo, ZIP_STORED
from bundle_films import B, REPO, api, sha, verify, after_48

TAG = 'ielts-reading-5-1-named-v1'
BRANCH = 'codex/ielts-reading-5-1'
PREFIX = 'https://github.com/' + REPO
ALL = 'Cambridge-IELTS-5-1-60-Aiden-Videos.zip'
PARTS = {'Cambridge-IELTS-5-12-Videos.zip': '5',
         'Cambridge-IELTS-4-3-24-Videos.zip': '43',
         'Cambridge-IELTS-2-1-24-Videos.zip': '21'}
INDEX = 'Cambridge-IELTS-5-1-mp4.sha256'
CHECK = 'Cambridge-IELTS-5-1-zips.sha256'
OUT = Path(os.environ.get('NAMED_DIR', 'named-videos')).resolve()


def read(name):
    return json.loads((B / (name+'.json')).read_bytes())


def manifest():
    request = read('中文篇名打包')
    assert request['tag'] == TAG and request['count'] == 60
    assert request['parts'] == list(PARTS.values())
    report = read('交付/六十篇四包复查')
    pairs = read('交付/前60部画面与讲义对应')
    sheets = {p['name']: p['sha256'] for p in read('讲义合集')['files']}
    packs = [read(k) for k in ('视频合集','视频增补','视频续包')]
    assert after_48(packs[2], packs[0], packs[1]) == 'IELTS-Reading-After-48-12-4K.zip'
    old = {e['file']: e for p in packs for e in p['files']}
    refs = {v['视频']: v for v in pairs}
    sources = report['包'][:3]
    expected = [f'{b}-{t}-{p}' for b in range(5,0,-1) for t in range(1,5) for p in range(1,4)]
    assert len(old) == len(pairs) == len(refs) == len(report['逐篇']) == 60
    assert [v['k'] for v in report['逐篇']] == expected
    result = []
    for r in report['逐篇']:
        code = r['k']
        basename = code+'.mp4'
        b,t,p = code.split('-')
        entry, ref = old[basename], refs[basename]
        assert ref['篇号'] == f'C{b}T{t}P{p}'
        assert r['sha'] == entry['sha256'] == ref['成片SHA256'] and r['bytes'] == entry['size']
        lesson = code+' '+r['title']
        assert ref['讲义'] == f'剑 {b} · Test {t}/{lesson}/01 视频同款精读.pdf'
        assert sheets[ref['讲义']] == ref['画面SHA256']
        assert bool(r['title'].endswith('（节选）')) == (code in {'3-1-1','1-1-1'})
        assert r['title'] == r['title'].strip() and re.search('[一-鿿]', r['title'])
        assert not re.search(r'[\x00-\x1f<>:"/\\|?*]', lesson)
        result.append(dict(file=lesson+'.mp4', old=basename, size=entry['size'], sha256=entry['sha256']))
    assert len({r['file'] for r in result}) == len({r['sha256'] for r in result}) == 60
    assert [e for v in PARTS.values() for e in result if e['file'][0] in v] == result
    return sources, packs, result


def download(pair):
    source,pack = pair
    url = source['url']
    assert url.startswith(PREFIX+'/releases/download/'+pack['tag']+'/')
    dest = OUT/Path(url).name
    sp.run(['curl','-fsSL','--retry','4','--retry-all-errors','--max-time','480','-o',str(dest),url],check=True)
    assert dest.stat().st_size == source['bytes'] and sha(dest) == source['sha256']
    verify(dest,pack['files'])
    print('source',dest.name,len(pack['files']))
    return dest


def write_zip(dest, entries, by_name):
    with ZipFile(dest,'x',compression=ZIP_STORED,allowZip64=True) as out:
        for row in entries:
            path, member = by_name[row['old']]
            info = ZipInfo(row['file'],(2026,12,13,0,0,0))
            info.external_attr = 0o100644 << 16
            info.file_size = row['size']
            with ZipFile(path) as source, source.open(member) as f, out.open(info,'w') as w:
                shutil.copyfileobj(f,w,2**20)
    verify(dest,entries)
    print('checked',dest.name,len(entries),dest.stat().st_size,sha(dest))


def build():
    sources, packs, rows = manifest()
    OUT.mkdir(exist_ok=False, parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        local = list(pool.map(download,zip(sources,packs,strict=True)))
    by_name = {e['file']:(p,e['file']) for p,pack in zip(local,packs) for e in pack['files']}
    write_zip(OUT/ALL, rows, by_name)
    for p in local:
        p.unlink()
    split_and_sign(rows)


def split_and_sign(rows):
    by_name = {e['old']:(OUT/ALL,e['file']) for e in rows}
    for name, numbers in PARTS.items():
        write_zip(OUT/name,[r for r in rows if r['file'][0] in numbers],by_name)
        assert (OUT/name).stat().st_size < 2**31
    (OUT/INDEX).write_text(''.join(r['sha256']+'  '+r['file']+'\n' for r in rows),encoding='utf8')
    (OUT/CHECK).write_text(''.join(sha(OUT/name)+'  '+name+'\n' for name in [ALL,*PARTS]),encoding='utf8')


def readback(command, path):
    expected = sha(path)
    for attempt in range(4):
        with sp.Popen(command,stdout=sp.PIPE) as proc:
            actual = hashlib.file_digest(proc.stdout,'sha256').hexdigest()
        if proc.returncode == 0 and actual == expected:
            print('download verified',path.name,path.stat().st_size,actual)
            return
        time.sleep(4 * (attempt+1))
    raise ValueError('Download verification failed for '+path.name)


def resume():
    request = read('中文篇名打包')['resume']
    aid = request['artifact']
    item = api(f'actions/artifacts/{aid}')
    assert item['name']==ALL and not item['expired'] and item['workflow_run']['id']==request['run']
    assert item['workflow_run']['head_sha']==request['commit']
    OUT.mkdir(exist_ok=False,parents=True)
    path = OUT/ALL
    with path.open('xb') as dest:
        sp.run(['gh','api',f'repos/{REPO}/actions/artifacts/{aid}/zip'],stdout=dest,check=True)
    assert sha(path)==request['sha256']==item['digest'].removeprefix('sha256:')
    assert path.stat().st_size==item['size_in_bytes']
    rows = manifest()[2]
    verify(path,rows)
    split_and_sign(rows)
    for name in PARTS:
        assert sha(OUT/name)==request['parts'][name],name
    print('restored',item['name'],item['digest'])


def check_full():
    aid = int(os.environ['ARTIFACT_ID'])
    item = api(f'actions/artifacts/{aid}')
    p = OUT/ALL
    assert not item['expired'] and item['name'] == p.name
    restore = read('中文篇名打包').get('resume')
    assert item['workflow_run']['id'] == (restore['run'] if restore else int(os.environ['GITHUB_RUN_ID']))
    if restore:
        assert aid == restore['artifact'] and sha(p)==restore['sha256']
    assert item['size_in_bytes'] == p.stat().st_size and item['digest'] == 'sha256:'+sha(p)
    readback(['gh','api',f'repos/{REPO}/actions/artifacts/{aid}/zip'],p)
    return f"{PREFIX}/actions/runs/{item['workflow_run']['id']}/artifacts/{aid}",item['expires_at']


def publish():
    assert os.environ['GITHUB_REPOSITORY'] == REPO and os.environ['GITHUB_REF_NAME'] == BRANCH
    assert os.environ['GITHUB_REF_TYPE'] == 'branch'
    full_link,expiry = check_full()
    files = [OUT/n for n in [*PARTS,INDEX,CHECK]]
    base = PREFIX+'/releases/download/'+TAG+'/'
    links = '\n'.join(f'- [{label}]({base}{n})' for n,label in zip(PARTS,('第 5 册 · 12 部','第 4–3 册 · 24 部','第 2–1 册 · 24 部')))
    notes = f"""[一次下载全部 60 部视频]({full_link})（登录 GitHub，有效期至 {expiry[:10]} UTC）

视频以「册号-Test-篇号 中文篇名.mp4」命名，例如 `5-1-1 约翰逊词典.mp4`。按第 5 册至第 1 册、Test 1 至 4、Passage 1 至 3 排列。3-1-1 和 1-1-1 保留节选标记。每个 MP4 与原发布版逐字节一致。

**无需登录的三个独立下载包**

{links}

三个包合计 60 部，分别解压到同一目录即可。使用整包或三个分包任选一种。压缩包内只有视频。

[文件名与逐片 SHA-256]({base}{INDEX})　·　[整包与分包 SHA-256]({base}{CHECK})"""
    title = '剑桥雅思阅读 5–1 册 · 60 部 4K 精读（中文篇名版）'
    def find():
        prior = read('中文篇名打包').get('resume')
        if prior:
            release=api(f"releases/{prior['draft']}")
            assert release['tag_name']==TAG and full_link in release['body']
            return release
        hits = [r for r in api('releases?per_page=100') if r['tag_name']==TAG]
        assert len(hits)<=1
        return hits[0] if hits else None
    release = find()
    if not release:
        sp.run(['gh','release','create',TAG,'--target',BRANCH,'--draft','--latest=false','--title',title,'--notes',notes],check=True)
        for k in range(6):
            time.sleep(k+1)
            release=find()
            if release:break
    assert release and release['target_commitish']==BRANCH and release['name']==title
    existing = {a['name']:a for a in release['assets']}
    expected = {p.name:('sha256:'+sha(p),p.stat().st_size,'uploaded') for p in files}
    def verify_assets(rel):
        assert {a['name']:(a['digest'],a['size'],a['state']) for a in rel['assets']} == expected
    if release['draft']:
        missing = [str(p) for p in files if p.name not in existing]
        if missing:
            sp.run(['gh','release','upload',TAG,*missing],check=True)
        for delay in (1,2,4,8,16):
            time.sleep(delay)
            current=api(f"releases/{release['id']}")
            if len(current['assets'])==len(expected):break
        verify_assets(current)
        sp.run(['gh','api','-X','PATCH',f"repos/{REPO}/releases/{release['id']}",'-F','draft=false','-f','make_latest=false','-f','body='+notes,'--silent'],check=True)
    final = api(f"releases/{release['id']}")
    assert not final['draft'] and not final['prerelease'] and full_link in final['body']
    verify_assets(final)
    def fetch(p):
        readback(['curl','-fsSL','--max-time','480',base+p.name],p)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fetch,files))
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
        print(notes,file=f)
    print(final['html_url'],full_link,expiry)


if __name__ == '__main__':
    {'build':build,'publish':publish,'resume':resume}[sys.argv[1]]()
