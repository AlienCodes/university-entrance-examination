"""Compile the 4K reading from the delivered PDF and checksum-bound spoken sentences."""
from lesson5 import *
from read import spell
import voice as V
from voice import np,sf,HZ
from PIL import Image
import fitz,math,os,tempfile,io,gc
from projection import decode,pages,encode,finalvideo
def reconcile_silent_edits(pid,r,m):
    if pid=='C1T1P1' and r['n']==28 and m['text']!=r['en']:
        assert m['text'].replace('smoldering','smouldering')==r['en']
        assert m['read']==spell(m['text']) and m['read'].replace('smoldering','smouldering')==spell(r['en'])
        assert not V.diff(m['read'],m['asr'])
        m.update(recorded_text=m['text'],recorded_read=m['read'],text=r['en'],read=spell(r['en']))
        return
    # The original segments were recorded before these typographic edits.
    # Never allow other texts or actual spoken-word changes through this path.
    if m['text']==r['en'] or r['n'] not in {'C3T4P1':(5,33),'C1T3P2':(14,32,43),'C4T2P3':(17,38,39,41,45,48),'C2T4P3':(33,),'C4T4P1':(5,27),'C3T3P3':(22,29),'C1T3P3':(24,),'C4T3P3':(14,),'C3T4P2':(26,),'C4T2P2':(3,7,18,27,31),'C1T4P2':(25,26),'C4T4P3':(2,),'C3T1P3':(14,23),'C2T4P1':(1,12),'C1T2P3':(14,15,16,20,23,25,28),'C2T1P1':(43,), 'C2T1P2':(22,32), 'C2T3P1':(39,41),'C4T4P2':(2,20,28),'C3T4P3':(1,22,31,42), 'C1T2P1':(8,12,18), 'C5T2P3':(8,), 'C4T1P1':(5,17,39,40), 'C4T2P1':(11,22,26,37,44), 'C3T1P2':(22,), 'C4T3P1':(32,), 'C1T1P2':(20,21)}.get(pid,()):return
    raw=json.loads((B/'备选'/f'{pid}.json').read_text())
    assert raw[r['n']-1]['en']==m['text'] and select(pid,raw)[r['n']-1]['en']==r['en']
    assert spell(m['text'])==m['read'] and not V.diff(m['read'],spell(r['en']))
    m.update(recorded_text=m['text'],recorded_read=m['read'],text=r['en'],read=spell(r['en']))

def mix(d,root,tmp):
    pid=d['pid'];items=[];parts=[]
    def blank(t):return np.zeros(round(t*HZ),'float32')
    start=2.45
    parts.append(blank(start))
    cursor=len(parts[0])
    for i,r in enumerate(d['rows']):
        f=root/pid/f"{r['n']:03}.flac"
        m=json.loads(f.with_suffix('.json').read_text())
        reconcile_silent_edits(pid,r,m)
        if pid=='C2T1P1' and r['n']==38 and m['text']!=r['en']:
            original=json.loads((B/'备选'/f'{pid}.json').read_text())[37]['en']
            assert m['text']==original and original.replace('in diametre.','in diameter.')==r['en']
            assert spell(original)==m['read'] and m['read'].replace('in diametre.','in diameter.')==spell(r['en'])
            # Keep the old take only if the ASR on this recording heard the book's actual word.
            assert not [a for a in V.diff(spell(r['en']),m['asr']) if a!=['metres','meters']]
            m.update(recorded_text=m['text'],recorded_read=m['read'],text=r['en'],read=spell(r['en']))
        if pid=='C1T1P2' and r['n']>=15 and m['p']==r['p']+1:
            m.update(recorded_p=m['p'],p=r['p'])
        if pid=='C1T1P2':assert m['p']==r['p']
        if pid=='C5T2P1' and r['n']==7 and m['text']!=r['en']:
            # The supplied PDF has a left quote before thermosetting. It is silent.
            assert m['text'].replace('Others are thermosetting','Others are ‘thermosetting')==r['en']
            assert spell(m['text'])==spell(r['en'])==m['read']
            m.update(recorded_text=m['text'],text=r['en'])
        assert (m['n'],m['text'],m['sha'],m['read'],m['profile'])==(i+1,r['en'],sha(f),spell(r['en']),V.IDENTITY)
        assert m['speaker']==V.SPEAKER and m['k']==f'{pid}-{i+1}'
        x,hz=sf.read(f,dtype='float32')
        assert hz==HZ and np.isfinite(x).all() and x.ndim==1 and np.max(abs(x))>.02
        if i:
            pad=blank(.98 if r['p']!=items[-1]['p'] else .75)
            parts.append(pad)
            cursor+=len(pad)
        m.update(start=cursor/HZ,end=(cursor+len(x))/HZ)
        items.append(m);parts.append(x);cursor+=len(x)
    parts.append(blank(2))
    x=np.concatenate(parts)
    del parts
    for k in [4,5,3,6,2,7,1,0]:
        checked,errors=V.master_aac(x,items,k,tmp/'voice.m4a',decode)
        print('LEVEL / AAC',k,errors,flush=True)
        if not errors:return checked
    raise ValueError(errors)
def assemble(pid,root,tmp,dest):
    d=read(pid)
    code=f"{d['book']}-{d['test']}-{d['passage']}"
    src=next((B/'已排版').glob(f'{code} */01 *.pdf'))
    check=src.parent.parent/f'{pid}-check.json'
    if check.is_file():
        doc=json.loads(check.read_text())
        assert doc['files'][0]['sha256']==sha(src)
    else:
        from video_ready import verify
        verify(pid,src)
    render(d,root,tmp,dest,src,code)

def render(d,root,tmp,dest,src,code,*,preview=False):
    pid=d['pid']
    assert code=='-'.join(pid[1::2])
    dest.mkdir(exist_ok=True,parents=True)
    p=dest/(code+'.mp4')
    meta=mix(d,root,tmp)
    if preview:meta.update(preview=True)
    save(meta,dest/(pid+'-timing.json'))
    states,thumbs=pages(src,meta,tmp)
    encode(tmp,p,states,meta)
    actual=finalvideo(p,states,thumbs)
    pcm=decode(p)
    assert hashlib.sha256(pcm).hexdigest()==meta['pcm']
    qa,_,errors=V.proof(pcm,meta['sentences'])
    assert not errors,errors
    assert qa['certificate']['mp3_sha256']==meta['encoded']['certificate']['mp3_sha256']
    assert qa['loudness']==meta['encoded']['loudness']
    findings=[]
    for m in meta['sentences']:
        a,b=[round(m[t]*HZ) for t in ['start','end']]
        text=V.hear(pcm[a:b])
        edits=V.diff(m['read'],text)
        print('MP4',m['n'],text,edits,flush=True)
        assert text
        m.update(final_text=text,final_diff=edits)
        if edits:findings.append(m['n'])
    meta.update(final_audio=qa,actual=actual,film_sha256=sha(p),source_pdf_sha256=sha(src),review=findings)
    save(meta,dest/(pid+'-timing.json'))
    print(actual,findings)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        assemble(sys.argv[1],Path(sys.argv[2]),Path(tmp),Path(sys.argv[3]))
