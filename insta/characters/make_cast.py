"""Two-scene dialogue Reel with the illustrated cast (Vikram, Tara, Sir Doc, Rohan)."""
import sys, asyncio, subprocess, json, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import insta_lesson as L, insta_bold as ib

CAST = (ROOT / 'insta/characters/cast').as_uri()
FIX = [("U C P six hundred", "UCP 600"), ("I C C's", "ICC's"), ("fifty lakh rupees", "₹50 lakh"),
       ("Thirty-nine", "39"), ("twenty-one", "21"), ("five banking", "5 banking")]
NAMES = {"Doc": "Sir Doc"}

# scene: (dialog file, left speaker, right speaker, title, [(pose, card text, emoji) per line])
SCENES = [
    ("ucp-a", "Vikram", "Tara", "PART 1 · THE EXPORTER", [
        ("vikram_point", "Will I get paid?", "🚢"), ("tara_present", "Letter of Credit", "📜"),
        ("vikram_thumbs", "UCP 600?", "❓"), ("tara_stand", "39 articles · Irrevocable", "🔒"),
        ("vikram_point", "Check my rice?", "🍚"), ("tara_present", "Documents, not goods · 21 days", "📄")]),
    ("ucp-b", "Doc", "Rohan", "PART 2 · THE EXAMINER", [
        ("doc_pen", "5 banking days", "⏱️"), ("rohan_point", "Basmati vs Sona Masoori", "🔍"),
        ("doc_check", "Discrepancy! One notice", "❌"), ("rohan_hold", "Complying presentation", "✅"),
        ("doc_pen", "Save this 🔖", "")]),
]
GAP = 0.8  # pause between scenes
LIGHT_BG = """const cv=document.getElementById('neo'),cx=cv.getContext('2d');
const BL=[[180,420,260,'#cfe3ff'],[900,700,300,'#ffe2c7'],[250,1250,280,'#d9f2e6'],[860,1550,260,'#e6dcff'],[540,980,220,'#fff1b8']];
function neo(t){const g=cx.createLinearGradient(0,0,0,1920);g.addColorStop(0,'#f7f9fd');g.addColorStop(1,'#e8eff8');cx.fillStyle=g;cx.fillRect(0,0,1080,1920);
 BL.forEach(([x,y,r,c],i)=>{const X=x+Math.sin(t*.5+i)*60,Y=y+Math.cos(t*.4+i*1.7)*50;const rg=cx.createRadialGradient(X,Y,0,X,Y,r);rg.addColorStop(0,c);rg.addColorStop(1,'rgba(255,255,255,0)');cx.fillStyle=rg;cx.fillRect(0,0,1080,1920)});
 cx.strokeStyle='rgba(18,48,107,.06)';cx.lineWidth=2;for(let k=0;k<6;k++){cx.beginPath();for(let x=0;x<=1080;x+=20){const y=300+k*260+Math.sin(x/160+t*.8+k)*30;x?cx.lineTo(x,y):cx.moveTo(x,y)}cx.stroke()}}"""


