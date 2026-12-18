// D2-01 · v0.1 · 提取自《稳就业》v2.8 第12镜的 verb、word、light。只绘制透明层，不启动播放。
(function(host){
'use strict';
function draw(g,ms,options={}){
 const {from='着力',to='加力',x=731,y=1072,scale=.83,birth=84,start=1624,change=2664,end=3294}=options;
 const [before,fixed]=Array.from(from),[after,same]=Array.from(to);
 if(!/^[\p{Script=Han}]{2}$/u.test(from)||!/^[\p{Script=Han}]{2}$/u.test(to)||fixed!==same||before===after)throw Error('请输入两个末字相同、首字不同的双字词');
 if(![ms,x,y,scale,birth,start,change,end].every(Number.isFinite)||!(birth>=0&&birth+250<=start&&start+270<=change&&change+145<=end&&scale>0&&x-230*scale>=108&&x+230*scale<=972&&y-150*scale>=231&&y+150*scale<=1536))throw Error('检查时间顺序、位置和安全区');
 g.save();
const clamp01=x=>Math.min(1,Math.max(0,x)),step=(m,a,b)=>{let t=clamp01((m-a)/(b-a));return t*t*(3-2*t)},out=(m,a,b)=>1-Math.pow(1-clamp01((m-a)/(b-a)),3);
 function word(str,x,y,size,gold=true,w=760,depth=4){
  g.save();g.translate(x,y);g.font=size+'px xy';g.textAlign='center';g.lineJoin='round';
  let q=g.measureText(str),top=-.5*(q.actualBoundingBoxAscent+q.actualBoundingBoxDescent),b=top+q.actualBoundingBoxAscent;
  let ink=g.createLinearGradient(0,top,0,-top);(gold?['#fffde4','#fff1b6','#ffcd68','#ffe49c']:['#fff','#fffcf4','#ebe8e2','#fff']).forEach((a,j)=>ink.addColorStop([0,.34,.84,1][j],a));
  g.shadowColor='#100b0ae6';g.shadowBlur=14;g.shadowOffsetY=7;
  g.strokeStyle='#23170fbb';g.lineWidth=size*.033;g.strokeText(str,0,b+depth,w);g.shadowColor='transparent';
  g.fillStyle=gold?'#905020':'#484039';g.fillText(str,0,b+depth,w);
  g.fillStyle=ink;g.fillText(str,0,b,w);g.restore()
 }
 function light(x,y,w,a){
  g.save();g.globalAlpha*=a;let l=g.createLinearGradient(x-w/2,0,x+w/2,0);
  ['#ffbf4e00','#f7b953','#fffacf','#f7b953','#ffbf4e00'].forEach((c,i)=>l.addColorStop(i/4,c));
  g.fillStyle=l;g.shadowColor='#ffa122';g.shadowBlur=8;g.fillRect(x-w/2,y,w,3);g.restore()
 }

  let reveal=out(ms,birth,birth+250),p=step(ms,change-65,change+145),z=out(ms,start,start+205);
  g.globalAlpha=reveal*(1-step(ms,end,end+180));g.translate(0,(1-reveal)*25);
  g.translate(x,y);g.scale(scale,scale);g.translate(-x,-y);
  light(x,y+100,380*reveal,.94);
  word(fixed,x+85,y,166,false);
  g.save();g.beginPath();g.rect(x-196,y-98,198,194);g.clip();
  if(z<1)light(x-81,y+63,130,1-z);
  if(p<1)word(before,x-81,y+181*(1-z)-191*p,166,false);
  if(p>0)word(after,x-81,y+191*(1-p),166,true);g.restore()
 
 g.restore();
}
host.FinanceD201=Object.freeze({draw,version:'0.1'});
})(globalThis);
