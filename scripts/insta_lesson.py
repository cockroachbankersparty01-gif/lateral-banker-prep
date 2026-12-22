"""Daily "Banker's quick lesson" Reel with an AI voiceover (6:30 PM Mon-Sat, 5:30 PM Sun).

  python scripts/insta_lesson.py render
1. Takes the next concept from insta/lessons.json (facts written from the study notes; RBI rates come live from data/rbi.json).
2. Gemini writes a 60-80 word script split into scenes. Every number it uses must appear in the facts, or the scene is dropped.
3. Gemini TTS voices it (voice Kore), scenes are timed to the pauses in the voice, and the Reel is built with subtitles,
   voice bars, the logo badge, a moving background, soft music and the app's opening animation at the end.
If Gemini fails, nothing is posted in this slot (the run is skipped) and the same concept is tried next time.
"""
import asyncio, datetime as dt, html, json, os, re, subprocess, sys, tempfile, wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta_post as ip  # noqa: E402
import insta_bold as ib  # noqa: E402
from insta_tts import tts  # noqa: E402

ROOT, OUT, PLAN, STATE, HERE = ip.ROOT, ip.OUT, ip.PLAN, ip.STATE, Path(__file__).resolve().parent
E = html.escape


def facts_for(item):
    r = ip.load(ROOT / "data/rbi.json", {})
    x, m = r.get("rates", {}), r.get("mpc", {})
    when = ip.fdate(m.get("date", "")) or "the latest"
    pct = lambda v: f"{v:.2f}%" if isinstance(v, (int, float)) else "?"
    if item["t"] == "Repo rate" and x.get("repo"):
        return f"The repo rate is the rate at which RBI lends to banks against government securities. After the MPC meeting of {when}, the repo rate is {pct(x['repo'])}, SDF {pct(x.get('sdf'))} and MSF {pct(x.get('msf'))}."
    if item["t"] == "SDF and MSF" and x.get("sdf"):
        return f"The Standing Deposit Facility (SDF) is the floor of the policy corridor and the Marginal Standing Facility (MSF) is the ceiling. After the MPC meeting of {when}, SDF is {pct(x['sdf'])} and MSF is {pct(x.get('msf'))}; the Bank Rate equals the MSF rate."
    if item["t"] == "CRR and SLR" and x.get("crr"):
        return f"CRR is the share of deposits banks keep as cash with RBI; SLR is kept in cash, gold or approved securities. CRR is {x['crr']:g}% of NDTL and SLR is {x.get('slr', 18):g}% of NDTL."
    return item["f"]


def script(topic, facts):
    prompt = (
        "Write the voiceover for a 14-second Instagram Reel called \"Banker's quick lesson\" for Indian bank officers preparing for "
        "lateral-entry and promotion exams. Use ONLY the facts below; do not add any number, rule or claim that is not in them. "
        "Plain, punchy Indian English; very short sentences; 35 to 45 words in total.\n"
        "Return JSON only: {\"scenes\": [{\"say\": \"spoken sentence\", \"show\": \"big on-screen text, max 16 characters\", \"emoji\": \"one emoji or empty\"}]}\n"
        "Rules: 5 or 6 scenes. Scene 1 is a scroll-stopping hook of at most 8 words that makes a banker curious "
        "(for example \"One ratio decides if a loan gets approved.\"), never a greeting. Scene 2 asks \"What is " + topic + "?\" "
        "(show the short name). The last scene says \"Save this, and follow Lateral Banker Prep for more.\" (show \"Save it 🔖\"). "
        "Write numbers in \"say\" as words people speak (one point five, seventy-five percent) and in \"show\" as digits.\n"
        f"TOPIC: {topic}\nFACTS: {facts}")
    raw = ib.gemini(prompt)
    data = json.loads(re.sub(r"^```(json)?|```$", "", raw.strip()))
    scenes = data.get("scenes") if isinstance(data, dict) else data
    pool = set(re.findall(r"\d+(?:\.\d+)?", facts.replace(",", "")))
    words = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "nine": "9"}
    good = []
    for s in scenes or []:
        say, show = str(s.get("say", "")).strip(), str(s.get("show", "")).strip()[:22]
        if not say:
            continue
        if any(n not in pool for n in re.findall(r"\d+(?:\.\d+)?", show.replace(",", "")) if len(n) > 1 or n not in "123"):
            show = ""  # an on-screen number that is not in the facts is dropped
        good.append({"say": say, "show": show, "emoji": str(s.get("emoji", ""))[:4]})
    if len(good) < 5:
        raise RuntimeError("script too short")
    short = topic if len(topic) <= 16 else topic.split()[0]
    if not good[1]["say"].lower().startswith("what is"):
        good.insert(1, {"say": f"What is {topic}?", "show": short + "?", "emoji": ""}) if len(good) < 7 else None
    else:
        good[1]["show"] = short + "?"
    return good


