"""Recheck the three downloaded ZIPs against the approved course and the published file order."""
from corpus import HERE, lessons, sha
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import csv, json, argparse, re

def check_files(p, names, checksums):
    with ZipFile(p) as z:
        assert z.namelist()==names, p.name
        assert len(set(names))==len(names)==len(checksums)
        for name in names:
            h=sha256()
            with z.open(name) as member:
                for chunk in iter(lambda: member.read(1024*1024),b''):
                    h.update(chunk)
            assert h.hexdigest()==checksums[name],name
    print(f'{p.name}  {len(names)} files  {p.stat().st_size} bytes  {sha(p)}')

def check(pdfs, shop, video):
    ts=lessons()
    index=list(csv.DictReader((HERE/'题目索引.csv').read_text(encoding='utf-8-sig').splitlines()))
    assert len(index)==len(ts)
    for i,t in zip(index,ts):
        assert (i['套次'],i['文件夹'],i['内容签名'])==(t['id'],t['name'],t['sig'])
        assert (i['题源'],i['原卷SHA256'])==(t['source']['pdf'],t['source']['sha256'])
        assert int(i['对译单元'])==len(t['lines']) and int(i['右栏词组'])==sum(len(l['pairs']) for l in t['lines'])
    assert sum(int(i['同款页'])+int(i['讲义页']) for i in index)==477
    names=[f"{t['name']}/{t['name']} · {label}.pdf" for t in ts for label in ['视频同款','逐句拆解讲义']]
    hashes={x.split('  ',1)[1]:x[:64] for x in (HERE/'讲义发布清单.sha256').read_text().splitlines()}
    check_files(pdfs,names,hashes)
    names=['视频封面/CET4-16x9.jpg','视频封面/CET4-4x3.jpg']+[f'商品图/{i:02d}.jpg' for i in range(1,6)]+['视频投稿.txt','小店商品.txt']
    check_files(shop,names,{n:sha(HERE/'B站'/Path(n).name) for n in names})
    lines=(HERE/'B站/视频投稿.txt').read_text().splitlines()
    parts=[(line[:7],part) for line in lines if re.match(r'^20\d\d\.\d\d ',line) for part in line[7:].strip().split('｜')]
    assert parts==[(t['id'][:4]+'.'+t['id'][4:6],f"P{t['num']:02d} {t['title']}") for t in ts]
    if video:
        entries=json.loads((HERE/'视频送审.json').read_text())
        records=json.loads((HERE/'音画终审记录.json').read_text())
        assert list(entries)==[t['id'] for t in ts]==[r['id'] for r in records]
        for t,r in zip(ts,records):
            e=entries[t['id']]
            assert (e['sig'],e['sha'],e['name'])==(t['sig'],r['sha'],t['name']+'.mp4')
            assert r['cert']['speaker']=='Aiden' and r['resolution']==[3840,2160]
            assert r['name']==e['name'] and r['sig']==e['sig'] and r['board']==sha(HERE/'board.pdf')
            assert [s['text'] for s in r['segments']]==[l['en'] for l in t['lines']]
        check_files(video,[r['name'] for r in records],{r['name']:r['sha'] for r in records})
        print('Matched 42 films to 42 original papers, 84 PDFs and all 42 Bilibili part numbers.')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for arg in ['pdfs','shop','video']:
        ap.add_argument(arg,type=Path)
    check(**vars(ap.parse_args()))
