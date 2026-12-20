"""Bold vacancy poster (11:00 IST) and animated Reel with music (19:30 IST) for each NEW bank vacancy.

  python scripts/insta_bold.py render poster|reel [--job JOB_ID]
Writes insta/plan.json (same format insta_post.py publishes). If no new vacancy needs a post, writes nothing.
Gemini (free tier, GEMINI_API_KEY) only shortens the eligibility into short lines; every number it gives must
appear in the checked job card, otherwise a rule-based short line is used. Music: insta/assets/beat1.m4a,
an original track (source: insta/assets/beat1-source.py), so no copyright claims.
"""
import asyncio, datetime as dt, html, json, os, re, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta_post as ip  # noqa: E402

ROOT, OUT, PLAN, STATE = ip.ROOT, ip.OUT, ip.PLAN, ip.STATE
FONT = (ROOT / "insta/assets/Anton-Regular.ttf").as_uri()
ICON = (ROOT / "insta/assets/icon-512.png").as_uri()
MUSIC = ROOT / "insta/assets/beat1.m4a"
E, cut, fdate = html.escape, ip.cut, ip.fdate


# ------------------------------------------------------------------ which vacancy
def pick(day, st, kind, job_id=None):
    done = st.setdefault("bold_done", {}).setdefault(kind, [])
    jobs = ip.open_jobs(day)
    if job_id:
        jobs = [j for j in jobs if j["id"] == job_id]
    else:
        def new(j):
            c = j["card"]
            seen = (c.get("dates") or {}).get("notified") or j.get("notified") or ""
            added = (j.get("addedAt") or "")[:10]
            recent = max(seen, added)
            return recent >= (day - dt.timedelta(days=5)).isoformat()
        live = [j for j in jobs if j["card"] and j["id"] not in done and (dt.date.fromisoformat(j["last"]) - day).days >= 2]
        fresh = sorted([j for j in live if new(j)], key=lambda j: (j.get("addedAt") or ""), reverse=True)
        # no new vacancy today: cover an older live vacancy that never got one, closing soonest first
        jobs = fresh or (sorted(live, key=lambda j: j["last"]) if os.environ.get("BOLD_BACKLOG") else [])
    return jobs[0] if jobs else None


# ------------------------------------------------------------------ short lines
def nums(text):
    return set(re.findall(r"\d+", text.replace(",", "")))


def ok(v, pool):
    return all(n in pool for n in re.findall(r"\d{2,}", str(v).replace(",", "")))


def short_lines(j):
    c = j["card"]
    src = json.dumps(c, ensure_ascii=False) + " " + j["post"]
    pool = nums(src)
    p0 = (c.get("posts") or [{}])[0]
    pay_n = [int(x) for x in re.findall(r"\d{5,6}", (c.get("pay") or "").replace(",", ""))]
    base = {
        "post": cut(p0.get("name") or j["post"], 24),
        "badge": cut(", ".join(dict.fromkeys(p.get("scale", "") for p in c.get("posts", []) if p.get("scale"))), 18),
        "qual": cut(c.get("education", ""), 30),
        "exp": cut(c.get("experience", ""), 30),
        "age": "",
        "select": cut(c.get("selection", ""), 30),
        "posting": cut(c.get("posting", ""), 18),
        "pay": "",
    }
    m = re.search(r"(\d{2})\s*(?:-|to|–)\s*(\d{2})\s*years", c.get("age", ""))
    if m:
        base["age"] = f"{m[1]} to {m[2]} years"
    if pay_n:  # Indian digit grouping: 64,820 / 1,05,280
        v = str(min(pay_n))
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", v[:-3])
        base["pay"] = "₹" + (head + "," if head else "") + v[-3:]
    if os.environ.get("LINES_JSON"):  # manual override for testing
        base.update(json.loads(os.environ["LINES_JSON"]))
        return base
    if os.environ.get("GEMINI_API_KEY"):
        try:
            ask = gemini
            prompt = ("Shorten these facts from an Indian bank recruitment notice for an Instagram graphic. Use ONLY the facts given; "
                      "never add anything. Return JSON only with these keys (strict max lengths):\n"
                      '{"post":"post name, max 24 chars","badge":"scale or grade, max 16 chars, or empty",'
                      '"qual":"qualification, max 30 chars","exp":"experience needed incl. where, e.g. 3 yrs as officer in PSB/pvt bank, max 45 chars, or empty",'
                      '"age":"age limit like 22 to 35 years, max 20 chars, or empty","select":"selection process, max 30 chars",'
                      '"posting":"place of posting, max 18 chars"}\nReturn ONE object. If there are several posts, cover them together (e.g. post "Manager to Chief Manager", age "25 to 45 years").\nFACTS:\n' + src[:6000])
            ai = json.loads(re.sub(r"^```(json)?|```$", "", ask(prompt).strip()))
            if isinstance(ai, list):
                ai = ai[0] if ai and isinstance(ai[0], dict) else {}
            lim = {"post": 24, "badge": 16, "qual": 30, "exp": 45, "age": 20, "select": 30, "posting": 18}
            for k, n in lim.items():
                v = re.sub(r"\s+", " ", str(ai.get(k) or "")).strip()
                if v and len(v) <= n + 2 and ok(v, pool):
                    base[k] = v
            return base
        except Exception as e:
            print("Gemini shortening failed:", e)
    return None  # without clean short lines we don't post; it is tried again at the next slot


