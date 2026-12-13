"""Allow an independently checked 01 PDF to start rendering before the study booklets.

Only the exact file with the recorded text, paper, audio reference and pair report
can take this route. publish.py still requires a complete, verified four-PDF ZIP.
"""
from lesson5 import B, read, save, sha
from pathlib import Path
import json,re,sys

def data(p):
    return json.loads(p.read_bytes())

def pending(pid):
    return B/'同款先行'/(pid+'.json')

def inspect(pid):
    from pairproof import prove_pairs
    from translation_review import audit
    assert re.fullmatch('C[1-5]T[1-4]P[1-3]',pid)
    doc=read(pid)
    name='-'.join(pid[1::2])+' '+doc['title_zh']
    pdf=B/'已排版'/name/'01 视频同款精读.pdf'
    assert (B/(pid+'.txt')).is_file() and pdf.exists()
    assert not (B/'已排版'/(pid+'-check.json')).exists()
    result=audit(pid,None,None,None,{})
    assert result['阶段']=='手工定稿' and not result['提示'],result
    pairs=prove_pairs(doc,pdf)
    assert pairs['PDF摘要']==sha(pdf) and not pairs['同形位置'] and not pairs['疑似不同色']
    assert pairs['页数']==result['屏']+1 and pairs['同页词组']==result['组']
    return dict(id=pid,source=doc['source_sha256'],manuscript=sha(B/(pid+'.txt')),
                pages=pairs['页数'],pdf=sha(pdf),audit=result,pairs=pairs)

def verify(pid,src):
    rec=data(pending(pid))
    assert rec['id']==pid and rec['pdf']==sha(src)==rec['pairs']['PDF摘要']
    assert rec['source']==data(B/'题本'/(pid+'.json'))['source_sha256']
    assert rec['manuscript']==sha(B/(pid+'.txt'))
    assert rec['audit']==data(B/'逐篇译校.json')['逐篇'][pid] and not rec['audit']['提示']
    assert rec['pages']==len(read(pid)['rows'])+1==rec['pairs']['页数']
    assert rec['pairs']==next(r for r in data(B/'同色逐页复核.json') if r['篇号']==pid)
    return rec

def main(pids,prior,note):
    from collections import Counter
    assert 0<len(pids)==len(set(pids))<=20
    queue=B/'逐篇合成.json'
    c=data(queue)
    assert str(prior) not in c['已合成']
    c['已合成'][str(prior)]=c['ids']
    done=set(sum(c['已合成'].values(),[]))
    assert done.isdisjoint(pids) and set(pids)<=set(c['待核译文'])
    pairs=B/'同色逐页复核.json'
    a=data(pairs)
    audit=B/'逐篇译校.json'
    z=data(audit)
    proofs=B/'交付/校样回读.json'
    prev=data(proofs)
    readback=data(B/'交付/十七篇实片回读.json')['逐篇']
    new={}
    for pid in pids:
        assert pid not in new and not pending(pid).exists()
        assert not any(row['篇号']==pid for row in a)
        rec=inspect(pid)
        if pid=='C3T4P1':
            # This passage never had a draft film. Bind it directly to the
            # verified paper and the four-way sentence correction record.
            assert pid not in prev['逐篇'] and pid not in readback
            assert rec['audit']['屏']==38 and rec['audit']['组']==177
            assert set(data(B/'交付'/'末三篇底本校读.json')['逐篇'][pid]['转录'][0])=={'链接','blob'}
            from remaining_takes import index
            takes=index()
            assert {v['meta']['n'] for v in takes.values() if v['meta']['k'].startswith(pid+'-')}=={2,13,34}
            item={'状态':'无旧校样，直接从原卷及逐句核验的录音制作','屏':38,'原卷':rec['source']}
        else:
            item=prev['逐篇'].pop(pid)
            assert item['合成报告内MP4']==readback[pid]['母片']
            assert item['片审输入']==sha(B/'片审输入'/(pid+'.json'))
            assert item['屏']==rec['audit']['屏']
            assert len(item['附件'])==2
        c['待核译文'].remove(pid)
        z['逐篇'][pid]=rec['audit']
        a.append(rec['pairs'])
        rec['旧校样']=item
        new[pid]=rec
    v=z['逐篇'].values()
    z.update(词组数=sum(y['组']for y in v),阶段分布=dict(Counter(y['阶段']for y in v)),提示屏数=sum(len(y['提示'])for y in v))
    c.update(ids=pids,revision=note)
    assert set(c['待核译文'])==set(prev['逐篇'])|({'C3T4P1'}-done-set(pids))
    save(sorted(a,key=lambda v:v['篇号']),pairs)
    save(z,audit)
    save(prev,proofs)
    for pid,rec in new.items():
        save(rec,pending(pid))
        verify(pid,next((B/'已排版').glob('-'.join(pid[1::2])+' */01 *.pdf')))
    save(c,queue)

if __name__=='__main__':
    main(sys.argv[3:],int(sys.argv[1]),sys.argv[2])
