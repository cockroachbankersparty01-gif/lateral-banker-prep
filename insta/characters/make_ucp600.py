import sys,asyncio,subprocess,json
sys.path.insert(0,'/home/claude/lateral-banker-prep/scripts');sys.path.insert(0,'/tmp/duo')
import insta_lesson as L, insta_bold as ib, datetime as dt
from chars import CHINTU,BANKER
from pathlib import Path
ROOT=Path('/home/claude/lateral-banker-prep')
lines=[tuple(x.split(":",1)) for x in (ROOT/'insta/tts/ucp600.dialog.txt').read_text().splitlines() if ":" in x]
lines=[(a.strip(),b.strip().replace("U C P six hundred","UCP 600").replace("I C C","ICC").replace("fifty lakh rupees","₹50 lakh").replace("Thirty-nine","39").replace("two thousand seven","2007").replace("twenty-one","21").replace("five banking","5 banking")) for a,b in lines]
shows=[("Will I get paid? 🤔","🚢"),("Letter of Credit","📜"),("UCP 600?","❓"),("39 articles · 2007","🌍"),("Cancel?","🤨"),("Irrevocable","🔒"),("Check my rice?","🍚"),("21 days","📄"),("And then?","⏳"),("5 banking days","✅"),("Thank you!","🙏"),("Save it 🔖","")]
wav=ROOT/'insta/tts/ucp600.dialog-Duo.wav'
dur,gl,env=L.gaps(wav);B=L.timing([{"say":t} for _,t in lines],dur,gl)
css=(ROOT/'scripts/insta_reel.css').read_text().replace('FONTURL',ib.FONT).replace('ICONURL',ib.ICON)
fd=(ROOT/'insta/assets/fonts').as_uri();bg=(ROOT/'scripts/insta_bg_silk.js').read_text()
cards=""
for i,((sp,t),(sh,em)) in enumerate(zip(lines,shows)):
    a=B[i];b=B[i+1] if i<len(lines)-1 else 999
    col="#ffd21f" if sp=="Banker" else "#fff"
    fs=120 if len(sh)<=10 else 96 if len(sh)<=15 else 80
    cards+=(f"<div class='sc2' style='opacity:0;animation:vis 0s {a}s forwards,hide 0s {b}s forwards'>"
            f"<div class='card pop' style='animation-delay:{a:.2f}s'><div class='em'>{em}</div><div class='sh' style='font-size:{fs}px;color:{col}'>{sh}</div></div></div>")
