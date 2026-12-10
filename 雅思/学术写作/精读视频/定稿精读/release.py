"""Publish only a verified set. Support an interrupted upload to the same draft."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request


def gh(*args):
    return subprocess.check_output(['gh',*args],text=True).strip()


def upload(folder):
    repo, branch, tag = (os.environ[k] for k in ['GITHUB_REPOSITORY','GITHUB_REF_NAME','TAG'])
    files = sorted(folder.iterdir())
    records = json.loads((folder/'video-checks.json').read_text())
    title = '剑桥雅思21–10 · 96篇写作范文逐句精读 · Aiden 4K'
    body = ('48篇小作文使用手账笔记本模板，48篇大作文使用晴空校园模板。每篇含纸本题号、英中原题、逐句翻译和当句词义。'
            '小作文同步展示定稿高清图，共48张。英文朗读使用Aiden。\n\n'
            '下载名称含 Aiden-4K 的 ZIP，即可按册号和 Test 查看视频。另附逐句稿、独立复核记录和成片校验清单。')
    releases = json.loads(gh('api','--paginate','--slurp',f'repos/{repo}/releases?per_page=100'))
    matches = [r for group in releases for r in group if r['tag_name']==tag]
    if not matches:
        gh('release','create',tag,'--target',branch,'--draft','--title',title,'--notes',body,'--latest=false')
    release_id = gh('release','view',tag,'--json','apiUrl','--jq','.apiUrl').rsplit('/',1)[-1]
    def info():
        record = json.loads(gh('api',f'repos/{repo}/releases/{release_id}'))
        assets = [a for page in json.loads(gh('api','--paginate','--slurp',f'repos/{repo}/releases/{release_id}/assets?per_page=100')) for a in page]
        return dict(isDraft=record['draft'], targetCommitish=record['target_commitish'], url=record['html_url'], assets=assets)
    current = info()
    if current['targetCommitish'] != branch or len(records)!=96:
        raise ValueError('Wrong release or coverage')
    known = {a['name']:a for a in current['assets']}
    if set(known)-{p.name for p in files}:
        raise ValueError('Unexpected asset on the release')
    for path in files:
        with path.open('rb') as handle:
            digest = 'sha256:' + hashlib.file_digest(handle,'sha256').hexdigest()
        old = known.get(path.name)
        if old and old.get('digest') == digest and old['size'] == path.stat().st_size:
            continue
        if not current['isDraft']:
            raise ValueError('Published content differs: ' + path.name)
        gh('release','upload',tag,str(path),'--clobber')
    def verify(view):
        assets = {a['name']:a for a in view['assets']}
        if set(assets) != {p.name for p in files}:
            raise ValueError('Incomplete uploaded asset list')
        for path in files:
            with path.open('rb') as handle:
                digest = 'sha256:' + hashlib.file_digest(handle,'sha256').hexdigest()
            if (assets[path.name].get('digest'),assets[path.name]['size']) != (digest,path.stat().st_size):
                raise ValueError('Remote archive differs: ' + path.name)
    verify(info())
    if current['isDraft']:
        gh('release','edit',tag,'--draft=false','--latest=false')
    published = info()
    verify(published)
    if published['isDraft']:
        raise ValueError('Release remains a draft')
    for asset in published['assets']:
        with (folder/asset['name']).open('rb') as handle:
            prefix = handle.read(32)
        request = urllib.request.Request(asset['browser_download_url'],headers={'Range':'bytes=0-31','User-Agent':'IELTS-release-check'})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request,timeout=45) as reply:
                    if reply.read(32) != prefix:
                        raise ValueError('Wrong public download content: '+asset['name'])
                break
            except (urllib.error.URLError,TimeoutError):
                if attempt == 4:
                    raise
                time.sleep(2**attempt)
    print(published['url'])


if __name__ == '__main__':
    upload(Path(sys.argv[1]))
