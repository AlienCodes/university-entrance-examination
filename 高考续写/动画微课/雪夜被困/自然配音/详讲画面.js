/* Enlarged teaching labels and stable, directly adjacent bilingual pairs. */
const artKeys={night:'ditch',ditch:'ditch',station:'train',platform:'train',window:'train',city:'reunion',sun:'garage',garage:'garage',cocoa:'cafe',cookies:'card',echo:'gift',hug:'hug',book:'book',tow:'tow'};
const sceneNames={ditch:'雪夜 · 车留在沟里',cafe:'咖啡馆 · 夫妇递上热饮',train:'车站 · 隔窗告别',reunion:'多伦多 · 当晚团聚',garage:'三天后 · 回来取车',gift:'车库前 · 交换心意',card:'自制饼干和卡片',tow:'承诺 · 安排拖车',hug:'车库前 · 瑞秋的回应',book:'迁移练习 · 借书与还书'};
const plates={};
window.loadLessonPlates=async function(files){
 await Promise.all(Object.entries(files).map(async ([name,url])=>{const im=new Image();im.src=url;await im.decode();plates[name]=im;}));
};
function fitWords(s,x,y,maxW,base,col,family,weight=500){
 let fs=base;font(fs,family,weight);
 while(g.measureText(s).width>maxW && fs>17){fs--;font(fs,family,weight)}
 type(s,x,y,fs,col,family,weight);return fs;
}
function shade(x,y,w,h,a,b){
 const d=g.createLinearGradient(x,y,x,y+h);d.addColorStop(0,a);d.addColorStop(1,b);g.fillStyle=d;g.fillRect(x,y,w,h);
}
function scenery(c,p,t){
 const key=artKeys[c.scene];
 if(!key){g.save();g.translate(608,107);g.beginPath();g.roundRect(0,0,610,398,8);g.clip();diagram(c.scene,p,t,c.kind);g.restore();return;}
 const img=plates[key],x=608,y=107,w=610,h=352;
 g.save();g.translate(x,y);g.beginPath();g.roundRect(0,0,w,h,8);g.clip();
 const target=Math.max(w/img.width,h/img.height),motion=ease(p);
 const k=target*(1.012+.025*motion),iw=k*img.width,ih=k*img.height;
 const dx=(w-iw)*(.48+.10*motion),dy=(h-ih)*(.48+.07*motion);
 g.drawImage(img,dx,dy,iw,ih);
 if(key==='ditch'){
   for(let i=0;i<45;i++){
    const sx=(i*47.7+t*(7+i%4))%653-20,sy=(i*31.3+t*(9+i%5))%375-10;
    g.globalAlpha=.14+.07*(i%3);line([[sx,sy],[sx-1.6,sy-2.1]],'#fff6df',.75+(i%3)*.35);
   }g.globalAlpha=1;
 }else if(key==='cafe'){
   for(let i=0;i<3;i++){
    const a=(t*.20+i/3)%1;g.globalAlpha=.14*Math.sin(Math.PI*a);
    g.beginPath();g.moveTo(291+i*5,209-a*24);g.bezierCurveTo(285+i*5,194-a*31,302+i*4,186-a*37,290+i*5,177-a*42);
    g.strokeStyle='#fff5da';g.lineWidth=1.6;g.stroke()
   }g.globalAlpha=1;
 }else if(key==='train'){
   const wash=g.createLinearGradient(280+32*Math.sin(t*.21),20,410+32*Math.sin(t*.21),285);wash.addColorStop(0,'#fff0');wash.addColorStop(.55,'rgba(247,237,201,.055)');wash.addColorStop(1,'#fff0');g.fillStyle=wash;g.fillRect(0,0,w,h);
 }
 shade(0,h-72,w,72,'rgba(18,39,43,0)','rgba(18,39,43,.64)');
 type(sceneNames[key],18,h-18,20,'#fffae8',sans,650);g.restore();
 const legend=(c.kind==='intro'||c.kind==='story'||(c.scene==='ditch'&&c.num<=2))?'原文留下的线索':(c.scene==='book'?'另一道题里的情节':'本课选择的一种续写');
 type(legend,610,494,18,slate,sans,600);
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
function dualBuild(c,p){
 smallMeta(c,'句子拆解');type(c.heading,58,179,45,ink,serif,850);
 type('为什么这样写',76,220,22,slate,sans,650);type('英文和对应意思',438,220,22,slate,sans,650);
 c.parts.forEach(([eng,why],i)=>{
   const y=238+i*111,h=101,hot=c.active===i;
   rounded(58,y,1162,h,6,hot?'#f3d9a7':'#eeeee2');if(hot)rect(58,y+3,5,h-6,ember);
   font(27,sans,700);const ls=wrap(why,334,false),yy=y+(ls.length===1?60:43);
   ls.forEach((s,n)=>type(s,78,yy+n*33,27,hot?ember:slate,sans,700));
   const fs=fitWords(eng,437,y+39,759,36,ink,latin,hot?700:500);
   if(hot){font(fs,latin,700);rect(437,y+46,g.measureText(eng).width*ease(p*5),2,ember)}
   fitWords(c.gloss[i],437,y+82,755,25,hot?'#49392d':'#405854',sans,550);
 });
}
function dualExample(c,p,t){
 smallMeta(c,'英文示范');type(c.heading,58,179,43,ink,serif,850);
 g.save();g.translate(827,215);g.scale(.64,.70);g.translate(-608,-107);scenery(c,p,t);g.restore();
 const x=59,width=745;let fs=33;
 function layout(size){return c.pairs.map(([en,zh])=>{font(size,latin,500);const a=wrap(en,width,true);font(23,sans,550);const b=wrap(zh,width,false);return {a,b,dh:a.length*(size+5)+b.length*31+16}})}
 let seq=layout(fs);
 while(seq.reduce((v,r)=>v+r.dh,0)>347&&fs>25)seq=layout(--fs);
 let y=225;
 seq.forEach(({a,b,dh},i)=>{
  const on=c.pairs[i][0].toLowerCase().includes(c.focus.toLowerCase());
  a.forEach((txt,j)=>type(txt,x,y+j*(fs+5),fs,ink,latin,on?650:500));
  const zy=y+(a.length-1)*(fs+5)+33;
  b.forEach((txt,j)=>type(txt,x,zy+j*31,23,slate,sans,550));
  if(i<c.pairs.length-1)line([[x,zy+(b.length-1)*31+13],[784,zy+(b.length-1)*31+13]],'#d0d1c1',1);
  y+=dh;
 });
}
function contrastCard(c){
 smallMeta(c,c.axis);fitWords(c.heading,59,176,1145,44,ink,serif,800);
 fitWords(c.ask,60,220,1155,24,slate,sans,550);
 [c.before,c.after].forEach(([en,zh],n)=>{
  const y=243+n*144;rounded(58,y,1162,129,8,n?'#dee8dc':'#eeeade');
  type(n?'本句选择':'换个写法',79,y+51,27,n?'#285b54':slate,sans,700);
  fitWords(en,257,y+48,927,35,ink,latin,n?700:500);
  fitWords(zh,257,y+92,930,25,slate,sans,550);
 });
}
function checkCard(c){
 smallMeta(c,'回看这句话');type(c.axis,59,190,44,ink,serif,850);
 type('给自己一个检查问题',61,258,24,ember,sans,700);
 const bottom=textBlock(c.test,61,329,1110,36,53,ink,serif,750);
 line([[60,bottom+32],[1217,bottom+32]],'#bfcbbe',1.5);
 type('它在全文里起的作用',61,bottom+75,24,'#34695f',sans,700);
 textBlock(c.payoff,61,bottom+132,1120,30,40,ink,sans,550);
}
function methodCard(c){
 smallMeta(c,'写前读题');type(c.heading,58,183,43,ink,serif,850);
 c.rules.forEach((s,i)=>{const y=229+i*98;rounded(59,y,1159,78,7,i===0?'#e0e9dc':'#efeddf');type(['线索','情节','语言'][i],82,y+50,24,ember,sans,700);type(s,215,y+52,30,ink,serif,700)});
}
function detailFooter(c,t,frame,total){
 const sub=c.captions.filter(v=>v.at<=t).at(-1)||c.captions[0];
 if(!sub?.meaning){subtitle(c,t,frame,total);return}
 rect(0,587,1280,133,ink);g.textAlign='center';
 fitWords(sub.text,640,630,1160,31,'#fff8e5',latin,600);
 fitWords(sub.meaning,640,671,1160,25,'#e2eada',sans,550);g.textAlign='left';
 rect(58,693,1162,2,'#5b7674');rect(58,692,1162*(frame+1)/total,3,'#e3b06d');
}
// A single, slow colour cue begins at the spoken reference. Keep each line in place.
function evidenceLine(text,row,cursor,needle,x,y,size,family,weight,colour,t,at) {
 const start=text.indexOf(row,cursor);
 type(row,x,y,size,colour,family,weight);
 if(!needle || start<0 || t<=at)return start+row.length;
 const begin=text.indexOf(needle),left=Math.max(start,begin),right=Math.min(start+row.length,begin+needle.length);
 if(begin<0 || left>=right)return start+row.length;
 const dt=t-at, smooth=f=>{const u=Math.max(0,Math.min(1,f));return u*u*(3-2*u)};
 const rising=smooth(dt/1.05),settling=smooth((dt-2.35)/1.2);
 const warm=rising*(1-.66*settling);
 font(size,family,weight);
 const a=x+g.measureText(text.slice(start,left)).width, span=text.slice(left,right),w=g.measureText(span).width;
 g.save();g.globalAlpha=.5*warm;rounded(a-2,y-size*.84,w+4,size*1.08,3,'#e6b568');
 g.restore();type(span,a,y,size,colour,family,weight);
 g.save();g.globalAlpha=warm*.87;type(span,a,y,size,'#843c19',family,weight);g.restore();
 g.save();g.globalAlpha=rising*(1-.38*settling);rect(a,y+4,w*rising,1.8,'#a5562b');g.restore();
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
function evidenceCard(c,time){
 const recap=c.kind==='sourceOverview';
 smallMeta(c,recap?'读题 · 划出线索':'逐句对照 · 从原文到续写');
 fitWords(c.heading,58,161,1160,40,ink,serif,800);
 const pair=(y,h,tag,en,zh,tone,mark)=>{
  rounded(58,y,1164,h,8,tone);rect(58,y+7,5,h-14,tag==='本句续写'?'#407363':ember);
  if(tag.startsWith('原文第'))tag=(tag.includes('节选')?'原文节选':'原文原句')+'　'+tag.replace('原文','').replace(' · 节选','');
  type(tag,80,y+31,20,tag==='本句续写'?'#366456':ember,sans,700);
  pairedEvidence(en,zh,80,y+39,1116,h-43,mark,time);
 };
 if(recap && c.sourcePairs.length===1){
  pair(183,285,c.locator,...c.sourcePairs[0],'#f2eddf',c.marks[0]);
 }else{
  const data=recap?c.sourcePairs:[[c.sourceEn,c.sourceZh],[c.en,c.pairs.map(q=>q[1]).join('')]];
  const extra=c.num===6?23:0;
  pair(181,162+extra,recap?'题给第一段段首':c.locator,...data[0],'#f2eddf',c.marks[0]);
  pair(347+extra,178-extra,recap?'题给第二段段首':'本句续写',...data[1],'#e5ece1',recap?c.marks[1]:null);
 }
 type(recap?'读题所得':'写作推理',61,552,22,ember,sans,700);
 fitWords(c.logic,180,552,1035,26,ink,sans,650);
}
function drawDetail(frame,tl){
 const c=tl.find(v=>v.first<=frame&&frame<v.first+v.frames),dt=frame-c.first,t=frame/24,p=dt/Math.max(1,c.frames-1);
 g.setTransform(1.5,0,0,1.5,0,0);g.textAlign='left';deepTop();header(c);
 if(c.kind==='evidence'||c.kind==='sourceOverview')evidenceCard(c,dt/24);else if(c.kind==='build')dualBuild(c,p);else if(c.kind==='example')dualExample(c,p,t);
 else if(c.kind==='contrast')contrastCard(c);else if(c.kind==='check')checkCard(c);else if(c.kind==='method')methodCard(c);else storyCard(c,p,t);
 detailFooter(c,dt/24,frame,tl.at(-1).first+tl.at(-1).frames);
}
draw=drawDetail;
