"""Bind two replacement lines to the source layer and to the two old recordings."""
from pathlib import Path
import json,re,sys,subprocess,hashlib,zipfile
from precision import B,spell,v,select
import precision
pid='C2T4P3'
key=sys.argv[1]
assert key in ('C2T4P3-10','C2T4P3-19')
n=int(key.split('-')[-1])
raw=json.loads((B/'备选'/f'{pid}.json').read_bytes())
pages=json.loads((B.parent/'审校/sources/C2/T4P3/source-pages.json').read_bytes())
lines=select(pid,raw)
for i in [10,19,33]:
    pg=44 if i==33 else 43
    source,=[p for p in pages if p['pdf_page']==pg]
    text=' '.join(t[4] for t in source['native_blocks'])
    clean=re.sub(r'\s+',' ',re.sub(r'-\s+','-',text))
    assert lines[i-1]['en'].replace('’',"'") in clean and lines[i-1]['en']!=raw[i-1]['en']
assert [t['n'] for t,u in zip(raw,lines,strict=True) if t['en']!=u['en']]==[10,19,33]
p=Path('old.zip')
with p.open('wb') as out:
    subprocess.run(['gh','api','repos/AlienCodes/university-entrance-examination/actions/artifacts/16627307058/zip'],stdout=out,check=True)
assert hashlib.sha256(p.read_bytes()).hexdigest()=='71b9829389565c49421a7c98b2fad0f8ed6c82cfdfaef33a08d30068fe77b7e7'
with zipfile.ZipFile(p) as z:
    def data(ext):
        at,=[s for s in z.namelist() if Path(s).name==f'{n:03}.{ext}']
        return z.read(at)
    old=json.loads(data('json'))
    assert old['text']==raw[n-1]['en'] and old['sha']==hashlib.sha256(data('flac')).hexdigest()
    assert old['k']==key and old['speaker']=='Aiden' and old['profile']==v.IDENTITY
precision.OLD[key]=old['sha']
print('BASE-SHA',key,old['sha'])
precision.cues=lambda k,t:[t,t,t]
precision.run(key)
for file in Path('auditions').glob('*/*.json'):
    record=json.loads(file.read_bytes())
    assert record['previous']==old['sha'] and record['text']==lines[n-1]['en']
