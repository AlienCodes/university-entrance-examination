"""Restore the matching print proof. Only a verified PDF may be paired with its audio."""
from pull import *
import re
from lesson5 import save
def proof(pid,run):
    info=get(f'runs/{run}')
    assert info['head_branch']=='codex/ielts-reading-5-1' and info['path'] in ('.github/workflows/ielts-5-1-proofs.yml','.github/workflows/ielts-5-1-reproof.yml')
    group='proof-'+pid
    for _ in range(152):
        hits=[a for a in get(f'runs/{run}/artifacts?per_page=100')['artifacts'] if a['name']==group and not a['expired']]
        if hits:break
        if get(f'runs/{run}')['status']=='completed':raise ValueError(('No proof',pid))
        time.sleep(60)
    assert len(hits)==1
    a=hits[0];local=Path(str(a['id'])+'.zip')
    for _ in range(4):
        with local.open('wb') as f:
            rc=subprocess.run(['gh','api',BASE+f"artifacts/{a['id']}/zip"],stdout=f)
        if rc.returncode==0 and 'sha256:'+sha(local)==a['digest']:break
        time.sleep(4)
    assert 'sha256:'+sha(local)==a['digest']
    with zipfile.ZipFile(local) as z:
        assert z.testzip() is None
        def data(fn):return json.loads(z.read(pid+'/'+fn))
        result=data('检查.json')
        assert result['id']==pid
        print(json.dumps(result,ensure_ascii=False))
        assert result['stage']=='已排样待终审' and 'error' not in result,pid
        assert not result['题句'],('先查题句标记',pid,result['题句'])
        version=data('译稿.json')
        info=read(pid,version)
        assert not any(row.get('issues') or row.get('risk','').strip(' 。无否-') for row in version) and not result['词义'],('核对译文差异',pid)
        fixes=json.loads((B/'逐句订正.json').read_text()).get(pid,{})
        for n,t in fixes.items():
            zh,*pairs=t.split('|')
            row=version[int(n)-1]
            assert row['n']==int(n) and row['zh']==zh and row['v']==[v.split('=',1) for v in pairs],(pid,n,'校样早于译文订正')
        doc=result['排印']
        assert doc['id']==pid and doc['source_sha256']==info['source_sha256'] and len(doc['files'])==4
        save(version,B/'校稿'/(pid+'.json'))
        code='-'.join(pid[1::2]);folder=B/'已排版'/(code+' '+info['title_zh'])
        folder.mkdir(exist_ok=True,parents=True)
        for row in doc['files']:
            name=row['file']
            assert Path(name).name==name and name.endswith('.pdf')
            page=folder/name
            page.write_bytes(z.read(pid+'/已排版/'+folder.name+'/'+name))
            assert page.stat().st_size==row['size'] and sha(page)==row['sha256']
        save(doc,folder.parent/(pid+'-check.json'))
        save(result,Path('intake')/(pid+'-source.json'))
        assert read(pid)['rows']==info['rows']
if __name__=='__main__':

    pid=sys.argv[1]
    assert re.fullmatch(r'C[1-5]T[1-4]P[1-3]',pid) and pid not in ('C3T1P1','C5T1P1','C5T1P2')
    cfg=json.loads((B/'逐篇合成.json').read_text())
    assert pid in cfg['ids']
    if not (B/(pid+'.txt')).is_file():
        proof(pid,cfg.get('proof_overrides',{}).get(pid,cfg['proof']))
    from pairproof import prove_pairs
    code='-'.join(pid[1::2])
    src,=(B/'已排版').glob(f'{code} */01 *.pdf')
    pairs=prove_pairs(read(pid),src)
    if (B/(pid+'.txt')).is_file():
        reference,=[r for r in json.loads((B/'同色逐页复核.json').read_bytes()) if r['篇号']==pid]
        assert reference==pairs,(pid,pairs)
    assert not pairs['疑似不同色'] and pairs['PDF摘要']==sha(src)
    pull(pid,cfg['run'],boundaries=cfg.get('boundaries'),acronyms=cfg.get('acronyms'),part_runs=cfg.get('part_runs'))
