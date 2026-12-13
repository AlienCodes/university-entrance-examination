"""Archive only the never-released first proof of the London example."""
from lesson5 import B,sha,save
import json,subprocess as sp,shutil

def retire(cfg, queue):
    pid='C3T4P1'
    assert cfg['replace_unpublished']==pid and list(cfg['review'])==[pid]
    load=lambda p: json.loads((B/p).read_bytes())
    old=load('空气污染校订.json')['retired']
    assert old in load('退回成片.json')
    assert old not in str(load('视频续包.json'))
    assert all(p['file']!='3-4-1.mp4' for p in load('视频续包.json')['files'])
    assert queue['已合成']['49135158494']==[pid,'C1T3P2'] and not queue['待核译文']
    assert cfg['prior']==49137777529 and cfg['previous']==['C1T1P3']
    media=load('交付/逐篇终审/C3T4P1/C3T4P1-media.json')
    assert media['run']==49135158494 and media['sha']==old
    previous=load('同款先行/C3T4P1.json')
    check=load('已排版/C3T4P1-check.json')
    pdf=media['pdf']
    assert pdf==previous['pdf']==check['files'][0]['sha256']=='5017857e9af473d96a37e2c9972a2dddb27de5507f1a3f32bf8382ebc5f1ee61'
    loc,=list((B/'已排版').glob('3-4-1 *'))
    assert loc.is_dir() and len(check['files'])==4
    for v in check['files']:assert sha(loc/v['file'])==v['sha256']
    zipname='已排版/IELTS-3-4-1-Reading-PDF.zip'
    assert sha(B/zipname)==check['archive']['sha256']
    archive=B/'交付'/'退回预审'/'49135158494'
    assert not archive.exists()
    original=['交付/逐篇终审/C3T4P1','交付/C3T4P1-timing.json','交付/录音回读/C3T4P1','同款先行/C3T4P1.json','已排版/C3T4P1-check.json',zipname,str(loc.relative_to(B))]
    for fn in original:
        p=B/fn
        assert p.exists()
        target=archive/fn
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.move(str(p), str(target))
        sp.run(['git','add','--sparse','-Af','--',str(p),str(target)],check=True)
    pairs=load('同色逐页复核.json')
    assert [a for a in pairs if a['篇号']==pid]==[previous['pairs']]
    pairs.remove(previous['pairs'])
    save(pairs,B/'同色逐页复核.json')
    queue['已合成']['49135158494'].remove(pid)
    queue['待核译文'].append(pid)
    save(queue,B/'逐篇合成.json')
