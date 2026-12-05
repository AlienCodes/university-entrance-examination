/* Scene coordinates are in the 1280 × 720 teaching grid. The master is 1080p. */
function font(size,family=sans,weight=500){g.font=weight+' '+size+'px '+family}
function textBlock(text,x,y,width,size,height,color=ink,family=sans,weight=500,english=false){
  font(size,family,weight);
  const lines=wrap(text,width,english);
  if(!english && lines.length>1){
    for(let n=0;n<lines.length-1;n++){
      const a=[...lines[n]],b=[...lines[n+1]];
      if(a.length>5 && b.length<4){
        const amount=Math.min(4,Math.ceil((a.length-b.length)/2));
        b.unshift(...a.splice(-amount));
      }
      if(b.length && '，。？！；、：”）'.includes(b[0]) && a.length>2)b.unshift(a.pop());
      lines[n]=a.join('');lines[n+1]=b.join('');
    }
  }
  for(let i=0;i<lines.length;i++)type(lines[i],x,y+i*height,size,color,family,weight);
  return y+(lines.length-1)*height;
}
function pill(text,x,y,bg='#e0e8de',fg='#31574e'){
  font(15,sans,650);const w=g.measureText(text).width+24;
  g.fillStyle=bg;g.beginPath();g.roundRect(x,y,w,29,5);g.fill();
  type(text,x+12,y+20,15,fg,sans,650);return w;
}
function rounded(x,y,w,h,r,color){
 g.fillStyle=color;g.beginPath();g.roundRect(x,y,w,h,r);g.fill();
}
function arrow(x,y,xx,yy,color,w=3){
 const angle=Math.atan2(yy-y,xx-x);
 line([[x,y],[xx,yy]],color,w);
 for(const side of [-1,1])line([[xx,yy],[xx-12*Math.cos(angle+side*.48),yy-12*Math.sin(angle+side*.48)]],color,w)
}
function cup(x,y,k,t){
 g.save();g.translate(x,y);g.scale(k,k);
 ellipse(0,23,62,8,'#a79272');g.strokeStyle='#b45e44';g.lineWidth=10;g.beginPath();g.ellipse(43,-10,18,13,0,0,2*Math.PI);g.stroke();
 path([[-43,-31],[40,-31],[34,9],[23,20],[-20,20],[-34,11]],'#b95d3d');
 ellipse(-1,-30,42,10,'#e4ae85');ellipse(-1,-30,35,6,'#57392e');
 for(let j=0;j<3;j++){
   g.beginPath();g.moveTo(-18+j*16,-43);g.bezierCurveTo(-31+j*16,-53,-3+j*16+3*Math.sin(t),-61,-17+j*16,-75);
   g.strokeStyle='#e8dec7';g.lineWidth=3;g.stroke();
 }g.restore();
}
function gift(x,y,k){
 g.save();g.translate(x,y);g.scale(k,k);
 path([[-62,-18],[23,-36],[65,-15],[-19,5]],'#e1ba85');
 path([[-62,-18],[-19,5],[-19,36],[-62,11]],'#bc815e');
 path([[-19,5],[65,-15],[65,14],[-19,36]],'#a1674c');
 for(const [xx,yy] of [[-30,-15],[-3,-20],[22,-13],[-5,-6]]){
 ellipse(xx,yy,13,6,'#cf8649');for(let i=0;i<4;i++)ellipse(xx-6+i*4,yy+(i%2?1:-2),1.3,.9,'#805539')}
 g.save();g.translate(24,-45);g.rotate(-.15);rect(-13,-14,53,29,'#faf2d8');
 line([[-6,-6],[28,-6]],'#a7856d',1.5);line([[-6,0],[16,0]],'#a7856d',1.5);g.restore();g.restore();
}
function diagram(scene,p,t,kind){
 const cream='#fff3d5',light='#c6d9ce',herb='#83b7a8',amber='#e8b16d',plum='#c07e66';
 rect(0,0,610,398,'#23454a');
 if(scene==='route'||scene==='tracks'){
  type('两条线索',35,60,26,cream,serif,750);
  const reverse=scene==='tracks',plan=kind==='outline'||reverse;
  const lanes=[{y:147,label:'人',left:'受困',right:'去多伦多',color:herb},{y:281,label:'车',left:'陷在沟里',right:plan?'有人保管':'如何安置？',color:amber}];
  lanes.forEach(({y,label,left,right,color},j)=>{
   ellipse(62,y,23,23,color);type(label,51,y+8,22,'#18373c',sans,700);
   type(left,110,y+7,21,cream);type(right,433,y+7,21,cream);
   const fr=ease((p*1.6-j*.16));line([[211,y],[401,y]],'#5f7875',2);
   if(reverse)arrow(401,y,400-180*fr,y,color);else arrow(211,y,212+184*fr,y,color);
  });
  if(reverse)type('从段二的结果，往回找段一的行动',35,365,18,light);
 }else if(scene==='tow'){
  const sh=g.createLinearGradient(0,0,0,330);sh.addColorStop(0,'#214552');sh.addColorStop(1,'#bdcfc5');g.fillStyle=sh;g.fillRect(0,0,610,398);
  ellipse(505,75,34,34,'#e5dcb9');for(let i=0;i<14;i++)pine(i*49,212+6*Math.sin(i),55+12*(i%3),'#547776');
  path([[0,205],[220,226],[330,278],[460,239],[610,221],[610,398],[0,398]],'#dce6d9');
  const f=ease(p*.94+.06),cx=420-80*f,cy=263-22*f;
  rect(92,181,95,42,'#bc704b');path([[185,216],[185,169],[218,169],[239,191],[239,218]],'#dc9969');
  path([[192,176],[213,176],[224,189],[192,189]],'#355d65');line([[170,182],[206,135],[246,157]],'#a35b43',8);
  for(const wx of [110,210]){ellipse(wx,222,13,13,'#273e44');ellipse(wx,222,6,6,'#bcbdad')}
  line([[245,156],[cx-45,cy+1]],'#526b68',2.3);car(cx,cy,.81,.13*(1-f));
  pill('示例续写',22,20); type('拖出沟 → 放进车库',40,352,26,ink,serif,750);
 }else if(['cocoa','cookies','echo'].includes(scene)){
  const night=scene==='cocoa';rect(0,0,610,398,night?'#294751':'#475c56');rect(0,266,610,132,'#b99b77');
  for(let i=0;i<10;i++)line([[0,285+i*14],[610,279+i*14]],'#ad8e6c',1);
  rounded(32,29,546,190,9,'#76918b');rounded(42,39,526,170,4,night?'#395761':'#98aca0');
  for(let j=0;j<12;j++)pine(52+j*45,193,30+(j*7)%30,night?'#4b686d':'#758f84');
  rect(296,34,10,180,'#d9c9a7');pill(night?'原文细节':'示例续写',18,19);
  if(night){cup(299,270,1.45,t);type('夫妇 → 艾米丽',204,361,24,ink,serif,750)}
  else {cup(133,255,.99,t);arrow(222,252,350,252,cream,3);gift(454,252,1.2);
    type('收到热饮',77,354,24,ink,serif,750);type('送出饼干和卡片',361,354,24,ink,serif,750)}
 }else if(scene==='window'){
   rect(0,0,610,398,'#985f4a');rounded(43,35,524,266,24,'#ddd6ba');rounded(56,48,498,239,15,'#719397');
   g.save();g.beginPath();g.roundRect(56,48,498,239,15);g.clip();
   for(let i=-1;i<14;i++){const px=((i*57-t*18)%700+700)%700-30;pine(px,210,45+(i+1)%4*7,'#466e71')}
   rect(48,207,510,85,'#d6e0ce');figure(350,237,.94,t,'#ae6c4b');figure(385,239,.91,t,'#476c66');
   for(let i=0;i<40;i++){const xx=63+(i*73)%474,yy=55+(i*47)%217;ellipse(xx,yy,1.4,1.4,'#ebf0e3')}
   g.restore();figure(129,325,2.13,t,'#29474b');line([[139,244],[160,227],[156+3*Math.sin(t*3),204]],'#29474b',9);
   type('告别时，她在做什么？',47,367,25,cream,serif,700);
 }else if(scene==='city'||scene==='hug'){
   const reunion=scene==='city';rect(0,0,610,398,reunion?'#31535d':'#5c7773');ellipse(490,80,42,42,'#eac892');
   if(reunion){for(let i=0;i<19;i++){
      const x=i*36-8,h=30+(i*47)%79;rect(x,234-h,32,h,'#466767');for(let b=0;b<3;b++)rect(x+5+b*8,226-h,3,7,'#cfac70')}
     path([[434,226],[445,114],[441,111],[447,94],[450,64],[452,94],[458,110],[454,115],[466,226]],'#314d53')}
   else{garage(305,241);pine(97,236,110,'#3a5c5b')}
   path([[0,236],[135,224],[303,244],[515,231],[610,237],[610,398],[0,398]],'#dfe6d7');
   const a=ease(p*2);figure(255+a*24,304,1.9,t,'#ac5740');g.save();g.translate(603,0);g.scale(-1,1);figure(279+a*24,304,1.95,t,'#4b6661');g.restore();
   type(reunion?'赶上圣诞团聚':'一个拥抱，接住一句道谢',39,360,25,ink,serif,700);
 }else if(scene==='book'){
   pill('迁移练习',24,20);type('第二天，她来还书。',39,112,34,cream,serif,750);
   for(const [x,c] of [[100,'#c07552'],[403,'#d4ad70']]){
     g.save();g.translate(x,216);g.rotate(-.09);rounded(0,0,89,65,4,c);line([[12,4],[12,61]],cream,2);
     line([[24,22],[69,22]],cream,2);line([[24,31],[58,31]],cream,2);g.restore()}
   arrow(217,244,368,244,herb);type(kind==='try'?'先前发生了什么？':'有人把书借给她',50,330,22,cream);
   type('她来还书',396,330,22,cream);
 }
}
const illustrated=new Set(['route','tracks','tow','cocoa','cookies','echo','window','city','hug','book']);
function artwork(c,p,t){
 if(illustrated.has(c.scene)){
   g.save();g.translate(608,107);g.beginPath();g.roundRect(0,0,610,398,8);g.clip();diagram(c.scene,p,t,c.kind);g.restore();
 }else{
   const idx={night:3,ditch:3,station:1,platform:2,sun:4,garage:5}[c.scene]??3;
   panel(idx,p,t,false);
   pill(c.kind==='intro'?'原文现场':(c.scene==='ditch'?'原文留下的难题':'示例续写'),624,123,'#23484c','#fff1d3');
   if(idx===5) {rounded(970,428,219,44,4,'#e1e5d7');type('承诺兑现：车在车库外',979,456,17,ink,sans,650)}
 }
}
function header(c){
  rect(58,40,6,23,ember);type('高考英语   /   读后续写',76,59,19,ink,sans,650);
  type('雪夜被困',343,59,20,slate,serif,750);
  g.textAlign='right';type('2026  新课标Ⅰ卷',1219,59,19,slate,sans,600);g.textAlign='left';
  line([[59,79],[1220,79]],'#92a29a',1.1);
}
function subtitle(c,local,frame,total){
 rect(0,587,1280,133,ink);
 const sub=c.captions.filter(v=>v.at<=local).at(-1)||c.captions[0];
 let txt=sub?.text||'';
 if(!txt)txt=c.kind==='try'?'暂停几秒，先说出你的写法。':'检查自己的第一段：它能让第二段的开头顺理成章吗？';
 font(25,sans);let rows=wrap(txt,1145,false);
 const size=rows.length>2?22:25;
 if(size!==25){font(size,sans);rows=wrap(txt,1145,false)}
 g.textAlign='center';
 rows.forEach((s,n)=>type(s,640,rows.length===1?654:637+n*36,size,'#fff7e9',sans,500));
 g.textAlign='left';rect(58,693,1162,2,'#5b7674');rect(58,692,1162*(frame+1)/total,3,'#e3b06d');
}
function sentenceLabel(c){
 return c.chapter+' · 段内第 '+(c.chapter==='第二段'?c.num-6:c.num)+' 句';
}
function storyCard(c,p,t){
 const labels={intro:'先解决一个写作难题',story:'回到原文',bridge:'接好两段',try:'轮到你写',outline:'排好先后',idea:'决定写什么',review:'收笔自查',answer:'核对思路'};
 pill(c.num?sentenceLabel(c):c.chapter,59,113);
 const size=c.heading.length>18?43:49;
 const titleEnd=textBlock(c.heading,58,224,503,size,size*1.4,ink,serif,850);
 rect(61,titleEnd+28,46,4,ember);textBlock(c.detail,59,titleEnd+79,495,24,38,slate,sans,500);
 artwork(c,p,t);
 type(labels[c.kind]||'',62,548,19,ember,sans,700);
 if(c.kind==='try'){const remain=Math.max(1,Math.ceil((1-p)*c.frames/24));
   type('思考时间   '+remain+' 秒',610,549,19,ink,sans,600);rect(795,537,422,5,'#dcd8c9');rect(795,537,422*p,5,mustard)}
}
function buildCard(c,p){
 pill(sentenceLabel(c),59,110);type(c.heading,59,209,47,ink,serif,850);
 type('把意思写成英语',61,250,21,slate);
 for(let i=0;i<c.parts.length;i++){
   const current=i===c.active,y=276+89*i;
   rounded(59,y,1159,77,6,current?'#f3dab1':'#ecece1');
   if(current)rect(59,y+4,5,69,ember);
   const [english,chinese]=c.parts[i];
   const short=chinese.length>14?17:19;
   textBlock(chinese,79,y+46,320,short,22,current?ember:slate,sans,current?700:550);
   const size=english.length>47?32:37;type(english,430,y+50,size,ink,latin,current?700:500);
   if(current){font(size,latin,700);rect(430,y+59,g.measureText(english).width*ease(p*4),2.5,ember)}
 }
}
function exampleCard(c,p,t){
 pill(sentenceLabel(c),59,110);type(c.heading,58,196,43,ink,serif,850);
 const size=c.en.length>108?34:39;const width=665;const focus=c.focus.toLowerCase(),idx=c.en.toLowerCase().indexOf(focus);
 let spaces=0,words=c.en.split(' '),x=59,y=274;font(size,latin,500);
 for(const word of words){
   const w=g.measureText(word).width,space=g.measureText(' ').width;
   if(x+w>59+width&&x>59){x=59;y+=size*1.38}
   if(idx>=0&&spaces<idx+focus.length&&spaces+word.length>idx){
     rect(x-1,y-size*.77,w+2,size*.97,'#f2d599')}
   type(word,x,y,size,ink,latin,500);x+=w+space;spaces+=word.length+1;
 }
 g.save();g.translate(748,158);g.scale(.77,.80);g.translate(-608,-107);artwork(c,p,t);g.restore();
 type('这一句的作用',60,510,17,ember,sans,700);
 textBlock(c.detail,60,546,1154,20,27,slate);
}
function lessonFrame(frame,timeline){
 const c=timeline.find(v=>v.first<=frame&&frame<v.first+v.frames);
 const t=frame/24,local=(frame-c.first)/24,p=(frame-c.first)/Math.max(1,c.frames-1);
 g.setTransform(1.5,0,0,1.5,0,0);g.textAlign='left';rect(0,0,1280,720,paper);
 g.fillStyle=grain;g.fillRect(0,0,1280,720);header(c);
 if(c.kind==='build')buildCard(c,p);else if(c.kind==='example')exampleCard(c,p,t);
 else storyCard(c,p,t);
 subtitle(c,local,frame,timeline.at(-1).first+timeline.at(-1).frames);
}
draw=lessonFrame;
