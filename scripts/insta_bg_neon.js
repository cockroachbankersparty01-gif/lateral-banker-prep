// Neon light-streak background drawn for time t (deterministic, so every frame can be rendered on demand)
(function(){
const W=1080,H=1920,c=document.getElementById('neo'),x=c.getContext('2d');
let seed=7;const R=()=>{seed=(seed*16807)%2147483647;return seed/2147483647;};
const parts=[...Array(140)].map(()=>({x:R()*W,y:R()*H,r:1+R()*3.5,v:10+R()*40,p:R()*6.28,h:R()<.6?190:285}));
const traces=[...Array(26)].map(()=>{const x0=R()*W,pts=[[x0,H]];let px=x0,py=H;for(let k=0;k<4;k++){py-=60+R()*120;pts.push([px,py]);px+=(R()<.5?-1:1)*(40+R()*120);py-=40+R()*60;pts.push([px,py]);}return {pts,h:R()<.5?190:285,o:R()*3};});
window.neo=function(t){
 x.globalCompositeOperation='source-over';
 const g=x.createLinearGradient(0,0,0,H);g.addColorStop(0,'#05081a');g.addColorStop(.55,'#0a0c2a');g.addColorStop(1,'#140728');x.fillStyle=g;x.fillRect(0,0,W,H);
 x.globalCompositeOperation='lighter';
 // circuit traces at the bottom, pulses running up
 for(const tr of traces){x.strokeStyle=`hsla(${tr.h},100%,60%,.18)`;x.lineWidth=3;x.beginPath();tr.pts.forEach((p,i)=>i?x.lineTo(p[0],p[1]):x.moveTo(p[0],p[1]));x.stroke();
   const k=((t*0.5+tr.o)%1.6)/1.6*(tr.pts.length-1),i=Math.floor(k),f=k-i;if(i<tr.pts.length-1){const a=tr.pts[i],b=tr.pts[i+1],px=a[0]+(b[0]-a[0])*f,py=a[1]+(b[1]-a[1])*f;
   const rg=x.createRadialGradient(px,py,0,px,py,26);rg.addColorStop(0,`hsla(${tr.h},100%,75%,.9)`);rg.addColorStop(1,'transparent');x.fillStyle=rg;x.fillRect(px-26,py-26,52,52);}}
 // flowing light ribbons
 const ribbons=[[190,0,1],[200,1.7,.8],[285,3.1,1.1],[300,4.4,.7],[180,5.6,.9],[275,2.3,.6]];
 for(const [h,ph,sp] of ribbons){for(let pass=0;pass<2;pass++){x.strokeStyle=pass?`hsla(${h},100%,80%,.9)`:`hsla(${h},100%,60%,.22)`;x.lineWidth=pass?2.2:16;x.beginPath();
   for(let s=0;s<=60;s++){const u=s/60,yy=H*(0.18+0.75*u),xx=W*(0.5+0.42*Math.sin(u*3.2+ph+t*sp*0.9)+0.12*Math.sin(u*9+t*1.7+ph));s?x.lineTo(xx,yy):x.moveTo(xx,yy);}x.stroke();}}
 // drifting particles (bokeh)
 for(const p of parts){const yy=(p.y-t*p.v+H*10)%H,xx=p.x+Math.sin(t*0.8+p.p)*14,a=.35+.35*Math.sin(t*2+p.p);
   const rg=x.createRadialGradient(xx,yy,0,xx,yy,p.r*4);rg.addColorStop(0,`hsla(${p.h},100%,80%,${a})`);rg.addColorStop(1,'transparent');x.fillStyle=rg;x.fillRect(xx-p.r*4,yy-p.r*4,p.r*8,p.r*8);}
 x.globalCompositeOperation='source-over';
 const v=x.createRadialGradient(W/2,H/2,H*0.25,W/2,H/2,H*0.75);v.addColorStop(0,'transparent');v.addColorStop(1,'rgba(0,0,0,.55)');x.fillStyle=v;x.fillRect(0,0,W,H);
};})();
