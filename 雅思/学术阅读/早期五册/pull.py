"""Restore only SHA-bound audio from the named run on this branch; no cross-lesson fallbacks."""
from pathlib import Path
import sys,json,os,subprocess,zipfile,hashlib,time
from lesson5 import B,read,sha
BASE='repos/'+os.environ.get('GITHUB_REPOSITORY','AlienCodes/university-entrance-examination')+'/actions/'
def get(path):
    for trial in range(5):
        try:return json.loads(subprocess.check_output(['gh','api',BASE+path]))
        except subprocess.CalledProcessError:
            if trial==4:raise
            time.sleep(4*(trial+1))
def patched(pid,number,run,root):
    from boundaries import HOTEL_LETTERS,ARCHITECTURE
    letters=pid=='C2T2P1' and number in HOTEL_LETTERS
    architecture=pid=='C1T1P3' and number in ARCHITECTURE
    if architecture:assert (root/pid/f'{number:03}.flac').is_file()
    if letters:assert (root/pid/f'{number:03}.flac').is_file()
    ai=pid=='C5T3P3'
    workflow='ai' if ai else ('heading' if pid=='C3T2P3' else 'breaks')
    name='corrected-ai-phrases' if ai else 'corrected-boundaries'
    tourism=pid=='C1T2P3' and number in (21,22)
    if tourism:workflow='tourism'
    if (pid,number)==('C1T1P1',11):workflow='fire'
    if pid=='C1T4P2' and number in (5,9,12):
        assert (root/pid/f'{number:03}.flac').is_file()
        workflow='recruitment'
    if architecture:workflow='architecture'
    if letters:workflow='subject' if number==5 else 'letters'
    if pid=='C3T4P2' and number in (3,28):
        assert (root/pid/f'{number:03}.flac').is_file()
        workflow='suffrage-check'
    if (pid,number)==('C1T3P3',25):
        assert (root/pid/'025.flac').is_file()
        workflow='bailyn'
    if (pid,number)==('C5T3P2',24):
        assert (root/pid/'024.flac').is_file()
        workflow='delta'
    if (pid,number)==('C2T3P3',6):
        assert (root/pid/f'{number:03}.flac').is_file()
        workflow='scanners'
    if (pid,number)==('C4T2P2',20):
        assert (root/pid/f'{number:03}.flac').is_file()
        workflow='clinics'
    if pid=='C1T4P3' and number in (8,32):
        assert (root/pid/f'{number:03}.flac').is_file()
        workflow='population'
    if (pid,number)==('C2T2P2',24):
        assert (root/pid/'024.flac').exists()
        workflow='languages'
    if (pid,number)==('C2T2P1',24):workflow='hotel'
    if (pid,number)==('C3T2P3',9):workflow='role'
    if (pid,number)==('C4T4P2',13):workflow='tylor'
    if pid=='C1T1P2' and number in (13,14):workflow='zoo'
    if (pid,number)==('C2T3P1',7):workflow='nursing'
    if (pid,number)==('C4T1P3',29):workflow='soft'
    if pid=='C5T2P2' and number in (8,14):workflow='laugh'
    if (pid,number)==('C2T1P2',13):workflow='health'
    if pid=='C2T1P3' and number in (17,29):workflow='children'
    if ai and number==43:workflow,name='hal','corrected-hal'
    assert get(f'runs/{run}')['path']==f'.github/workflows/ielts-5-1-{workflow}.yml'
    assert get(f'runs/{run}')['head_branch']=='codex/ielts-reading-5-1'
    [a]=[r for r in get(f'runs/{run}/artifacts?per_page=100')['artifacts']
         if r['name']==name and not r['expired']]
    pack=Path(str(a['id'])+'.zip')
    for trial in range(4):
        if pack.exists() and 'sha256:'+sha(pack)==a['digest']:break
        with pack.open('wb') as out:
            rc=subprocess.run(['gh','api',BASE+f"artifacts/{a['id']}/zip"],stdout=out)
        if rc.returncode==0 and 'sha256:'+sha(pack)==a['digest']:break
        time.sleep(4)
    assert 'sha256:'+sha(pack)==a['digest']
    path=root/pid/f'{number:03}.flac'
    with zipfile.ZipFile(pack) as z:
        assert z.testzip() is None
        blob=z.read(pid+'/'+path.name)
        meta=z.read(pid+'/'+path.with_suffix('.json').name)
    note=json.loads(meta)
    row=read(pid)['rows'][number-1]
    assert note['n']==number==row['n'] and note['text']==row['en'] and note['k']==f'{pid}-{number}'
    assert note['sha']==hashlib.sha256(blob).hexdigest() and len(note['clips'])==(1 if ai or letters or architecture or tourism or (pid=='C1T4P2' and number in (9,12)) or (pid,number) in {('C1T3P3',25),('C5T3P2',24),('C3T4P2',3),('C3T4P2',28),('C2T3P3',6),('C4T2P2',20),('C1T4P3',8),('C1T4P3',32),('C2T2P2',24),('C2T2P1',24),('C3T2P3',9),('C4T4P2',13),('C1T1P2',13),('C1T1P2',14),('C2T3P1',7),('C4T1P3',29),('C5T2P2',8),('C5T2P2',14),('C2T1P3',17),('C2T1P3',29),('C2T1P2',13)} else 2)
    from boundaries import accepted
    assert accepted(pid,number,note['diff'],note['asr'])
    if path.exists():
        old=json.loads(path.with_suffix('.json').read_text())
        assert old['sha']==sha(path)
        if (pid,number)==('C1T1P1',11):
            from read import spell,v
            assert old['sha']=='8b2977782fa6cfac30b0e3aab603e47a8d2c8cb1e9edad3cb712310e64487a34'
            assert old['text'].replace('years ago In Arctic','years ago. In Arctic')==row['en']
            assert note['clips'][0]['cue'].endswith('years ago.') and note['clips'][1]['cue'].startswith('In Arctic')
            assert note['read']==spell(row['en']) and not v.diff(note['read'],' '.join(t['cue'] for t in note['clips']))
            assert note['gap']==.52
        elif tourism:
            from read import spell,v
            original=json.loads((B/'备选'/f'{pid}.json').read_text())[number-1]['en']
            assert old['text']==original!=row['en'] and note['read']==spell(row['en'])
            assert v.diff(note['read'],note['asr'])==note['diff']
            assert 'contemporary Americans' in read(pid)['rows'][21]['en']
            assert note['speaker']==old['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
        elif pid=='C1T4P2':
            from boundaries import RECRUITMENT
            from read import v,spell
            assert old['sha']==RECRUITMENT[number]
            assert note['speaker']==old['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
            assert note['read']==spell(row['en']) and v.diff(note['read'],note['asr'])==note['diff']
            assert not v.diff(note['read'],' '.join(c['cue'] for c in note['clips']))
            if number==5:
                assert old['text'].replace('public sectors Dr','public sectors. Dr')==row['en']
                assert note['clips'][0]['cue'].endswith('public sectors.') and note['gap']==.49
            else:assert old['text']==row['en']
        elif architecture:
            from read import v,spell
            assert old['sha']==ARCHITECTURE[number] and old['text']==row['en']
            assert note['read']==spell(row['en']) and v.diff(note['read'],note['asr'])==note['diff']
            assert ('seemed to offer' if number==23 else 'reflects a growing') in note['asr'].lower()
            assert not v.diff(note['read'],note['clips'][0]['cue'])
        elif letters:
            from read import v,reading_cue,spell
            assert old['sha']==HOTEL_LETTERS[number] and old['text']==row['en']
            cue=reading_cue(pid,row['en'])
            if number==5:
                from boundaries import hotel_five
                assert hotel_five(note['asr'])
                cue=cue.replace('A H I decided','AHI decided')
            assert note['read']==spell(row['en']) and note['clips'][0]['cue']==spell(cue)
            assert v.diff(note['read'],note['asr'])==note['diff']
        elif pid=='C3T4P2' and number in (3,28):
            from read import spell,v
            assert old['sha']=={3:'aa521c51cd22941d4721021538b64fb2676c8c3737a2756dfd46e07555474b5d',
                                28:'8eeeb727af5be91ff3f00126d2c84f2b09cb51f27ae6248032552669269ee01e'}[number]
            assert old['text']==json.loads((B/'备选'/f'{pid}.json').read_bytes())[number-1]['en']!=row['en']
            assert note['read']==spell(row['en'])==note['clips'][0]['cue']
            assert old['speaker']==note['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
            assert not note['diff'] and not v.diff(note['read'],note['asr'])
            if number==3:assert note['read'].endswith('nineteen oh six to nineteen fourteen.')
            else:assert 'the bills of enfranchisement of 1918 and 1928' in row['en']
        elif (pid,number)==('C1T3P3',25):
            from read import v,spell
            assert old['sha']=='ed5e0781ea3ab89a03185f5c1e473b2e8fe9df234fa2cda6f9993ad0f52fe78f'
            assert old['text']==row['en']==note['text'] and note['read']==spell(row['en'])
            assert note['sha']=='b950e0b8ae3291dba1159b581d061d3462794685067907e86b598698408295a5' and note['clips'][0]['cue']=="Lot-ta Baylin of Massachusetts Institute of Technology adds that many corporate managers find it difficult to measure the contribution of their underlings to a firm's well-being, so they use the number of hours worked as a proxy for output."
            assert old['speaker']==note['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
            assert note['diff']==v.diff(note['read'],note['asr'])
        elif (pid,number)==('C5T3P2',24):
            from read import spell,v
            assert old['sha']=='bff418914ae8d12ef9263dbdc47871de9cb1d45f332c88e64864f0093ea0145a'
            assert old['text']==row['en']==note['text'] and old['sha']!=note['sha']
            assert note['read']==spell(row['en']) and note['read'].startswith('Lead from engines')
            assert note['clips'][0]['cue']=='Led'+note['read'][4:]
            assert old['speaker']==note['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
            assert not note['diff'] and not v.diff(note['read'],note['asr'])
        elif (pid,number)==('C2T3P3',6):
            from read import spell,v
            assert old['sha']=='8549ddc70ed4dd76f57288459989faf5872f33d63c7a8783ca9161e4b972acb5'
            assert old['text']==row['en']==note['text'] and old['sha']!=note['sha']
            assert note['read']==spell(row['en'])==note['clips'][0]['cue']
            assert old['speaker']==note['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
            assert v.diff(note['read'],note['asr'])==note['diff']
        elif (pid,number)==('C4T2P2',20):
            from read import spell,v
            assert old['sha']=='28d7a932f1844a02a826c0c2d91eb8c06c92d5fc754506329a4a2615ed6bc695'
            assert old['text']==row['en']==note['text'] and old['diff']==[['therapists','therapist']]
            assert note['read']==spell(row['en'])==note['clips'][0]['cue']
            assert old['speaker']==note['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
            assert not note['diff'] and not v.diff(note['read'],note['asr'])
        elif pid=='C1T4P3' and number in (8,32):
            from read import spell,v
            assert old['sha']=={8:'1d00af4be45e8ea62ac39a61fc78e10d58c66b10885e3718f8e6b11f5bffbb3c',
                                32:'40feb48c03db9c14984038badf9a2da40d91bef5c8984d26e2c85a77fd40ceae'}[number]
            src=json.loads((B/'备选'/f'{pid}.json').read_bytes())[number-1]['en']
            assert old['text']==src!=row['en']
            assert old['speaker']==note['speaker']=='Aiden' and note['profile']==old['profile']==v.IDENTITY
            assert note['read']==spell(row['en'])==note['clips'][0]['cue']
            assert v.diff(note['read'],note['asr'])==note['diff']==[]
            if number==32:assert 'is logged' in note['asr'].lower()
        elif (pid,number)==('C2T2P2',24):
            from read import v,spell
            assert old['sha']=='fabfa4a6c9b381765884f8abba3a5c1520ceaff7b3f0317e808e34381c9e49cf'
            assert old['text']==row['en'] and note['read']==spell(row['en'])
            assert note['profile']==old['profile']==v.IDENTITY and note['speaker']==old['speaker']=='Aiden'
            assert accepted(pid,number,[],note['clips'][0]['cue'])
            assert v.diff(note['read'],note['asr'])==note['diff']
        elif (pid,number)==('C2T3P1',7):
            assert old['text']==row['en'] and ['used','use'] in old['diff'] and not note['diff']
        elif (pid,number)==('C4T1P3',29):
            assert old['text']==row['en'] and old['diff']==[['soft','sa']] and not note['diff']
            assert old['sha']=='c34cd7075326fb57357e6fc3710a6887d46da42b67e22d1af00bf5cff41fb4d9'
        elif (pid,number)==('C2T1P2',13):
            assert old['sha']=='2ac7503bf46d89fcbbe9204602a986a84e091a2181526a3312ac7e37b4f1a7f2'
            assert old['text'].replace('increase the risk','increase risk')==row['en']
            assert 'increase risk of disease' in note['asr'].lower()
        elif pid=='C2T1P3' and number in (17,29):
            original=json.loads((B/'备选'/f'{pid}.json').read_text())[number-1]['en']
            assert original==old['text'] and original!=row['en'] and not note['diff']
            if number==29:assert 'five-year-olds' in row['en'] and 'seventy-two point five' in note['read']
        elif (pid,number)==('C5T2P2',14):
            assert old['text']==row['en'] and old['diff']==[['kant and','canton']] and not note['diff']
            assert old['sha']=='8da31a12e757162000ee48abb73a139ff51b5773b8d50ebb37f7d13546524d5e'
        elif (pid,number)==('C5T2P2',8):
            assert old['text']==row['en']=='Hah!' and old['diff']==[['hah','huh']]
            assert old['sha']=='26e9e5de7db3223dda6faa8d3b0d9d94c698213fb7b317cbd42361f3f7411cca'
            assert note['asr'].strip().casefold().rstrip('!.') in ('ha','hah')
        else:assert old['text']!=row['en'] or (ai and number==43)
    path.write_bytes(blob)
    path.with_suffix('.json').write_bytes(meta)
    print('Verified replacement',pid,number,note['sha'])
def add_ending(run,folder):
    pid='C5T4P2'
    info=get(f'runs/{run}')
    assert info['head_branch']=='codex/ielts-reading-5-1' and info['path']=='.github/workflows/ielts-5-1-glass.yml'
    [a]=[r for r in get(f'runs/{run}/artifacts?per_page=100')['artifacts']
         if r['name']=='glass-ending-C5T4P2' and not r['expired']]
    package=Path(str(a['id'])+'.zip')
    for trial in range(4):
        with package.open('wb') as f:
            rc=subprocess.run(['gh','api',BASE+f"artifacts/{a['id']}/zip"],stdout=f)
        if rc.returncode==0 and 'sha256:'+sha(package)==a['digest']:break
        time.sleep(5)
    assert 'sha256:'+sha(package)==a['digest']
    import_ending(package,folder,read(pid)['rows'])

def import_ending(package,folder,rows):
    pid='C5T4P2'
    assert len(rows)==46 and {int(f.stem) for f in folder.glob('*.flac')}==set(range(1,38))
    data={}
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None
        for n in range(38,47):
            path=f'{pid}/{n:03}'
            blob=z.read(path+'.flac');meta=z.read(path+'.json')
            t=json.loads(meta)
            assert t['n']==n and t['k']==f'{pid}-{n}' and t['text']==rows[n-1]['en']
            assert t['speaker']=='Aiden' and hashlib.sha256(blob).hexdigest()==t['sha']
            data[f'{n:03}.flac']=blob;data[f'{n:03}.json']=meta
    assert all(not (folder/f).exists() for f in data)
    for f,b in data.items():(folder/f).write_bytes(b)

def pull(pid,run,missing=(),boundaries=None,acronyms=None,part_runs=None):
    root=Path('source')
    root.mkdir(exist_ok=True)
    name=f'reading-{pid}-'
    info=get(f'runs/{run}')
    assert info['head_branch']=='codex/ielts-reading-5-1' and info['path']==('.github/workflows/ielts-5-1-history.yml' if pid=='C3T1P1' else '.github/workflows/ielts-5-1-aiden.yml'),info['path']
    wanted={name+str(i):(part_runs or {}).get(name+str(i),run) for i in range(3)}
    for extra in set(wanted.values())-{run}:
        recovery=get(f'runs/{extra}')
        assert recovery['head_branch']==info['head_branch'] and recovery['path']=='.github/workflows/ielts-5-1-recover.yml'
    for _ in range(128):
        jobs=[]
        for src in set(wanted.values()):
            for page in range(1,4):
                batch=get(f'runs/{src}/artifacts?per_page=100&page={page}')['artifacts']
                jobs.extend(a for a in batch if wanted.get(a['name'])==src and not a['expired'] and a.get('digest') and a.get('size_in_bytes'))
                if len(batch)<100:break
        if len(jobs)==3:break
        if all(get(f'runs/{src}')['status']=='completed' for src in set(wanted.values())):raise ValueError(('Missing audio',pid))
        print(pid,'awaiting verified recording',len(jobs),flush=True)
        time.sleep(45)
    assert {a['name'] for a in jobs}=={name+str(i) for i in range(3)}
    for a in jobs:
        p=Path(str(a['id'])+'.zip')
        for trial in range(4):
            with p.open('wb') as f:rc=subprocess.run(['gh','api',BASE+f"artifacts/{a['id']}/zip"],stdout=f).returncode
            if rc==0 and 'sha256:'+sha(p)==a['digest']:break
            time.sleep(4)
        assert 'sha256:'+sha(p)==a['digest']
        with zipfile.ZipFile(p) as z:
            for f in z.namelist():
                path=Path(f)
                assert '..' not in path.parts and len(path.parts)<=2 and not path.is_absolute()
                if f.endswith('/'):continue
                assert path.suffix in ['.json','.flac'] and path.stem.isdigit()
                dst=root/pid/path.name
                dst.parent.mkdir(exist_ok=True)
                assert not dst.exists()
                dst.write_bytes(z.read(f))
    if boundaries:
        from boundaries import CUTS
        if pid=='C1T4P2':
            patched(pid,9,boundaries[pid],root)
            patched(pid,12,boundaries[pid+'-12'],root)
        if pid=='C3T4P2':
            for n in (3,28):patched(pid,n,boundaries[pid],root)
        if pid=='C1T3P3':patched(pid,25,boundaries[pid],root)
        if pid=='C5T3P2' and pid in boundaries:patched(pid,24,boundaries[pid],root)
        if pid=='C2T3P3':patched(pid,6,boundaries[pid],root)
        if pid=='C4T2P2':patched(pid,20,boundaries[pid],root)
        if pid=='C1T4P3':
            for n in (8,32):patched(pid,n,boundaries[pid],root)
        if pid=='C2T2P2':patched(pid,24,boundaries[pid],root)
        if pid=='C2T1P2':patched(pid,13,boundaries[pid],root)
        if pid=='C2T1P3':
            for n in (17,29):patched(pid,n,boundaries[pid],root)
        if pid=='C5T2P2':
            for n in (8,14):patched(pid,n,boundaries[pid],root)
        if pid=='C4T1P3':patched(pid,29,boundaries[pid],root)
        if pid=='C2T3P1':patched(pid,7,boundaries[pid],root)
        if pid=='C1T1P3':patched(pid,35,boundaries[pid],root)
        if pid=='C1T2P3':
            for n in (21,22):patched(pid,n,boundaries[pid],root)
        if pid=='C1T1P2':
            for n in (13,14):patched(pid,n,boundaries[pid],root)
        if pid=='C4T4P2':patched(pid,13,boundaries[pid],root)
        if pid=='C2T2P1':
            from boundaries import HOTEL_LETTERS
            patched(pid,24,boundaries[pid],root)
            for n in HOTEL_LETTERS:patched(pid,n,boundaries['subject' if n==5 else 'letters'],root)
        if pid=='C3T2P3':patched(pid,9,boundaries['role'],root)
        if pid in CUTS:patched(pid,CUTS[pid][0],boundaries[pid],root)
    if acronyms and pid=='C5T3P3':
        from boundaries import AI_RETAKES
        for n in AI_RETAKES:patched(pid,n,acronyms['hal' if n==43 else 'ai'],root)
    if pid=='C5T4P2' and run==48970887658:
        add_ending(48990109166,root/pid)
    if run==48970887658:
        from reviewed import install,install_reviewed
        install(pid,root)
        install_reviewed(pid,root)
        if pid in ('C3T4P1','C1T3P2','C1T1P3'):
            from remaining_takes import install as apply_corrections
            apply_corrections(pid,root)
        if pid=='C3T2P2':
            from reviewed import install_environment
            install_environment(root)
        if pid=='C4T2P3':
            from reviewed import align_dog_gesture
            align_dog_gesture(root)
        if pid=='C5T2P2':
            from reviewed import join_language_understanding
            join_language_understanding(root)
        if pid=='C2T4P3':
            from reviewed import shorten_genome_pauses
            shorten_genome_pauses(root)
        if pid in ('C5T3P1','C5T4P1','C3T4P3','C4T4P1','C2T4P3'):
            from reviewed import clean_education_and_tourism
            clean_education_and_tourism(pid,root)
        if pid=='C1T3P3':
            from reviewed import clean_work_pauses
            clean_work_pauses(root)
        if pid=='C1T4P1':
            # Only the intake in the break before the repeated word "glass".
            from reviewed import _clean_gaps
            _clean_gaps(root,pid,{32:('419b3cec7d4182d65ea6c235db2cf7fa6b76a0f028071213f12c9793c1c4697c',4260,4454)})
        if pid=='C4T3P3':
            from reviewed import space_substitution_frame,remove_observer_tail
            remove_observer_tail(root)
            space_substitution_frame(root)
        if pid=="C3T4P2":
            # Heard a short intake between "Davison" and "throwing".
            from reviewed import _clean_gaps
            _clean_gaps(root,pid,{27:('ac2ee8aab6784bdfe58dd1fbef631e4ac7c4c7183688569eeec95db60fee8162',4297,4550)})
        if pid=="C4T1P2":
            from reviewed import clean_whale_pauses
            clean_whale_pauses(root)
        if pid=="C2T4P2":
            from reviewed import clean_picture_pauses
            clean_picture_pauses(root)
        if pid=="C1T3P1":
            from reviewed import clean_spoken_restart
            clean_spoken_restart(root)
    required=set(range(1,len(read(pid)['rows'])+1))
    assert set(missing) <= required and len(set(missing))==len(missing)
    assert {int(p.stem) for p in (root/pid).glob('*.flac')}==required-set(missing)
if __name__=='__main__':pull(sys.argv[1],int(sys.argv[2]))
