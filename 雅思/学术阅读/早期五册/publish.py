"""Publish only the exact reviewed film and the four PDFs used in the same lesson."""
from pathlib import Path
import json,os,subprocess as sp,hashlib,zipfile,re,time,sys
B=Path(__file__).resolve().parent
def gh(*args):return sp.check_output(['gh',*args],text=True)
def api(path):return json.loads(gh('api','repos/'+os.environ['GITHUB_REPOSITORY']+'/'+path))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def recover(run,pid):
    row=api('actions/runs/'+str(run))
    assert row['head_branch']=='codex/ielts-reading-5-1' and row['path'] in ('.github/workflows/ielts-5-1-film.yml','.github/workflows/ielts-5-1-retake.yml','.github/workflows/ielts-5-1-history.yml','.github/workflows/ielts-5-1-bound.yml')
    need={pid+'-4K',pid+'-report'}
    code='-'.join(pid[1::2])
    for k in range(1,4):
        assets=api(f'actions/runs/{run}/artifacts?per_page=100&page={k}')['artifacts']
        for a in assets:
            if a['name'] not in need or a['expired']:continue
            p=Path(str(a['id'])+'.zip')
            for attempt in range(4):
                with p.open('wb') as f:
                    status=sp.run(['gh','api','repos/'+os.environ['GITHUB_REPOSITORY']+f"/actions/artifacts/{a['id']}/zip"],stdout=f)
                if status.returncode==0 and 'sha256:'+sha(p)==a['digest']:break
                time.sleep(5)
            assert 'sha256:'+sha(p)==a['digest']
            with zipfile.ZipFile(p) as z:
                name=code+'.mp4' if a['name']==pid+'-4K' else pid+'-timing.json'
                assert z.namelist()==[name] and z.testzip() is None
                z.extract(name)
            need.remove(a['name'])
        if not need or len(assets)<100:break
    assert not need,need
def check_movie(digest):
    rejected=json.loads((B/'退回成片.json').read_bytes())
    if digest in rejected:
        raise ValueError(rejected[digest])

def prepare(pid,confirm):
    check_movie(confirm['sha'])
    code='-'.join(pid[1::2])
    movie=Path(code+'.mp4');audit=Path(pid+'-timing.json')
    d=json.loads(audit.read_text());u=d['actual']
    assert not d.get('preview'), 'Video proofs are not approved finals'
    assert sha(movie)==d['film_sha256']==confirm['sha']
    assert (u['width'],u['height'],u['fps'])==(3840,2160,30) and u['max_error']<3 and d['final_audio']
    for phase in ('master','encoded','final_audio'):
        q=d[phase]
        c=q['certificate']
        assert q['clause_check']==c['chain']=='clause-v1' and c['passed'] is True
        assert q['loudness']==c['loudness'] and q['loudness']['breath_count']==0
        assert re.fullmatch('[0-9a-f]{64}',c['mp3_sha256'])
    assert d['final_audio']['certificate']['mp3_sha256']==d['encoded']['certificate']['mp3_sha256']
    assert d['final_audio']['loudness']==d['encoded']['loudness']
    assert d['review']==[m['n'] for m in d['sentences'] if m['final_diff']]==confirm['reviewed']
    assert not d['review'] or confirm['note']
    assert all(m['speaker']=='Aiden' and m['n']==i and m['corr']>.988 and m['final_text'] for i,m in enumerate(d['sentences'],1))
    folder=B/'已排版'
    f=json.loads((folder/(pid+'-check.json')).read_text())
    assert f['id']==pid and len(f['files'])==4
    assert f['files'][0]['sha256']==d['source_pdf_sha256'] and u['checks']==f['files'][0]['pages']==len(d['sentences'])+1
    z=folder/('IELTS-'+code+'-Reading-PDF.zip')
    assert sha(z)==f['archive']['sha256']
    with zipfile.ZipFile(z) as pack:
        assert len(pack.namelist())==4 and not pack.testzip()
        for name,row in zip(sorted(pack.namelist()),f['files'],strict=True):
            assert name.startswith(code+' ') and Path(name).name==row['file'] and hashlib.sha256(pack.read(name)).hexdigest()==row['sha256']
    digest=Path(code+'-SHA256SUMS.txt')
    digest.write_text(''.join(sha(p)+'  '+p.name+'\n' for p in [movie,z,audit]))
    return code,[movie,z,audit,digest]
