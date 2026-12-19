// Silky flowing light-wave background (purple, pink, gold) with warm bokeh, drawn for time t
(function(){
const W=1080,H=1920,c=document.getElementById('neo'),x=c.getContext('2d');
let seed=11;const R=()=>{seed=(seed*16807)%2147483647;return seed/2147483647;};
const bok=[...Array(70)].map(()=>({x:R()*W,y:R()*H,r:6+R()*26,v:6+R()*18,p:R()*6.28,h:R()<.5?35:320}));
const ribbons=[ // [centre y, amplitude, tilt, phase, speed, hue from, hue to]
 [1500,260,-0.55,0.0,0.55,270,400],[1650,200,-0.35,1.8,0.45,300,390],
 [380,220,0.35,3.0,0.5,320,260],[250,180,0.5,4.4,0.4,400,300],[1000,320,-0.9,2.2,0.5,330,410]];
window.neo=function(t){
 x.globalCompositeOperation='source-over';
 const g=x.createLinearGradient(0,0,W,H);g.addColorStop(0,'#0b0612');g.addColorStop(.5,'#120816');g.addColorStop(1,'#0a0510');x.fillStyle=g;x.fillRect(0,0,W,H);
 x.globalCompositeOperation='lighter';
 for(const b of bok){const yy=(b.y-t*b.v+H*10)%H,xx=b.x+Math.sin(t*.5+b.p)*20,a=.12+.08*Math.sin(t*1.3+b.p);
   const rg=x.createRadialGradient(xx,yy,0,xx,yy,b.r);rg.addColorStop(0,`hsla(${b.h},90%,65%,${a*2})`);rg.addColorStop(.7,`hsla(${b.h},90%,60%,${a})`);rg.addColorStop(1,'transparent');x.fillStyle=rg;x.beginPath();x.arc(xx,yy,b.r,0,6.29);x.fill();}
 for(const [cy,amp,tilt,ph,sp,h1,h2] of ribbons){
   for(let k=0;k<56;k++){const f=k/55,off=(f-.5)*170,hue=h1+(h2-h1)*f;
     x.strokeStyle=`hsla(${hue},100%,${50+25*Math.sin(f*3.14)}%,${0.16+0.34*Math.sin(f*3.14)})`;x.lineWidth=2.4;x.beginPath();
     for(let s=0;s<=48;s++){const u=s/48,xx=-80+u*(W+160);
       const yy=cy+tilt*(xx-W/2)+off*(0.6+0.4*Math.sin(u*4+t*sp+ph))+amp*Math.sin(u*2.6+t*sp*1.2+ph+f*0.9)*0.6+amp*0.25*Math.sin(u*6.3-t*sp*1.6+ph*2);
       s?x.lineTo(xx,yy):x.moveTo(xx,yy);}x.stroke();}}
 x.globalCompositeOperation='source-over';
 const v=x.createRadialGradient(W/2,H*0.45,H*0.2,W/2,H*0.45,H*0.8);v.addColorStop(0,'rgba(0,0,0,.18)');v.addColorStop(1,'rgba(0,0,0,.45)');x.fillStyle=v;x.fillRect(0,0,W,H);
};})();
