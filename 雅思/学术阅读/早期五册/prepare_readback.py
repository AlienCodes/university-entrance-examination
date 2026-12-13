"""Prove the new lecture pages and actual spoken inputs. Never publish or mark a film accepted here."""
import json,subprocess as sp,os,tempfile
from pathlib import Path
from lesson5 import B,read,save,sha
from print5 import board
from translation_review import audit
from video_ready import main as stage, verify
from pull import pull
from film import reconcile_silent_edits, V, spell, sf, np
from align import checks

branch=os.environ['GITHUB_REF_NAME']
assert branch=='codex/ielts-reading-5-1' and os.environ['GITHUB_REPOSITORY']=='AlienCodes/university-entrance-examination'
load=lambda p:json.loads((B/p).read_bytes())
cfg=load('复核同款请求.json')
queue=load('逐篇合成.json')
prior=cfg['prior']
assert queue['ids']==cfg['previous'] and str(prior) not in queue['已合成']
if cfg.get('replace_unpublished'):
    from archive_air import retire
    retire(cfg,queue)
assert set(cfg['review'])<=set(queue['待核译文'])
assert checks('It may fall in May.','它在5月下降。',[('in May','在5月')])
assert checks('It may fall in May, then rise.','它在5月下降，随后上升。',[('in May','在5月')])
assert not checks('It falls in May, then rises.','它在5月下降，随后上升。',[('in May','在5月')])
for duration,ok,wrong in [('2:05:42','2小时5分42秒','2小时50分42秒'),('2:55:18','2小时55分18秒','2小时55分81秒')]:
    assert not checks(duration,ok,[(duration,ok)])
    assert checks(duration,wrong,[(duration,wrong)])
    assert checks(duration,ok,[(duration,wrong)])
assert checks('1999 2:05:42','1998年2小时5分42秒',[('2:05:42','2小时5分42秒')])
period=[('mid-1980s','20世纪80年代中期')]
assert not checks('In the mid-1980s, the idea gained currency.','20世纪80年代中期，这一看法逐渐流行起来。',period)
assert checks('In the mid-1980s, the idea gained currency.','20世纪80年代初，这一看法逐渐流行起来。',period)
assert checks('In the mid-1980s, the idea gained currency.','20世纪80年代中期，这一看法逐渐流行起来。',[('1980s','20世纪80年代')])
assert checks('In the mid-1980s, a 1999 prediction was made.','20世纪80年代中期，有人对1998年作出预测。',period)
paired_en='His aim is to understand not only humour but language understanding and reasoning in machines.'
paired_zh='他的目的既是为了理解幽默，也是为了弄清机器如何理解语言和进行推理。'
paired_terms=[('understand not only humour','既是为了理解幽默')]
assert not checks(paired_en,paired_zh,paired_terms)
assert checks(paired_en,paired_zh.split('，')[0]+'。',paired_terms)
assert checks(paired_en,paired_zh,[('understand not only humour','理解幽默')])
assert checks('He does not agree. '+paired_en,paired_zh,paired_terms)
assert checks('He has only one aim. '+paired_en,paired_zh,paired_terms)
# Positive and negative checks for durations, clock time and May as a calendar month.
for span,target,bad in [('for the last 3,500 million years','在过去35亿年间','在过去35万年间'),
                          ('over 3,500 million years','按 35 亿年的时间','按 35 万年的时间'),
                          ('over 500,000 years','在50万年间','在5万年间'),
                          ('7.49 a.m.','上午 7 点 49 分','上午 7 点 48 分'),
                          ('8 May, 1902','1902 年 5 月 8 日','1902 年 6 月 8 日')]:
    assert not checks(span,target,[(span,target)])
    assert checks(span,bad,[(span,bad)])
    assert checks(span,target,[(span,bad)])