def upload(pid,confirm):
    recover(confirm['run'],pid)
    release_ready(pid,confirm)
def release_ready(pid,confirm):
    code,files=prepare(pid,confirm)
    version=confirm.get('version','v1')
    assert re.fullmatch('v[1-9][0-9]*',version)
    tag='ielts-reading-5-1-'+code+'-'+version
    title='剑桥雅思 '+pid[1]+' · Test '+pid[3]+' · Passage '+pid[5]+'　'+json.loads((B.parent/'原稿'/(pid+'.json')).read_text())['title_zh']
    notes='单篇下载 · '+title+'\n\nAiden 英文朗读，3840 × 2160。PDF 压缩包包含视频同款精读、逐题解析、长难句与写作句式、同义替换与错题复练。\n\n'+confirm['note']
    target=confirm.get('ref','codex/ielts-reading-5-1')
    if 'ref' in confirm:
        assert re.fullmatch('[0-9a-f]{40}',target)
        if 'draft_id' in confirm:
            assert api('git/ref/tags/'+tag)['object']['sha']==target
        else:
            assert api('actions/runs/'+str(confirm['run']))['head_sha']==target
    if confirm.get('release_branch'):
        assert 'ref' in confirm and confirm['release_branch']==os.environ['GITHUB_REF_NAME']=='codex/ielts-reading-5-1'
        target=confirm['release_branch']
    def check_assets(release):
        assert release['tag_name']==tag and release['target_commitish']==target
        assert release['name']==title and release['body'].strip().replace('\r\n','\n')==notes.strip()
        assets=release['assets']
        expected={f.name:f for f in files}
        found=set()
        for row in assets:
            f=expected[row['name']]
            assert f.name not in found and row['state']=='uploaded'
            assert row['size']==f.stat().st_size and row['digest']=='sha256:'+sha(f)
            found.add(f.name)
        return [f for f in files if f.name not in found]
    key=confirm.get('draft_id')
    if key is None:
        matches=[x['id'] for x in api('releases?per_page=100') if x['tag_name']==tag]
        assert len(matches)<=1
        key=matches[0] if matches else None
    if key is not None:
        assert type(key) is int and 'ref' in confirm
        release=api('releases/'+str(key))
        assert release['id']==key
        missing=check_assets(release)
        if missing:
            assert release['draft']
            # Only the reviewed files missing from this exact draft. Never replace existing assets.
            gh('release','upload',tag,*map(str,missing))
            release=api('releases/'+str(key))
    else:
        gh('release','create',tag,'--target',target,'--latest=false','--draft','--title',title,'--notes',notes,*map(str,files))
        release=next(a for a in api('releases?per_page=100') if a['tag_name']==tag and a['draft'])
    assert not check_assets(release)
    if release['draft']:
        gh('api','-X','PATCH','repos/'+os.environ['GITHUB_REPOSITORY']+'/releases/'+str(release['id']),'-F','draft=false','-f','make_latest=false')
    published=api('releases/tags/'+tag)
    assert published['id']==release['id'] and not published['draft'] and not check_assets(published)
    pin=api('git/ref/tags/'+tag)['object']['sha']
    if confirm.get('release_branch'):
        assert pin==confirm['release_commit']
    else:
        assert pin==target
    for a in published['assets']:
        print(a['name'],a['size'],a['digest'],a['browser_download_url'])
if __name__=='__main__':
    for pid,conf in json.loads((B/'单篇交付.json').read_text()).items():
        assert re.fullmatch(r'C[1-5]T[1-4]P[1-3]',pid)
        if '--test' in sys.argv:print(prepare(pid,conf))
        else:upload(pid,conf)
