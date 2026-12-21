"""Daily quiz Reel (1:15 PM) and quiz Story (1:35 PM) for Instagram.

  python scripts/insta_quizreel.py render quiz     -> 13-second Reel: hook, question, 4 options, 5-second
                                                      countdown with ticks, answer reveal with confetti
  python scripts/insta_quizreel.py render story    -> 9:16 Story image of today's question ("reply with A-D")
Falls back to the normal quiz image if no question fits the Reel. Music and ticks: insta/assets/quiz-beat.m4a,
an original track (source: insta/assets/quiz-beat-source.py), timed to this layout.
"""
import asyncio, html, json, random, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta_post as ip  # noqa: E402

ROOT, OUT, PLAN, STATE = ip.ROOT, ip.OUT, ip.PLAN, ip.STATE
HERE = Path(__file__).resolve().parent
FONT = (ROOT / "insta/assets/Anton-Regular.ttf").as_uri()
ICON = (ROOT / "insta/assets/icon-512.png").as_uri()
MUSIC = ROOT / "insta/assets/quiz-beat.m4a"
E = html.escape
HOOKS = [("Only 1 in 10", "bankers get", "this right 😳"), ("Can you answer", "this in", "5 seconds? ⏱️"),
         ("90% of bankers", "get this", "wrong 😬"), ("Promotion exam", "favourite", "question 🎯"),
         ("Your branch", "manager may", "miss this 👀"), ("JAIIB / CAIIB", "test:", "try this 🧠")]


def pick(st):
    qs = ip.load(ROOT / "data/questions.json", {}).get("questions", [])
    done = set(st.setdefault("q_done", []))
    for q in qs:
        o = q.get("o", [])
        if q["id"] in done or len(o) != 4 or len(q["q"]) > 130 or max(len(x) for x in o) > 34:
            continue
        return q
    return None


def base_css():
    return (HERE / "insta_reel.css").read_text().replace("FONTURL", FONT).replace("ICONURL", ICON) + (HERE / "insta_quiz.css").read_text()


def reel_html(q, day):
    rnd = random.Random(day.toordinal())
    h1, h2, h3 = HOOKS[day.toordinal() % len(HOOKS)]
    wide = max(len(x) for x in q["o"]) <= 16
    conf = "".join(
        f"<i class='cf' style='left:{rnd.randint(80, 1000)}px;background:{rnd.choice(['#ffd21f', '#d7261e', '#1f5bff', '#1a9f5a', '#fff'])};"
        f"--dx:{rnd.randint(-300, 300)}px;--dy:{rnd.randint(-900, -300)}px;--r:{rnd.randint(-720, 720)}deg;animation-delay:{9.0 + rnd.random() * 0.15:.2f}s'></i>"
        for _ in range(70))
    fs = 50 if wide else 44
    pad = "" if wide else "padding:20px 24px"
    opts = "".join(
        f"<div class='op {'ok' if i == q['a'] else 'no'} pop' style='animation-delay:{3.0 + 0.35 * i:.2f}s,9.0s;font-size:{fs}px;{pad}'><b>{'ABCD'[i]}</b><span>{E(o)}</span></div>"
        for i, o in enumerate(q["o"]))
    qfs = 66 if len(q["q"]) < 80 else 58 if len(q["q"]) < 110 else 52
    grid = "" if wide else "grid-template-columns:1fr;gap:20px;top:660px"
    ring_top, low = (1190, 1520) if wide else (1270, 1560)
    ans = f"Answer: {'ABCD'[q['a']]} · {q['o'][q['a']]}"
    afs = int(min(96, 1000 / max(1, 0.47 * (len(ans) + 2))))
    expl = ip.cut(q.get("e", ""), 170)
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{base_css()}</style></head><body>
<div id='bg'></div><div class='blob' id='b1'></div><div class='blob' id='b2'></div><div id='bar'></div><div class='brand'>LATERAL BANKER <b>PREP</b></div>
<div class='sc s1'><div class='hook shake'><div class='A slam' style='animation-delay:0s'>{E(h1)}</div><div class='A slam' style='animation-delay:.25s;color:#ffd21f'>{E(h2)}</div><div class='A slam' style='animation-delay:.5s'>{E(h3)}</div></div></div>
<div class='sc s2'><div class='qq' style='font-size:{qfs}px'>{E(q['q'])}</div><div class='ops' style='{grid}'>{opts}</div>
<div class='ring' style='top:{ring_top}px'><svg width='300' height='300'><circle cx='150' cy='150' r='140' fill='none' stroke='rgba(255,255,255,.15)' stroke-width='18'/><circle class='f' cx='150' cy='150' r='140' fill='none' stroke='#ffd21f' stroke-width='18' stroke-linecap='round'/></svg><div class='n A' id='cd'>5</div></div>
<div class='ask' style='top:{low}px'>⏳ Lock your answer in the comments!</div>
<div class='res' style='top:200px'><div class='A' style='font-size:{afs}px'>{E(ans)} ✅</div><p>{E(expl)}</p></div>
<div class='cta' style='top:{ring_top + 30}px'><span>Got it right? Send this to a banker friend 👀</span></div></div>
<div class='flash'></div>{conf}
<script>window.setT=t=>{{document.getAnimations().forEach(a=>{{a.pause();a.currentTime=t*1000}});document.getElementById('cd').textContent=Math.max(1,Math.ceil(5-(t-4.4)/0.92));}}</script></body></html>"""


def story_html(q):
    opts = "".join(f"<div class='op' style='opacity:1;font-size:46px;margin-bottom:22px;padding:22px 24px'><b>{'ABCD'[i]}</b><span>{E(o)}</span></div>" for i, o in enumerate(q["o"]))
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{base_css()}
.sc{{opacity:1}}#bar{{display:none}}</style></head><body><div id='bg'></div><div class='blob' id='b1'></div><div class='blob' id='b2'></div><div class='brand' style='top:110px'>LATERAL BANKER <b>PREP</b></div>
<div style='position:absolute;top:240px;left:60px;right:60px;text-align:center'><span class='A' style='display:inline-block;background:#d7261e;border:6px solid #fff;border-radius:20px;padding:12px 34px;font-size:84px'>Today's question 🧠</span></div>
<div style='position:absolute;top:420px;left:60px;right:60px;font-size:56px;font-weight:900;line-height:1.25'>{E(q['q'])}</div>
<div style='position:absolute;top:820px;left:60px;right:60px'>{opts}</div>
<div style='position:absolute;top:1490px;left:0;right:0;text-align:center'><span class='A' style='display:inline-block;background:#ffd21f;color:#0b1736;border-radius:20px;padding:14px 36px;font-size:70px'>Reply with A, B, C or D 👇</span>
<p style='font-size:40px;font-weight:800;margin-top:26px'>The answer is in today's Reel on our profile</p></div></body></html>"""


