"""Check the reviewed MP4 itself and pin listening decisions to the exact audio."""
from corpus import *
import io,os,subprocess,zipfile,tempfile,sys,csv
from 交付 import store,digest
sys.path.insert(0,str(ROOT/'tools/tts'))
import 合格证 as cert
SPEAKER='Aiden'
VOICE='296054ef9e80398b81d00abff6dd2a297c3c34ff45f45f671675a2bb80533b3a'
WEIGHTS='0c0e3051f131929182e2c023b9537f8b1c68adfe'
def inspect(t,path,manual):
    k=t['id'];f=path/(t['name']+'.mp4');meta=path/(k+'.json');q=json.loads(meta.read_text())
    assert q['sig']==t['sig'] and q['id']==k and q['name']==f.name and q['board']==sha(HERE/'board.pdf')
    assert sha(f)==q['sha'] and q['cert']['sha']==sha(path/(k+'.flac'))
    assert q['cert']['speaker']==SPEAKER and q['cert']['profile']==VOICE and q['cert']['revision']==WEIGHTS
    for src in ('master','aac_proof'):
        c=q[src]
        assert c['clause_check']==cert.CHAIN and not cert.cert_problems(c['certificate'],c['loudness'])
        if src=='master':assert c['certificate']['mp3_sha256']==q['cert']['sha']
    v,a=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))['streams']
    assert (v['width'],v['height'],v['r_frame_rate'],a['sample_rate'],v['codec_name'],a['codec_name'])==(3840,2160,'30/1','48000','h264','aac')
    assert q['resolution']==[3840,2160] and q['fps']==30 and abs(float(a['duration'])-float(v['duration']))<.06
    assert abs(q['seconds']-float(a['duration']))<.001 and abs(q['final_lufs']+16)<=.7 and q['peak_db']<=-1 and q['breaths']==0 and q['buzz_db']<=3
    qs=q['segments']; assert len(qs)==len(t['lines'])
    assert abs(qs[0]['start']-7.8)<1/48000 and abs(float(a['duration'])-qs[-1]['end']-2)<.04
    assert q['frames']==int(v['nb_frames'])==q['cuts'][-1]
    assert q['cuts']==[0,45]+[round((s['start']-.3)*30) for s in qs]+[q['frames']]
    assert len(q['picture_mae'])==2*(2+len(qs)) and max(q['picture_mae'])<7
    issues=[]
    changed=json.loads((HERE/'读音.json').read_text())
    pause_edits=json.loads((HERE/'停顿.json').read_text())
    for j,(l,s) in enumerate(zip(t['lines'],qs)):
        key=f'{k}:{j+1}'
        assert s['k']==key and s['text']==l['en'] and s['correlation']>.987 and s['asr'].strip() and s['parts']
        if j:assert abs(s['start']-qs[j-1]['end']-.8)<1/48000
        assert s['end']>s['start']
        if key in pause_edits:
            assert pause_edits[key]==dict(sha=s['sha'],silences=s['silences_removed'])
        if key in changed:
            assert changed[key]=={'en':l['en'],'say':s['read']},key
        if s['edits'] or s['raw_edits'] or key in changed:
            evidence=manual.get(key,{})
            if evidence.get('sha')!=q['sha'] or evidence.get('asr')!=s['asr'] or not evidence.get('note','').strip():
                issues.append([key,s['edits'],s['raw_edits']])
    return f,q,issues
