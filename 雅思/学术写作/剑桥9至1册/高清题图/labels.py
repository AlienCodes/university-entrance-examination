"""Retype scan lettering at its verified position, leaving plot geometry intact."""
import re
from typeset import INK, PAL, BASE, text, rect, line, save

def place(key,size,edits):
    filename=BASE/'SVG'/(key+'.svg')
    svg=filename.read_text()
    svg=re.sub(r'<!--live-labels-->.+?<!--end-labels-->','',svg,flags=re.S)
    w,h=map(float,re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"',svg).groups())
    cells=[]
    for l,t,r,b,labels,fs,bold in edits:
        cells.append(rect(l,t,r-l,b-t,'white'))
        lines=labels.split('|')
        for j,name in enumerate(lines):
            base=(t+b)/2+(j-(len(lines)-1)/2)*fs*1.06+fs*.34
            cells.append(text((l+r)/2,base,name,fs,'middle',bold))
    block='<!--live-labels--><g transform="scale(%s %s)">%s</g><!--end-labels-->'%(w/size[0],h/size[1],''.join(cells))
    filename.write_text(svg.replace('</svg>',block+'</svg>'))

def land_table():
    # The lower panel has a merged heading, four measure columns and no
    # horizontal rules between the three body rows. All rules are explicit.
    key='8-1-1'
    f=BASE/'SVG'/(key+'.svg')
    svg=re.sub(r'<!--land-table-->.+?<!--end-land-table-->','',f.read_text(),flags=re.S)
    w,h=map(float,re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"',svg).groups())
    s=[rect(0,504,889,436,'white'),text(444,566,'Causes of land degradation by region',31,'middle',True),
       rect(56,596,766,52,'#dceae7'),rect(56,648,766,69,'#eff5f3')]
    x=[56,210,364,518,670,822]
    for y in [597,647,717,867]:s.append(line(56,y,822,y,'#4e7177',1.8))
    for i,xx in enumerate(x):s.append(line(xx,597 if i in (0,1,5) else 647,xx,867,'#4e7177',1.8))
    s.extend([text(133,632,'Region',22,'middle',True),text(516,632,'% land degraded by...',22,'middle',True)])
    for j,label in enumerate([['deforestation'],['over-','cultivation'],['over-','grazing'],['Total land','degraded']]):
        for i,t in enumerate(label):s.append(text((x[j+1]+x[j+2])/2,687+(i-(len(label)-1)/2)*24,t,20,'middle'))
    for i,row in enumerate([['North America','0.2','3.3','1.5','5%'],['Europe','9.8','7.7','5.5','23%'],['Oceania*','1.7','0','11.3','13%']]):
        for j,t in enumerate(row):s.append(text((x[j]+x[j+1])/2,762+45*i,t,20,'middle'))
    s.append(text(58,904,'* A large group of islands in the South Pacific including Australia and New Zealand',18))
    block=f'<!--land-table--><g transform="scale({w/889} {h/940})">'+''.join(s)+'</g><!--end-land-table-->'
    f.write_text(svg.replace('</svg>',block+'</svg>'))

def update():
    land_table()
    place('1-2-1',(1139,1150),[
     (75,7,261,66,'INCOMING|INFORMATION',22,True),(318,78,506,138,'ANALYSIS &|FORECASTING',22,True),
     (594,172,813,235,'PREPARING THE|BROADCAST',22,True),(841,87,1007,138,'BROADCAST',22,True),
     (62,215,150,246,'satellite',20,False),(327,371,493,408,'satellite photo',20,False),
     (59,492,128,527,'radar',20,False),(329,688,481,722,'radar screen',20,False),
     (64,1094,209,1132,'drifting buoy',20,False),(327,992,496,1031,'synoptic chart',20,False),
     (841,335,1024,369,'TV newsreader',20,False),(897,651,971,681,'radio',20,False),
     (855,946,1036,1006,'recorded|announcement',20,False)])
    edits=[(25,0,610,38,'Expenditure on fast foods by income groups',25,True),
      (185,41,407,95,'Pence per person|per week',21,False),
      (803,80,984,116,'Hamburgers',20,False),(805,123,978,161,'Fish and Chips',20,False),(807,170,886,209,'Pizza',20,False),
      (312,474,469,516,'High Income',23,False),(546,474,740,517,'Average Income',23,False),(823,474,984,517,'Low Income',23,False),
      (25,546,556,592,'Consumption of fast foods 1970 - 1990',25,True),
      (196,594,313,626,'grammes',20,False),
      (635,655,765,687,'Hamburgers',18,False),(451,761,600,790,'Fish and Chips',18,False),(792,939,861,969,'Pizza',18,False)]
    for lab,cy in zip(range(40,0,-5),[122,166,209,252,297,339,382,425]):
        edits.append((200,cy-16,241,cy+15,str(lab),19,False))
    for lab,cy in zip([500,400,300,200,100],[676,743,811,878,945]):
        edits.append((202,cy-14,250,cy+15,str(lab),18,False))
    for lab,cx in zip([1970,1975,1980,1985,1990],[254,405,556,708,859]):
        edits.append((cx-35,1027,cx+35,1056,str(lab),19,False))
    place('1-3-1',(1160,1061),edits)
    edits=[(58,23,851,57,'Village of Chorleywood showing development between 1868 and 1994',19,True),
           (523,342,718,403,'Chorleywood Park|and Golf course',21,False),
           (203,700,318,737,'Main roads',19,False),(202,779,401,817,'Motorway (built 1970)',18,False),(202,855,392,893,'Railway (built 1909)',18,False)]
    for yr,cy in [('1868 - 1883',720),('1883 - 1922',772),('1922 - 1970',825),('1970 - 1994',876)]:
        edits.append((509,cy-17,626,cy+17,yr,18,False))
    place('1-4-1',(1160,919),edits)
    # The chart at 2-2 has no printed data labels above the bars.
    # Preserve the observed geometry in coordinates measured on the printed plate;
    # in particular, there are eight rectangles, not ten.
    s=[text(504,44,'Leisure time in a typical week: by sex and employment status, 1998–99',23,'middle',True)]
    for j,title in enumerate(['Males','Females']):
        s.extend([rect(145,90+32*j,28,20,PAL[j]),text(181,108+32*j,title,19)])
    s.extend([line(71,72,71,528,INK,2),line(71,528,953,528,INK,2)])
    for n in range(0,101,20):
        yy=528-n*4.56;s.extend([line(66,yy,76,yy,INK,2),text(58,yy+6,n,17,'end')])
    s.append('<g transform="translate(22 300) rotate(-90)">'+text(0,0,'Hours of leisure time',20,'middle')+'</g>')
    for l,t,r,j in [(102,312,148,0),(148,358,193,1),(327,342,373,1),(462,141,509,0),(509,189,554,1),(643,141,690,0),(690,190,735,1),(868,297,914,1)]:
        s.append(rect(l,t,r-l,528-t,PAL[j]))
    for x,ls in [(146,['Employed','full time']),(327,['Employed','part time']),(508,['Unemployed']),(689,['Retired']),(871,['Housewives'])]:
        for i,lab in enumerate(ls):s.append(text(x,554+23*i,lab,18,'middle'))
    save('2-2-1',1000,605,''.join(s))
    s=[]
    labs=['Interest in subject','To gain qualifications','Helpful for current job','To improve prospects|of promotion','Enjoy|learning/studying','To able to change|jobs','To meet people']
    vals=[40,38,22,20,20,12,9]
    for i,(lab,n) in enumerate(zip(labs,vals)):
        y=60+i*63
        for j,l in enumerate(lab.split('|')):s.append(text(369,y+10+(j-(len(lab.split('|'))-1)/2)*23,l,20,'end'))
        s.append(rect(390,y-20,n*13,36,'#5c9a98'));s.append(text(390+n*13-8,y+7,n,21,'end',True,'#ffffff'))
    s+= [line(390,24,390,477,INK,2),line(390,463,1040,463,INK,2)]
    for i in range(1,5):
        xx=390+i*130;s.append(line(xx,463,xx,474,INK,2));s.append(text(xx,501,str(i*10),21,'middle'))
    s.append(text(1039,501,'%',21,'middle'))
    s.extend([text(43,606,'How the costs of each',24,'start',True),text(43,638,'course should be shared',24,'start',True)])
    # Three exact contributions, preserving the orientation and outside labels.
    from typeset import sector
    from math import pi
    a=-pi/2
    for n,col in [(40,PAL[0]),(35,PAL[1]),(25,PAL[3])]:
        end=a+n/100*2*pi;s.append(sector(694,739,140,a,end,col));a=end
    for x,y,l,n in [(921,594,'Individual','40%'),(433,599,'Taxpayer','25%'),(442,880,'Employer','35%')]:
        s.extend([text(x,y,l,23,'middle'),text(x,y+30,n,24,'middle',True)])
    save('1-1-1',1100,943,''.join(s))
    # Individual bar geometries are measured on the printed graph (1000 wide).
    # Keeping positions in plot coordinates avoids converting estimates into
    # spurious exact billions. Only axis ticks are labelled on the output.
    s=[text(505,44,'UK telephone calls, by category, 1995–2002',36,'middle',True),
       text(150,99,'Call type:',25)]
    colors=['#317a83','#79a997','#bc7e51']
    for i,title in enumerate(['Local – fixed line','National and international – fixed line','Mobiles (all calls)']):
        yy=75+i*38;s.extend([rect(271,yy,26,26,colors[i]),text(313,yy+22,title,24)])
    for n in range(0,101,10):
        yy=807-5.72*n;s.extend([line(99,yy,973,yy,'#d4dfdf',1),text(83,yy+7,n,20,'end')])
    s.append(rect(99,235,874,572,'none','#536b76',1.4))
    s.append('<g transform="translate(36 518) rotate(-90)">'+text(0,0,'Minutes (billions)',22,'middle',True)+'</g>')
    starts=[117,226,335,444,554,662,772,880]
    tops=[(396,595,789),(354,572,777),(321,549,766),(297,533,756),(292,521,731),(321,487,669),(354,465,584),(396,458,549)]
    for i,(left,ys) in enumerate(zip(starts,tops)):
        for j,top in enumerate(ys):s.append(rect(left+25*j,top,24.5,807-top,colors[j]))
        s.append(text(left+37,847,1995+i,20,'middle'))
    save('9-2-1',1000,869,''.join(s))

if __name__=='__main__':update()