def gemini(prompt):
    import requests, time
    models = os.environ.get("GEMINI_MODELS", "gemini-flash-latest,gemini-flash-lite-latest").split(",")
    last = ""
    for attempt in range(3):
        for model in models:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"},
                                  json={"contents": [{"parts": [{"text": prompt}]}],
                                        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}, timeout=60)
                if r.status_code == 200:
                    c = (r.json().get("candidates") or [{}])[0]
                    return "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []))
                last = f"{model} HTTP {r.status_code}"
            except Exception as e:
                last = f"{model}: {e}"
        time.sleep(20)
    raise RuntimeError(last)


def fit(text, width, mx, k=0.47):
    return int(min(mx, width / max(1, k * len(text))))


def split2(s):
    w = s.split()
    if len(w) < 2:
        return s, ""
    best = min(range(1, len(w)), key=lambda i: abs(len(" ".join(w[:i])) - len(" ".join(w[i:]))))
    return " ".join(w[:best]), " ".join(w[best:])


# ------------------------------------------------------------------ poster
POSTER_CSS = """@font-face{font-family:Anton;src:url('%s')}*{box-sizing:border-box;margin:0}
body{width:1080px;height:1350px;background:radial-gradient(circle at 80%% 10%%,#1d3a7a 0,#0b1736 55%%,#071026 100%%);color:#fff;font-family:'Noto Sans','DejaVu Sans',sans-serif;overflow:hidden;position:relative}
.A{font-family:Anton,Impact,sans-serif;text-transform:uppercase;letter-spacing:.5px;line-height:1.02}
.brand{position:absolute;top:44px;left:48px;background:#fff;color:#0b1736;border-radius:40px;padding:12px 28px;font-weight:900;font-size:28px;letter-spacing:.06em}.brand b{color:#d7261e}
.tag{position:absolute;top:48px;right:48px;color:#ffd21f;font-size:44px}
.ribbon{background:#d7261e;transform:skewX(-8deg);margin:0 -10px;padding:14px 60px;box-shadow:0 10px 0 rgba(0,0,0,.25)}.ribbon div{transform:skewX(8deg);font-size:118px;text-align:center;color:#fff}
.pt{display:flex;gap:26px;align-items:center;margin:0 48px}.no{background:#ffd21f;color:#0b1736;border-radius:14px;font-size:60px;padding:2px 18px}
.ph{font-size:62px;color:#ffd21f}.pd{font-size:40px;font-weight:700;margin:8px 48px 0 72px;line-height:1.3}
.line{height:4px;background:#fff;opacity:.85;margin:26px 48px}
.apply{position:absolute;left:24px;right:24px;bottom:58px;background:#ffd21f;color:#0b1736;text-align:center;padding:18px 0;border:6px solid #0b1736;outline:4px solid #ffd21f}
.foot{position:absolute;left:0;right:0;bottom:0;text-align:center;font-size:22px;color:#9fb0d0;padding:14px;font-weight:700}"""


