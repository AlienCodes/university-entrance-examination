"""Join isolated retries only when the entire original part is present."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

BASE = Path(__file__).resolve().parent
PROFILE = '296054ef9e80398b81d00abff6dd2a297c3c34ff45f45f671675a2bb80533b3a'
OLD_SHA = 'd254ec1f32632a1c50b9333da6b40445db6d62ff0c0df78ead02d9ab29dd045f'


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(pid, part, output=Path('readings'), previous=Path('previous.zip')):
    assert (pid,part) in {('C3T4P2',0),('C1T3P3',0),('C5T2P2',1),('C4T3P2',1),('C4T4P2',2)}
    rows=json.loads((BASE/'备选'/f'{pid}.json').read_text())
    en=sum(json.loads((BASE.parent/'原稿'/f'{pid}.json').read_text())['paragraphs'],[])
    assert [r['en'] for r in rows]==en
    folder=output/pid
    if pid=='C5T2P2':
        assert digest(previous)==OLD_SHA
        with zipfile.ZipFile(previous) as z:
            assert sorted(z.namelist())==[f'{pid}/{n:03d}.{fmt}' for n in (2,5) for fmt in ('flac','json')]
            for name in z.namelist():
                f=output/name
                assert not f.exists()
                f.write_bytes(z.read(name))
    expected={f'{n:03d}.{fmt}' for n in range(part+1,len(en)+1,3) for fmt in ('flac','json')}
    assert {p.name for p in folder.iterdir()}==expected,expected-{p.name for p in folder.iterdir()}
    assert list(output.iterdir())==[folder]
    for n in range(part+1,len(en)+1,3):
        f=folder/f'{n:03d}.flac'
        r=json.loads(f.with_suffix('.json').read_text())
        assert (r['k'],r['n'],r['p'],r['text'])==(f'{pid}-{n}',n,rows[n-1]['p'],en[n-1])
        assert r['profile']==PROFILE and r['speaker']=='Aiden'
        assert r['read'] and r['asr'] and isinstance(r['diff'],list)
        assert digest(f)==r['sha'] and f.read_bytes()[:4]==b'fLaC'
        print(r['k'],r['diff'],r['sha'])


if __name__=='__main__':
    verify(sys.argv[1],int(sys.argv[2]))
