"""Set the printed figures as labelled vector charts. Blank cells remain blank."""
from pathlib import Path
from math import sin,cos,pi
from xml.sax.saxutils import escape

BASE=Path(__file__).resolve().parent
INK='#16364b'
TEAL='#17696d'
PAL=['#297e84','#d08b51','#73899f','#95b9a2','#a186a7']
def text(x,y,s,size=28,anchor='start',bold=False,fill=INK):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-family="DejaVu Sans, Arial, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>'
def rect(x,y,w,h,c,edge='none',sw=1):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" stroke="{edge}" stroke-width="{sw}"/>'
def line(x,y,x2,y2,c='#acbfbe',sw=1):
    return f'<path d="M{x:.2f} {y:.2f}L{x2:.2f} {y2:.2f}" stroke="{c}" stroke-width="{sw}" fill="none"/>'
def save(key,w,h,body):
    s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><title>Cambridge IELTS {key.split("-")[0]} Test {key.split("-")[1]} Writing Task 1</title>{rect(0,0,w,h,"white")}{body}</svg>'
    (BASE/'SVG'/(key+'.svg')).write_text(s+'\n')
def table_block(y,title,headers,rows,widths,header_h=80,row_h=63,sz=26,bold_last=False):
    x0=28; bounds=[x0]
    for w in widths:bounds.append(bounds[-1]+w)
    w=sum(widths);parts=[]
    if title:
        titles=title.split('\n')
        for s in titles:
            parts.append(text(x0+w/2,y+39,s,35,'middle',True));y+=48
        y+=11
    parts.append(rect(x0,y,w,header_h,'#dbeae7'))
    for i,s in enumerate(headers):
        ss=s.split('\n'); cx=bounds[i]+(12 if i==0 else widths[i]/2)
        for j,l in enumerate(ss):parts.append(text(cx,y+header_h/2+(j-(len(ss)-1)/2)*31+10,l,sz,'start' if i==0 else 'middle',True))
    y+=header_h
    for ri,row in enumerate(rows):
        if len(row)!=len(widths):raise ValueError(row)
        parts.append(rect(x0,y,w,row_h,'#eff5f4' if ri%2 else '#ffffff'))
        for i,s in enumerate(row):
            if s=='':continue
            ss=s.split('\n')
            for j,l in enumerate(ss):
                yy=y+row_h/2+sz*.33+(j-(len(ss)-1)/2)*(sz+2)
                parts.append(text(bounds[i]+(12 if i==0 else widths[i]/2),yy,l,sz,'start' if i==0 else 'middle',bold_last and ri==len(rows)-1))
        parts.append(line(x0,y,bounds[-1],y));y+=row_h
    top=y-header_h-len(rows)*row_h
    for x in bounds:parts.append(line(x,top,x,y,'#93aaaa',1.1))
    parts.extend([line(x0,top,bounds[-1],top,TEAL,2.4),line(x0,y,bounds[-1],y,TEAL,2.4)])
    return ''.join(parts),y
