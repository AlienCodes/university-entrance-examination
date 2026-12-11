"""Publish only a verified set. Support an interrupted upload to the same draft."""
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

from edition import EDITION, IDS, require
from recovery import expected_revision


def gh(*args):
    return subprocess.check_output(['gh',*args],text=True).strip()


def upload(folder):
    repo, revision, tag = (os.environ[k] for k in ['GITHUB_REPOSITORY','GITHUB_SHA','TAG'])
    require(tag == 'ielts-writing-21-10-intensive-video-v6', 'Unexpected release tag')
    files = sorted(folder.iterdir())
    records = json.loads((folder/'video-checks.json').read_text())
    require([r['id'] for r in records] == IDS and all(r['edition'] == EDITION and
            r['source_revision'] == expected_revision(r['id'], revision) for r in records),
            'Release needs all 96 checked v6 films from their verified source runs')
    names = {r['archive'] for r in records} | {'SHA256SUMS.txt','video-checks.json','IELTS-Writing-sentence-translations-and-reviews.zip'}
    require({p.name for p in files} == names, 'Release folder differs from the verified package list')
    expected_hashes = {}
    for line in (folder/'SHA256SUMS.txt').read_text().splitlines():
        digest, name = line.split('  ', 1)
        require(name not in expected_hashes, 'Duplicate release checksum')
        expected_hashes[name] = digest
    require(set(expected_hashes) == names-{'SHA256SUMS.txt'}, 'Incomplete checksum list')
    local = {}
    for path in files:
        with path.open('rb') as handle:
            digest = hashlib.file_digest(handle, 'sha256').hexdigest()
        if path.name in expected_hashes:
            require(expected_hashes[path.name] == digest, path.name + ' changed after packaging')
        local[path.name] = ('sha256:' + digest, path.stat().st_size)
    title = '剑桥雅思 21–10 册｜96 篇大小作文满分范文逐句精读（4K）'
    body = ('每篇视频均标明册号和 Test，附英中原题、逐句译文和按语境解释的词汇搭配。'
            '48篇小作文在题目页完整展示原图，朗读结束后保留末屏1.5秒。48篇大作文在末句停留0.5秒，再展示与题意相关的照片2秒。\n\n'
            '下载文件名含 Aiden-4K 的 ZIP。解压后，视频统一按「册号-Test号 文种」命名，例如 21-1 小作文.mp4 和 21-1 大作文.mp4。剑桥 12 册按原书使用 Test 5–8。满分范文指按 IELTS 公开标准作教学估分的示范作答。学习资料包收录逐句稿、独立复核记录、'
            '48张小作文题图及48张大作文片尾照片，照片均附作者、来源、使用许可和裁切说明。另附成片核查清单和 SHA-256 摘要。')
    releases = json.loads(gh('api','--paginate','--slurp',f'repos/{repo}/releases?per_page=100'))
    matches = [r for group in releases for r in group if r['tag_name']==tag]
    if not matches:
        gh('release','create',tag,'--target',revision,'--draft','--title',title,'--notes',body,'--latest=false')
    release_id = gh('release','view',tag,'--json','apiUrl','--jq','.apiUrl').rsplit('/',1)[-1]
    def info():
        record = json.loads(gh('api',f'repos/{repo}/releases/{release_id}'))
        assets = [a for page in json.loads(gh('api','--paginate','--slurp',f'repos/{repo}/releases/{release_id}/assets?per_page=100')) for a in page]
        return dict(isDraft=record['draft'], targetCommitish=record['target_commitish'], url=record['html_url'], assets=assets)
    current = info()
    if current['targetCommitish'] != revision:
        raise ValueError('Wrong release or coverage')
    def owned_assets(view):
        assets = {a['name']:a for a in view['assets']}
        extras = set(assets) - names
        # The printed lesson pack may be attached to this same tag after the video team publishes it.
        for name in extras:
            handout = (name in {'handout-checks.json', 'handout-SHA256SUMS.txt'} or
                       re.fullmatch(r'IELTS-Writing-96-Four-PDFs(?:-[0-9]{2}-of-[0-9]{2})?\.zip', name))
            require(not view['isDraft'] and handout, 'Unexpected asset on the video release: ' + name)
        return {name:asset for name,asset in assets.items() if name in names}
    known = owned_assets(current)
    for path in files:
        old = known.get(path.name)
        if old and (old.get('digest'),old['size']) == local[path.name]:
            continue
        if not current['isDraft']:
            raise ValueError('Published content differs: ' + path.name)
        gh('release','upload',tag,str(path),'--clobber')
    def verify(view):
        assets = owned_assets(view)
        if set(assets) != {p.name for p in files}:
            raise ValueError('Incomplete uploaded asset list')
        for path in files:
            if (assets[path.name].get('digest'),assets[path.name]['size']) != local[path.name]:
                raise ValueError('Remote archive differs: ' + path.name)
    verify(info())
    if current['isDraft']:
        gh('release','edit',tag,'--draft=false','--latest=false')
    published = info()
    verify(published)
    if published['isDraft']:
        raise ValueError('Release remains a draft')
    for asset in owned_assets(published).values():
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
