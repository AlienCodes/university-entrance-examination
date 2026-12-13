"""Match only public movie assets to the exact handout, manuscript and final audio record."""
from pathlib import Path
import json
from lesson5 import read,sha

B=Path(__file__).resolve().parent
def load(p):
    return json.loads((B/p).read_bytes())

def verify(movies,books):
    by_id={s['篇号']:s for s in load('同色逐页复核.json')}
    assert len(by_id)==len(load('同色逐页复核.json'))
    out=[]
    for spec in movies:
        code=spec['file'].removesuffix('.mp4')
        pid='C%sT%sP%s'%tuple(code.split('-'))
        timing=load('交付/'+pid+'-timing.json')
        d=read(pid)
        row,=[f for f in books['files'] if f['source'].startswith('已排版/'+code+' ') and f['name'].endswith('/01 视频同款精读.pdf')]
        pdf=by_id[pid]
        assert pid in books['ids'] and not pdf['疑似不同色']
        assert row['sha256']==sha(B/row['source'])==timing['source_pdf_sha256']==pdf['PDF摘要']
        assert timing['film_sha256']==spec['sha256'] and not timing.get('preview')
        assert timing['actual']['checks']==len(d['rows'])+1==pdf['页数']
        assert timing['actual']['max_error']<3
        assert (timing['actual']['width'],timing['actual']['height'],timing['actual']['fps'])==(3840,2160,30)
        assert pdf['同页词组']==sum(len(r['v']) for r in d['rows'])
        for stage in ('master','encoded','final_audio'):
            s=timing[stage]
            assert s['certificate']['passed'] and s['loudness']['breath_count']==0
        assert timing['encoded']['certificate']['mp3_sha256']==timing['final_audio']['certificate']['mp3_sha256']
        for source,voice in zip(d['rows'],timing['sentences'],strict=True):
            assert voice['n']==source['n'] and voice['k']==pid+'-'+str(source['n'])
            assert voice['text']==source['en'] and voice['speaker']=='Aiden' and voice['corr']>.988
        out.append(dict(篇号=pid,视频=spec['file'],讲义=row['name'],画面SHA256=row['sha256'],成片SHA256=spec['sha256']))
    assert len({e['篇号'] for e in out})==len(movies)
    return out

if __name__=='__main__':
    movies=load('视频合集.json')['files']
    books=load('讲义合集.json')
    pairs=verify(movies,books)
    print('已核对',len(pairs),'部，各自的精读 PDF、正文、Aiden 音轨报告与发布清单相符。')