def build(out):
    wavs, segs, t0 = [], [], 0.0
    for name, left, right, title, plan in SCENES:
        txt = (ROOT / f'insta/tts/{name}.dialog.txt').read_text().splitlines()
        lines = [tuple(s.strip() for s in x.split(":", 1)) for x in txt if ":" in x]
        wav = ROOT / f'insta/tts/{name}.dialog-Duo.wav'
        dur, gl, env = L.gaps(wav)
        B = L.timing([{"say": t} for _, t in lines], dur, gl)
        for i, ((sp, say), (pose, card, em)) in enumerate(zip(lines, plan)):
            for a, b in FIX: say = say.replace(a, b)
            segs.append(dict(a=t0 + B[i], b=t0 + (B[i + 1] if i < len(lines) - 1 else dur + GAP),
                             sp=sp, left=left, right=right, side='L' if sp == left else 'R',
                             say=say, pose=pose, card=card, em=em, title=title))
        wavs.append((wav, env, t0, dur)); t0 += dur + GAP
    total = t0 - GAP
    env = [0.0] * int(total * 30 + 2)
    for _, e, s, _d in wavs:
        for k, v in enumerate(e):
            if int(s * 30) + k < len(env): env[int(s * 30) + k] = v

    css = (ROOT / 'scripts/insta_reel.css').read_text().replace('FONTURL', ib.FONT).replace('ICONURL', ib.ICON)
    fd = (ROOT / 'insta/assets/fonts').as_uri(); bg = LIGHT_BG
    poses = sorted({s['pose'] for s in segs} | {"vikram_point", "tara_stand", "doc_pen", "rohan_hold"})
    imgs = "".join(f"<img class='pz' id='p_{p}' src='{CAST}/{p}.png'>" for p in poses)
    H = f"""<!doctype html><html><head><meta charset='utf-8'><style>{css}
@font-face{{font-family:Inter;src:url('{fd}/Inter-ExtraBold.otf');font-weight:800}}
#bg,.blob{{display:none}}.brand{{box-shadow:0 6px 20px rgba(18,48,107,.18)}}#bar{{background:#d7261e}}#neo{{position:absolute;inset:0}}
.tagl{{position:absolute;top:150px;left:0;right:0;text-align:center}}.tagl span{{display:inline-block;background:#d7261e;border-radius:30px;padding:8px 26px;font:800 34px Inter;letter-spacing:.08em}}
.card{{position:absolute;left:80px;right:80px;top:240px;height:330px;background:#12306b;border:4px solid #ffd21f;box-shadow:0 18px 40px rgba(18,48,107,.25);border-radius:40px;text-align:center;padding-top:28px}}
.card .em{{font-size:120px;line-height:1;height:120px}}.card .sh{{font-family:Anton;text-transform:uppercase;line-height:1.05;margin-top:22px;color:#ffd21f}}
.stage{{position:absolute;left:0;right:0;top:600px;height:720px}}
.floor{{position:absolute;left:60px;right:60px;top:1250px;height:60px;border-radius:50%;background:radial-gradient(rgba(18,48,107,.18),transparent 70%)}}
.pz{{position:absolute;bottom:0;max-height:660px;display:none;transform-origin:50% 100%}}
.nm{{position:absolute;top:1300px;font:800 36px Inter;padding:6px 22px;border-radius:30px;background:#12306b;border:3px solid #ffd21f}}
#nL{{left:110px;color:#fff}}#nR{{color:#fff}}#nR{{right:110px}}
.cap{{position:absolute;left:50px;right:50px;top:1390px;text-align:center;font:800 50px/1.25 Inter;color:#12306b;text-shadow:none}}.cap b{{color:#d7261e}}.who{{color:#d7261e}}
#ttl{{position:absolute;inset:0;z-index:20;white-space:nowrap;display:flex;align-items:center;justify-content:center;font:64px Anton;color:#fff;letter-spacing:.04em;background:rgba(8,12,36,.0);opacity:0}}
#ttl span{{background:#d7261e;padding:18px 40px;border-radius:24px}}
</style></head><body><canvas id='neo' width='1080' height='1920'></canvas><div id='bg'></div><div id='bar' style='animation-duration:{total:.2f}s'></div>
<div class='brand'>LATERAL BANKER <b>PREP</b></div><div class='tagl'><span>🚢 TRADE FINANCE · UCP 600</span></div>
<div class='card' id='card'><div class='em' id='em'></div><div class='sh' id='sh'></div></div>
<div class='floor'></div><div class='stage'>{imgs}</div>
<div class='nm' id='nL'></div><div class='nm' id='nR'></div><div class='cap' id='cap'></div><div id='ttl'><span id='tt'></span></div>
<script>{bg}</script><script>const ENV={json.dumps([round(x,3) for x in env])},S={json.dumps(segs)},N={json.dumps(NAMES)};
const K=/(UCP 600|letter of credit|irrevocable|documents, not goods|21 days|5 banking days|discrepancy|complying presentation|get paid|Lateral Banker Prep)/gi;
const $=id=>document.getElementById(id);const nm=x=>N[x]||x;
function poseOf(who,k){{for(let j=k;j>=0;j--)if(S[j].sp==who&&S[j].left==S[k].left)return S[j].pose;
 for(let j=k;j<S.length;j++)if(S[j].sp==who)return S[j].pose;return null}}
window.setT=t=>{{neo(t);document.getAnimations().forEach(a=>{{a.pause();a.currentTime=t*1000}});
 let k=0;while(k<S.length-1&&t>=S[k+1].a)k++;const s=S[k];
 const first=k==0||S[k-1].left!=s.left, since=t-s.a;
 const e=ENV[Math.min(ENV.length-1,Math.floor(t*30))]||0;
 document.querySelectorAll('.pz').forEach(x=>x.style.display='none');
 const sceneStart=S.find(x=>x.left==s.left).a, inS=t-sceneStart;
 [['L',s.left,120],['R',s.right,120]].forEach(([side,who,m])=>{{
   const p=poseOf(who,k);if(!p)return;const el=$('p_'+p);el.style.display='block';
   const talk=s.sp==who, w=el.naturalWidth*Math.min(1,660/el.naturalHeight);
   const x=side=='L'?Math.max(20,300-w/2):Math.min(1060-w,780-w/2);
   const slide=Math.max(0,1-inS/0.5);const off=(side=='L'?-1:1)*700*slide*slide;
   const sc=talk?1.04+e*0.03:0.9, bob=Math.sin(t*3+(side=='L'?0:1.6))*5-(talk?e*10:0);
   el.style.left=x+'px';el.style.transform=`translate(${{off}}px,${{bob}}px) scale(${{sc}})`;
   el.style.filter=talk?'drop-shadow(0 10px 24px rgba(18,48,107,.35))':'opacity(.6) saturate(.7)';el.style.zIndex=talk?2:1;
   $('n'+side).textContent=nm(who);$('n'+side).style.opacity=talk?1:.55;}});
 const pop=Math.min(1,since/0.25);$('card').style.transform=`scale(${{0.85+0.15*pop}})`;$('card').style.opacity=pop;
 $('em').textContent=s.em;$('sh').textContent=s.card;$('sh').style.fontSize=(s.card.length<=12?100:s.card.length<=18?80:64)+'px';
 $('cap').innerHTML='<span class="who">'+nm(s.sp)+':</span> '+s.say.replace(K,'<b>$1</b>');
 const tv=inS<1.1?(inS<0.15?inS/0.15:inS>0.85?(1.1-inS)/0.25:1):0;$('ttl').style.opacity=tv;$('tt').textContent=s.title;}}
</script></body></html>"""
    fr = Path('/tmp/castfr'); fr.mkdir(exist_ok=True)
    for p in fr.glob('*.jpg'): p.unlink()
    asyncio.run(ib.shoot_reel(H, str(fr), secs=round(total, 2)))
    # audio: scene A, gap, scene B
    a = subprocess.run
    parts = []
    for i, (w, _, s, d) in enumerate(wavs):
        parts += ["-i", str(w)]
    fc = (f"[1:a]aresample=44100,apad=pad_dur={GAP}[a0];[2:a]aresample=44100[a1];[a0][a1]concat=n=2:v=0:a=1[v];"
          "[3:a]aresample=44100,volume=0.10[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0,aformat=channel_layouts=stereo[a]")
    a(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{fr}/%04d.jpg", *parts, "-stream_loop", "-1", "-i", str(ROOT / "insta/assets/beat1.m4a"),
       "-filter_complex", fc,
       "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
       "-t", f"{total:.2f}", "-movflags", "+faststart", str(out)], check=True)
    ib.add_outro(Path(out), dt.date.today())
    print('ok', round(total, 1), [round(s['a'], 1) for s in segs])


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else '/tmp/ucp600-cast.mp4')
