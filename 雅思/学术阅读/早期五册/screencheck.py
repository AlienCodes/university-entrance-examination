"""Render a private video proof from a locked bilingual text. No student releases here."""
from lesson5 import B,read,save,sha
from pairproof import prove_pairs
from print5 import board
from pathlib import Path
import re,sys,json,hashlib

def check(pid,output):
    assert re.fullmatch(r'C[1-5]T[1-4]P[1-3]',pid)
    cfg=json.loads((B/'逐篇合成.json').read_bytes())
    plan=json.loads((B/'视频校样.json').read_bytes())
    assert pid in plan and pid in cfg['待核译文'] and pid not in cfg['ids']
    assert all(pid not in v for v in cfg['已合成'].values())
    assert not (B/f'{pid}.txt').exists() and not (B/'校稿'/f'{pid}.json').exists()
    code='-'.join(pid[1::2])
    assert not list((B/'已排版').glob(code+' *')) and not (B/'已排版'/f'{pid}-check.json').exists()
    data=B/'片审输入'/f'{pid}.json'
    assert sha(data)==plan[pid]['sha256']
    v=json.loads(data.read_bytes())
    proof=read(pid,v)
    rpt=json.loads((B/'逐篇译校.json').read_bytes())['逐篇'][pid]
    assert rpt['阶段'] in ('已取回校样','逐句订正待排审') and set(rpt['提示'])==set(plan[pid]['复查'])
    if rpt['阶段']=='逐句订正待排审':
        assert rpt['指纹']==plan[pid]['译稿']
        revised=json.loads((B/'逐句订正.json').read_bytes())[pid]
        assert set(revised)=={str(n) for n in range(1,len(v)+1)}
    body=[[r['n'],r['p'],r['en'],r['zh'],r['v']] for r in proof['rows']]
    assert hashlib.sha256(json.dumps(body,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()==rpt['指纹']
    edits=json.loads((B/'逐句订正.json').read_bytes()).get(pid,{})
    for n,s in edits.items():
        r=v[int(n)-1]
        assert r['zh']+'|'+'|'.join(a+'='+b for a,b in r['v'])==s
    assert len(v)==rpt['屏'] and sum(len(r['v']) for r in v)==rpt['组']
    output.mkdir(parents=True,exist_ok=True)
    pdf=output/'01 视频同款精读.pdf'
    layout=board(proof,pdf)
    pairs=prove_pairs(proof,pdf)
    assert not pairs['疑似不同色'] and not pairs['同形位置']
    assert pairs['PDF摘要']==layout['sha256'] and pairs['同页词组']==rpt['组']
    save(dict(stage='视频校样待逐篇终审',article=pid,source=plan[pid],layout=layout,pairs=pairs),output/'screen.json')
    return cfg,proof,pdf

def main(pid):
    from pull import pull
    from film import render
    from tempfile import TemporaryDirectory
    cfg,doc,pdf=check(pid,Path('screen'))
    # Only the ephemeral runner uses this input. No four-booklet report is fabricated.
    save(json.loads((B/'片审输入'/f'{pid}.json').read_bytes()),B/'校稿'/f'{pid}.json')
    assert read(pid)['rows']==doc['rows']
    pull(pid,cfg['run'],boundaries=cfg['boundaries'],acronyms=cfg['acronyms'],part_runs=cfg['part_runs'])
    if '--prepare-only' in sys.argv:
        return
    with TemporaryDirectory() as tmp:
        render(doc,Path('source'),Path(tmp),Path('film'),pdf,'-'.join(pid[1::2]),preview=True)
def finish(pid):
    from film import render
    from tempfile import TemporaryDirectory
    pdf=Path('screen/01 视频同款精读.pdf')
    info=json.loads(Path('screen/screen.json').read_bytes())
    assert info['article']==pid and sha(pdf)==info['layout']['sha256']==info['pairs']['PDF摘要']
    assert info['source']==json.loads((B/'视频校样.json').read_bytes())[pid]
    assert sha(B/'片审输入'/f'{pid}.json')==info['source']['sha256']
    doc=read(pid)
    assert doc['rows']==read(pid,json.loads((B/'片审输入'/f'{pid}.json').read_bytes()))['rows']
    with TemporaryDirectory() as tmp:
        render(doc,Path('source'),Path(tmp),Path('film'),pdf,'-'.join(pid[1::2]),preview=True)

if __name__=='__main__':
    if '--finish' in sys.argv:finish(sys.argv[1])
    else:main(sys.argv[1])