def poster_html(j, L):
    pts = [("Qualification", L["qual"]), ("Experience", L["exp"]), ("Age", L["age"]), ("Selection", L["select"])]
    pts = [p for p in pts if p[1]][:3]
    rows = '<div class="line"></div>'.join(
        f"<div class='pt'><span class='A no'>0{i + 1}</span><span class='A ph'>{E(h)}</span></div><p class='pd'>{E(v)}</p>"
        for i, (h, v) in enumerate(pts))
    post = L["post"] + (f" • {L['badge']}" if L["badge"] else "")
    last = dt.date.fromisoformat(j["last"]).strftime("%-d %B %Y")
    tag = f"{j['n']} {'post' if j['n'] == '1' else 'posts'}" if j["n"] else "New vacancy"
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{POSTER_CSS % FONT}</style></head><body>"
            f"<div class='brand'>LATERAL BANKER <b>PREP</b></div><div class='A tag'>{E(tag)}</div>"
            f"<div style='padding:150px 48px 0'><div class='A' style='font-size:{fit(j['bank'], 984, 96)}px'>{E(j['bank'])}</div>"
            f"<div class='A' style='font-size:{fit(post, 984, 66)}px;color:#ffd21f'>{E(post)}</div></div>"
            f"<div class='ribbon' style='margin-top:34px'><div class='A'>Who can apply?</div></div><div style='height:40px'></div>{rows}"
            f"<div class='A apply' style='font-size:{fit('Apply by ' + last, 1000, 92, .44)}px'>Apply by {E(last)}</div>"
            f"<div class='foot'>Source: {E(j['bank'])} official notice · apply only on the bank's website</div></body></html>")


# ------------------------------------------------------------------ reel
REEL_CSS = (Path(__file__).resolve().parent / "insta_reel.css").read_text() if (Path(__file__).resolve().parent / "insta_reel.css").exists() else ""


def reel_html(j, L, day):
    n = j["n"]
    days = (dt.date.fromisoformat(j["last"]) - day).days
    b1, b2 = split2(j["bank"])
    bs = fit(max(b1, b2, key=len), 1000, 150)
    num = (f"<div class='num A pop' style='animation-delay:.5s;font-size:{460 if len(n) <= 3 else 340}px'><span id='cnt'>{E(n)}</span></div>"
           f"<div class='sub A up' style='top:960px;font-size:150px;animation-delay:1s'>Officer {'post' if n == '1' else 'posts'}</div>") if n else (
           f"<div class='sub A pop' style='top:520px;font-size:{fit(L['post'], 1000, 170)}px;color:#ffd21f;animation-delay:.5s'>{E(L['post'])}</div>"
           f"<div class='sub A up' style='top:760px;font-size:120px;animation-delay:1s'>Apply now</div>")
    checks = [("Qualification", L["qual"]), ("Experience", L["exp"]), ("Age", L["age"]), ("Selection", L["select"])]
    checks = [c for c in checks if c[1]][:3]
    chk = "".join(f"<div class='chk left' style='animation-delay:{6.4 + .7 * i:.1f}s'><i>✓</i><div><small>{E(h)}</small>{E(v)}</div></div>"
                  for i, (h, v) in enumerate(checks))
    if L["pay"]:
        s4 = (f"<div class='sub A up' style='top:330px;font-size:110px;animation-delay:9.05s'>Basic pay from</div>"
              f"<div class='sub A pop' style='top:500px;animation-delay:9.4s'><span class='money' style='font-size:{fit(L['pay'], 1000, 250, .5)}px'>{E(L['pay'])}</span></div>"
              f"<div class='sub A up' style='top:800px;font-size:80px;color:#ffd21f;animation-delay:9.9s'>per month + allowances</div>")
    else:
        s4 = (f"<div class='sub A up' style='top:330px;font-size:110px;animation-delay:9.05s'>Selection</div>"
              f"<div class='sub A pop' style='top:500px;font-size:{fit(L['select'] or 'As per notice', 1000, 110)}px;color:#ffd21f;animation-delay:9.4s'>{E(L['select'] or 'As per notice')}</div>")
    if L["posting"]:
        s4 += f"<div class='sub pop' style='top:1000px;animation-delay:10.4s'><span class='yb A' style='font-size:{fit('📍 Posting: ' + L['posting'], 940, 80)}px'>📍 Posting: {E(L['posting'])}</span></div>"
    left = "Last day today" if days == 0 else "Only 1 day left" if days == 1 else f"Only {days} days left"
    last = dt.date.fromisoformat(j["last"]).strftime("%-d %b %Y")
    post = L["post"]
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{REEL_CSS.replace('FONTURL', FONT).replace('ICONURL', ICON)}</style></head><body>
<div id="bg"></div><div class="blob" id="b1"></div><div class="blob" id="b2"></div><div id="bar"></div><div class="brand">LATERAL BANKER <b>PREP</b></div>
<div class="sc s1"><div class="stamp"><span class="A slam" style="animation-delay:.1s">🚨 New vacancy</span></div>{num}
 <div class="sub up" style="top:1160px;font-size:52px;font-weight:800;animation-delay:1.5s">Bankers, this one is for you 👇</div></div>
