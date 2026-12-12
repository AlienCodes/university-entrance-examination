"""Package only vetted film directories. No text is retyped for the standalone files."""
import csv,io,tempfile,zipfile,subprocess as sp,shutil,sys,hashlib,json
from pathlib import Path
from corpus import *
from guide import paren,readnotes
from board import norm,verify_slides
import fitz
sys.path.insert(0,str(ROOT/'tools'/'tts'))
import 合格证 as cert
def audit_film(t,f,idx):
    k=t['id'];q=json.loads((f/(k+'.json')).read_text());mp=f/q['name'];mp3=f/(k+'.mp3')
    assert q['name']==t['name']+'.mp4'
    assert q['id']==k and q['sig']==t['sig'] and q['board']==idx['sha']
    assert q['sha']==sha(mp)
    assert not cert.cert_problems(q['cert'])
    assert q['cert']['mp3_sha256']==sha(mp3)
    assert q['resolution']==[3840,2160] and q['fps']==30
    assert len(q['picture_mae'])==2*(len(t['lines'])+2) and max(q['picture_mae'])<7
    seg=q['segments']
    assert [z['text'] for z in seg]==[l['en'] for l in t['lines']]
    assert min(z['correlation'] for z in seg)>.987 and all(z['asr'] for z in seg)
    assert q['breaths']==0 and q['buzz_db']<=3 and abs(q['final_lufs']+16)<.7 and q['peak_db']<=-1
    assert all(abs(b['start']-a['end']-.8)<.005 for a,b in zip(seg,seg[1:]))
    assert q['cuts']==[0,45]+[round((i['start']-.3)*30) for i in seg]+[q['frames']]
    info=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_streams',mp]))
    a,b=info['streams']
    assert (a['codec_name'],a['width'],a['height'],a['r_frame_rate'],a['nb_frames'])==('h264',3840,2160,'30/1',str(q['frames']))
    assert b['codec_name']=='aac' and b['sample_rate']=='48000'
    assert abs(float(b['duration'])-seg[-1]['end']-2)<.04
    assert abs(float(a['duration'])-float(b['duration']))<.06
    sp.run(['ffmpeg','-xerror','-loglevel','error','-i',mp,'-vn','-f','null','-'],check=True)
    return q,mp
def cut(doc,a,z,t):
    out=fitz.open()
    out.insert_pdf(doc,from_page=a,to_page=z-1,links=False)
    out.set_metadata({'title':t['name'],'author':'大学英语六级 · 翻译真题'})
    out.set_toc([[1,t['name'],1]]+[[2,k,i-a] for rank,k,i in doc.get_toc() if rank==2 and a<i<=z])
    for i in range(z-a):
        assert norm(out[i].get_text())==norm(doc[a+i].get_text())
    return out.tobytes(garbage=4,deflate=True,no_new_id=True)
def run(src,where):
    where.mkdir(parents=True,exist_ok=True)
    ts=lessons(verify=True);readnotes(ts)
    index=json.loads((HERE/'board.json').read_text())
    assert index['list']==verify_slides(HERE/'board.pdf',ts)
    assert index['sha']==sha(HERE/'board.pdf')
    b=fitz.open(HERE/'board.pdf');g=fitz.open(HERE/'guide.pdf')
    start=[p-1 for depth,title,p in g.get_toc() if depth==1 and p>=4]+[len(g)]
    assert len(start)==32
    for old,new in [('board','Slides'),('guide','Guide')]:
        shutil.copyfile(HERE/(old+'.pdf'),where/f'CET6-Translation-{new}.pdf')
    def member(path):
        info=zipfile.ZipInfo(path,(2026,12,12,0,0,0))
        info.create_system=3
        info.external_attr=0o100644 << 16
        return info
    files=[];reports=[];master=where/'CET6-Translation-2021-2026-4K.zip'
    stream=io.StringIO();wr=csv.writer(stream)
    wr.writerow(['序号','场次','题目','翻译单元','重点表达','同款PDF起始页','讲义起始页','视频时长','分辨率','视频SHA256'])
    with zipfile.ZipFile(master,'w',allowZip64=True) as z:
        for i,t in enumerate(ts):
            name=t['name'];k=t['id'];root=src/k
            q,mp=audit_film(t,root,index)
            span=index['list'][i];assert span['sig']==t['sig']
            zh=g[start[i]].get_text()
            assert all(norm(p) in norm(zh) for p in t['source']['paragraphs']+paren(t))
            for j,l in enumerate(t['lines']):
                text=norm(g[start[i]+1+j//2].get_text())
                assert all(norm(v) in text for v in [l['en'],clean(l['zh']),*t['notes'][j],*(a+b for a,b in l['pairs'])])
            for typ,file,blob in [('MP4',mp.name,mp.read_bytes()),
                     ('PDF',name+' · 视频同款.pdf',cut(b,span['first'],span['first']+span['pages'],t)),
                     ('PDF',name+' · 逐句拆解讲义.pdf',cut(g,start[i],start[i+1],t))]:
                path=name+'/'+file
                z.writestr(member(path),blob)
                files.append([path,len(blob),hashlib.sha256(blob).hexdigest()])
            sec=round(q['seconds'])
            wr.writerow([i+1,t['label'],t['title'],len(t['lines']),sum(len(l['pairs']) for l in t['lines']),span['first']+1,start[i]+1,f'{sec//60}:{sec%60:02d}','3840×2160',q['sha']])
            reports.append(q)
            print(k,'verified',flush=True)
        z.writestr(member('查题目录.csv'),stream.getvalue().encode('utf-8-sig'))
        z.writestr(member('SHA256SUMS.txt'),''.join(f'{h}  {f}\n' for f,_,h in files).encode())
    assert len({r['sha'] for r in reports})==31
    with zipfile.ZipFile(master) as z:
        assert len(z.namelist())==95
        for f,n,h in files:
            blob=z.read(f)
            assert n==len(blob) and hashlib.sha256(blob).hexdigest()==h
            if f.endswith('.pdf'):
                p=fitz.open(stream=blob,filetype='pdf');assert len(p)>2
                assert all('\ufffd' not in page.get_text() for page in p)
    (where/'CET6-Translation-Index.csv').write_bytes(stream.getvalue().encode('utf-8-sig'))
    result={'films':len(reports),'pdfs':62,'entries':files,'seconds':round(sum(r['seconds'] for r in reports),2),
        'video_pages':len(b),'guide_pages':len(g),'segments':sum(len(r['segments']) for r in reports),
        'pairs':sum(len(l['pairs']) for t in ts for l in t['lines']),'report':reports}
    (where.parent/'video-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')
    (where/'SHA256SUMS.txt').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(where.glob('CET6-Translation-*'))))
    print({k:v for k,v in result.items() if k!='report' and k!='entries'})
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