def draw_tables():
    specs={
      '2-1-1':('', ['Consumer durables','1972','1974','1976','1978','1979','1981','1982','1983'],
        [['Percentage of\nhouseholds with:']+['']*8,['central heating','37','43','48','52','55','59','60','64'],['television','93','95','96','96','97','97','97','98'],['video','','','','','','','','18'],['vacuum cleaner','87','89','92','92','93','94','95',''],['refrigerator','73','81','88','91','92','93','93','94'],['washing machine','66','68','71','75','74','78','79','80'],['dishwasher','','','','3','3','4','4','5'],['telephone','42','50','54','60','67','75','76','77']], [323]+[139]*8,73,72,26,False),
      '4-1-1':('', ['Family type','Proportion of people from each\nhousehold type living in poverty'],
        [['single aged person','6%     (54,000)'],['aged couple','4%     (48,000)'],['single, no children','19%     (359,000)'],['couple, no children','7%     (211,000)'],['sole parent','21%     (232,000)'],['couple with children','12%     (933,000)'],['all households','11%     (1,837,000)']], [540,885],94,68,30,True),
      '5-4-1':('Underground Railway Systems',['City','Date opened','Kilometres of route','Passengers per year\n(in millions)'],
        [['London','1863','394','775'],['Paris','1900','199','1191'],['Tokyo','1927','155','1927'],['Washington DC','1976','126','144'],['Kyoto','1981','11','45'],['Los Angeles','2001','28','50']], [335,306,373,410],94,68,27,False),
      '6-2-1':('Average distance in miles travelled per person per year, by mode of travel',['','1985','2000'],
        [['Walking','255','237'],['Bicycle','51','41'],['Car','3,199','4,806'],['Local bus','429','274'],['Long distance bus','54','124'],['Train','289','366'],['Taxi','13','42'],['Other','450','585'],['All modes','4,740','6,475']], [660,380,390],66,58,27,True),
      '7-1-1':('Percentage of national consumer expenditure by category – 2002',['Country','Food/Drinks/Tobacco','Clothing/Footwear','Leisure/Education'],
        [['Ireland','28.91%','6.43%','2.21%'],['Italy','16.36%','9.00%','3.20%'],['Spain','18.80%','6.51%','1.98%'],['Sweden','15.77%','5.40%','3.22%'],['Turkey','32.14%','6.63%','4.35%']], [266,423,398,362],80,70,28,False),
    }
    for key,sp in specs.items():
        title,headers,rows,widths,*settings=sp
        body,y=table_block(24,title,headers,rows,widths,*settings)
        save(key,sum(widths)+56,y+26,body)
    a,y=table_block(22,'VISITS ABROAD BY UK RESIDENTS BY PURPOSE OF VISIT (1994-98)',
        ['','1994','1995','1996','1997','1998'],[
        ['Holiday','15,246','14,898','17,896','19,703','20,700'],
        ['Business','3,155','3,188','3,249','3,639','3,957'],
        ['Visits to friends and relatives','2,689','2,628','2,774','3,051','3,181'],
        ['Other reasons','982','896','1,030','1,054','990'],
        ['TOTAL','22,072','21,610','24,949','27,447','28.828']],[420,207,207,207,207,207],62,61,25,True)
    b,y=table_block(y+32,'DESTINATIONS OF VISITS ABROAD BY UK RESIDENTS\nBY MAIN REGION (1994-98)',['','Western Europe','North America','Other areas','Total'],[
        ['1994','19,371','919','1,782','22,072'],['1995','18,944','914','1,752','21,610'],['1996','21,877','1,167','1,905','24,949'],['1997','23,661','1,559','2,227','27,447'],['1998','24,519','1,823','2,486','28,828']],[207,340,334,322,252],65,61,25)
    save('2-3-1',1511,y+25,a+b)
def sector(cx,cy,r,aa,bb,c):
    x,y=cx+r*cos(aa),cy+r*sin(aa);X,Y=cx+r*cos(bb),cy+r*sin(bb)
    return f'<path d="M{cx:.2f} {cy:.2f}L{x:.2f} {y:.2f}A{r} {r} 0 {int(bb-aa>pi)} 1 {X:.2f} {Y:.2f}Z" fill="{c}" stroke="#ffffff" stroke-width="2"/>'
def legend(x,y,name,color):
    return rect(x,y-24,29,25,color)+text(x+42,y-2,name,25)