<div class="sc s2"><div class="rib left" style="top:520px;animation-delay:3.05s"><div class="A" style="text-align:center;font-size:{bs}px">{E(b1)}</div>{f'<div class="A" style="text-align:center;font-size:{bs}px;margin-top:6px">{E(b2)}</div>' if b2 else ''}</div>
 <div class="sub A right" style="top:1020px;font-size:{fit(post, 1000, 96)}px;color:#ffd21f;animation-delay:3.6s">{E(post)}</div>
 {f'<div class="sub A pop" style="top:1150px;animation-delay:4.1s"><span class="yb" style="font-size:{fit(L["badge"], 900, 90)}px">{E(L["badge"])}</span></div>' if L['badge'] else ''}</div>
<div class="sc s3"><div class="sub A slam" style="top:250px;font-size:140px;animation-delay:5.55s">Who can</div>
 <div class="sub A slam" style="top:400px;font-size:170px;color:#ffd21f;animation-delay:5.8s">apply?</div><div style="position:absolute;top:680px;left:0;right:0">{chk}</div></div>
<div class="sc s4">{s4}</div>
<div class="sc s5"><div class="sub A up" style="top:260px;font-size:120px;animation-delay:11.55s">Last date</div>
 <div class="sub A slam" style="top:420px;animation-delay:11.85s"><span class="yb" style="font-size:150px">{E(last)}</span></div>
 <div class="sub A pop" style="top:720px;animation-delay:12.5s"><span class="pulse" style="display:inline-block;background:#d7261e;color:#fff;border-radius:22px;padding:14px 40px;font-size:90px">⏳ {left}</span></div>
 <div class="sub A up" style="top:980px;font-size:84px;color:#ffd21f;animation-delay:13.1s">Follow for daily bank jobs</div>
 <div class="sub up" style="top:1110px;font-size:50px;font-weight:800;animation-delay:13.5s">Share with a banker friend 🔁</div>
 <div class="sub" style="top:1220px;font-size:36px;opacity:.8">Apply only on the bank's official website</div></div>
<script>const N={int(n) if n.isdigit() else 0};window.setT=t=>{{document.getAnimations().forEach(a=>{{a.pause();a.currentTime=t*1000}});
const c=document.getElementById('cnt');if(c&&N>1){{const p=Math.max(0,Math.min(1,(t-0.5)/0.9));c.textContent=Math.round(N*(1-Math.pow(1-p,3)));}}}}</script></body></html>"""


async def shoot_poster(h, f):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        pg = await b.new_page(viewport={"width": 1080, "height": 1350})
        await pg.set_content(h)
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=str(f), type="jpeg", quality=92)
        await b.close()


async def shoot_file(page, f, w=1080, h=1350):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        pg = await b.new_page(viewport={"width": w, "height": h})
        await pg.goto(Path(page).as_uri())
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=str(f), type="jpeg", quality=92)
        await b.close()


async def shoot_reel(h, folder, fps=30, secs=15):  # also used for the 3 s ending
    from playwright.async_api import async_playwright
    page = Path(folder) / "reel.html"
    page.write_text(h)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        await pg.goto(page.as_uri())
        await pg.wait_for_timeout(600)
        for i in range(int(round(fps * secs))):
            await pg.evaluate(f"setT({i / fps})")
            await pg.screenshot(path=f"{folder}/{i:04d}.jpg", type="jpeg", quality=88)
        await b.close()


def outro_html(day):
    """The app's own opening animation (logo, name, three features, then "Welcome to"), in Inter, plus a follow line."""
    c = ip.cfg()
    cta, sub = (("Download free on Google Play", "Link in bio") if c["app_live"]
                else ("Follow @lateral_banker_prep", "Bank jobs · RBI updates · Daily quiz"))
    h = (Path(__file__).resolve().parent / "insta_outro.html").read_text()
    h = h.replace("a.currentTime=t*1000", f"a.currentTime=t*{OUTRO_SPEED}*1000")
    return (h.replace("FONTDIR", (ROOT / "insta/assets/fonts").as_uri()).replace("CTATEXT", E(cta)).replace("SUBTEXT", E(sub)))


OUTRO_FULL = 4.6
OUTRO_SPEED = 1.7          # the app animation plays faster at the end of Reels (about 2.7 s)
OUTRO_SECS = round(OUTRO_FULL / OUTRO_SPEED, 2)