def gaps(wav):
    import numpy as np
    w = wave.open(str(wav)); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float); sr = w.getframerate()
    fr = int(sr * 0.02); e = np.array([np.sqrt((x[i:i + fr] ** 2).mean()) for i in range(0, len(x) - fr, fr)])
    sil = e < e.max() * 0.04
    out, i = [], 0
    while i < len(sil):
        if sil[i]:
            j = i
            while j < len(sil) and sil[j]:
                j += 1
            if (j - i) * 0.02 >= 0.10 and i > 0 and j < len(sil):
                out.append(((i + j) / 2 * 0.02, (j - i) * 0.02))
            i = j
        else:
            i += 1
    env = [float(np.sqrt((x[int(k / 30 * sr):int((k + 1) / 30 * sr)] ** 2).mean() + 1e-9)) for k in range(int(len(x) / sr * 30) + 1)]
    mx = max(env) or 1
    return len(x) / sr, out, [round(v / mx, 3) for v in env]


def timing(scenes, dur, gl):
    """Scene start times: each boundary goes to a pause in the voice, chosen in order so the total distance from the
    text-length estimate is smallest (dynamic programming). Falls back to the estimate when pauses run out."""
    tot = sum(len(s["say"]) for s in scenes); acc, est = 0, []
    for s in scenes[:-1]:
        acc += len(s["say"]); est.append(dur * acc / tot)
    g = [c for c, _ in gl]
    n, m = len(est), len(g)
    if m < n:
        return [0.0] + [round(e, 2) for e in est] + [round(dur, 2)]
    INF = 1e9
    D = [[INF] * (m + 1) for _ in range(n + 1)]; P = [[0] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        D[0][j] = 0
    for i in range(1, n + 1):
        for j in range(i, m + 1):
            take = D[i - 1][j - 1] + abs(g[j - 1] - est[i - 1])
            skip = D[i][j - 1]
            D[i][j], P[i][j] = (take, 1) if take <= skip else (skip, 0)
    out, i, j = [], n, m
    while i > 0:
        if P[i][j] == 1:
            out.append(g[j - 1]); i -= 1
        j -= 1
    return [0.0] + [round(t, 2) for t in reversed(out)] + [round(dur, 2)]


def page(topic, scenes, B, env, bg):
    css = (HERE / "insta_reel.css").read_text().replace("FONTURL", ib.FONT).replace("ICONURL", ib.ICON)
    js = (HERE / f"insta_bg_{bg}.js").read_text()
    fd = (ROOT / "insta/assets/fonts").as_uri()
    blocks = []
    for i, s in enumerate(scenes):
        a, b = B[i], (B[i + 1] if i < len(scenes) - 1 else 999)
        show = s["show"] or ""
        fs = 300 if len(show) <= 5 else 200 if len(show) <= 9 else 140 if len(show) <= 13 else 110
        em = f"<div class='sub pop' style='top:{560 + int(fs * 1.25)}px;font-size:150px;animation-delay:{a + .35:.2f}s'>{E(s['emoji'])}</div>" if s["emoji"] else ""
        col = "#ffd21f" if i % 2 else "#fff"
        blocks.append(f"<div class='sc2' style='opacity:0;animation:vis 0s {a}s forwards,hide 0s {b}s forwards'>"
                      f"<div class='sub A slam' style='top:540px;font-size:{fs}px;color:{col};animation-delay:{a + .03:.2f}s'>{E(show)}</div>{em}</div>")
    caps = [s["say"] for s in scenes]
    keys = [re.escape(w) for w in {topic} | {s["show"] for s in scenes if len(s["show"]) > 2} if w]
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{css}
@font-face{{font-family:Inter;src:url('{fd}/Inter-ExtraBold.otf');font-weight:800}}
#bg,.blob{{display:none}}#neo{{position:absolute;inset:0}}.sc2{{position:absolute;inset:0}}
.tagl{{position:absolute;top:150px;left:0;right:0;text-align:center}}.tagl span{{display:inline-block;background:#d7261e;border-radius:30px;padding:8px 26px;font:800 34px Inter;letter-spacing:.08em}}
.cap{{position:absolute;left:60px;right:60px;top:1330px;text-align:center;font:800 54px/1.25 Inter;color:#fff;text-shadow:0 4px 18px rgba(0,0,0,.8)}}.cap b{{color:#ffd21f}}
.bars{{position:absolute;left:50%;top:1240px;margin-left:-110px;width:220px;height:60px;display:flex;gap:10px;align-items:center;justify-content:center}}.bars i{{width:14px;border-radius:7px;background:#ffd21f;height:10px}}
</style></head><body><canvas id='neo' width='1080' height='1920'></canvas><div id='bg'></div><div id='bar' style='animation-duration:{B[-1]:.2f}s'></div>
<div class='brand'>LATERAL BANKER <b>PREP</b></div><div class='tagl'><span>⚡ BANKER'S QUICK LESSON</span></div>
{''.join(blocks)}<div class='bars'>{'<i></i>' * 9}</div><div class='cap' id='cap'></div>
<script>{js}</script><script>const ENV={json.dumps(env)},B={json.dumps(B)},C={json.dumps(caps)},K={json.dumps(keys)};
const re=K.length?new RegExp('('+K.join('|')+')','gi'):null;const esc=s=>s.replace(/[&<>]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;'}})[c]);
window.setT=t=>{{neo(t);document.getAnimations().forEach(a=>{{a.pause();a.currentTime=t*1000}});let k=0;while(k<C.length-1&&t>=B[k+1])k++;
 let h=esc(C[k]);if(re)h=h.replace(re,'<b>$1</b>');document.getElementById('cap').innerHTML=h;
 const e=ENV[Math.min(ENV.length-1,Math.floor(t*30))]||0;document.querySelectorAll('.bars i').forEach((b,i)=>{{const f=.35+.65*Math.abs(Math.sin(i*1.7+t*9));b.style.height=(10+e*55*f)+'px'}});}}</script></body></html>"""


def render():
    day = ip.today()
    st = ip.load(STATE, {})
    if PLAN.exists():
        PLAN.unlink()
    if st.get("lesson_done") == day.isoformat():
        print("Lesson already posted today."); return
    items = ip.load(ROOT / "insta/lessons.json", [])
    k = st.get("lesson_next", 0) % len(items)
    item = items[k]
    facts = facts_for(item)
    try:
        scenes = script(item["t"], facts)
    except Exception as e:
        print("Could not write the script:", e, "- nothing posted, will retry next time."); return
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"{day.isoformat()}-lesson.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "v.wav"
        try:
            tts(" ".join(s["say"] for s in scenes), str(wav), os.environ.get("LESSON_VOICE", "Kore"))
        except SystemExit as e:
            print("Voice failed:", e, "- nothing posted, will retry next time."); return
        dur, gl, env = gaps(wav)
        B = timing(scenes, dur, gl)
        bg = "neon" if day.toordinal() % 2 == 0 else "silk"
        asyncio.run(ib.shoot_reel(page(item["t"], scenes, B, env, bg), tmp, secs=round(dur, 2)))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{tmp}/%04d.jpg", "-i", str(wav),
                        "-stream_loop", "-1", "-i", str(ROOT / "insta/assets/beat1.m4a"), "-filter_complex",
                        "[1:a]aresample=44100[v];[2:a]aresample=44100,volume=0.12[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0,aformat=channel_layouts=stereo[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-movflags", "+faststart", str(f)], check=True)
    ib.add_outro(f, day)
    st["lesson_next"] = k + 1
    st["lesson_done"] = day.isoformat()
    body = " ".join(s["say"] for s in scenes[1:-1])
    cap = (f"⚡ Banker's quick lesson: {item['t']}\n\n{body}\n\n"
           f"Roz ek banking concept 📚 Save karo, exam mein kaam aayega!\n\n"
           f"🔖 Save this for your lateral entry / promotion exam and follow @lateral_banker_prep for one concept every day.\n\n"
           f"Voiceover made with AI.\n\n{ip.TAGS['fact']} #bankinglesson #creditappraisal")
    PLAN.write_text(json.dumps({"slot": "lesson", "date": day.isoformat(), "caption": cap[:2150],
                                "files": [str(f.relative_to(ROOT))], "state": st}, ensure_ascii=False, indent=1))
    print(cap)


if __name__ == "__main__":
    if sys.argv[1:2] != ["render"]:
        sys.exit(__doc__)
    render()
