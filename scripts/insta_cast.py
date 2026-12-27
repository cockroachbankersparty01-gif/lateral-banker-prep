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
VOICES = {"Vikram": "Puck", "Tara": "Kore", "Doc": "Charon", "Rohan": "Fenrir", "Meera": "Leda", "Priya": "Aoede"}
NAMES = {"Doc": "Sir Doc"}
GAP = 0.8
# face points in each pose image (pixels): mouth x, y, width, left eye x, y, right eye x, y, eye radius
FACE = {"priya_stand": (335, 295, 76, 283, 205, 383, 203, 16), "priya_teach": (210, 200, 48, 177, 142, 247, 137, 10), "priya_wave": (251, 182, 47, 212, 122, 280, 120, 10),
        "vikram_point": (174, 127, 37, 160, 85, 195, 85, 8), "vikram_thumbs": (195, 133, 30, 187, 93, 222, 100, 8),
        "tara_present": (277, 123, 28, 263, 86, 297, 86, 8), "tara_stand": (148, 115, 30, 128, 79, 168, 79, 8),
        "doc_pen": (204, 143, 40, 175, 95, 225, 95, 8), "doc_check": (228, 167, 26, 235, 115, 277, 128, 7),
        "rohan_point": (257, 170, 44, 218, 128, 268, 123, 10), "rohan_hold": (147, 145, 46, 127, 106, 175, 106, 10),
        "meera_stand": (195, 147, 26, 173, 108, 212, 108, 8), "meera_rush": (235, 163, 28, 224, 122, 264, 125, 8)}