def make_outro(day, folder):
    """Ending: the app's opening animation, then the follow / download line."""
    sub = Path(folder) / "outro"
    sub.mkdir(exist_ok=True)
    asyncio.run(shoot_reel(outro_html(day), sub, secs=OUTRO_SECS))
    out = Path(folder) / "outro.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{sub}/%04d.jpg",
                    "-i", str(ROOT / "insta/assets/outro-sting.m4a"), "-af", f"atempo={OUTRO_SPEED}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-t", str(OUTRO_SECS), str(out)], check=True)
    return out


def add_outro(f, day=None):
    """Append the app ending to a Reel. Falls back to the static logo clip (insta/assets/outro.mp4)."""
    day = day or ip.today()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            outro = make_outro(day, tmp)
        except Exception as e:
            print("App ending failed, using logo clip:", e)
            outro = ROOT / "insta/assets/outro.mp4"
        if not outro.exists():
            return
        t = Path(str(f) + ".tmp.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-i", str(outro), "-filter_complex",
                        "[0:v]fps=30,setsar=1[v0];[1:v]fps=30,setsar=1[v1];[0:a]aresample=44100,aformat=channel_layouts=stereo[a0];"
                        "[1:a]aresample=44100,aformat=channel_layouts=stereo[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]",
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(t)], check=True)
        t.replace(f)


def caption(j, L, kind):
    last = fdate(j["last"])
    lines = [f"🚨 New vacancy: {j['bank']} – {j['post']}" + (f" ({j['n']} {'post' if j['n'] == '1' else 'posts'})" if j["n"] else ""), ""]
    for h, v in (("Qualification", L["qual"]), ("Experience", L["exp"]), ("Age", L["age"]), ("Basic pay from", L["pay"]),
                 ("Selection", L["select"]), ("Posting", L["posting"])):
        if v:
            lines.append(f"✅ {h}: {v}")
    cats, ex = j["card"].get("cats"), j["card"].get("exam")
    if kind == "detail" and cats:
        lines.append("📊 Vacancies: " + " · ".join(f"{k} {v}" for k, v in cats.items()))
    if kind == "detail" and ex:
        lines.append(f"📝 Online test: {sum(t['q'] for t in ex['tests'])} questions, {ex['marks']} marks")
    lines += ["", f"📅 Last date: {last}", "Apply only on the bank's official website. Check the full notice before applying.", "",
              ip.cta(), "", ("Save this and share it with a banker friend 🔁\n\n" if kind == "reel" else "") + ip.TAGS["jobs"]]
    return "\n".join(lines)


def render(kind, job_id=None):
    day = ip.today()
    st = ip.load(STATE, {})
    if PLAN.exists():
        PLAN.unlink()
    j = pick(day, st, kind, job_id)
    if not j:
        print("No new vacancy needs a", kind, "today. Nothing to post.")
        return
    L = short_lines(j)
    if not L:
        print("Could not make short lines for", j["id"], "- nothing posted, will retry next time.")
        return
    print("Vacancy:", j["id"], json.dumps(L, ensure_ascii=False))
    OUT.mkdir(parents=True, exist_ok=True)
    if kind == "poster":
        f = OUT / f"{day.isoformat()}-poster-{j['id']}.jpg"
        asyncio.run(shoot_poster(poster_html(j, L), f))
    elif kind == "detail":
        import insta_detail
        f = OUT / f"{day.isoformat()}-detail-{j['id']}.jpg"
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "d.html"
            page.write_text(insta_detail.detail_html(j, L))
            asyncio.run(shoot_file(page, f))
    else:
        f = OUT / f"{day.isoformat()}-reel-{j['id']}.mp4"
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(shoot_reel(reel_html(j, L, day), tmp))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{tmp}/%04d.jpg", "-i", str(MUSIC),
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
                            "-b:a", "192k", "-t", "15", "-movflags", "+faststart", str(f)], check=True)
        add_outro(f)
    st["bold_done"][kind] = (st["bold_done"][kind] + [j["id"]])[-200:]
    cap = ip.hing(caption(j, L, kind), kind)
    PLAN.write_text(json.dumps({"slot": kind, "date": day.isoformat(), "caption": cap[:2150],
                                "files": [str(f.relative_to(ROOT))], "state": st}, ensure_ascii=False, indent=1))
    print(cap)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2 or a[0] != "render" or a[1] not in ("poster", "reel", "detail"):
        sys.exit(__doc__)
    render(a[1], a[a.index("--job") + 1] if "--job" in a else None)
