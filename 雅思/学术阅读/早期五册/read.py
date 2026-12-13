"""Record the supplied source in sentence order with the established IELTS voice."""
from extract import select
import hashlib,json,os,sys,re
from pathlib import Path
B=Path(__file__).resolve().parent
sys.path.insert(0,str(B.parents[2]/'四级/翻译'))
import voice as v
import numpy as np
def spell(e):
    if e=='The Purple, White and Green: Suffragettes in London 1906–14.':
        e=e.replace('1906–14.', '1906 to 1914.')
    e=e.replace('A$1.6 million','one point six million Australian dollars').replace('£700,000','seven hundred thousand pounds')
    e=e.replace('40-storey Brisbane','forty-storey Brisbane')
    e=e.replace('360 BC','three hundred and sixty B C')
    # Cambridge 2 p.31 distances, Cambridge 4 p.73 wall clock. Preserve
    # '20 km range' as a singular attributive unit and other decimals as-is.
    e=e.replace('8 km a day','eight kilometres a day').replace('25 km a day','twenty-five kilometres a day')
    e=e.replace('at 7.49 a.m.','at seven forty-nine a.m.')
    # Disambiguate only forms which actually occur in these five volumes.
    for a,b in [('U.S.team','U.S. team'),('2:55:18','two hours, fifty-five minutes and eighteen seconds'),
        ('2:05:42','two hours, five minutes and forty-two seconds'),('one-12,000th','one twelve-thousandth'),
        ('14th-16th','fourteenth to sixteenth'),('34(1): 111-21','volume thirty-four, issue one, pages one hundred eleven to one hundred twenty-one'),
        ('1939-45','1939 to 1945'),('PM10','P M ten'),('1:4 ','one to four '),('1:8.','one to eight.'),
        ('US$30-$100','thirty to one hundred U S dollars'),('$US12 billion','twelve billion U S dollars'),
        ('1,350°C','one thousand three hundred and fifty degrees Celsius'),('°C',' degrees Celsius')]:
        e=e.replace(a,b)
    e=re.sub(r'US\$([0-9,]+) billion',r'\1 billion U S dollars',e)
    e=re.sub(r'(?<=\d)-(?=\d)',' to ',e)
    for a,b in [('£1,575','one thousand five hundred and seventy-five pounds'),('George III','George the Third'),
      ('Dr ','Doctor '),
      ('A Table Alphabeticall','A Table Alphabetical'),('hard usuall English wordes','hard usual English words'),
      ('conquer-lexical','conquer — lexical'),('law-according','law — according'),('words,’conferred','words, ‘conferred')]:
        e=e.replace(a,b)
    e=e.replace('‘leader’','leader').replace('‘pupil’','pupil').replace('‘teacher-subject’','teacher-subject').replace('‘teachers’','teachers')
    return v.normalize(e).replace('’',"'").replace('‘','').replace("'.",".").replace("',",",")
def reading_cue(pid,line):
    if pid!='C2T2P1':return line
    cue=re.sub(r'\b(?:AHI|SAH)\b',lambda match:' '.join(match[0]),line)
    assert not v.diff(line,cue)
    return cue

def record(pid,index,count,start=1,stop=10000):
    assert 0<=index<count and 1<=start<stop
    d=Path('readings')/pid
    d.mkdir(exist_ok=True,parents=True)
    src=json.loads((B.parent/'原稿'/f'{pid}.json').read_text())
    rows=json.loads((B/'备选'/f'{pid}.json').read_text())
    assert sum(src['paragraphs'],[])==[r['en'] for r in rows]
    rows=select(pid,rows)
    if pid=='C5T1P2':
        rows[0]['en']=rows[0]['en'].replace('‘leader in','‘leader’ in')
    for row in rows:
        n=row['n']
        if not start<=n<stop or (n-1)%count!=index:continue
        en=row['en']
        line=spell(en)
        cue=reading_cue(pid,line)
        k=pid+'-'+str(n)
        print('RECORD',k,line,flush=True)
        if re.search(r'\d',line):print('CHECK_DIGIT',k)
        best=None
        for a in range(3):
            seed=int(hashlib.sha256(('reading-5-1/'+k+cue).encode()).hexdigest()[:7],16)+a
            x=v.record(cue,k,seed,pad_short=(k=="C5T2P2-8" and cue=="Hah!"))
            wps=len(line.split())/(len(x)/v.HZ)
            text=v.hear(x)
            diff=v.diff(line,text)
            noise=v.breath_check(x,v.HZ)
            print('COMPARE',k,a,round(wps,2),diff,noise,flush=True)
            if noise or not text or not .65<wps<4.75:continue
            cost=sum(max(len(i.split()),len(j.split())) for i,j in diff)
            duplicate=best and diff==best[2]['diff']
            if best is None or cost<best[0]:
                best=(cost,x,dict(k=k,n=n,p=row['p'],text=en,read=line,cue=cue,seed=seed,asr=text,diff=diff,profile=v.IDENTITY,speaker=v.SPEAKER))
            if cost==0 or duplicate:break
        if best is None:
            print('NO_TAKE',k)
            continue
        _,x,m=best
        path=d/f'{n:03}.flac'
        v.cache_take(path,x)
        m['sha']=v.sha(path)
        path.with_suffix('.json').write_text(json.dumps(m,ensure_ascii=False,indent=1)+'\n')
    want={r["n"] for r in rows[index::count] if start<=r["n"]<stop}
    assert want and all({int(f.stem) for f in d.glob(ext)}==want for ext in ("*.flac","*.json"))
if __name__=='__main__':
    record(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),*map(int,sys.argv[4:]))