def pie(cx,cy,r,vals,labels,cols,text_size=27):
    total=sum(vals);angle=-pi/2;body=[];targets=[]
    for val,label,col in zip(vals,labels,cols):
        if val==0:continue
        end=angle+2*pi*val/total;mid=(angle+end)/2
        body.append(sector(cx,cy,r,angle,end,col));angle=end
        targets.append((cos(mid),sin(mid),label,col))
    for side in (-1,1):
        group=sorted((t for t in targets if (1 if t[0]>=0 else -1)==side),key=lambda t:t[1])
        baseline=None
        for u,v,label,c in group:
            target=cy+(r+18)*v
            if baseline is not None:target=max(target,baseline+text_size+7)
            baseline=target;xx=cx+(r+40)*side
            startx=cx+r*.965*u;starty=cy+r*.965*v
            elbow=cx+(r+16)*side
            body.append(f'<path d="M{startx:.2f} {starty:.2f}L{elbow:.2f} {target:.2f}L{xx:.2f} {target:.2f}" fill="none" stroke="{c}" stroke-width="2"/>')
            body.append(text(xx+side*6,target+text_size/3,label,text_size,'start' if side==1 else 'end',True))
    return ''.join(body)
def draw_pies():
    # Every chart uses the same key-to-colour assignment across all years.
    parts=[]
    for i,(country,year,values) in enumerate([
       ('YEMEN',2000,['50.1%','46.3%','3.6%']),('YEMEN',2050,['37.0%','57.3%','5.7%']),
       ('ITALY',2000,['14.3%','61.6%','24.1%']),('ITALY',2050,['11.5%','46.2%','42.3%'])]):
        y=73+(i//2)*434;x=34+(i%2)*718
        if i%2==0:parts.append(text(740,y-20,country,39,'middle',True))
        parts.extend([rect(x,y,690,363,'white','#bdcfcf',2),text(x+342,y+35,year,27,'middle',True),pie(x+342,y+190,131,[float(v[:-1]) for v in values],values,[PAL[1],PAL[0],PAL[3]])])
    for x,label,c in [(285,'0–14 years',PAL[1]),(625,'15–59 years',PAL[0]),(1020,'60+ years',PAL[3])]:parts.append(legend(x,943,label,c))
    save('9-3-1',1480,974,''.join(parts))
    parts=[]
    fuels=['Coal','Oil','Natural Gas','Hydro Power','Nuclear Power']
    for i,(country,year,values) in enumerate([('Australia',1980,[50,10,20,20,0]),('Australia',2000,[130,2,2,36,0]),('France',1980,[25,20,25,5,15]),('France',2000,[25,25,2,2,126])]):
        y=94+(i//2)*463;cx=360+(i%2)*625;cy=y+146
        if i%2==0:parts.append(text(675,y-28,'Units of electricity by fuel source in '+country,34,'middle',True))
        parts.extend([pie(cx,cy,122,values,list(map(str,values)),PAL,27),text(cx,y+315,year,29,'middle',True),text(cx,y+354,'Total Production:',24,'middle'),text(cx,y+386,str(sum(values))+' units',26,'middle',True)])
    for i,f in enumerate(fuels):parts.append(legend(1274,545+i*61,f,PAL[i]))
    save('7-4-1',1560,963,''.join(parts))
    # The original labels are adjacent to each sector. The legend and compact
    # per-pie key avoid ambiguous leader lines for the two smallest slices.
    parts=[]; names=['Teachers’ salaries','Furniture and equipment','Resources e.g. books','Other workers’ salaries','Insurance']
    for i,(year,values) in enumerate([(1981,[40,15,15,28,2]),(1991,[50,5,20,22,3]),(2001,[45,23,9,15,8])]):
        cx=[385,1125,755][i];y=[71,71,572][i]
        parts.extend([text(cx,y,'Total School Spending '+str(year),33,'middle',True),pie(cx,y+202,135,values,[str(v)+'%' for v in values],PAL,27)])
    for i,n in enumerate(names):
        x=[74,550,1040,310,875][i];y=[985,985,985,1037,1037][i];parts.append(legend(x,y,n,PAL[i]))
    save('8-2-1',1510,1077,''.join(parts))
if __name__=='__main__':
    draw_tables();draw_pies()
