"""Rerecord only identified sentences. Leave the script and every other take unchanged."""
from read import *
from lesson5 import read,sha,save
from pull import pull
def retake(pid,root,numbers):
    d=read(pid)
    for n in numbers:
        row=d['rows'][n-1];f=root/pid/f'{n:03d}.flac'
        old=json.loads(f.with_suffix('.json').read_text())
        assert old['text']==row['en'] and old['sha']==sha(f) and n==row['n']
        expected=spell(row['en']);k=f'{pid}-{n}'
        options=[expected.replace('teacher-subject','teacher subject'),expected.replace('teacher-subject','teacher, subject'),expected]
        for a in range(6):
            cue=options[a%len(options)]
            assert not v.diff(expected,cue)
            seed=old['seed']+1212+7*a
            x=v.record(cue,k,seed)
            text=v.hear(x)
            diff=v.diff(expected,text)
            print(k,a,text,diff,flush=True)
            if diff or v.breath_check(x,v.HZ) or not .9<len(expected.split())/(len(x)/v.HZ)<3.8:continue
            v.sf.write(f,x,v.HZ,subtype='PCM_24')
            save(dict(k=k,n=n,p=row['p'],text=row['en'],read=expected,spoken_cue=cue,seed=seed,asr=text,diff=diff,profile=v.IDENTITY,speaker=v.SPEAKER,sha=sha(f),replaces=old['sha']),f.with_suffix('.json'))
            break
        else:raise ValueError((k,'本句尚未通过，保留原件'))
if __name__=='__main__':
    pid='C5T1P2'
    pull(pid,48959708578)
    ids=json.loads((B/'补录.json').read_text())[pid]
    for f in sorted((Path('source')/pid).glob('*.json')):
        m=json.loads(f.read_text())
        if m['n'] not in ids and m['diff'] and any(a=='' and b=='s' for a,b in m['diff']) and 'teacher-subject' in m['text']:
            ids.append(m['n'])
    retake(pid,Path('source'),ids)