# second pose a speaker switches to halfway through a long line (a gesture change)
POSE2 = {"vikram_point": "vikram_thumbs", "vikram_thumbs": "vikram_point", "tara_present": "tara_stand", "tara_stand": "tara_present",
         "doc_pen": "doc_check", "doc_check": "doc_pen", "rohan_point": "rohan_hold", "rohan_hold": "rohan_point",
         "meera_stand": "meera_rush", "meera_rush": "meera_stand"}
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
    poses = sorted({s['pose'] for s in segs} | {POSE2.get(s['pose'], s['pose']) for s in segs})
    face = {}
    from PIL import Image
    for p in poses:
        im = Image.open(ROOT / f'insta/characters/cast/{p}.png').convert('RGBA')
        f = FACE.get(p)
        if not f: continue
        mx, my, mw, lx, ly, rx, ry, er = f
        def avg(pts):
            c = [im.getpixel((int(x), int(y))) for x, y in pts]; c = [q for q in c if q[3] > 200] or [(200, 150, 120, 255)]
            return '#%02x%02x%02x' % tuple(sum(q[k] for q in c) // len(c) for k in range(3))
        skin = avg([(mx - mw * .75, my - mw * .1), (mx + mw * .75, my - mw * .1), (mx, my + mw * .45), (mx - mw * .5, my + mw * .3), (mx + mw * .5, my + mw * .3)])
        lid = avg([(lx, ly - er * 1.6), (rx, ry - er * 1.6), (lx - er * 1.3, ly), (rx + er * 1.3, ry)])
        face[p] = dict(w=im.width, h=im.height, f=f, skin=skin, lid=lid)
    def ov(p):
        if p not in face: return ""
        d = face[p]; mx, my, mw, lx, ly, rx, ry, er = d['f']
        return (f"<svg class='ov' viewBox='0 0 {d['w']} {d['h']}' preserveAspectRatio='none'>"
                f"<defs><filter id='b_{p}' x='-50%' y='-50%' width='200%' height='200%'><feGaussianBlur stdDeviation='{mw*.08:.1f}'/></filter></defs>"
                f"<g class='mg' style='display:none'><ellipse cx='{mx}' cy='{my}' rx='{mw*.66:.1f}' ry='{mw*.42:.1f}' fill='{d['skin']}' filter='url(#b_{p})'/>"
                f"<ellipse class='mo' cx='{mx}' cy='{my}' rx='{mw*.4:.1f}' ry='2' fill='#5b1a1f' stroke='#2b0d0d' stroke-width='{max(1.5,mw*.06):.1f}'/>"
                f"<ellipse class='tg' cx='{mx}' cy='{my}' rx='{mw*.22:.1f}' ry='1' fill='#d45a63'/>"
                f"<rect class='th' x='{mx-mw*.3:.1f}' y='{my}' width='{mw*.6:.1f}' height='{mw*.09:.1f}' rx='2' fill='#fff'/>"
                f"<path class='cl' d='M{mx-mw*.38:.1f} {my:.1f} Q{mx} {my+mw*.16:.1f} {mx+mw*.38:.1f} {my:.1f}' stroke='#3b1a12' stroke-width='{max(1.5,mw*.07):.1f}' fill='none' stroke-linecap='round'/></g>"
                f"<g class='lids' style='display:none'>"
                + "".join(f"<ellipse cx='{x}' cy='{y}' rx='{er*1.35:.1f}' ry='{er*1.15:.1f}' fill='{d['lid']}'/><path d='M{x-er*1.3:.1f} {y+er*.2:.1f} Q{x} {y+er*.9:.1f} {x+er*1.3:.1f} {y+er*.2:.1f}' stroke='#2a1a14' stroke-width='2.2' fill='none'/>" for x, y in ((lx, ly), (rx, ry)))
                + "</g></svg>")
    imgs = "".join(f"<div class='pz' id='p_{p}' data-w='{face.get(p,{}).get('w',0)}' data-h='{face.get(p,{}).get('h',0)}'><img src='{CAST}/{p}.png'>{ov(p)}</div>" for p in poses)
    css = (ROOT / 'scripts/insta_reel.css').read_text().replace('FONTURL', ib.FONT).replace('ICONURL', ib.ICON)
    fd = (ROOT / 'insta/assets/fonts').as_uri(); bg = LIGHT_BG
    FJS = {p: d['f'] for p, d in face.items()}
    H = f"""<!doctype html><html><head><meta charset='utf-8'><style>{css}
@font-face{{font-family:Inter;src:url('{fd}/Inter-ExtraBold.otf');font-weight:800}}
#bg,.blob{{display:none}}.brand{{box-shadow:0 6px 20px rgba(18,48,107,.18)}}#bar{{background:#d7261e}}#neo{{position:absolute;inset:0}}
.tagl{{position:absolute;top:150px;left:0;right:0;text-align:center}}.tagl span{{display:inline-block;background:#d7261e;border-radius:30px;padding:8px 26px;font:800 34px Inter;letter-spacing:.08em}}
.card{{position:absolute;left:80px;right:80px;top:240px;height:300px;background:#12306b;border:4px solid #ffd21f;box-shadow:0 18px 40px rgba(18,48,107,.25);border-radius:40px;text-align:center;padding-top:22px;z-index:5}}
.card .em{{font-size:110px;line-height:1;height:110px}}.card .sh{{font-family:Anton;text-transform:uppercase;line-height:1.05;margin-top:18px;color:#ffd21f}}
#vp{{position:absolute;left:0;top:560px;width:1080px;height:810px;overflow:hidden}}
#world{{position:absolute;left:0;top:0;width:1080px;height:810px;transform-origin:0 0}}
.floor{{position:absolute;left:60px;right:60px;top:700px;height:60px;border-radius:50%;background:radial-gradient(rgba(18,48,107,.18),transparent 70%)}}
.pz{{position:absolute;bottom:80px;display:none;transform-origin:50% 100%}}.pz img{{display:block;width:100%;height:100%}}
.ov{{position:absolute;left:0;top:0;width:100%;height:100%}}
.nm{{position:absolute;top:745px;font:800 36px Inter;padding:6px 22px;border-radius:30px;background:#12306b;border:3px solid #ffd21f;color:#fff}}
#nL{{left:110px}}#nR{{right:110px}}
.rx{{position:absolute;font-size:90px;background:#fff;border-radius:50%;width:130px;height:130px;text-align:center;line-height:130px;box-shadow:0 8px 24px rgba(18,48,107,.25);display:none;z-index:4}}
.cap{{position:absolute;left:50px;right:50px;top:1395px;text-align:center;font:800 50px/1.25 Inter;color:#12306b}}.cap b{{color:#d7261e}}.who{{color:#d7261e}}
#ttl{{position:absolute;inset:0;z-index:20;white-space:nowrap;display:flex;align-items:center;justify-content:center;font:64px Anton;color:#fff;letter-spacing:.04em;opacity:0}}
#ttl span{{background:#d7261e;padding:18px 40px;border-radius:24px}}
</style></head><body><canvas id='neo' width='1080' height='1920'></canvas><div id='bg'></div><div id='bar' style='animation-duration:{total:.2f}s'></div>
<div class='brand'>LATERAL BANKER <b>PREP</b></div><div class='tagl'><span>🚢 {ep['tag']}</span></div>
<div class='card' id='card'><div class='em' id='em'></div><div class='sh' id='sh'></div></div>
<div id='vp'><div id='world'><div class='floor'></div>{imgs}<div class='rx' id='rx'></div><div class='nm' id='nL'></div><div class='nm' id='nR'></div></div></div>
<div class='cap' id='cap'></div><div id='ttl'><span id='tt'></span></div>
<script>{bg}</script><script>const ENV={json.dumps([round(x,3) for x in env])},S={json.dumps(segs)},N={json.dumps(NAMES)},F={json.dumps(FJS)},P2={json.dumps(POSE2)};
const K=new RegExp({json.dumps(KRE)},'gi');
const $=id=>document.getElementById(id);const nm=x=>N[x]||x;const sm=x=>x<0?0:x>1?1:x*x*(3-2*x);
function poseOf(who,k){{for(let j=k;j>=0;j--)if(S[j].sp==who&&S[j].left==S[k].left)return S[j].pose;
 for(let j=k;j<S.length;j++)if(S[j].sp==who)return S[j].pose;return null}}
const H0=640;
window.setT=t=>{{neo(t);
 let k=0;while(k<S.length-1&&t>=S[k+1].a)k++;const s=S[k];
 const since=t-s.a, len=s.b-s.a;
 const e=ENV[Math.min(ENV.length-1,Math.floor(t*30))]||0, e2=ENV[Math.min(ENV.length-1,Math.floor(t*30)+1)]||0, en=(e+e2)/2;
 document.querySelectorAll('.pz').forEach(x=>x.style.display='none');
 const first=S.findIndex(x=>x.left==s.left), sceneStart=S[first].a, inS=t-sceneStart, li=k-first;
 let spk=null;
 [['L',s.left],['R',s.right]].forEach(([side,who])=>{{
   let p=poseOf(who,k);if(!p)return;const talk=s.sp==who;
   if(talk&&len>4.5&&P2[p]&&since>len*0.5)p=P2[p];
   const el=$('p_'+p);el.style.display='block';
   const nw=+el.dataset.w,nh=+el.dataset.h,sc0=H0/nh,w=nw*sc0;el.style.width=w+'px';el.style.height=H0+'px';
   const x=side=='L'?Math.max(20,300-w/2):Math.min(1060-w,780-w/2);
   const slide=sm(1-inS/0.6);const off=(side=='L'?-1:1)*800*slide;
   const walk=slide>0?Math.abs(Math.sin(inS*14))*-18:0;
   const lean=talk?Math.sin(t*2.1)*2.2+(side=='L'?1.5:-1.5)*en:Math.sin(t*1.3+(side=='L'?0:2))*1.0;
   const nod=(!talk&&Math.floor(since/1.6)%2==1)?Math.max(0,Math.sin((since%1.6)/1.6*Math.PI*2))*2.5:0;
   const sc=talk?1.03+en*0.025:0.93, bob=Math.sin(t*3+(side=='L'?0:1.6))*4-(talk?en*8:0)+walk;
   el.style.left=x+'px';el.style.transform=`translate(${{off}}px,${{bob}}px) rotate(${{lean+nod}}deg) scale(${{sc}},${{sc*(talk?1+en*0.012:1)}})`;
   el.style.filter=talk?'drop-shadow(0 10px 24px rgba(18,48,107,.35))':'saturate(.85)';el.style.opacity=talk?1:.82;el.style.zIndex=talk?2:1;
   const mg=el.querySelector('.mg');
   if(mg){{if(talk&&slide==0){{mg.style.display='';const f=F[p],mw=f[2];const op=en>0.06?Math.min(1,en*1.7):0;
     const mo=mg.querySelector('.mo'),tg=mg.querySelector('.tg'),th=mg.querySelector('.th'),cl=mg.querySelector('.cl');
     const jit=0.75+0.25*Math.abs(Math.sin(t*23));const ry=op*mw*0.34*jit;
     mo.setAttribute('ry',Math.max(0.1,ry));mo.style.display=op>0?'':'none';cl.style.display=op>0?'none':'';
     tg.setAttribute('cy',f[1]+ry*0.5);tg.setAttribute('ry',ry*0.35);tg.style.display=op>0.3?'':'none';
     th.setAttribute('y',f[1]-ry+1);th.style.display=op>0.25?'':'none';}}else mg.style.display='none';}}
   const lids=el.querySelector('.lids');if(lids){{const ph=(t+(side=='L'?0:1.7))%3.4;lids.style.display=ph<0.13?'':'none';}}
   $('n'+side).textContent=nm(who);$('n'+side).style.opacity=talk?1:.55;
   if(talk)spk={{el,x,w,p,side}};
   if(!talk){{const q=s.say.trim().slice(-1);const r=$('rx');const em=q=='?'?'🤔':q=='!'?'😮':'';
     if(em&&since<1.6&&slide==0){{const pp=sm(since/0.25);r.style.display='block';r.textContent=em;
       r.style.left=(x+w/2-65+(side=='L'?-40:40))+'px';r.style.top='20px';r.style.transform=`scale(${{pp}})`;}}else r.style.display='none';}}
 }});
 // camera: wide on the first line of a scene and every third line, else a close-up on the speaker
 const close=spk&&li%3!=0&&inS>0.8&&len>1.2;
 const W=$('world');
 if(close){{const f=F[spk.p]||[spk.w/2/(H0/640),150];const sc0=H0/(+spk.el.dataset.h);
   const fx=spk.x+f[0]*sc0, fy=(810-80-H0)+f[1]*sc0;const Z=2.25+0.15*Math.min(1,since/len);
   const tx=Math.min(0,Math.max(1080-1080*Z,540-fx*Z)), ty=Math.min(0,Math.max(810-810*Z,330-fy*Z));
   W.style.transform=`translate(${{tx}}px,${{ty}}px) scale(${{Z}})`;$('rx').style.display='none';
   $('nL').style.opacity=0;$('nR').style.opacity=0;}}
 else{{const Z=1+0.05*Math.min(1,since/Math.max(1,len));W.style.transform=`translate(${{540-540*Z}}px,${{810-810*Z}}px) scale(${{Z}})`;}}
 const pop=sm(since/0.25);$('card').style.transform=`scale(${{0.85+0.15*pop}})`;$('card').style.opacity=pop;
 $('em').textContent=s.em;$('sh').textContent=s.card;$('sh').style.fontSize=(s.card.length<=12?96:s.card.length<=18?76:62)+'px';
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
    elif a == ["stills"]:  # local test: stills <id> t1,t2,...
        ep = next(e for e in json.loads(EPS.read_text()) if e['id'] == sys.argv[2])
        ib.shoot_reel, real = None, ib.shoot_reel
        async def grab(h, folder, fps=30, secs=15):
            from playwright.async_api import async_playwright
            pg_ = Path(folder) / "reel.html"; pg_.write_text(h)
            async with async_playwright() as p:
                b = await p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
                pg = await b.new_page(viewport={"width": 1080, "height": 1920}); await pg.goto(pg_.as_uri()); await pg.wait_for_timeout(600)
                for t in sys.argv[3].split(","):
                    await pg.evaluate(f"setT({t})"); await pg.screenshot(path=f"/tmp/still_{t}.jpg", type="jpeg", quality=85)
                await b.close()
            raise SystemExit(0)
        ib.shoot_reel = grab; build(ep, "/tmp/x.mp4")
    elif a == ["build"]:   # local test: build <id> <out>
        ep = next(e for e in json.loads(EPS.read_text()) if e['id'] == sys.argv[2]); print(build(ep, sys.argv[3]))
    else:
        sys.exit(__doc__)