def examine(cache,all_done):
    ts=lessons()
    manual=json.loads((HERE/'听审记录.json').read_text())
    found={};marked=set();unresolved=[]
    select=HERE/'指定成片.json'
    expected=json.loads(select.read_text()) if select.is_file() else {}
    changes=json.loads((HERE/'读音.json').read_text())
    pauses=json.loads((HERE/'停顿.json').read_text())
    records=[]
    report=[]
    for t in ts:
        k=t['id']
        candidates=sorted(cache.glob('*/films/'+k+'/'+k+'.json'),key=lambda p:-int(p.parents[2].name))
        ok=False
        for c in candidates:
            if k in expected and int(c.parents[2].name)!=expected[k]:continue
            raw=json.loads(c.read_text())
            if 'aac_proof' not in raw:continue
            if any(s['silences_removed']!=pauses[s['k']]['silences'] if 'silences_removed' in s else s['k'] in pauses for s in raw['segments']):continue
            if any(changes.get(s['k'],{}).get('say',s['read'])!=s['read'] for s in raw['segments']):continue
            f,q,issues=inspect(t,c.parent,manual)
            jar=c.parents[2]
            art_id=int(jar.name)
            if issues:
                unresolved.extend(issues)
                break
            found[k]=dict(artifact=art_id,archive=(jar/'sha').read_text().strip(),sha=q['sha'],meta=sha(c),sig=t['sig'],name=f.name)
            scores=q['aac_proof']['loudness']
            report.append([t['name'],q['cert']['speaker'],len(q['segments']),q['seconds'],q['final_lufs'],scores['short_term_std_lu'],scores['clause_tail_min_db'],q['breaths'],q['buzz_db'],q['sha']])
            records.append(q)
            for s in q['segments']:
                if s['k'] in manual:marked.add(s['k'])
            ok=True
            break
    print('accepted',len(found),'outstanding edits',len(unresolved))
    for issue in unresolved:print(*issue)
    if all_done:
        assert len(found)==42 and not unresolved and marked==set(manual)
        assert set(changes)<=marked
        if expected:assert all(found[k]['artifact']==art for k,art in expected.items())
        assert len(set(id['artifact'] for id in found.values()))==42
        assert len(set(id['sha'] for id in found.values()))==42
        with (HERE/'成片核对.csv').open('w',encoding='utf-8-sig') as fp:
            w=csv.writer(fp,lineterminator='\n')
            w.writerow(['篇目','音色','对译单元','秒','音轨LUFS','短时波动LU','最弱尾音落差dB','换气声检测处数','目标频点最大突起dB','成片SHA256'])
            w.writerows(report)
        (HERE/'音画终审记录.json').write_text(json.dumps(records,ensure_ascii=False,indent=1)+'\n')
        (HERE/'视频送审.json').write_text(json.dumps(found,ensure_ascii=False,indent=1)+'\n')
def pull(d):
    ts=lessons()
    manual=json.loads((HERE/'听审记录.json').read_text())
    entries=json.loads((HERE/'视频送审.json').read_text())
    assert list(entries)==[t['id'] for t in ts]
    approved=json.loads((HERE/'音画终审记录.json').read_text())
    assert [q['id'] for q in approved]==list(entries)
    assert len({r['sha'] for r in entries.values()})==42
    d.mkdir(exist_ok=True,parents=True);files=[]
    with tempfile.TemporaryDirectory() as td:
        wd=Path(td)
        for t in ts:
            k=t['id'];r=entries[k]
            assert r['sig']==t['sig'] and str(r['artifact']).isdigit()
            z=wd/'incoming.zip';path=wd/'films'/k;path.mkdir(parents=True)
            with z.open('wb') as h:
                for attempt in range(3):
                    h.seek(0)
                    h.truncate()
                    p=subprocess.run(['gh','api',f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{r['artifact']}/zip"],stdout=h)
                    h.flush()
                    if p.returncode==0 and sha(z)==r['archive']:break
                    if attempt<2:
                        import time
                        time.sleep(2**(attempt+1))
            assert sha(z)==r['archive']
            with zipfile.ZipFile(z) as data:
                for name in (k+'.json',k+'.flac',t['name']+'.mp4'):
                    (path/name).write_bytes(data.read('films/'+k+'/'+name))
            f,q,issues=inspect(t,path,manual)
            assert q==approved[t['num']-1] and r['name']==f.name
            assert r['sha']==q['sha'] and r['meta']==sha(path/(k+'.json')) and not issues
            files.append((f.name,f));print(k,f.name,q['sha'],flush=True)
        store(d/'CET4-Translation-Aiden-4K-201806-202606.zip',files)
if __name__=='__main__':
    if sys.argv[1]=='pull':pull(Path(sys.argv[2]))
    else:examine(Path(sys.argv[2]),sys.argv[1]=='approve')
