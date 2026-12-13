"""Only spend a film runner on lessons for which all files have arrived."""
import json,os,time,re,subprocess
from pathlib import Path
B=Path(__file__).resolve().parent
def available(run):
    base='repos/'+os.environ['GITHUB_REPOSITORY']+'/actions/runs/'+str(run)
    def get(tail):
        return json.loads(subprocess.check_output(['gh','api',base+tail]))
    info=get('')
    assert info['head_branch']=='codex/ielts-reading-5-1'
    names=set()
    for page in range(1,6):
        items=get(f'/artifacts?per_page=100&page={page}')['artifacts']
        names.update(a['name'] for a in items if not a['expired'] and a.get('digest') and a.get('size_in_bytes')
                     and not (run==49017450964 and info['conclusion']!='success'))
        if len(items)<100:break
    return names,info['status']=='completed'

def source_run(d,pid,part):
    return d.get('part_runs',{}).get(f'reading-{pid}-{part}',d['run'])

def eligible(d,manual,assets):
    ready=[]
    for pid in d['ids']:
        if not all(f'reading-{pid}-{part}' in assets[source_run(d,pid,part)] for part in range(3)):continue
        if pid=='C5T4P2' and d['run']==48970887658 and 'glass-ending-C5T4P2' not in assets[48990109166]:continue
        if pid not in manual and 'proof-'+pid not in assets[d.get('proof_overrides',{}).get(pid,d['proof'])]:continue
        if pid in d['boundaries'] and 'corrected-boundaries' not in assets[d['boundaries'][pid]]:continue
        if pid=='C1T4P2' and 'corrected-boundaries' not in assets[d['boundaries'][pid+'-12']]:continue
        if pid=='C2T2P1' and any('corrected-boundaries' not in assets[d['boundaries'][key]] for key in ('letters','subject')):continue
        if pid=='C3T2P3' and 'corrected-boundaries' not in assets[d['boundaries']['role']]:continue
        if pid=='C5T3P3' and ('corrected-ai-phrases' not in assets[d['acronyms']['ai']] or 'corrected-hal' not in assets[d['acronyms']['hal']]):continue
        ready.append(pid)
    return ready

def main():
    d=json.loads((B/'逐篇合成.json').read_text())
    assert 0<len(d['ids'])==len(set(d['ids']))<=60 and all(re.fullmatch(r'C[1-5]T[1-4]P[1-3]',i) for i in d['ids'])
    manual={f.stem for f in B.glob('C?T?P?.txt')}
    assert not {'C5T1P1','C5T1P2','C3T1P1'}&set(d['ids'])
    runs={d['run']}
    for pid in d['ids']:
        runs.update(source_run(d,pid,part) for part in range(3))
        if pid=='C5T4P2' and d['run']==48970887658:runs.add(48990109166)
        if pid not in manual:runs.add(d.get('proof_overrides',{}).get(pid,d['proof']))
        if pid in d['boundaries']:runs.add(d['boundaries'][pid])
        if pid=='C1T4P2':runs.add(d['boundaries'][pid+'-12'])
        if pid=='C2T2P1':runs.update(d['boundaries'][k] for k in ('letters','subject'))
        if pid=='C3T2P3':runs.add(d['boundaries']['role'])
        if pid=='C5T3P3':runs.update(d['acronyms'].values())
    assert not set(d['ids']) & set(d.get('待核译文',[]))
    done=set();assets={};ready=[];last=None
    stop=time.monotonic()+325*60
    while time.monotonic()<stop:
        for run in runs-done:
            try:
                assets[run],closed=available(run)
                if closed:done.add(run)
            except subprocess.CalledProcessError:print('retry after next interval',run)
        if set(assets)==runs:
            ready=eligible(d,manual,assets)
            progress=tuple(map(lambda x:len(assets[x]),sorted(runs)))+(len(ready),)
            if progress!=last:
                print('附文件的完整篇号',ready,'附件数',dict(zip(sorted(runs),progress)))
                last=progress
            if len(ready)==len(d['ids']) or runs==done:break
        time.sleep(145)
    assert set(assets)==runs
    waiting=[p for p in d['ids'] if p not in ready]
    print('仅取回附件齐备的篇目，仍待上游',waiting)
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:print('ids='+json.dumps(ready),file=out)
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as out:
        print('进入合成检查',len(ready),'篇。仍待附件',len(waiting),'篇。',*waiting,file=out)
if __name__=='__main__':main()
