"""Publish a checked set of Cambridge teaching materials and read back the complete public downloads."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

REPO = "AlienCodes/university-entrance-examination"


def publish_files(folder, tag, names, title, notes):
    def require(ok, message):
        if not ok:
            raise ValueError(message)
    shared=runpy.run_path(str(Path(__file__).with_name('发布精读资料.py')))
    gh,assets,readback=shared['gh'],shared['assets'],shared['readback']
    require(os.environ['GITHUB_REPOSITORY']==REPO,'错误仓库')
    require({p.name for p in folder.iterdir()}==names and 'SHA256SUMS.txt' in names,'完整交付目录')
    expected={name:(folder.joinpath(name).stat().st_size,'sha256:'+shared['sha'](folder/name)) for name in names}
    hashes=dict(line.split('  ',1)[::-1] for line in (folder/'SHA256SUMS.txt').read_text().splitlines())
    require(hashes=={n:v[1][7:] for n,v in expected.items() if n!='SHA256SUMS.txt'},'本地SHA清单')
    endpoint=f'repos/{REPO}/releases'
    base=subprocess.run(['gh','api',endpoint+'/tags/'+tag],capture_output=True,text=True)
    if base.returncode:
        require('404' in base.stderr+base.stdout,base.stderr)
        records=[r for r in json.loads(gh('api',endpoint+'?per_page=100')) if r['tag_name']==tag]
        if not records:
            with tempfile.TemporaryDirectory() as tmp:
                data=Path(tmp)/'release.json'
                data.write_text(json.dumps(dict(tag_name=tag,target_commitish=os.environ['GITHUB_SHA'],name=title,body=notes,draft=True,make_latest='false'),ensure_ascii=False))
                records=[json.loads(gh('api','--method','POST',endpoint,'--input',str(data)))]
        release=records[0]
    else:
        release=json.loads(base.stdout)
    require(release['tag_name']==tag,'release identity')
    known=assets(release)
    require(set(known)<=names,'额外附件')
    for name in sorted(names):
        old=known.get(name,{})
        if (old.get('size'),old.get('digest'))!=expected[name]:
            require(release['draft'],name+' 已公开版本与本次字节不同')
            gh('release','upload',tag,str(folder/name),'--repo',REPO,'--clobber')
    require({n:(v['size'],v['digest']) for n,v in assets(release).items()}==expected,'远程附件SHA')
    if release['draft']:
        gh('api','--method','PATCH',f'{endpoint}/{release["id"]}','-F','draft=false','-f','make_latest=false')
    live=json.loads(gh('api',endpoint+'/tags/'+tag))
    require(not live['draft'] and live['id']==release['id'],'Release 发布状态')
    for name,asset in assets(live).items():
        readback(asset,expected[name][1][7:])
        print('公开链接完整回读通过',name,flush=True)
    print(live['html_url'],flush=True)