spk=[sp for sp,_ in lines];caps=[t for _,t in lines]
H=f"""<!doctype html><html><head><meta charset='utf-8'><style>{css}
@font-face{{font-family:Inter;src:url('{fd}/Inter-ExtraBold.otf');font-weight:800}}
#bg,.blob{{display:none}}#neo{{position:absolute;inset:0}}.sc2{{position:absolute;inset:0}}
.tagl{{position:absolute;top:150px;left:0;right:0;text-align:center}}.tagl span{{display:inline-block;background:#d7261e;border-radius:30px;padding:8px 26px;font:800 34px Inter;letter-spacing:.08em}}
.card{{position:absolute;left:90px;right:90px;top:250px;height:420px;background:rgba(10,14,40,.72);border:4px solid rgba(255,255,255,.25);border-radius:40px;text-align:center;padding-top:40px}}
.card .em{{font-size:150px;line-height:1}}.card .sh{{font-family:Anton;text-transform:uppercase;line-height:1.05;margin-top:24px}}
.char{{position:absolute;top:700px;transform-origin:50% 100%;transition:none}}#chintu{{left:40px}}#banker{{right:40px}}
.name{{position:absolute;top:1255px;font:800 36px Inter;padding:6px 22px;border-radius:30px}}#n1{{left:150px;background:#f28c28}}#n2{{right:150px;background:#12306b;border:3px solid #ffd21f}}
.cap{{position:absolute;left:50px;right:50px;top:1330px;text-align:center;font:800 50px/1.25 Inter;color:#fff;text-shadow:0 4px 18px rgba(0,0,0,.9)}}.cap b{{color:#ffd21f}}
.who{{color:#ffd21f}}
</style></head><body><canvas id='neo' width='1080' height='1920'></canvas><div id='bg'></div><div id='bar' style='animation-duration:{dur:.2f}s'></div>
<div class='brand'>LATERAL BANKER <b>PREP</b></div><div class='tagl'><span>🚢 TRADE FINANCE WITH CHINTU</span></div>
{cards}<div class='char' id='chintu'>{CHINTU}</div><div class='char' id='banker'>{BANKER}</div>
<div class='name' id='n1'>Chintu</div><div class='name' id='n2'>Banker Didi</div><div class='cap' id='cap'></div>
<script>{bg}</script><script>const ENV={json.dumps(env)},B={json.dumps(B)},S={json.dumps(spk)},C={json.dumps(caps)};
const K=/(UCP 600|letter of credit|irrevocable|documents, not goods|21 days|5 banking days|get paid|Lateral Banker Prep)/gi;
const ch=document.getElementById('chintu'),bk=document.getElementById('banker');
const cm=ch.querySelector('.mouth'),bm=bk.querySelector('.mouth'),ce=ch.querySelector('.eyes'),be=bk.querySelector('.eyes'),arm=ch.querySelector('#c-arm');
window.setT=t=>{{neo(t);document.getAnimations().forEach(a=>{{a.pause();a.currentTime=t*1000}});
 let k=0;while(k<C.length-1&&t>=B[k+1])k++;const who=S[k];
 document.getElementById('cap').innerHTML='<span class="who">'+(who=='Banker'?'Didi':'Chintu')+':</span> '+C[k].replace(K,'<b>$1</b>');
 const e=ENV[Math.min(ENV.length-1,Math.floor(t*30))]||0;const open=Math.min(1,e*1.6);
 const talkC=who=='Chintu',talkB=who=='Banker';
 cm.setAttribute('ry',talkC?(5+open*22):5);bm.setAttribute('ry',talkB?(5+open*20):5);
 const blink=(x)=>((t+x)%3.3)<0.12?0.1:1;
 ce.setAttribute('transform',`translate(0,${{168*(1-blink(0))}}) scale(1,${{blink(0)}})`);be.setAttribute('transform',`translate(0,${{168*(1-blink(1.4))}}) scale(1,${{blink(1.4)}})`);
 ch.style.transform=`translateY(${{Math.sin(t*3)*6}}px) scale(${{talkC?1.06:0.96}})`;ch.style.opacity=talkC?1:0.8;
 bk.style.transform=`translateY(${{Math.sin(t*3+1.5)*6}}px) scale(${{talkB?1.06:0.96}})`;bk.style.opacity=talkB?1:0.8;
 arm.setAttribute('transform',talkC?`rotate(${{Math.sin(t*8)*12}} 240 330)`:'rotate(0 240 330)');}}</script></body></html>"""
Path('/tmp/duo/fr').mkdir(exist_ok=True)
asyncio.run(ib.shoot_reel(H,'/tmp/duo/fr',secs=round(dur,2)))
f=Path('/tmp/ucp600-chintu.mp4')
subprocess.run(["ffmpeg","-y","-loglevel","error","-framerate","30","-i","/tmp/duo/fr/%04d.jpg","-i",str(wav),"-stream_loop","-1","-i",str(ROOT/"insta/assets/beat1.m4a"),"-filter_complex","[1:a]aresample=44100[v];[2:a]aresample=44100,volume=0.10[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0,aformat=channel_layouts=stereo[a]","-map","0:v","-map","[a]","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-t",f"{dur:.2f}","-movflags","+faststart",str(f)],check=True)
ib.add_outro(f,dt.date(2026,12,22));print('ok',[round(x,1) for x in B])
