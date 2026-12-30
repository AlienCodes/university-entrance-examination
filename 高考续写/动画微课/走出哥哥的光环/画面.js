/* Episode 22 (x11 · 2024年12月 T8联考 · 走出哥哥的光环) unified 4K visual renderer with 10/10 Visual Formula Boards. */
const sceneNames={
 s01:'哥哥放书轻搭肩头 · 静候泪水平息',
 s02:'泪眼模糊掏出皱卷 · 苦涩指向红字 76',
 s03:'沙发并肩含泪倾诉 · 跑步机般奔命重压',
 s04:'非但未怒温和微笑 · 坦白哈佛背后挣扎',
 s05:'午后金光暖心点拨 · 成长勇气胜过单次分数',
 s06:'释然涌心真诚致歉 · 兄妹心结彻底融化',
 s07:'台灯下平静摊开考卷 · 直面复盘失利末页',
 s08a:'走下疯狂焦虑跑步机 · 稳步按自己节奏学习',
 s08b:'任务间隙留出喘息 · 阳光后廊舒心小憩',
 s09a:'再战生物赢自豪微笑 · 弗洛姆老师满眼赞许',
 s09b:'显微镜前细绘叶脉 · 学习热爱重新归来',
 s10:'夕阳并肩走出光环 · 坚定迈向属于自己的路'
};
const plates={};
window.loadLessonPlates=async function(files){
 await Promise.all(Object.entries(files).map(async ([name,url])=>{const im=new Image();im.src=url;await im.decode();plates[name]=im;}));
};
function clamp01(v){return Math.max(0,Math.min(1,v));}
function smoothstep(v){const u=clamp01(v);return u*u*(3-2*u);}
function fitWords(s,x,y,maxW,base,col,family,weight=500,minFs=12){
 let fs=base;font(fs,family,weight);
 while(g.measureText(s).width>maxW && fs>minFs){fs-=0.5;font(fs,family,weight)}
 type(s,x,y,fs,col,family,weight);return fs;
}
function badgePill(txt,x,y,bg,fg='#fff',fs=14.5,h=25,pad=20,maxW=0){
 let useFs=fs;
 font(useFs,sans,700);
 if(maxW>0){
  while(g.measureText(txt).width+pad>maxW && useFs>11.5){useFs-=0.5;font(useFs,sans,700);}
 }
 const w=Math.ceil(g.measureText(txt).width)+pad;
 rounded(x,y,w,h,h/2,bg);
 type(txt,x+pad/2,y+Math.round(h*0.72),useFs,fg,sans,700);
 return w;
}
function drawSpotlightRect(x,y,w,h,r,baseBg,hotBg,active,startT,time){
 const dt=active?Math.max(0,time-startT):0;
 const rise=active?smoothstep(dt/0.28):0;
 const burst=(active && dt<1.35)?(0.42*Math.pow(Math.sin(Math.PI*dt/0.45),2)):0;
 const breath=active?(0.48+0.26*(0.5+0.5*Math.sin(time*5.2))):0;
 rounded(x,y,w,h,r,active?hotBg:baseBg);
 if(active){
  if(burst>0.01){
   g.save();g.globalAlpha=burst*0.48;rounded(x,y,w,h,r,'#ffd97d');g.restore();
  }
  g.save();g.globalAlpha=Math.min(0.95,(breath+burst*0.45)*rise);
  g.strokeStyle='#f0b23a';g.lineWidth=5.5;
  g.beginPath();g.roundRect(x-1.5,y-1.5,w+3,h+3,r+1);g.stroke();
  g.strokeStyle='#c65224';g.lineWidth=2.4;
  g.beginPath();g.roundRect(x,y,w,h,r);g.stroke();
  g.restore();
 }
}
const PUNCT_RE=/^[，。！？；：、,.!?;:”》）]+$/;
function tokenizeRow(row,isEnglish){
 const tokens=[];
 if(isEnglish){
  const parts=row.match(/\S+\s*/g)||[];
  for(const tok of parts){
   const hasPunct=/[,.!?;:]["”']?\s*$/.test(tok);
   tokens.push({text:tok,weight:tok.trim().length+(hasPunct?5:0)});
  }
  return tokens;
 }
 const parts=row.match(/[A-Za-z0-9'’-]+|./gu)||[];
 for(const part of parts){
  if(tokens.length && PUNCT_RE.test(part)){
   tokens[tokens.length-1].text+=part;
   tokens[tokens.length-1].weight+=4;
  }else{
   const isAscii=/^[A-Za-z0-9'’-]+$/.test(part);
   tokens.push({text:part,weight:isAscii?Math.max(2,Math.ceil(part.length*0.6)):1});
  }
 }
 return tokens;
}
function sliceWholeTokens(row,frac,isEnglish=false){
 if(frac<=0)return '';
 if(frac>=0.985)return row;
 const tokens=tokenizeRow(row,isEnglish);
 const totalW=tokens.reduce((s,t)=>s+t.weight,0);
 const budget=frac*totalW;
 let acc=0,out='';
 for(const tok of tokens){
  if(acc+tok.weight*0.55<=budget){out+=tok.text;acc+=tok.weight;}
  else break;
 }
 return out;
}
function drawWipedBlock(text,x,y,maxW,size,lh,color,family,weight,prog,highlights,hlTimes,time){
 if(prog<=0)return;
 font(size,family,weight);
 const rows=wrap(text,maxW,false);
 const rowWeights=rows.map(r=>Math.max(1,tokenizeRow(r,false).reduce((s,t)=>s+t.weight,0)));
 const totalW=Math.max(1,rowWeights.reduce((s,w)=>s+w,0));
 const totalLen=Math.max(1,rows.reduce((s,r)=>s+r.length,0));
 const spans=[];
 for(const kw of (highlights||[])){
  if(!kw)continue;
  let pos=text.indexOf(kw);
  if(pos>=0)spans.push({kw,start:pos,end:pos+kw.length});
 }
 let effectiveProg=clamp01(prog);
 for(const sp of spans){
  const ht=hlTimes?.[sp.kw];
  if(ht!==undefined && time>=ht){
   const targetP=Math.min(1,(sp.end+2)/totalLen);
   if(targetP>effectiveProg)effectiveProg=targetP;
  }
 }
 let weightCursor=0, textCursor=0;
 rows.forEach((row,idx)=>{
  const rowStartInText=text.indexOf(row,textCursor);
  const absStart=rowStartInText>=0?rowStartInText:textCursor;
  textCursor=absStart+row.length;
  const rowStartP=weightCursor/totalW;
  const rowSpanP=rowWeights[idx]/totalW;
  weightCursor+=rowWeights[idx];
  const lineP=clamp01((effectiveProg-rowStartP)/rowSpanP);
  if(lineP<=0)return;
  const visRow=sliceWholeTokens(row,lineP,false);
  if(!visRow)return;
  const visEndAbs=absStart+visRow.length;
  const ly=y+idx*lh;
  type(visRow,x,ly,size,color,family,weight);
  for(const sp of spans){
   const left=Math.max(absStart,sp.start);
   const right=Math.min(visEndAbs,sp.end);
   if(left>=right)continue;
   const ht=hlTimes?.[sp.kw];
   let active=false, dt=0;
   if(ht!==undefined){
    if(time>=ht){active=true;dt=time-ht;}
   }else{
    active=true;
    const kwRatio=(sp.start-absStart)/Math.max(1,row.length);
    dt=Math.max(0.08,(lineP-kwRatio)*2.4);
   }
   if(!active)continue;
   const rising=smoothstep(dt/.32);
   const pulse=(dt<1.8)?(.28*Math.pow(Math.sin(Math.PI*dt/.50),2)):0;
   const warm=Math.min(1,rising*(.76+pulse));
   font(size,family,weight);
   const pre=visRow.slice(0,left-absStart);
   const seg=visRow.slice(left-absStart,right-absStart);
   const ax=x+g.measureText(pre).width;
   const sw=g.measureText(seg).width;
   g.save();g.globalAlpha=.62*warm;rounded(ax-3,ly-size*.86,sw+6,size*1.12,4,'#f0bf63');g.restore();
   type(seg,ax,ly,size,'#7a3110',family,700);
   g.save();g.globalAlpha=rising;rect(ax,ly+4,sw*rising,2.4,'#ad492d');g.restore();
  }
 });
}
function shade(x,y,w,h,a,b){
 const d=g.createLinearGradient(x,y,x,y+h);d.addColorStop(0,a);d.addColorStop(1,b);g.fillStyle=d;g.fillRect(x,y,w,h);
}
function drawPlateBox(key,x,y,w,h,p,t,legendText,showLabel=true){
 const img=plates[key];
 if(!img)return;
 g.save();g.translate(x,y);g.beginPath();g.roundRect(0,0,w,h,10);g.clip();
 const target=Math.max(w/img.width,h/img.height),motion=ease(p);
 const k=target*(1.07+.024*motion),iw=k*img.width,ih=k*img.height;
 const dx=(w-iw)*(.49+.04*motion),dy=(h-ih)*(.40+.04*motion);
 g.drawImage(img,dx,dy,iw,ih);
 if(showLabel && sceneNames[key]){
  shade(0,h-64,w,64,'rgba(18,39,43,0)','rgba(18,39,43,.68)');
  type(sceneNames[key],18,h-17,19,'#fffae8',sans,650);
 }
 g.restore();
 if(legendText)type(legendText,x+2,y+h+26,17,slate,sans,600);
}
const deepTop=()=>{rect(0,0,1280,720,paper);g.fillStyle=grain;g.fillRect(0,0,1280,720);};
function header(c){
 rect(58,40,6,23,ember);type('高考英语   /   读后续写',76,59,19,ink,sans,650);
 type('走出哥哥的光环',326,59,19,slate,serif,750);
 if(c.kind==='recap'){
  g.textAlign='center';type('原题剧情回顾　'+c.screen+' / '+c.totalScreens,776,59,17,slate,sans,600);g.textAlign='left';
 }
 g.textAlign='right';type('2024年12月  T8联考',1219,59,19,slate,sans,600);g.textAlign='left';
 line([[59,79],[1220,79]],'#92a29a',1.1);
}
function sentenceLabel(c){
 return c.chapter+' · 段内第 '+(c.chapter==='第二段'?c.num-5:c.num)+' 句';
}
function smallMeta(c,rhs=''){
 pill(c.num?sentenceLabel(c):c.chapter,59,95);
 if(rhs){g.textAlign='right';type(rhs,1216,118,19,slate,sans,600);g.textAlign='left'}
}
function englishBlock(s,x,y,w,size,lh,bold=false){
 font(size,latin,bold?700:500);const rows=wrap(s,w,true);
 rows.forEach((l,i)=>type(l,x,y+lh*i,size,ink,latin,bold?700:500));return rows.length;
}
function recapRow(rowIdx,data,p,t,showArt=true){
 const top=rowIdx===0?96:350;
 if(rowIdx===1)line([[60,top-12],[1220,top-12]],'#bcc6bc',1.4);
 const paraLabel='原文第'+'一二三四五六七八九十'[data.paragraph-1]+'段';
 pill(paraLabel,60,top+16,'#e0e8de','#31574e');
 fitWords(data.heading,60,top+94,590,37,ink,serif,850);
 rect(62,top+115,42,3,ember);
 textBlock(data.detail,60,top+152,555,22,33,slate,sans,500);
 if(showArt){
  drawPlateBox(data.art,700,top,518,228,p,t,'',false);
 }
}
function recapCard(c,dtFrame,p,t){
 if(c.row===0){
  if(dtFrame>=1)recapRow(0,c,p,t,dtFrame>=3);
 }else{
  recapRow(0,c.upper,1,t,true);
  recapRow(1,c,p,t,true);
 }
}
function dualBuild(c,p,dt){
 smallMeta(c,'句子拆解');type(c.heading,58,179,44,ink,serif,850);
 type('为什么这样写',76,220,22,slate,sans,650);type('英文和对应意思',438,220,22,slate,sans,650);
 const count=c.parts.length;
 const rowGap=count===2?168:116, rowH=count===2?152:108, startY=count===2?238:234;
 const maxEngW=759;
 const rowSpecs=c.parts.map(([eng],i)=>{
  const hot=c.active===i;
  let fs=count===2?32:30;
  let lines=[eng];
  font(fs,latin,hot?700:500);
  if(g.measureText(eng).width>maxEngW){
   const minSingle=count===2?30:27;
   let singleFs=fs;
   while(singleFs>minSingle){
    singleFs-=1;font(singleFs,latin,hot?700:500);
    if(g.measureText(eng).width<=maxEngW)break;
   }
   font(singleFs,latin,hot?700:500);
   if(g.measureText(eng).width<=maxEngW){
    fs=singleFs;lines=[eng];
   }else{
    fs=count===2?30:25;
    while(fs>(count===2?26:22)){
     font(fs,latin,hot?700:500);
     const wrapped=wrap(eng,maxEngW,true);
     if(wrapped.length<=2){lines=wrapped;break;}
     fs-=1;
    }
    if(lines.length===1){font(fs,latin,hot?700:500);lines=wrap(eng,maxEngW,true);}
   }
  }
  return {fs,lines};
 });
 const minRowFs=Math.min(...rowSpecs.map(r=>r.fs));
 rowSpecs.forEach(r=>{
  if(r.lines.length===1 && r.fs>minRowFs+2){
   r.fs=Math.max(count===2?30:26,minRowFs+2);
  }
 });
 c.parts.forEach(([eng,why],i)=>{
  const y=startY+i*rowGap,h=rowH,hot=c.active===i;
  const {fs,lines}=rowSpecs[i];
  rounded(58,y,1162,h,6,hot?'#f3d9a7':'#eeeee2');if(hot)rect(58,y+3,5,h-6,ember);
  font(26,sans,700);const ls=wrap(why,334,false),yy=y+(ls.length===1?(h/2+9):(h/2-8));
  ls.forEach((s,n)=>type(s,78,yy+n*32,26,hot?ember:slate,sans,700));
  const weight=hot?700:500;
  font(fs,latin,weight);
  const widths=lines.map(l=>g.measureText(l).width);
  const totalW=widths.reduce((a,b)=>a+b,0);
  const drawn=totalW*ease(p*4.5);
  if(lines.length===1){
   const baseY=y+(count===2?58:42);
   type(lines[0],437,baseY,fs,ink,latin,weight);
   if(hot)rect(437,baseY+7,drawn,2.5,ember);
   fitWords(c.gloss[i],437,y+(count===2?112:86),755,count===2?24:22,hot?'#49392d':'#405854',sans,550);
  }else{
   const lineH=count===2?38:30;
   const baseY=y+(count===2?42:31);
   let acc=0;
   lines.forEach((l,li)=>{
    const ly=baseY+li*lineH;
    type(l,437,ly,fs,ink,latin,weight);
    if(hot){
     const segW=Math.max(0,Math.min(widths[li],drawn-acc));
     if(segW>0)rect(437,ly+6,segW,2.5,ember);
    }
    acc+=widths[li];
   });
   fitWords(c.gloss[i],437,y+(count===2?128:94),755,count===2?23:21,hot?'#49392d':'#405854',sans,550);
  }
 });
}
function dualExample(c,p,t){
 smallMeta(c,'英文示范');fitWords(c.heading,58,174,1150,42,ink,serif,850);
 const seqPlates=(c.artSeq&&c.artSeq.length)?c.artSeq:[c.scene];
 const ix=768,iy=198,iw=452,ih=334;
 const legend='我们安排的情节';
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
 while(seq.reduce((v,r)=>v+r.dh,0)>342 && fs>26){fs-=1;zhFs=Math.max(21,Math.round(fs*.66));seq=layout(fs,zhFs);}
 const totalH=seq.reduce((v,r)=>v+r.dh,0)-14;
 let y=Math.max(224,Math.round(218+(344-totalH)/2));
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
    const vis=sliceWholeTokens(txt,lineP,true);
    if(vis)type(vis,x,y+j*(fs+7),fs,ink,latin,on?700:550);
   });
   const zy=y+(a.length-1)*(fs+7)+zhFs+10;
   const zhP=smoothstep((segProg-.12)/.75);
   if(zhP>0){
    g.save();g.globalAlpha=zhP;
    b.forEach((txt,j)=>{
     const lp=clamp01(zhP*b.length-j);
     const vis=sliceWholeTokens(txt,lp,false);
     if(vis)type(vis,x,zy+j*(zhFs+8),zhFs,slate,sans,550);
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
function drawArrowHead(x,y,col){
 g.save();g.fillStyle=col;g.beginPath();
 g.moveTo(x+11,y);g.lineTo(x-4,y-7.5);g.lineTo(x-4,y+7.5);g.closePath();g.fill();
 g.restore();
}
function drawChronologyTimeline(x,y,w,h,activeStage,dt,compact=false){
 rounded(x,y,w,h,8,'#e7efe4');
 rect(x,y+8,5,h-16,'#366456');
 const hdr=compact?'用我们写的例句 · 对照时间轴一步步拼出来':'公式：过去完成时 · 直观时间轴（had + 过去分词）';
 type(hdr,x+22,y+(compact?27:30),compact?19:20,'#285b54',sans,700);
 const axisY=y+(compact?74:94);
 const x0=x+44, xEnd=x+w-48;
 const nx1=x+245, nx2=x+715, nx3=x+1048;
 line([[x0,axisY],[xEnd,axisY]],'#8ca398',3.2);
 drawArrowHead(xEnd,axisY,'#366456');
 const spanAlpha=activeStage>=2?0.95:0.70;
 g.save();g.globalAlpha=spanAlpha;
 line([[nx1+12,axisY],[nx2-12,axisY]],'#c87d2e',4.2);
 g.restore();
 g.textAlign='center';
 const midX=(nx1+nx2)/2;
 type('比此刻倾诉更早 → had + 过去分词',midX,axisY-11,15,'#8a3c16',sans,700);
 const pulse=.5+.5*Math.sin(dt*5.0);
 if(activeStage>=1){
  g.save();g.globalAlpha=.24+.22*pulse;
  g.fillStyle='#f0bf63';g.beginPath();g.arc(nx1,axisY,17+3*pulse,0,Math.PI*2);g.fill();
  g.restore();
 }
 g.fillStyle='#b84c24';g.beginPath();g.arc(nx1,axisY,10,0,Math.PI*2);g.fill();
 g.fillStyle='#fffaf0';g.beginPath();g.arc(nx1,axisY,4,0,Math.PI*2);g.fill();
 const p1Txt='① 先发生（过去的过去）';
 font(15,sans,700);const p1W=Math.ceil(g.measureText(p1Txt).width)+22;
 rounded(nx1-p1W/2,axisY-42,p1W,25,12,'#f3d9a7');
 type(p1Txt,nx1,axisY-24,15,'#843c19',sans,700);
 type('had run on an endless treadmill',nx1,axisY+(compact?28:32),compact?18:20,'#7a3110',latin,700);
 type('此前在无尽跑步机上拼命奔跑',nx1,axisY+(compact?51:58),compact?16:17,'#4d3927',sans,600);
 const n2Hot=activeStage>=2;
 if(n2Hot){
  g.save();g.globalAlpha=.22+.20*pulse;
  g.fillStyle='#5aa08b';g.beginPath();g.arc(nx2,axisY,17+3*pulse,0,Math.PI*2);g.fill();
  g.restore();
 }
 g.fillStyle=n2Hot?'#21534b':'#8aa39a';g.beginPath();g.arc(nx2,axisY,n2Hot?10:8,0,Math.PI*2);g.fill();
 g.fillStyle='#fffaf0';g.beginPath();g.arc(nx2,axisY,3.8,0,Math.PI*2);g.fill();
 const p2Txt='② 然后发生（沙发倾诉这一刻）';
 font(15,sans,700);const p2W=Math.ceil(g.measureText(p2Txt).width)+22;
 g.save();g.globalAlpha=n2Hot?1:0.55;
 rounded(nx2-p2W/2,axisY-42,p2W,25,12,'#d4e6da');
 type(p2Txt,nx2,axisY-24,15,'#21534b',sans,700);
 type('I confessed …, terrified of …',nx2,axisY+(compact?28:32),compact?18:20,'#1f3a36',latin,700);
 type('此刻向哥哥倾诉并点透恐惧',nx2,axisY+(compact?51:58),compact?16:17,'#35544c',sans,600);
 g.restore();
 g.fillStyle='#6c837c';g.beginPath();g.arc(nx3,axisY,7,0,Math.PI*2);g.fill();
 type('③ 现在',nx3,axisY-18,15,'#526b64',sans,700);
 type('Now',nx3,axisY+26,17,'#526b64',latin,600);
 g.textAlign='left';
}
function checkCard(c,dt){
 smallMeta(c,'回看这句话');
 fitWords(c.heading,59,174,1150,43,ink,serif,800);
 const totalDur=Math.max(3.0,c.frames/24);
 if(c.chronology && c.turns && c.turns.length>=4){
  // Sentence 3 4-turn chronological past-perfect assembly with visual horizontal timeline:
  const t1=c.turns[1].at, tZh=c.turns[2].at, tWhy=c.turns[3].at;
  const whyEnd=Math.max(tWhy+1.2,(c.turns.at(-1)?.end||totalDur)-0.25);
  const stage2=dt>=t1;
  g.save();g.globalAlpha=smoothstep(dt/.35);
  drawChronologyTimeline(58,192,1164,148,stage2?2:1,dt,true);
  g.restore();
  rounded(58,348,1164,104,8,'#f2eddf');
  rect(58,354,5,92,stage2?'#366456':ember);
  if(!stage2){
   const pulse=.55+.45*Math.sin(dt*5.5);
   const clauseEn="how hard I had run on an endless treadmill";
   const clauseZh='自己此前如何在无尽的跑步机上拼命奔跑（更早发生 → 过去完成时 had + 过去分词）';
   g.save();g.globalAlpha=.24+.18*pulse;rounded(76,358,1080,42,6,'#e6b568');g.restore();
   fitWords(clauseEn,84,389,1100,28,'#843c19',latin,700);
   fitWords(clauseZh,84,432,1100,21,'#4d3927',sans,650);
  }else{
   const p2=smoothstep((dt-t1)/.45);
   g.save();g.globalAlpha=p2;
   const lines=englishBlock(c.en,80,382,1110,25,31,true);
   const readingZh=dt>=tZh && dt<tWhy;
   if(readingZh){
    const glow=.22+.16*Math.sin((dt-tZh)*5.0);
    g.save();g.globalAlpha=glow;rounded(76,382+(lines-1)*31+8,1080,32,5,'#e6b568');g.restore();
   }
   fitWords(c.zh,80,382+(lines-1)*31+31,1110,22,readingZh?'#1f3a36':slate,sans,readingZh?650:550);
   g.restore();
  }
  if(dt>=tWhy){
   const whyA=smoothstep((dt-tWhy)/.35);
   const whyP=clamp01((dt-tWhy)/Math.max(1.2,whyEnd-tWhy));
   g.save();g.globalAlpha=whyA;
   type('为什么这样写',60,478,22,ember,sans,700);
   // Auto-fit font size so why block NEVER exceeds 2 lines (y <= 553 < 587!)
   let wfs=26, wlh=34;
   for(;wfs>=22;wfs-=1){
    font(wfs,sans,550);
    if(wrap(c.why,1135,false).length<=2){wlh=wfs+8;break;}
   }
   drawWipedBlock(c.why,60,516,1135,wfs,wlh,ink,sans,550,whyP,c.whyHighlights,c.whyHighlightTimes,dt);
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
  drawWipedBlock(c.why,60,502,1135,28,39,ink,sans,550,whyP,c.whyHighlights,c.whyHighlightTimes,dt);
  g.restore();
 }
}
function evidenceLine(text,row,cursor,needle,x,y,size,family,weight,colour,t,at){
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
 let size=32,rows,trans,zhSize=25,zhLh=31;
 for(;size>=20;size--){
  zhSize=size>=24?25:Math.max(20,size);
  zhLh=size>=24?31:(zhSize+5);
  font(size,latin,550);rows=wrap(en,w,true);
  font(zhSize,sans,550);trans=wrap(zh,w,false);
  if(rows.length*(size+6)+trans.length*zhLh+8<=height)break;
 }
 if(size<20)throw Error('Bilingual card overflow: '+en);
 let cur=0;for(const line of rows){cur=evidenceLine(en,line,cur,mark?.en,x,y+size,size,latin,550,ink,time,mark?.at);y+=size+6}
 y+=4;
 cur=0;for(const line of trans){cur=evidenceLine(zh,line,cur,mark?.zh,x,y+zhSize,zhSize,sans,550,'#35544c',time,mark?.at);y+=zhLh}
}
/* Universal Zero-Overflow 4K Visual Formula Board for ALL 10 Sentences (S01-S10) with Golden Spotlight + S10 Live Deletion Demo */
function drawUniversalFormulaBoard(c,time){
 const spec=c.grammarBoard.spec;
 const boardA=smoothstep((time-c.grammarBoardAt)/.35);
 const exHot=c.gbStep1At!==undefined && time>=c.gbStep1At;
 const delHot=Boolean(spec.emphDemo && c.gbDeleteAt!==undefined && time>=c.gbDeleteAt);
 const remHot=Boolean(spec.emphDemo && c.gbRemainAt!==undefined && time>=c.gbRemainAt);
 const s1Show=c.gbStep2At!==undefined && time>=c.gbStep2At;
 const s2Hot=c.gbStep3At!==undefined && time>=c.gbStep3At;
 const s3Hot=c.gbStep4At!==undefined && time>=c.gbStep4At;
 const formulaActive=!exHot;
 const exActive=exHot && !s1Show;

 // Zone 1: Top Formula Bar + Everyday Mini-Example + Usage Rules
 g.save();g.globalAlpha=boardA;
 rounded(58,178,1164,190,8,'#f5eee0');
 rect(58,186,5,174,ember);
 fitWords(spec.title,80,207,1112,20,ember,sans,700,15);

 // Formula Bar (flashes with golden spotlight when introducing formula; flashes crimson + strikethrough on It was / that in S10!)
 drawSpotlightRect(80,220,1120,48,8,'#efe1c2','#fae4bc',formulaActive,c.grammarBoardAt,time);
 const tagTxt=spec.formulaTag||'核心公式';
 rounded(92,228,90,32,16,ember);
 type(tagTxt,103,250,17,'#fff',sans,700);
 const toks=spec.formula||[];
 let fScale=19.5;
 const measureToks=(fs)=>{
  let total=0;
  for(const tk of toks){
   const fam=tk.fam==='latin'?latin:sans;
   const wt=tk.pill?750:700;
   font(fs,fam,wt);
   const tw=g.measureText(tk.t).width;
   total+=tk.pill?(tw+24):(tw+11);
  }
  return total;
 };
 while(measureToks(fScale)>992 && fScale>14){fScale-=0.5;}
 let fx=196;
 for(const tk of toks){
  const fam=tk.fam==='latin'?latin:sans;
  const wt=tk.pill?750:700;
  font(fScale,fam,wt);
  const tw=g.measureText(tk.t).width;
  if(tk.pill){
   const isDelPill=delHot && (tk.t==='It was' || tk.t==='that');
   const pillBg=isDelPill?(remHot?'#b07872':'#d62828'):tk.pill;
   rounded(fx-6,227,tw+14,34,7,pillBg);
   if(isDelPill && !remHot){
    const ddt=Math.max(0,time-c.gbDeleteAt);
    const fl=0.55+0.45*Math.sin(ddt*10.0);
    g.save();g.globalAlpha=fl;g.strokeStyle='#ffd97d';g.lineWidth=3.5;
    g.beginPath();g.roundRect(fx-7.5,225.5,tw+17,37,8);g.stroke();g.restore();
   }
   type(tk.t,fx+1,250,fScale,'#fff',fam,wt);
   if(isDelPill){
    const strikeP=smoothstep((time-c.gbDeleteAt)/0.45);
    g.save();g.strokeStyle='#fff3c4';g.lineWidth=3.0;
    g.beginPath();g.moveTo(fx-3,244);g.lineTo(fx-3+(tw+8)*strikeP,244);g.stroke();
    g.restore();
   }
   fx+=tw+22;
  }else{
   type(tk.t,fx,250,fScale,tk.col||'#5e4a35',fam,wt);
   fx+=tw+10;
  }
 }

 // Left Everyday Mini-Example Card (with S10 live crimson-gold flash + strikethrough + remaining-sentence reveal!)
 const exStartT=remHot?c.gbRemainAt:(delHot?c.gbDeleteAt:(c.gbStep1At||c.grammarBoardAt));
 drawSpotlightRect(80,278,574,80,7,exHot?'#f5e8cc':'#ebe5d6','#fae4bc',exActive,exStartT,time);
 if(spec.emphDemo && delHot){
  const ddt=Math.max(0,time-c.gbDeleteAt);
  const strikeP=smoothstep(ddt/0.50);
  const flashPulse=0.5+0.5*Math.sin(ddt*9.0);
  const lbl=remHot
   ?'② 删掉 It was 和 that → 看下面剩下的完整句子！'
   :'① 闪红并划掉这两处骨架（It was 与 that）！';
  fitWords(lbl,94,300,546,14.5,remHot?'#1b6b4b':'#c92a2a',sans,700,12);
  const segs=[
   {t:'It was',del:true},
   {t:' that evening ',del:false},
   {t:'that',del:true},
   {t:' I learned what courage meant.',del:false},
  ];
  let efs=18.5;
  for(;efs>=13.5;efs-=0.5){
   let tot=0;
   for(const sg of segs){font(efs,latin,sg.del?800:700);tot+=g.measureText(sg.t).width+(sg.del?6:0);}
   if(tot<=544)break;
  }
  let sx=94;
  for(const sg of segs){
   font(efs,latin,sg.del?800:700);
   const sw=g.measureText(sg.t).width;
   if(sg.del){
    if(!remHot){
     g.save();g.globalAlpha=0.35+0.45*flashPulse;rounded(sx-3,310,sw+6,23,5,'#ff6b6b');g.restore();
     g.save();g.globalAlpha=0.75+0.25*flashPulse;g.strokeStyle='#c92a2a';g.lineWidth=2.0;
     g.beginPath();g.roundRect(sx-3,310,sw+6,23,5);g.stroke();g.restore();
     type(sg.t,sx,327,efs,'#b01212',latin,800);
    }else{
     g.save();g.globalAlpha=0.38;rounded(sx-2,311,sw+4,21,4,'#d9c5be');g.restore();
     type(sg.t,sx,327,efs,'#9c7a74',latin,700);
    }
    g.save();g.strokeStyle=remHot?'#b83232':'#d62828';g.lineWidth=3.0;
    g.beginPath();g.moveTo(sx-2,321);g.lineTo(sx-2+(sw+4)*strikeP,321);g.stroke();
    g.restore();
    sx+=sw+5;
   }else{
    type(sg.t,sx,327,efs,'#155d42',latin,750);
    if(remHot){
     g.save();g.globalAlpha=0.85;rect(sx+2,331,Math.max(0,sw-4),2.4,'#1b7a55');g.restore();
    }
    sx+=sw;
   }
  }
  if(remHot){
   const rA=smoothstep((time-c.gbRemainAt)/0.35);
   g.save();g.globalAlpha=rA;
   rounded(90,335,554,20,5,'#d4ebd9');
   fitWords('剩余完整句：That evening I learned what courage meant. ✓ 完整通顺！',96,350,542,13.8,'#13523a',sans,750,11.5);
   g.restore();
  }else{
   fitWords('把句首 It was 和中间 that 一起划掉，看剩下的词是不是完整句！',94,350,546,14.2,'#a62222',sans,700,12);
  }
 }else{
  fitWords(spec.exLabel,94,300,546,14.5,exHot?'#8a3310':'#5e6e68',sans,700,12);
  const exPre=spec.exPre||'', exHotTxt=spec.exHot||'', exPost=spec.exPost||'';
  let efs=19, wPre=0, wHot=0, wPost=0;
  for(;efs>=13.5;efs-=0.5){
   font(efs,latin,650);wPre=g.measureText(exPre).width;wPost=g.measureText(exPost).width;
   font(efs,latin,800);wHot=g.measureText(exHotTxt).width;
   if(wPre+wHot+wPost<=546)break;
  }
  if(exPre)type(exPre,94,327,efs,'#35544c',latin,650);
  if(exHotTxt){
   type(exHotTxt,94+wPre,327,efs,'#a1330e',latin,800);
   if(exHot)rect(94+wPre,332,wHot,2.4,'#c65224');
  }
  if(exPost)type(exPost,94+wPre+wHot,327,efs,'#1f3a36',latin,650);
  fitWords(spec.exNote,94,350,546,14.5,'#5e4633',sans,600,12);
 }

 // Right Usage Rules Card (also spotlights when remHot activates on S10!)
 drawSpotlightRect(670,278,530,80,7,'#e7efe4','#fae4bc',remHot && !s1Show,c.gbRemainAt||c.grammarBoardAt,time);
 fitWords(spec.ruleTitle,686,300,500,15,(remHot && !s1Show)?'#8a3310':'#21534b',sans,700,12.5);
 fitWords(spec.rule1,686,325,500,14.2,'#1f3a36',sans,650,12);
 fitWords(spec.rule2,686,349,500,14.2,'#35544c',sans,600,12);
 g.restore();

 // Zone 2: Bottom Live Step-by-Step Assembly into THIS Sentence (2-step or 3-step)
 if(s1Show){
  const z2A=smoothstep((time-c.gbStep2At)/.38);
  g.save();g.globalAlpha=z2A;
  rounded(58,376,1164,198,8,'#e7efe4');
  rect(58,384,5,182,'#366456');
  fitWords(spec.applyTitle,80,404,1112,19.5,'#285b54',sans,700,15);

  const steps=spec.steps||[];
  const nSteps=steps.length;
  const gap=nSteps===3?40:48;
  const widths=spec.widths||(nSteps===3?[346,346,348]:[536,536]);
  let cx=80;
  for(let si=0;si<nSteps;si++){
   const st=steps[si];
   const cw=widths[si];
   const shown=(si===0)?s1Show:((si===1)?s2Hot:s3Hot);
   const active=(si===0 && s1Show && !s2Hot) || (si===1 && s2Hot && (nSteps===2 || !s3Hot)) || (si===2 && s3Hot);
   const startT=(si===0)?(c.gbStep2At||time):((si===1)?(c.gbStep3At||time):(c.gbStep4At||time));

   // Arrow before card si > 0
   if(si>0){
    const arrCol=shown?'#b8421b':'#8ca398';
    g.save();g.globalAlpha=shown?1:0.4;
    const ax0=cx-gap+6, ax1=cx-14;
    line([[ax0,471],[ax1,471]],arrCol,3);
    drawArrowHead(ax1,471,arrCol);
    g.restore();
   }

   g.save();
   g.globalAlpha=shown?1:0.45;
   drawSpotlightRect(cx,416,cw,110,7,'#f4f0e4','#fae4bc',active,startT,time);
   badgePill(st.badge,cx+12,424,st.color||'#366456','#fff',14,24,18,cw-24);

   // English text: auto-fit into 1 or 2 lines inside [y=456..500]
   const innerW=cw-26;
   let sfs=20, sLines=[st.en];
   for(;sfs>=14.5;sfs-=0.5){
    font(sfs,latin,750);
    sLines=wrap(st.en,innerW,true);
    if(sLines.length<=2)break;
   }
   const enColor=active?'#8a2c0c':'#1f3a36';
   if(sLines.length===1){
    type(sLines[0],cx+14,480,sfs,enColor,latin,750);
   }else{
    const lh=Math.round(sfs+4);
    type(sLines[0],cx+14,471,sfs,enColor,latin,750);
    type(sLines[1],cx+14,471+lh,sfs,enColor,latin,750);
   }
   fitWords(st.zh,cx+14,516,innerW,14.5,'#4d5f5a',sans,600,11.5);
   g.restore();

   cx+=cw+gap;
  }

  // Bottom Summary Motto Bar
  rounded(80,534,1120,30,6,'#d7e7dc');
  fitWords(spec.summary,98,554,1084,15.5,'#1f4d43',sans,700,12.5);
  g.restore();
 }
}
function evidenceCard(c,time,p){
 const recap=c.kind==='given';
 smallMeta(c,recap?'读题 · 划出线索':'从原文到续写');
 fitWords(c.heading,58,161,1160,39,ink,serif,800);
 const pair=(y,h,tag,en,zh,tone,mark)=>{
  rounded(58,y,1164,h,8,tone);rect(58,y+7,5,h-14,ember);
  if(tag.startsWith('原文第'))tag=(tag.includes('节选')?'原文节选':'原文原句')+'　'+tag.replace('原文','').replace(' · 节选','');
  type(tag,80,y+31,20,ember,sans,700);
  pairedEvidence(en,zh,80,y+39,1116,h-43,mark,time);
 };
 if(recap){
  const inPara2=Boolean(c.para2Preview && c.para2At!==undefined && time>=c.para2At && (c.para2End===undefined || time<c.para2End));
  if(inPara2){
   const a2=smoothstep((time-c.para2At)/.35);
   const p2MarkAt=(c.para2MarkAt!==undefined)?c.para2MarkAt:(c.para2At+0.35);
   g.save();g.globalAlpha=a2;
   pair(184,178,'题给第二段段首',c.para2Preview[0],c.para2Preview[1],'#e5ece1',
        {en:c.para2Preview[0],zh:c.para2Preview[1],at:p2MarkAt});
   g.restore();
   const hintAt=(c.para2HintAt!==undefined)?c.para2HintAt:(p2MarkAt+1.8);
   if(c.para2Hint && time>=hintAt){
    const ah=smoothstep((time-hintAt)/.35);
    const hDur=Math.max(1.4,((c.para2End!==undefined)?c.para2End:(c.frames/24))-hintAt-0.25);
    const hProg=clamp01((time-hintAt)/hDur);
    g.save();g.globalAlpha=ah;
    rounded(58,384,1164,174,8,'#e8efe5');
    rect(58,392,5,158,'#366456');
    type('倒推第一段脉络',80,422,22,ember,sans,700);
    drawWipedBlock(c.para2Hint,80,464,1110,26,40,ink,sans,650,hProg,[],null,time);
    g.restore();
   }
   return;
  }
  const backA=(c.para2End!==undefined && time>=c.para2End)?smoothstep((time-c.para2End)/.35):1;
  g.save();g.globalAlpha=backA;
  pair(184,178,c.locator,...c.sourcePairs[0],'#f2eddf',c.marks?.[0]);
  g.restore();
  const logicAt=(c.logicAt!==undefined)?c.logicAt:((c.turns && c.turns.length>=2)?c.turns[1].at:3.5);
  const dur=Math.max(2.0,(c.frames/24)-logicAt);
  if(time>=logicAt){
   const a=smoothstep((time-logicAt)/.38);
   const prog=clamp01((time-logicAt)/Math.max(1.5,dur-.4));
   g.save();g.globalAlpha=a;
   rounded(58,384,1164,174,8,'#e8efe5');
   rect(58,392,5,158,'#366456');
   type('读题所得',80,422,22,ember,sans,700);
   drawWipedBlock(c.logic,80,464,1110,26,40,ink,sans,650,prog,[],null,time);
   g.restore();
  }
  return;
 }
 const markAt=c.marks?.[0]?.at??0.8;
 const quoteAt=(c.quoteAt!==undefined)?c.quoteAt:Math.max(0.15,markAt-0.4);
 const para2At=(c.para2At!==undefined)?c.para2At:2.8;
 const totalDur=Math.max(3.0,c.frames/24);
 if(c.grammarBoard && c.grammarBoardAt!==undefined && time>=c.grammarBoardAt){
  drawUniversalFormulaBoard(c,time);
  return;
 }
 const measureQuoteH=(en,zh)=>{
  let s=32,r,tr,zs=25,zlh=31;
  for(;s>=20;s--){
   zs=s>=24?25:Math.max(20,s);
   zlh=s>=24?31:(zs+5);
   font(s,latin,550);r=wrap(en,1116,true);
   font(zs,sans,550);tr=wrap(zh,1116,false);
   if(r.length*(s+6)+tr.length*zlh+8<=141)break;
  }
  return Math.max(134,Math.min(184,r.length*(s+6)+tr.length*zlh+54));
 };
 let quoteH=measureQuoteH(c.sourceEn,c.sourceZh);
 if(c.para2Preview)quoteH=Math.max(quoteH,measureQuoteH(c.para2Preview[0],c.para2Preview[1]));
 const quoteY=178;
 if(c.para2Preview && time<quoteAt && time>=para2At){
  const a0=smoothstep((time-para2At)/0.35);
  g.save();g.globalAlpha=a0;
  pair(quoteY,quoteH,'题给第二段段首',c.para2Preview[0],c.para2Preview[1],'#e5ece1',
       {en:c.para2Preview[0],zh:c.para2Preview[1],at:para2At+0.35});
  g.restore();
 }else if(time>=quoteAt){
  const qa=smoothstep((time-quoteAt)/0.35);
  g.save();g.globalAlpha=qa;
  pair(quoteY,quoteH,c.locator,c.sourceEn,c.sourceZh,'#f2eddf',c.marks?.[0]);
  g.restore();
 }
 const steps=c.steps||[];
 const boxY=quoteY+quoteH+8;
 let stepFs=24,stepLh=32,goalFs=24,goalLh=30,boxH=154,s1Base=boxY+62,s2Base=boxY+106,goalBase=boxY+182;
 for(const cfg of [
  {sf:24,slh:32,sg:12,gf:24,glh:30,hh:38},
  {sf:24,slh:30,sg:10,gf:23,glh:28,hh:36},
  {sf:23,slh:29,sg:9,gf:22,glh:27,hh:35},
  {sf:22,slh:28,sg:8,gf:22,glh:26,hh:34},
  {sf:21,slh:26,sg:6,gf:21,glh:25,hh:32}
 ]){
  font(cfg.sf,sans,600);
  const rows1=steps[0]?wrap(steps[0],1082,false):[];
  const rows2=steps[1]?wrap(steps[1],1082,false):[];
  font(cfg.gf,sans,650);
  const rowsG=c.logic?wrap(c.logic,1032,false):[];
  const b1=boxY+cfg.hh+cfg.sf;
  const b2=b1+Math.max(1,rows1.length)*cfg.slh+cfg.sg;
  const lastBase=rows2.length?(b2+(rows2.length-1)*cfg.slh):(b1+Math.max(0,rows1.length-1)*cfg.slh);
  const bh=(lastBase+18)-boxY;
  const gb=boxY+bh+26;
  const gBottom=gb+Math.max(0,rowsG.length-1)*cfg.glh+10;
  stepFs=cfg.sf;stepLh=cfg.slh;goalFs=cfg.gf;goalLh=cfg.glh;
  boxH=bh;s1Base=b1;s2Base=b2;goalBase=gb;
  if(gBottom<=581)break;
 }
 const st=c.stepTimes;
 const t1=(st&&st[0]!==undefined)?st[0]:(quoteAt+Math.max(1.2,(totalDur-quoteAt)*.22));
 const t2=(st&&st[1]!==undefined)?st[1]:(quoteAt+Math.max(2.4,(totalDur-quoteAt)*.52));
 const tGoal=(st&&st[2]!==undefined)?st[2]:(quoteAt+Math.max(3.4,(totalDur-quoteAt)*.76));
 if(time>=t1){
  const boxA=smoothstep((time-t1)/.32);
  const w1=clamp01((time-t1)/Math.max(1.2,Math.min(3.2,t2-t1-.12)));
  g.save();g.globalAlpha=boxA;
  rounded(58,boxY,1164,boxH,8,'#e7efe4');
  rect(58,boxY+8,5,boxH-16,'#366456');
  type('写作构思 · 一步步推出来',80,boxY+30,20,'#285b54',sans,700);
  if(steps[0]){
   rounded(80,s1Base-19,24,24,12,'#366456');
   type('1',87,s1Base-1,16,'#fff',sans,700);
   drawWipedBlock(steps[0],114,s1Base,1082,stepFs,stepLh,ink,sans,600,w1,[],null,time);
  }
  g.restore();
 }
 if(time>=t2 && steps[1]){
  const a2=smoothstep((time-t2)/.30);
  const w2=clamp01((time-t2)/Math.max(1.2,Math.min(3.2,tGoal-t2-.12)));
  g.save();g.globalAlpha=a2;
  rounded(80,s2Base-19,24,24,12,ember);
  type('2',87,s2Base-1,16,'#fff',sans,700);
  drawWipedBlock(steps[1],114,s2Base,1082,stepFs,stepLh,ink,sans,600,w2,[],null,time);
  g.restore();
 }
 if(time>=tGoal){
  const aG=smoothstep((time-tGoal)/.30);
  const wG=clamp01((time-tGoal)/Math.max(1.0,Math.min(2.6,totalDur-tGoal-.25)));
  g.save();g.globalAlpha=aG;
  type('本句目标',61,goalBase,22,ember,sans,700);
  drawWipedBlock(c.logic,180,goalBase,1032,goalFs,goalLh,ink,sans,650,wG,[],null,time);
  g.restore();
 }
}
function reviewCard(c,p,t){
 pill(c.chapter,59,113);
 const titleEnd=textBlock(c.heading,58,214,503,42,58,ink,serif,850);
 rect(61,titleEnd+24,46,4,ember);
 const detailEnd=textBlock(c.detail,59,titleEnd+70,495,24,38,slate,sans,500);
 drawPlateBox(c.scene,608,107,610,352,p,t,'我们安排的情节');
 const wcY=Math.max(512,detailEnd+42);
 if(c.wordCounts)type('题给段首另计　第一段 '+c.wordCounts[0]+' 词　第二段 '+c.wordCounts[1]+' 词',59,wcY,22,slate,sans,600);
 type('收笔自查',62,Math.min(562,wcY+35),19,ember,sans,700);
}
function subtitleFooter(c,local,frame,total){
 rect(0,587,1280,133,ink);
 if(c.kind==='recap' && c.row===0 && local < (c.captions[0]?.at ?? 0)){
  rect(58,693,1162,2,'#5b7674');rect(58,692,1162*(frame+1)/total,3,'#e3b06d');return;
 }
 const sub=c.captions.filter(v=>v.at<=local).at(-1)||c.captions[0];
 if(sub?.meaning){
  g.textAlign='center';
  fitWords(sub.text,640,630,1160,31,'#fff8e5',latin,600);
  fitWords(sub.meaning,640,671,1160,25,'#e2eada',sans,550);g.textAlign='left';
  rect(58,693,1162,2,'#5b7674');rect(58,692,1162*(frame+1)/total,3,'#e3b06d');
  return;
 }
 const txt=sub?.text||'';
 font(25,sans);let rows=wrap(txt,1145,false);
 const size=rows.length>2?22:25;
 if(size!==25){font(size,sans);rows=wrap(txt,1145,false)}
 g.textAlign='center';
 rows.forEach((s,n)=>type(s,640,rows.length===1?654:637+n*36,size,'#fff7e9',sans,500));
 g.textAlign='left';
 rect(58,693,1162,2,'#5b7674');rect(58,692,1162*(frame+1)/total,3,'#e3b06d');
}
window.draw=function(frame,tl){
 const c=tl.find(v=>v.first<=frame&&frame<v.first+v.frames)||tl.at(-1);
 const dtFrame=frame-c.first,t=frame/24,p=Math.min(1,dtFrame/Math.max(1,c.frames-(c.silentHoldFrames||0)-1));
 g.setTransform(3,0,0,3,0,0);g.textAlign='left';deepTop();header(c);
 if(c.kind==='recap')recapCard(c,dtFrame,p,t);
 else if(c.kind==='evidence'||c.kind==='given')evidenceCard(c,dtFrame/24,p);
 else if(c.kind==='build')dualBuild(c,p,dtFrame/24);
 else if(c.kind==='example')dualExample(c,p,t);
 else if(c.kind==='check')checkCard(c,dtFrame/24);
 else reviewCard(c,p,t);
 const totalActive=tl.at(-1).first+tl.at(-1).frames-(tl.at(-1).silentHoldFrames||0);
 subtitleFooter(c,dtFrame/24,Math.min(frame,totalActive-1),totalActive);
};