async def frames(h, folder, fps=30, secs=13):
    from playwright.async_api import async_playwright
    page = Path(folder) / "q.html"
    page.write_text(h)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=ip.os.environ.get("CHROME", "/usr/bin/google-chrome"))
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        await pg.goto(page.as_uri())
        await pg.wait_for_timeout(600)
        for i in range(fps * secs):
            await pg.evaluate(f"setT({i / fps})")
            await pg.screenshot(path=f"{folder}/{i:04d}.jpg", type="jpeg", quality=88)
        await b.close()


async def still(h, f):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=ip.os.environ.get("CHROME", "/usr/bin/google-chrome"))
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        await pg.set_content(h)
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=str(f), type="jpeg", quality=92)
        await b.close()


def render(kind):
    day = ip.today()
    st = ip.load(STATE, {})
    if PLAN.exists():
        PLAN.unlink()
    OUT.mkdir(parents=True, exist_ok=True)
    if kind == "story":
        qz = st.get("quiz") or {}
        qs = {q["id"]: q for q in ip.load(ROOT / "data/questions.json", {}).get("questions", [])}
        q = qs.get(qz.get("id")) if qz.get("date") == day.isoformat() and qz.get("reel") else None
        if not q or qz.get("story"):
            print("No quiz Reel today (or Story already posted). Nothing to post.")
            return
        st["quiz"]["story"] = True
        f = OUT / f"{day.isoformat()}-story.jpg"
        asyncio.run(still(story_html(q), f))
        PLAN.write_text(json.dumps({"slot": "story", "story": True, "date": day.isoformat(), "caption": "",
                                    "files": [str(f.relative_to(ROOT))], "state": st}, ensure_ascii=False, indent=1))
        print("Story ready for", q["id"])
        return
    q = pick(st)
    if not q:
        print("No question fits the Reel today; posting the quiz image instead.")
        ip.render("quiz")
        return
    st["q_done"] = (st["q_done"] + [q["id"]])[-2000:]
    st["quiz"] = {"date": day.isoformat(), "id": q["id"], "reel": True}
    f = OUT / f"{day.isoformat()}-quizreel.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(frames(reel_html(q, day), tmp))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{tmp}/%04d.jpg", "-i", str(MUSIC),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-b:a", "192k", "-t", "13", "-movflags", "+faststart", str(f)], check=True)
        from insta_bold import add_outro
        add_outro(f)
    opts = "\n".join(f"{'ABCD'[i]}) {o}" for i, o in enumerate(q["o"]))
    cap = (f"Can you answer this in 5 seconds? ⏱️\n\n{q['q']}\n\n{opts}\n\n"
           f"Comment your answer BEFORE the reveal 👇 Then send this to a banker friend and see if they get it right.\n\n"
           f"A new question every day at 1:15 PM. Follow @lateral_banker_prep so you don't miss one.\n\n{ip.TAGS['quiz']}")
    cap = ip.hing(cap, "quiz")
    PLAN.write_text(json.dumps({"slot": "quiz", "date": day.isoformat(), "caption": cap[:2150], "meta": {"ans": "ABCD"[q["a"]]},
                                "files": [str(f.relative_to(ROOT))], "state": st}, ensure_ascii=False, indent=1))
    print(cap)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2 or a[0] != "render" or a[1] not in ("quiz", "story"):
        sys.exit(__doc__)
    render(a[1])
