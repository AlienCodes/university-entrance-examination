/* Upgraded visual storytelling v3:
   - Zero spoilers: source cards appear strictly at quoteAt, Sentence 6 shows para-2 prompt first at para2At.
   - Synced left-to-right progressive reveals for 读题所得, 写作构思 (stepTimes), 本句目标, and 为什么这样写.
   - Live golden keyword highlighting (whyHighlights + whyHighlightTimes) as each key point is spoken.
   - Sentence 7 4-turn chronological tense assembly with clean isolated Chinese reading turn. */
const artKeys={night:'ditch',ditch:'ditch',station:'station_info',platform:'wait_platform',window:'train',city:'reunion',sun:'sunny_road',garage:'car_ready',cocoa:'cafe',cookies:'card',echo:'drive_away_sun',hug:'hug',book:'book',tow:'tow'};
const sceneNames={
 ditch:'雪夜 · 车留在沟里',
 cafe:'咖啡馆 · 夫妇递上热饮',
 station_info:'咖啡馆 · 指路告知车次',
 tow:'承诺 · 安排拖车',
 garage_safe:'温暖车库 · 妥善保管',
 drive_station:'风雪兼程 · 开车送站',
 wait_platform:'雪夜站台 · 陪她等车',
 train:'车站 · 隔窗告别',
 reunion:'多伦多 · 当晚团聚',
 christmas_dinner:'多伦多 · 圣诞团聚大餐',
 sunny_road:'雪后初晴 · 阳光旧路',
 car_ready:'车库门外 · 爱车如新',
 garage:'三天后 · 回来取车',
 gift:'车库前 · 交换心意',
 card:'自制饼干和卡片',
 hug:'车库前 · 瑞秋的回应',
 drive_away_sun:'暖阳归途 · 满心温暖',
 book:'迁移练习 · 借书与还书'
};
const plates={};
window.loadLessonPlates=async function(files){
 await Promise.all(Object.entries(files).map(async ([name,url])=>{const im=new Image();im.src=url;await im.decode();plates[name]=im;}));
};
function clamp01(v){return Math.max(0,Math.min(1,v));}
function smoothstep(v){const u=clamp01(v);return u*u*(3-2*u);}
function fitWords(s,x,y,maxW,base,col,family,weight=500){
 let fs=base;font(fs,family,weight);
 while(g.measureText(s).width>maxW && fs>17){fs--;font(fs,family,weight)}
 type(s,x,y,fs,col,family,weight);return fs;
}
function fitWordsWipe(s,x,y,maxW,base,col,family,weight,prog){
 if(prog<=0)return base;
 let fs=base;font(fs,family,weight);
 while(g.measureText(s).width>maxW && fs>17){fs--;font(fs,family,weight)}
 const tw=g.measureText(s).width+8;
 g.save();g.beginPath();g.rect(x-4,y-fs-4,tw*clamp01(prog)+8,fs+18);g.clip();
 type(s,x,y,fs,col,family,weight);
 g.restore();
 return fs;
}
function drawWipedBlock(text,x,y,maxW,size,lh,color,family,weight,prog,highlights,hlTimes,time){
 if(prog<=0)return;
 font(size,family,weight);
 const rows=wrap(text,maxW,false);
 const totalLen=Math.max(1,rows.reduce((s,r)=>s+r.length,0));
 // Locate all highlight spans within the full text
 const spans=[];
 for(const kw of (highlights||[])){
  if(!kw)continue;
  let pos=text.indexOf(kw);
  if(pos>=0)spans.push({kw,start:pos,end:pos+kw.length});
 }
 // Ensure wipe cursor has at least reached any keyword whose spoken time has already arrived
 let effectiveProg=clamp01(prog);
 for(const sp of spans){
  const ht=hlTimes?.[sp.kw];
  if(ht!==undefined && time>=ht){
   const targetP=Math.min(1,(sp.end+2)/totalLen);
   if(targetP>effectiveProg)effectiveProg=targetP;
  }
 }
 let charCursor=0, textCursor=0;
 rows.forEach((row,idx)=>{
  const rowStartInText=text.indexOf(row,textCursor);
  const absStart=rowStartInText>=0?rowStartInText:textCursor;
  textCursor=absStart+row.length;
  const rowStartP=charCursor/totalLen;
  const rowSpanP=Math.max(1,row.length)/totalLen;
  charCursor+=row.length;
  const lineP=clamp01((effectiveProg-rowStartP)/rowSpanP);
  if(lineP<=0)return;
  font(size,family,weight);
  const tw=g.measureText(row).width+8;
  const ly=y+idx*lh;
  g.save();g.beginPath();g.rect(x-6,ly-size-4,tw*lineP+12,size+16);g.clip();
  type(row,x,ly,size,color,family,weight);
  // Overlay live golden highlight + rust bold + underline on active keywords in this row
  for(const sp of spans){
   const left=Math.max(absStart,sp.start);
   const right=Math.min(absStart+row.length,sp.end);
   if(left>=right)continue;
   const ht=hlTimes?.[sp.kw];
   let active=false, dt=0;
   if(ht!==undefined){
    if(time>=ht){active=true;dt=time-ht;}
   }else{
    const kwStartP=(sp.start-absStart)/Math.max(1,row.length);
    if(lineP>=kwStartP+.02){active=true;dt=Math.max(0.05,(lineP-kwStartP)*2.2);}
   }
   if(!active)continue;
   const rising=smoothstep(dt/.32);
   const pulse=(dt<1.8)?(.28*Math.pow(Math.sin(Math.PI*dt/.50),2)):0;
   const warm=Math.min(1,rising*(.76+pulse));
   font(size,family,weight);
   const pre=row.slice(0,left-absStart);
   const seg=row.slice(left-absStart,right-absStart);
   const ax=x+g.measureText(pre).width;
   const sw=g.measureText(seg).width;
   g.save();g.globalAlpha=.62*warm;rounded(ax-3,ly-size*.86,sw+6,size*1.12,4,'#f0bf63');g.restore();
   type(seg,ax,ly,size,'#7a3110',family,700);
   g.save();g.globalAlpha=rising;rect(ax,ly+4,sw*rising,2.4,'#ad492d');g.restore();
  }
  g.restore();
 });
}
function shade(x,y,w,h,a,b){
 const d=g.createLinearGradient(x,y,x,y+h);d.addColorStop(0,a);d.addColorStop(1,b);g.fillStyle=d;g.fillRect(x,y,w,h);
}
function drawPlateBox(key,x,y,w,h,p,t,legendText){
 const img=plates[key];
 if(!img)return;
 g.save();g.translate(x,y);g.beginPath();g.roundRect(0,0,w,h,10);g.clip();
 const target=Math.max(w/img.width,h/img.height),motion=ease(p);
 const k=target*(1.012+.028*motion),iw=k*img.width,ih=k*img.height;
 const dx=(w-iw)*(.48+.09*motion),dy=(h-ih)*(.48+.06*motion);
 g.drawImage(img,dx,dy,iw,ih);
 if(key==='ditch'||key==='wait_platform'||key==='drive_station'){
   for(let i=0;i<36;i++){
    const sx=(i*47.7+t*(7+i%4))%(w+40)-20,sy=(i*31.3+t*(9+i%5))%(h+20)-10;
    g.globalAlpha=.13+.06*(i%3);line([[sx,sy],[sx-1.6,sy-2.1]],'#fff6df',.75+(i%3)*.35);
   }g.globalAlpha=1;
 }else if(key==='cafe'||key==='station_info'){
   for(let i=0;i<3;i++){
    const a=(t*.20+i/3)%1;g.globalAlpha=.13*Math.sin(Math.PI*a);
    g.beginPath();g.moveTo(w*.48+i*5,h*.58-a*22);g.bezierCurveTo(w*.47+i*5,h*.54-a*28,w*.49+i*4,h*.51-a*34,w*.48+i*5,h*.48-a*39);
    g.strokeStyle='#fff5da';g.lineWidth=1.5;g.stroke();
   }g.globalAlpha=1;
 }else if(key==='train'||key==='sunny_road'||key==='drive_away_sun'){
   const wash=g.createLinearGradient(w*.4+30*Math.sin(t*.21),20,w*.68+30*Math.sin(t*.21),h*.8);
   wash.addColorStop(0,'#fff0');wash.addColorStop(.55,'rgba(247,237,201,.065)');wash.addColorStop(1,'#fff0');
   g.fillStyle=wash;g.fillRect(0,0,w,h);
 }
 shade(0,h-66,w,66,'rgba(18,39,43,0)','rgba(18,39,43,.68)');
 type(sceneNames[key]||'',18,h-17,19,'#fffae8',sans,650);
 g.restore();
 if(legendText)type(legendText,x+2,y+h+26,17,slate,sans,600);
}
function scenery(c,p,t){
 const key=artKeys[c.scene];
 if(!key){g.save();g.translate(608,107);g.beginPath();g.roundRect(0,0,610,398,8);g.clip();diagram(c.scene,p,t,c.kind);g.restore();return;}
 const legend=(c.kind==='intro'||c.kind==='story'||(c.scene==='ditch'&&c.num<=2))?'原文留下的线索':(c.scene==='book'?'另一道题里的情节':'我们安排的情节');
 drawPlateBox(key,608,107,610,352,p,t,legend);
}
artwork=scenery;
const deepTop=()=>{rect(0,0,1280,720,paper);g.fillStyle=grain;g.fillRect(0,0,1280,720);};
function smallMeta(c,rhs=''){
 pill(c.num?sentenceLabel(c):c.chapter,59,95);
 if(rhs){g.textAlign='right';type(rhs,1216,118,19,slate,sans,600);g.textAlign='left'}
}
function englishBlock(s,x,y,w,size,lh,bold=false){
 font(size,latin,bold?700:500);const rows=wrap(s,w,true);
 rows.forEach((l,i)=>type(l,x,y+lh*i,size,ink,latin,bold?700:500));return rows.length;
}
function dualBuild(c,p,dt){
 smallMeta(c,'句子拆解');type(c.heading,58,179,45,ink,serif,850);
 type('为什么这样写',76,220,22,slate,sans,650);type('英文和对应意思',438,220,22,slate,sans,650);
 let activeIdx=c.active;
 let localP=p;
 if(c.num===3 && c.active===1 && c.turns && c.turns.length>=2){
  const enAt=c.turns[1].at;
  if(dt<enAt){activeIdx=0;localP=clamp01(dt/Math.max(.5,enAt));}
  else{activeIdx=1;localP=clamp01((dt-enAt)/Math.max(.6,(c.frames/24)-enAt));}
 }
 c.parts.forEach(([eng,why],i)=>{
   const y=238+i*111,h=101,hot=activeIdx===i;
   rounded(58,y,1162,h,6,hot?'#f3d9a7':'#eeeee2');if(hot)rect(58,y+3,5,h-6,ember);
   font(27,sans,700);const ls=wrap(why,334,false),yy=y+(ls.length===1?60:43);
   ls.forEach((s,n)=>type(s,78,yy+n*33,27,hot?ember:slate,sans,700));
   const fs=fitWords(eng,437,y+39,759,36,ink,latin,hot?700:500);
   if(hot){
    font(fs,latin,700);
    const uw=g.measureText(eng).width*ease(localP*4.5);
    rect(437,y+46,uw,2.5,ember);
   }
   fitWords(c.gloss[i],437,y+82,755,25,hot?'#49392d':'#405854',sans,550);
 });
}
function dualExample(c,p,t){
 smallMeta(c,'英文示范');type(c.heading,58,174,43,ink,serif,850);
 const seqPlates=(c.artSeq&&c.artSeq.length)?c.artSeq:[artKeys[c.scene]];
 const ix=768,iy=198,iw=452,ih=334;
 const legend=(c.scene==='ditch'&&c.num<=2)?'原文留下的线索':'我们安排的情节';
 if(seqPlates.length>=2){
  const split=.48,fadeW=.09;
  const blend=smoothstep((p-split)/fadeW);
  drawPlateBox(seqPlates[0],ix,iy,iw,ih,clamp01(p/split),t,blend<.5?legend:'');
  if(blend>0){
   g.save();g.globalAlpha=blend;
   drawPlateBox(seqPlates[1],ix,iy,iw,ih,clamp01((p-split)/(1-split)),t,blend>=.5?legend:'');
   g.restore();
  }
  for(let k=0;k<2;k++){
   const activeDot=(k===0&&blend<.5)||(k===1&&blend>=.5);
   rounded(ix+iw-46+k*22,iy+ih+16,activeDot?16:8,6,3,activeDot?ember:'#c9cab9');
  }
 }else{
  drawPlateBox(seqPlates[0],ix,iy,iw,ih,p,t,legend);
 }
 const x=58,width=680;let fs=38,zhFs=25;
 function layout(size,zSize){
  return c.pairs.map(([en,zh])=>{
   font(size,latin,600);const a=wrap(en,width,true);
   font(zSize,sans,550);const b=wrap(zh,width,false);
   return {a,b,enLen:en.length,dh:a.length*(size+7)+b.length*(zSize+8)+20};
  });
 }
 let seq=layout(fs,zhFs);
 while(seq.reduce((v,r)=>v+r.dh,0)>356 && fs>26){fs-=1;zhFs=Math.max(21,Math.round(fs*.66));seq=layout(fs,zhFs);}
 const totalH=seq.reduce((v,r)=>v+r.dh,0)-14;
 let y=Math.max(210,Math.round(202+(358-totalH)/2));
 const totalChars=seq.reduce((s,r)=>s+Math.max(8,r.enLen),0);
 const revealCursor=clamp01((p-.02)/.88)*totalChars;
 let charAcc=0;
 seq.forEach(({a,b,enLen,dh},i)=>{
  const span=Math.max(8,enLen);
  const segProg=clamp01((revealCursor-charAcc)/span);
  charAcc+=span;
  const on=c.pairs[i][0].toLowerCase().includes(c.focus.toLowerCase());
  if(segProg>0){
   const totalLineUnits=a.length;
   a.forEach((txt,j)=>{
    const lineP=clamp01(segProg*totalLineUnits-j);
    if(lineP<=0)return;
    font(fs,latin,on?700:550);
    const tw=g.measureText(txt).width+8;
    const ly=y+j*(fs+7);
    g.save();g.beginPath();g.rect(x-4,ly-fs,tw*lineP+6,fs+14);g.clip();
    type(txt,x,ly,fs,ink,latin,on?700:550);
    g.restore();
   });
   const zy=y+(a.length-1)*(fs+7)+zhFs+10;
   const zhP=smoothstep((segProg-.12)/.75);
   if(zhP>0){
    g.save();g.globalAlpha=zhP;
    b.forEach((txt,j)=>{
     font(zhFs,sans,550);
     const tw=g.measureText(txt).width+8;
     const ly=zy+j*(zhFs+8);
     g.save();g.beginPath();g.rect(x-4,ly-zhFs,tw*Math.min(1,zhP*1.15)+6,zhFs+12);g.clip();
     type(txt,x,ly,zhFs,slate,sans,550);
     g.restore();
    });
    g.restore();
   }
   if(i<c.pairs.length-1){
    g.save();g.globalAlpha=smoothstep(segProg);
    line([[x,zy+(b.length-1)*(zhFs+8)+14],[x+width,zy+(b.length-1)*(zhFs+8)+14]],'#d0d1c1',1);
    g.restore();
   }
  }
  y+=dh;
 });
}
function checkCard(c,dt){
 smallMeta(c,'回看这句话');
 fitWords(c.heading,59,174,1150,44,ink,serif,800);
 const totalDur=Math.max(3.0,c.frames/24);
 if(c.chronology && c.turns && c.turns.length>=3){
  // Sentence 7 4-turn chronological tense assembly:
  // Turn 0: past-perfect clause; Turn 1: full sentence; Turn 2: clean Chinese reading; Turn 3: progressive why + highlights.
  const t1=c.turns[1].at;
  const has4=c.turns.length>=4;
  const tZh=has4?c.turns[2].at:t1;
  const tWhy=has4?c.turns[3].at:c.turns[2].at;
  const whyEnd=Math.max(tWhy+1.2,(c.turns.at(-1)?.end||totalDur)-0.25);
  rounded(58,205,1162,226,8,'#e6ede2');
  rect(58,211,5,214,'#366456');
  const stage2=dt>=t1;
  const b1=smoothstep(dt/.35);
  g.save();g.globalAlpha=b1;
  rounded(80,222,296,30,15,'#f3d9a7');
  type('① 先发生（三天前 · 过去完成时）',94,243,17,'#843c19',sans,700);
  g.restore();
  if(stage2){
   const b2=smoothstep((dt-t1)/.45);
   g.save();g.globalAlpha=b2;
   rounded(390,222,296,30,15,'#d4e6da');
   type('② 后发生（三天后 · 一般过去时）',404,243,17,'#21534b',sans,700);
   g.restore();
  }
  if(!stage2){
   const pulse=.55+.45*Math.sin(dt*5.5);
   const clauseEn='... the road that had trapped her ...';
   const clauseZh='那条先前困住她的路（更早发生 → 过去完成时 had trapped）';
   g.save();g.globalAlpha=.26+.20*pulse;rounded(76,274,690,46,6,'#e6b568');g.restore();
   type(clauseEn,84,308,33,'#843c19',latin,700);
   type(clauseZh,84,362,24,'#4d3927',sans,650);
  }else{
   const p2=smoothstep((dt-t1)/.55);
   g.save();g.globalAlpha=p2;
   const lines=englishBlock(c.en,80,298,1100,32,40,true);
   const readingZh=has4 && dt>=tZh && dt<tWhy;
   if(readingZh){
    const glow=.22+.16*Math.sin((dt-tZh)*5.0);
    g.save();g.globalAlpha=glow;rounded(76,298+(lines-1)*40+13,1080,40,5,'#e6b568');g.restore();
   }
   textBlock(c.zh,80,298+(lines-1)*40+42,1095,24,32,readingZh?'#1f3a36':slate,sans,readingZh?650:550);
   g.restore();
  }
  if(dt>=tWhy){
   const whyA=smoothstep((dt-tWhy)/.35);
   const whyP=clamp01((dt-tWhy)/Math.max(1.2,whyEnd-tWhy));
   g.save();g.globalAlpha=whyA;
   type('为什么这样写',60,456,23,ember,sans,700);
   drawWipedBlock(c.why,60,504,1135,29,40,ink,sans,550,whyP,c.whyHighlights,c.whyHighlightTimes,dt);
   g.restore();
  }
  return;
 }
 rounded(58,209,1162,217,8,'#e6ede2');
 rect(58,215,5,205,'#366456');
 type('我们写的这句话',80,246,22,'#285b54',sans,700);
 const lines=englishBlock(c.en,80,294,1100,32,39,true);
 const whyAt=(c.turns && c.turns.length>=2)?c.turns[1].at:1.8;
 const whyEnd=Math.max(whyAt+1.2,(c.turns?.at(-1)?.end||totalDur)-0.25);
 const readingZh=dt<whyAt;
 if(readingZh && dt>.45){
  const glow=.22+.16*Math.sin((dt-.45)*5.0);
  g.save();g.globalAlpha=glow;rounded(76,294+(lines-1)*39+14,1080,40,5,'#e6b568');g.restore();
 }
 textBlock(c.zh,80,294+(lines-1)*39+43,1095,24,32,readingZh?'#1f3a36':slate,sans,readingZh?650:550);
 if(dt>=whyAt){
  const a=smoothstep((dt-whyAt)/.35);
  const whyP=clamp01((dt-whyAt)/Math.max(1.2,whyEnd-whyAt));
  g.save();g.globalAlpha=a;
  type('为什么这样写',60,452,23,ember,sans,700);
  drawWipedBlock(c.why,60,502,1135,29,40,ink,sans,550,whyP,c.whyHighlights,c.whyHighlightTimes,dt);
  g.restore();
 }
}
function detailFooter(c,t,frame,total){
 if(c.kind==='preface' && t<c.captions[0].at){rect(0,587,1280,133,ink);return;}
 const sub=c.captions.filter(v=>v.at<=t).at(-1)||c.captions[0];
 if(!sub?.meaning){subtitle(c,t,frame,total);return}
 rect(0,587,1280,133,ink);g.textAlign='center';
 fitWords(sub.text,640,630,1160,31,'#fff8e5',latin,600);
 fitWords(sub.meaning,640,671,1160,25,'#e2eada',sans,550);g.textAlign='left';
 rect(58,693,1162,2,'#5b7674');rect(58,692,1162*(frame+1)/total,3,'#e3b06d');
}
function evidenceLine(text,row,cursor,needle,x,y,size,family,weight,colour,t,at) {
 const start=text.indexOf(row,cursor);
 type(row,x,y,size,colour,family,weight);
 if(!needle || start<0 || t<=at)return start+row.length;
 const begin=text.indexOf(needle),left=Math.max(start,begin),right=Math.min(start+row.length,begin+needle.length);
 if(begin<0 || left>=right)return start+row.length;
 const dt=t-at;
 const rising=smoothstep(dt/.38);
 const pulse=(dt<2.2)?(.35*Math.pow(Math.sin(Math.PI*dt/.55),2)):0;
 const settling=smoothstep((dt-2.4)/1.1);
 const warm=Math.min(1,rising*(.72+pulse)*(1-.36*settling));
 font(size,family,weight);
 const a=x+g.measureText(text.slice(start,left)).width, span=text.slice(left,right),w=g.measureText(span).width;
 g.save();g.globalAlpha=.68*warm;rounded(a-4,y-size*.86,w+8,size*1.12,4,'#f0bf63');g.restore();
 type(span,a,y,size,colour,family,weight);
 g.save();g.globalAlpha=Math.min(1,warm*.95);type(span,a,y,size,'#7a3110',family,700);g.restore();
 g.save();g.globalAlpha=rising*(1-.25*settling);rect(a,y+4,w*rising,2.4,'#ad492d');g.restore();
 return start+row.length;
}
function pairedEvidence(en,zh,x,y,w,height,mark,time){
 let size=32,rows,trans,zhSize=25;
 for(;size>=24;size--){
  font(size,latin,550);rows=wrap(en,w,true);
  font(zhSize,sans,550);trans=wrap(zh,w,false);
  if(rows.length*(size+6)+trans.length*31+8<=height)break;
 }
 if(size<24)throw Error('Bilingual card overflow: '+en);
 let cur=0;for(const line of rows){cur=evidenceLine(en,line,cur,mark?.en,x,y+size,size,latin,550,ink,time,mark?.at);y+=size+6}
 y+=4;
 cur=0;for(const line of trans){cur=evidenceLine(zh,line,cur,mark?.zh,x,y+zhSize,zhSize,sans,550,'#35544c',time,mark?.at);y+=31}
}
function evidenceCard(c,time,p){
 const recap=c.kind==='given'||c.kind==='sourceOverview';
 smallMeta(c,recap?'读题 · 划出线索':'从原文到续写');
 fitWords(c.heading,58,161,1160,40,ink,serif,800);
 const pair=(y,h,tag,en,zh,tone,mark)=>{
  rounded(58,y,1164,h,8,tone);rect(58,y+7,5,h-14,tag==='本句续写'?'#407363':ember);
  if(tag.startsWith('原文第'))tag=(tag.includes('节选')?'原文节选':'原文原句')+'　'+tag.replace('原文','').replace(' · 节选','');
  type(tag,80,y+31,20,tag==='本句续写'?'#366456':ember,sans,700);
  pairedEvidence(en,zh,80,y+39,1116,h-43,mark,time);
 };
 if(recap && c.sourcePairs.length===1){
  pair(186,255,c.locator,...c.sourcePairs[0],'#f2eddf',c.marks?.[0]);
  const logicAt=(c.turns && c.turns.length>=2)?c.turns[1].at:3.5;
  const dur=Math.max(2.0,(c.frames/24)-logicAt);
  if(time>=logicAt){
   const a=smoothstep((time-logicAt)/.38);
   const prog=clamp01((time-logicAt)/Math.max(1.5,dur-.4));
   g.save();g.globalAlpha=a;
   rounded(58,462,1164,104,8,'#e8efe5');
   rect(58,469,5,90,'#366456');
   type('读题所得',80,496,22,ember,sans,700);
   drawWipedBlock(c.logic,80,534,1110,25,34,ink,sans,650,prog,[],null,time);
   g.restore();
  }
  return;
 }
 if(recap){
  pair(181,162,'题给第一段段首',...c.sourcePairs[0],'#f2eddf',c.marks?.[0]);
  pair(347,178,'题给第二段段首',...c.sourcePairs[1],'#e5ece1',c.marks?.[1]);
  type('读题所得',61,552,22,ember,sans,700);
  fitWords(c.logic,180,552,1035,26,ink,sans,650);
  return;
 }
 // Evidence slide (Sentences 1-11): ZERO SPOILERS!
 const extra=c.num===6?24:0;
 const markAt=c.marks?.[0]?.at??0.8;
 const quoteAt=(c.quoteAt!==undefined)?c.quoteAt:Math.max(0.15,markAt-0.4);
 const para2At=(c.para2At!==undefined)?c.para2At:2.8;
 const totalDur=Math.max(3.0,c.frames/24);
 if(c.num===6 && time<quoteAt && time>=para2At){
  // Sentence 6: show "题给第二段段首" right when teacher mentions it!
  const a0=smoothstep((time-para2At)/0.35);
  g.save();g.globalAlpha=a0;
  pair(181,168+extra,'题给第二段段首','Three days later, Emily returned to get her car.','三天后，艾米丽回来取她的车。','#e5ece1',
       {en:'Three days later, Emily returned to get her car.',zh:'三天后，艾米丽回来取她的车。',at:para2At+0.35});
  g.restore();
 }else if(time>=quoteAt){
  const qa=smoothstep((time-quoteAt)/0.35);
  g.save();g.globalAlpha=qa;
  pair(181,168+extra,c.locator,c.sourceEn,c.sourceZh,'#f2eddf',c.marks?.[0]);
  g.restore();
 }
 const steps=c.steps||[];
 const boxY=358+extra, boxH=166-extra;
 const st=c.stepTimes;
 const t1=st?st[0]:(quoteAt+Math.max(1.2,(totalDur-quoteAt)*.22));
 const t2=st?st[1]:(quoteAt+Math.max(2.4,(totalDur-quoteAt)*.52));
 const tGoal=st?st[2]:(quoteAt+Math.max(3.4,(totalDur-quoteAt)*.76));
 if(time>=t1){
  const boxA=smoothstep((time-t1)/.32);
  const w1=clamp01((time-t1)/Math.max(1.2,Math.min(3.2,t2-t1-.12)));
  g.save();g.globalAlpha=boxA;
  rounded(58,boxY,1164,boxH,8,'#e7efe4');
  rect(58,boxY+8,5,boxH-16,'#366456');
  type('写作构思 · 一步步推出来',80,boxY+33,20,'#285b54',sans,700);
  if(steps[0]){
   rounded(80,boxY+50,24,24,12,'#366456');
   type('1',87,boxY+68,16,'#fff',sans,700);
   fitWordsWipe(steps[0],114,boxY+69,1085,25,ink,sans,600,w1);
  }
  g.restore();
 }
 if(time>=t2 && steps[1]){
  const a2=smoothstep((time-t2)/.30);
  const w2=clamp01((time-t2)/Math.max(1.2,Math.min(3.2,tGoal-t2-.12)));
  g.save();g.globalAlpha=a2;
  rounded(80,boxY+96,24,24,12,ember);
  type('2',87,boxY+114,16,'#fff',sans,700);
  fitWordsWipe(steps[1],114,boxY+115,1085,25,ink,sans,600,w2);
  g.restore();
 }
 if(time>=tGoal){
  const aG=smoothstep((time-tGoal)/.30);
  const wG=clamp01((time-tGoal)/Math.max(1.0,Math.min(2.6,totalDur-tGoal-.25)));
  g.save();g.globalAlpha=aG;
  type('本句目标',61,554,22,ember,sans,700);
  fitWordsWipe(c.logic,180,554,1035,25,ink,sans,650,wG);
  g.restore();
 }
}
function drawDetail(frame,tl){
 const c=tl.find(v=>v.first<=frame&&frame<v.first+v.frames),dt=frame-c.first,t=frame/24,p=Math.min(1,dt/Math.max(1,c.frames-(c.silentHoldFrames||0)-1));
 g.setTransform(1.5,0,0,1.5,0,0);g.textAlign='left';deepTop();header(c);
 if(c.kind==='evidence'||c.kind==='given'||c.kind==='sourceOverview')evidenceCard(c,dt/24,p);
 else if(c.kind==='build')dualBuild(c,p,dt/24);
 else if(c.kind==='example')dualExample(c,p,t);
 else if(c.kind==='check')checkCard(c,dt/24);
 else {storyCard(c,p,t);if(c.wordCounts)type('题给段首另计　第一段 '+c.wordCounts[0]+' 词　第二段 '+c.wordCounts[1]+' 词',59,515,22,slate,sans,600);}
 detailFooter(c,dt/24,frame,tl.at(-1).first+tl.at(-1).frames-(tl.at(-1).silentHoldFrames||0));
}
draw=drawDetail;