assert checks('It may happen on 8 May, 1902','1902 年 5 月 8 日发生。',[('8 May, 1902','1902 年 5 月 8 日')])
assert checks('Over 500 species survived over 500,000 years.','500个物种在50万年间存活。',[('over 500,000 years','在50万年间')])
inputs=[]
if 'C3T2P2' in cfg['review']:
    import hashlib,zipfile,io
    folder=B/'交付'/'环境管理补录回读'
    proof=load('交付/环境管理补录回读/CD复听.json')
    assert proof['run']==49122633423 and set(proof['records'])=={'C3T2P2/015-0','C3T2P2/036-0'}
    for key,item in proof['records'].items():
        a=item['artifact']
        dst=folder/(key.split('/')[1][:3]+'.flac')
        if not dst.exists():
            raw=sp.check_output(['gh','api','repos/AlienCodes/university-entrance-examination/actions/artifacts/'+str(a['id'])+'/zip'])
            assert len(raw)==a['bytes'] and hashlib.sha256(raw).hexdigest()==a['sha']
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                assert json.loads(z.read(key+'.json'))==item['meta']
                dst.write_bytes(z.read(key+'.flac'))
            inputs.append(dst)
        assert sha(dst)==item['meta']['sha']
    for row in read('C3T2P2')['rows']:
        if row['n'] in (10,11,24,41,42):
            import re
            assert not checks(row['en'],row['zh'],row['v'])
            broken=re.sub(r'70年代|80年代|1万','60年代',row['zh'],count=1)
            assert broken!=row['zh'] and checks(row['en'],broken,row['v'])
if set(cfg['review']) & {'C3T4P1','C1T3P2','C1T1P3'}:
    from remaining_takes import fetch
    inputs.extend(fetch(cfg['review']))
for pid,wanted in cfg['review'].items():
    doc=read(pid)
    assert doc['pid']==pid
    info=audit(pid,None,None,None,{})
    print('AUDIT',pid,info)
    assert not info['提示'] and info['阶段']=='手工定稿'
    loc=B/'已排版'/('-'.join(pid[1::2])+' '+doc['title_zh'])
    loc.mkdir(exist_ok=True,parents=True)
    src=loc/'01 视频同款精读.pdf'
    assert not src.exists()
    meta=board(doc,src)
    pull(pid,queue['run'],boundaries=queue['boundaries'],acronyms=queue['acronyms'],part_runs=queue['part_runs'])
    raw=Path('source')/pid
    actual=[]
    proofs=B/'交付'/'录音回读'/pid
    proofs.mkdir(exist_ok=True,parents=True)
    for row in doc['rows']:
        n=row['n']
        flac=raw/f'{n:03}.flac'
        m=json.loads(flac.with_suffix('.json').read_bytes())
        reconcile_silent_edits(pid,row,m)
        assert m['k']==pid+'-'+str(n) and m['profile']==V.IDENTITY and m['speaker']=='Aiden'
        assert m['sha']==sha(flac) and m['text']==row['en'] and m['read']==spell(row['en'])
        x,hz=sf.read(flac,dtype='float32')
        assert np.isfinite(x).all() and x.ndim==1 and hz==48000
        spoken=V.hear(x)
        dif=V.diff(m['read'],spoken)
        log=dict(n=n,text=m['text'],sha=m['sha'],heard=spoken,diff=dif)
        assert spoken and len(x)>hz/6
        if n in wanted or dif:
            print('LISTEN',pid,n,dif,spoken)
            wav=proofs/f'{n:03}.wav'
            sp.run(['ffmpeg','-loglevel','error','-i',str(flac),'-ar','24000','-ac','1','-c:a','pcm_s16le',str(wav)],check=True)
            inputs.append(wav)
            log.update(listen=sha(wav))
        actual.append(log)
    for k,v in cfg['required'].items():
        if k.startswith(pid+'-'):assert actual[int(k.split('-')[1])-1]['sha']==v
    report=proofs/'同款与分句.json'
    save(dict(印本=doc['source_sha256'],讲义=meta,译校=info,录音=actual),report)
    inputs.extend([report,src,B/'同款先行'/(pid+'.json')])
if cfg.get('listen_environment'):
    from environment_readback import readback
    inputs.extend(readback())
stage(list(cfg['review']),prior,cfg['note'])
inputs.extend(B/p for p in ['逐篇合成.json','同色逐页复核.json','逐篇译校.json','交付/校样回读.json'])
for pid in cfg['review']:
    status=verify(pid,next((B/'已排版').glob('-'.join(pid[1::2])+' */01 *.pdf')))
    print('BIND',pid,status['pdf'],status['audit'])
for path in inputs:assert path.is_file() and path.is_relative_to(B)
sp.run(['git','add','--sparse','-f','--',*map(str,inputs)],check=True)
sp.run(['git','config','user.name','github-actions[bot]'],check=True)
sp.run(['git','config','user.email','41898282+github-actions[bot]@users.noreply.github.com'],check=True)
sp.run(['git','commit','-qm','保留待复听的同款 PDF、录音核验与逐篇合成预备清单'],check=True)
sp.run(['git','push','origin','HEAD:refs/heads/'+branch],check=True)
print('待复听，未触发正式合成。复听后通过专用提交更新逐篇合成.json的说明。')
