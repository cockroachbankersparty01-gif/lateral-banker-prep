"""Trade-finance dialogue Reels with the illustrated cast (Vikram, Tara, Sir Doc, Rohan, Meera).

  python scripts/insta_cast.py voice    make the dialogue voices for the next episode (if missing)
  python scripts/insta_cast.py render   build the next episode's Reel and write insta/plan.json
Episodes: insta/cast/episodes.json (pre-written and fact-checked). Voices: insta/tts/cast/<id>-<scene>.wav
"""
import sys, os, re, asyncio, subprocess, json, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import insta_post as ip, insta_lesson as L, insta_bold as ib, insta_tts as T  # noqa: E402

EPS = ROOT / 'insta/cast/episodes.json'
VDIR = ROOT / 'insta/tts/cast'
CAST = (ROOT / 'insta/characters/cast').as_uri()
VOICES = {"Vikram": "Puck", "Tara": "Kore", "Doc": "Charon", "Rohan": "Fenrir", "Meera": "Leda"}
NAMES = {"Doc": "Sir Doc"}
GAP = 0.8
FIX = [("U C P six hundred", "UCP 600"), ("U R C five twenty two", "URC 522"), ("U R D G seven five eight", "URDG 758"),
       ("I S P ninety eight", "ISP98"), ("I C C", "ICC"), ("U R D G", "URDG"), ("U R C", "URC"), ("U C P", "UCP"), ("I S P", "ISP"), ("L C", "LC"), ("D P", "D/P"), ("D A", "D/A"),
       ("F O B", "FOB"), ("C I F", "CIF"), ("C I P", "CIP"), ("E X W", "EXW"), ("D D P", "DDP"),
       ("twenty twenty", "2020"), ("July twenty ten", "July 2010"), ("publication five ninety", "Publication 590"),
       ("eleven rules", "11 rules"), ("about ten thousand dollars", "about USD 10,000"), ("eleven thousand dollars", "USD 11,000"),
       ("one hundred and ten percent", "110%"), ("ten percent", "10%"), ("five percent", "5%"),
       ("Five business days", "5 business days"), ("three business days", "3 business days"), ("seven business days", "7 business days"), ("Seven business days", "7 business days"),
       ("five business days", "5 business days"), ("three se seven", "3 se 7"),
       ("two year", "2-year"), ("fifty lakh rupees", "₹50 lakh"), ("twenty-one", "21"), ("back to back", "back-to-back")]
LIGHT_BG = """const cv=document.getElementById('neo'),cx=cv.getContext('2d');
const BL=[[180,420,260,'#cfe3ff'],[900,700,300,'#ffe2c7'],[250,1250,280,'#d9f2e6'],[860,1550,260,'#e6dcff'],[540,980,220,'#fff1b8']];
function neo(t){const g=cx.createLinearGradient(0,0,0,1920);g.addColorStop(0,'#f7f9fd');g.addColorStop(1,'#e8eff8');cx.fillStyle=g;cx.fillRect(0,0,1080,1920);
 BL.forEach(([x,y,r,c],i)=>{const X=x+Math.sin(t*.5+i)*60,Y=y+Math.cos(t*.4+i*1.7)*50;const rg=cx.createRadialGradient(X,Y,0,X,Y,r);rg.addColorStop(0,c);rg.addColorStop(1,'rgba(255,255,255,0)');cx.fillStyle=rg;cx.fillRect(0,0,1080,1920)});
 cx.strokeStyle='rgba(18,48,107,.06)';cx.lineWidth=2;for(let k=0;k<6;k++){cx.beginPath();for(let x=0;x<=1080;x+=20){const y=300+k*260+Math.sin(x/160+t*.8+k)*30;x?cx.lineTo(x,y):cx.moveTo(x,y)}cx.stroke()}}"""


def show(t):
    for a, b in FIX:
        t = re.sub(r"\b" + re.escape(a) + r"\b", b, t)
    return t


def wavs_for(ep):
    return [VDIR / f"{ep['id']}-{k}.wav" for k in range(len(ep['scenes']))]


def voice(ep):
    VDIR.mkdir(parents=True, exist_ok=True)
    for sc, w in zip(ep['scenes'], wavs_for(ep)):
        if w.exists():
            continue
        T.tts_dialog([(l['sp'], l['say']) for l in sc['lines']], str(w), {n: VOICES[n] for n in (sc['left'], sc['right'])},
                     ", spoken in natural Hinglish (everyday Hindi mixed with English banking terms) with a friendly Indian accent" if ep.get('lang') == 'hinglish' else "")
    return all(w.exists() for w in wavs_for(ep))


