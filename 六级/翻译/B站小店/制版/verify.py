"""Check sample provenance, the text of every listing entry, and the five upload files."""
import csv,re,zipfile,hashlib,subprocess
from pathlib import Path
import fitz
folder=Path(__file__).resolve().parents[1]
root=folder.parent
def clean(s):return ''.join(s.split())
rows=list(csv.DictReader((root/'CET6-Translation-Index.csv').open(encoding='utf-8-sig')))
dates={}
for t in rows:dates.setdefault(t['场次'].split()[0],[]).append(t['题目'])
desc=(folder/'商品简介.txt').read_text()
assert [l for l in desc.splitlines() if re.match(r'^20\d\d年',l)]==[d+'｜'+'、'.join(lst) for d,lst in dates.items()]
for kw in ['每个视频对应一个文件夹，每套两份 PDF','虚拟商品一旦售出，无法退款','不含视频','2021.06—最新']:
    assert kw in desc
assert not re.search(r'(31|62)\s*(套|个|份)',desc)
copy=(root/'B站投稿'/'视频简介-最新.txt').read_text()
assert len(copy.replace('\n','\r\n').encode('utf-16-le'))//2<=2000
assert [(str(i).zfill(2),r['题目']) for i,r in enumerate(rows,1)]==re.findall('^P([0-9]{2}) ([^｜\\n]+)｜',copy,re.M)
assert [p[2:] for p in copy.splitlines() if p.startswith('📅 ')]==list(dates)
b=fitz.open(root/'board.pdf')
g=fitz.open(root/'guide.pdf')
assert int(rows[13]['同款PDF起始页'])+6==110
assert int(rows[0]['讲义起始页'])+1==5
assert all(clean(x) in clean(b[109].get_text()) for x in ['The straight stem of bamboo symbolizes integrity.', '笔直','正直的品格'])
assert all(clean(x) in clean(g[4].get_text()) for x in ['has given more patients access to high-quality healthcare resources','近年来','抓住句意','组织英文'])
assert all(clean(x) in clean(g[int(rows[7]['讲义起始页'])+2].get_text()) for x in ['more than 50 billion cubic meters','Since water began flowing in 2014','has diverted'])
names=[f'{n:02}.jpg' for n in range(1,6)]
out=folder/'CET6-Shop-5.zip'
assert len({hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in names})==5
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
    for name in names:
        p=folder/name
        assert subprocess.check_output(['identify','-format','%m %wx%h',str(p)])==b'JPEG 1254x1254'
        assert p.stat().st_size<2_000_000
        entry=zipfile.ZipInfo(name,(2026,12,12,0,0,0))
        entry.external_attr=0o100644<<16
        z.writestr(entry,p.read_bytes())
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None and z.namelist()==names
    assert all(z.read(n)==(folder/n).read_bytes() for n in names)
print(out.name,out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest(),len(rows),len(dates))