def build(ep, out):
    keys = ep.get('keys', []) + ["Lateral Banker Prep"]
    KRE = "(" + "|".join(re.escape(k) for k in keys) + ")"
    wavs, segs, t0 = [], [], 0.0
    for sc, wav in zip(ep['scenes'], wavs_for(ep)):
        lines = sc['lines']
        dur, gl, env = L.gaps(wav)
        B = L.timing([{"say": l['say']} for l in lines], dur, gl)
        for i, l in enumerate(lines):
            segs.append(dict(a=t0 + B[i], b=t0 + (B[i + 1] if i < len(lines) - 1 else dur + GAP), sp=l['sp'],
                             left=sc['left'], right=sc['right'], say=show(l['say']), pose=l['pose'], card=l['card'],
                             em=l['em'], title=sc['title']))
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
<div class='brand'>LATERAL BANKER <b>PREP</b></div><div class='tagl'><span>🚢 {ep['tag']}</span></div>
<div class='card' id='card'><div class='em' id='em'></div><div class='sh' id='sh'></div></div>
<div class='floor'></div><div class='stage'>{imgs}</div>
<div class='nm' id='nL'></div><div class='nm' id='nR'></div><div class='cap' id='cap'></div><div id='ttl'><span id='tt'></span></div>
<script>{bg}</script><script>const ENV={json.dumps([round(x,3) for x in env])},S={json.dumps(segs)},N={json.dumps(NAMES)};
const K=new RegExp({json.dumps(KRE)},'gi');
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
    ins, chain = [], ""
    for k, (w, _, _s, _d) in enumerate(wavs):
        ins += ["-i", str(w)]
        chain += f"[{k+1}:a]aresample=44100" + (f",apad=pad_dur={GAP}" if k < len(wavs) - 1 else "") + f"[s{k}];"
    n = len(wavs)
    fc = chain + "".join(f"[s{k}]" for k in range(n)) + f"concat=n={n}:v=0:a=1[v];[{n+1}:a]aresample=44100,volume=0.10[m];" \
         "[v][m]amix=inputs=2:duration=first:dropout_transition=0,aformat=channel_layouts=stereo[a]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{fr}/%04d.jpg", *ins, "-stream_loop", "-1",
                    "-i", str(ROOT / "insta/assets/beat1.m4a"), "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-t", f"{total:.2f}", "-movflags", "+faststart", str(out)], check=True)
    ib.add_outro(Path(out), ip.today())
    return total


def next_ep(st):
    eps = json.loads(EPS.read_text())
    k = st.get("cast_next", 0)
    return (k, eps[k]) if k < len(eps) else (k, None)


def cta():
    c = ip.cfg()
    if c.get("app_live"):
        return "Practise more on the Lateral Banker Prep app (link in bio) 📲"
    try:
        return "App launches on Play Store " + dt.date.fromisoformat(c.get("launch_date", "")).strftime("%-d %b %Y") + " 🚀"
    except ValueError:
        return "Follow for daily bank exam prep 🚀"


def render():
    st = ip.load(ip.STATE, {})
    k, ep = next_ep(st)
    if not ep:
        print("No cast episode left."); return
    if not voice(ep):
        print("Voices missing; skipping."); return
    day = ip.today()
    out = ROOT / f"insta/out/{day.isoformat()}-cast-{ep['id']}.mp4"
    out.parent.mkdir(exist_ok=True)
    build(ep, out)
    st["cast_next"] = k + 1
    cap = (ep['caption'] + "\n\n🔖 Save it for your trade finance / JAIIB / lateral exam and share with a banker friend.\n"
           f"Follow @lateral_banker_prep for daily bank exam prep. {cta()}\n\nVoices made with AI.\n\n" + ep['tags'])
    ip.PLAN.write_text(json.dumps({"slot": "cast", "date": day.isoformat(), "caption": cap[:2150],
                                   "files": [str(out.relative_to(ROOT))], "meta": {"ep": ep['id']}, "state": st},
                                  ensure_ascii=False, indent=1))
    print(cap)


if __name__ == "__main__":
    a = sys.argv[1:2]
    if a == ["voice"]:
        st = ip.load(ip.STATE, {})
        k, ep = next_ep(st)
        print("voice", ep and ep['id'], ep and voice(ep))
    elif a == ["render"]:
        render()
    elif a == ["build"]:   # local test: build <id> <out>
        ep = next(e for e in json.loads(EPS.read_text()) if e['id'] == sys.argv[2]); print(build(ep, sys.argv[3]))
    else:
        sys.exit(__doc__)
