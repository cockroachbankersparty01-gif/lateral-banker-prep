"""Instagram auto-posting for Lateral Banker Prep.

Two steps, run by .github/workflows/instagram.yml:
  python scripts/insta_post.py render <slot> [--date YYYY-MM-DD]
      makes JPEG(s) in insta/out/ and writes insta/plan.json (caption + files)
  python scripts/insta_post.py publish <commit-sha> [--dry]
      posts the plan through the Instagram Graph API and updates insta/state.json

Slots: jobs, rbi, quiz, lastdate, answer, weekly (carousel)
Secrets: IG_TOKEN (Page token), IG_USER_ID.  No AI is used here: every
fact comes from the data files that the other jobs already check.
"""
import asyncio, datetime as dt, html, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "insta" / "out"
PLAN = ROOT / "insta" / "plan.json"
STATE = ROOT / "insta" / "state.json"
CFG = ROOT / "insta" / "config.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "cockroachbankersparty01-gif/lateral-banker-prep")
API = "https://graph.facebook.com/v23.0"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
E = html.escape

TAGS = {  # big + niche tags that bank aspirants and bankers actually follow
    "jobs": "#bankjobs #bankjobs2027 #bankrecruitment #lateralentry #specialistofficer #sbiso #ibpsso #bankofficer #banknaukri #sarkarinaukri #bankingjobs",
    "rbi": "#rbi #rbiupdate #rbinews #bankingawareness #currentaffairs #jaiib #caiib #bankpromotion #bankers #indianbanking",
    "quiz": "#bankingquiz #jaiib #caiib #jaiibexam #caiibexam #bankpromotion #sbipromotion #bankingawareness #bankexam #bankers",
    "answer": "#bankingquiz #jaiib #caiib #bankpromotion #sbipromotion #bankingawareness #bankexam #bankers",
    "lastdate": "#bankjobs #lastdate #bankrecruitment #lateralentry #specialistofficer #banknaukri #bankingjobs",
    "weekly": "#bankjobs #bankjobs2027 #weeklyroundup #bankrecruitment #lateralentry #specialistofficer #banknaukri",
    "fact": "#bankingawareness #currentaffairs #jaiib #caiib #bankpromotion #rbi #bankers #indianbanking",
}

HING = {  # one short Hinglish line in every caption
    "jobs": "Bankers ke liye nayi vacancies 👆 Apne colleague ko zaroor bhejo.",
    "rbi": "RBI ka aaj ka update 👆 Promotion aur JAIIB/CAIIB ke liye save kar lo.",
    "quiz": "Aaj ka sawal 🧠 Comment mein apna answer likho, phir Reel mein reveal dekho!",
    "answer": "Kitne logon ka answer sahi tha? Comment mein batao 👇",
    "lastdate": "Last date paas hai ⏰ Abhi apply karo, baad mein mat chhodna.",
    "weekly": "Is hafte ki saari bank vacancies ek jagah 👆 Save karo aur share karo.",
    "fact": "Revision ke liye save kar lo 📌 Exam mein kaam aayega.",
    "poster": "Nayi bank vacancy 🚨 Eligibility check karo aur banker dost ko bhejo.",
    "reel": "Nayi bank vacancy 🚨 Eligibility check karo aur banker dost ko bhejo.",
}


def hing(cap, key):
    line = HING.get(key)
    if not line or line in cap:
        return cap
    head, sep, rest = cap.partition("\n\n")
    return head + "\n\n" + line + (sep + rest if sep else "")



def load(p, d):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return d


def cfg():
    c = {"app_live": False, "play_url": ""}
    c.update(load(CFG, {}))
    return c


def fdate(s):
    try:
        return dt.date.fromisoformat(s[:10]).strftime("%-d %b %Y")
    except Exception:
        return s or ""


def cut(s, n):
    s = re.sub(r"\s+", " ", s or "").strip()
    if len(s) <= n:
        return s
    s = s[:n].rsplit(" ", 1)[0].rstrip(",;:-–")
    return s + "…"


# ---------------------------------------------------------------- page look
CSS = """*{box-sizing:border-box}body{margin:0;width:1080px;height:1350px;font-family:'Noto Sans','DejaVu Sans',sans-serif;background:#0F1729;color:#fff;position:relative;overflow:hidden}
.top{display:flex;align-items:center;justify-content:space-between;padding:56px 72px 0}.brand{font-weight:800;letter-spacing:.14em;font-size:26px;color:#E8A33D}.brand span{color:#9fb0d0}
.slot{background:rgba(232,163,61,.15);color:#E8A33D;border:2px solid #E8A33D;border-radius:40px;padding:10px 26px;font-weight:700;font-size:26px}
h1{font-size:80px;line-height:1.06;margin:52px 72px 18px;font-weight:800}h1 em{font-style:normal;color:#E8A33D}
.sub{font-size:31px;color:#b9c4dc;margin:0 72px 34px}
.card{background:#fff;color:#0F1729;border-radius:28px;margin:0 72px 22px;padding:28px 34px}
.row{display:flex;justify-content:space-between;align-items:center;gap:20px}.bank{font-size:37px;font-weight:800}.post{font-size:26px;color:#44506a;margin-top:6px;line-height:1.3}
.n{font-size:44px;font-weight:800;color:#1F3B73;text-align:right;flex-shrink:0}.n small{display:block;font-size:20px;color:#6b7790;font-weight:600}
.date{margin-top:14px;display:inline-block;background:#FDECEC;color:#B42318;border-radius:12px;padding:6px 16px;font-weight:800;font-size:25px}
.foot{position:absolute;left:0;right:0;bottom:0;background:#E8A33D;color:#0F1729;padding:30px 72px;display:flex;justify-content:space-between;align-items:center;font-size:30px;font-weight:800}
.foot span{font-weight:600;font-size:25px}
.opt{background:#fff;color:#0F1729;border-radius:22px;margin:0 72px 18px;padding:24px 30px;font-weight:600;display:flex;gap:22px;align-items:center;line-height:1.25}
.opt b{background:#1F3B73;color:#fff;border-radius:50%;width:56px;height:56px;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.opt.ok{background:#E8F6EF;outline:5px solid #1a8f5a}.opt.ok b{background:#1a8f5a}
.q{line-height:1.3;margin:0 72px 36px;font-weight:700}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin:0 72px}.tile{background:#fff;color:#0F1729;border-radius:24px;padding:28px}.tile small{display:block;color:#6b7790;font-size:25px;font-weight:700}.tile b{font-size:62px;color:#1F3B73}
.tile.hi{background:#E8A33D}.tile.hi b,.tile.hi small{color:#0F1729}
.big{font-size:230px;font-weight:900;color:#E8A33D;margin:6px 72px 0;line-height:1}
.note{font-size:30px;color:#d9e1f2;margin:22px 72px;line-height:1.45}.src{font-size:23px;color:#8f9bb5;margin:0 72px}
.kv{margin:0 72px;font-size:28px;line-height:1.4}.kv div{background:#fff;color:#0F1729;border-radius:20px;padding:20px 28px;margin-bottom:16px}.kv small{display:block;color:#6b7790;font-weight:700;font-size:22px;text-transform:uppercase;letter-spacing:.06em}"""


def page(slot, body):
    c = cfg()
    foot = ("Full details in the app<span>Link in bio · Google Play</span>" if c["app_live"]
            else "Lateral Banker Prep<span>Bank jobs · RBI updates · Daily quiz</span>")
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>"
            f"<div class='top'><div class='brand'>LATERAL BANKER <span>PREP</span></div><div class='slot'>{slot}</div></div>"
            f"{body}<div class='foot'>{foot}</div></body></html>")


def cta():
    c = cfg()
    return ("Full eligibility, fee and pay details in the Lateral Banker Prep app (link in bio)."
            if c["app_live"] else "Follow @lateral_banker_prep for daily bank jobs, RBI updates and a quiz every day.")


# ---------------------------------------------------------------- data
def today():
    d = os.environ.get("POST_DATE")
    return dt.date.fromisoformat(d) if d else dt.datetime.now(IST).date()


def open_jobs(day):
    jobs = load(ROOT / "data/jobs.json", {}).get("jobs", [])
    cards = load(ROOT / "data/jobs_ai.json", {}).get("cards", {})
    out = []
    for j in jobs:
        c = cards.get(j.get("id"), {})
        last = (c.get("dates") or {}).get("last") or j.get("lastDate") or ""
        if not last or last < day.isoformat():
            continue
        n = j.get("vacancies") or ""
        if not n and c.get("posts"):
            try:
                n = str(sum(int(p.get("n") or 0) for p in c["posts"])) or ""
            except Exception:
                n = ""
        out.append(dict(j, last=last, n=n if n not in ("0", "None") else "", card=c))
    return out


def job_html(j, post_len=70):
    n = f"<div class='n'>{E(j['n'])}<small>{'post' if j['n'] == '1' else 'posts'}</small></div>" if j["n"] else ""
    return (f"<div class='card'><div class='row'><div><div class='bank'>{E(j['bank'])}</div>"
            f"<div class='post'>{E(cut(j['post'], post_len))}</div></div>{n}</div>"
            f"<div class='date'>Apply by {E(fdate(j['last']))}</div></div>")


def capsule_items():
    idx = sorted(p.name for p in (ROOT / "data/capsules").glob("20??-??.json"))
    items = []
    for name in reversed(idx):
        c = load(ROOT / "data/capsules" / name, {})
        for s in c.get("sections", []):
            for it in s.get("items", []):
                if it.get("desc") and it.get("checked", True):
                    items.append(it)
    items.sort(key=lambda x: x.get("d", ""), reverse=True)
    seen, uniq = set(), []
    for it in items:  # drop repeats of the same release
        k = it.get("u") or it.get("h")
        if k in seen:
            continue
        seen.add(k)
        uniq.append(it)
    return uniq


# ---------------------------------------------------------------- slots
def s_jobs(day, st, label):
    jobs = open_jobs(day)
    if not jobs:
        return s_fact(day, st, label)
    seen = st.setdefault("job_count", {})
    jobs.sort(key=lambda j: (seen.get(j["id"], 0), j["last"]))
    pick = sorted(jobs[:3], key=lambda j: j["last"])
    for j in pick:
        seen[j["id"]] = seen.get(j["id"], 0) + 1
    total = len(jobs)
    body = (f"<h1>Bank officer jobs <em>open now</em></h1>"
            f"<p class='sub'>{total} openings live · dates checked against each official notice</p>"
            + "".join(job_html(j) for j in pick))
    lines = "\n".join(f"• {j['bank']} – {cut(j['post'], 80)}{' – ' + j['n'] + (' post' if j['n']=='1' else ' posts') if j['n'] else ''} – apply by {fdate(j['last'])}" for j in pick)
    soon = sorted([j for j in jobs if (dt.date.fromisoformat(j["last"]) - day).days <= 3], key=lambda j: j["last"])
    closing = ("\n\n⏰ Closing soon: " + "; ".join(f"{j['bank']} – {cut(j['post'], 50)} (last date {fdate(j['last'])})" for j in soon[:3])) if soon else ""
    cap = (f"Bank officer jobs open now 👇\n\n{lines}{closing}\n\n"
           f"{total} bank openings are live right now. Dates are checked against each bank's official notice. {cta()}\n\n{TAGS['jobs']}")
    return [page(label, body)], cap


def s_rbi(day, st, label):
    done = set(st.setdefault("rbi_done", []))
    fresh = [i for i in capsule_items() if (i.get("u") or i.get("h")) not in done]
    minor = ("Penalties", "Data and surveys", "Appointments")
    fresh.sort(key=lambda i: (i.get("sec") in minor, i.get("d", "") < (day - dt.timedelta(days=10)).isoformat()))
    for it in fresh:
        k = it.get("u") or it.get("h")
        st["rbi_done"] = (st["rbi_done"] + [k])[-400:]
        src = it.get("src") or "RBI"
        body = (f"<h1 style='font-size:{70 if len(it['h']) < 70 else 58}px'>{E(it['h'])}</h1>"
                f"<p class='sub'>{E(it.get('sec', 'RBI update'))} · {E(fdate(it.get('d', '')))}</p>"
                f"<div class='card' style='font-size:36px;line-height:1.45;font-weight:500'>{E(cut(it['desc'], 330))}</div>"
                f"<p class='src'>Source: {E(src)} press release, {E(fdate(it.get('d', '')))}</p>")
        cap = (f"{it['h']}\n\n{it['desc']}\n\nSource: {src}, {fdate(it.get('d',''))}.\n\n"
               f"Save this for your JAIIB / CAIIB / promotion revision. {cta()}\n\n{TAGS['rbi']}")
        return [page(label, body)], cap
    return s_rates(day, st, label)


def s_rates(day, st, label):
    r = load(ROOT / "data/rbi.json", {})
    x, m = r.get("rates", {}), r.get("mpc", {})
    pct = lambda v: f"{v:.2f}%" if isinstance(v, (int, float)) else "–"
    body = (f"<h1>Key RBI rates <em>to remember</em></h1><p class='sub'>As on {E(fdate(r.get('rates_asof', '')))}</p>"
            f"<div class='grid'><div class='tile hi'><small>Repo rate</small><b>{pct(x.get('repo'))}</b></div>"
            f"<div class='tile'><small>SDF</small><b>{pct(x.get('sdf'))}</b></div>"
            f"<div class='tile'><small>MSF = Bank Rate</small><b>{pct(x.get('msf'))}</b></div>"
            f"<div class='tile'><small>CRR / SLR</small><b>{x.get('crr', '–'):g}% / {x.get('slr', '–'):g}%</b></div></div>"
            f"<p class='note'>Stance: {E(m.get('stance', ''))}. Last MPC: {E(m.get('meeting', ''))} meeting, {E(fdate(m.get('date', '')))}.</p>"
            f"<p class='src'>Source: RBI website</p>")
    cap = (f"Key RBI policy rates to remember (as on {fdate(r.get('rates_asof',''))}):\n\n"
           f"Repo {pct(x.get('repo'))} · SDF {pct(x.get('sdf'))} · MSF / Bank Rate {pct(x.get('msf'))} · CRR {x.get('crr')}% · SLR {x.get('slr')}%\n\n"
           f"Source: RBI. {cta()}\n\n{TAGS['rbi']}")
    return [page(label, body)], cap


def s_fact(day, st, label):
    done = set(st.setdefault("fact_done", []))
    items = [i for i in capsule_items() if (i.get("u") or i.get("h")) not in done]
    if not items:
        return s_rates(day, st, label)
    it = items[len(items) // 2]  # an older item, not today's news
    k = it.get("u") or it.get("h")
    st["fact_done"] = (st["fact_done"] + [k])[-400:]
    st.setdefault("rbi_done", []).append(k)
    body = (f"<h1>Revision <em>fact</em></h1><p class='sub'>{E(it.get('sec', ''))} · {E(fdate(it.get('d', '')))}</p>"
            f"<div class='card'><div class='bank' style='font-size:40px;line-height:1.25'>{E(it['h'])}</div>"
            f"<div class='post' style='font-size:31px;margin-top:16px;line-height:1.45'>{E(cut(it['desc'], 300))}</div></div>"
            f"<p class='src'>Source: {E(it.get('src', 'RBI'))}</p>")
    cap = f"Revision fact 📌\n\n{it['h']}\n\n{it['desc']}\n\nSource: {it.get('src','RBI')}. {cta()}\n\n{TAGS['fact']}"
    return [page(label, body)], cap


def quiz_pick(st):
    qs = load(ROOT / "data/questions.json", {}).get("questions", [])
    done = set(st.setdefault("q_done", []))
    for q in qs:
        if q["id"] in done or len(q.get("o", [])) != 4:
            continue
        if len(q["q"]) > 260 or max(len(o) for o in q["o"]) > 90:
            continue
        return q
    return None


def opts_html(q, mark=False):
    size = 34 if max(len(o) for o in q["o"]) < 40 else 28
    return "".join(
        f"<div class='opt{' ok' if mark and i == q['a'] else ''}' style='font-size:{size}px'><b>{'ABCD'[i]}</b>{E(o)}{' ✓' if mark and i == q['a'] else ''}</div>"
        for i, o in enumerate(q["o"]))


def s_quiz(day, st, label):
    q = quiz_pick(st)
    if not q:
        return s_fact(day, st, label)
    st["q_done"] = (st["q_done"] + [q["id"]])[-2000:]
    st["quiz"] = {"date": day.isoformat(), "id": q["id"]}
    fs = 46 if len(q["q"]) < 120 else 40 if len(q["q"]) < 190 else 34
    body = (f"<h1>Question <em>of the day</em></h1><p class='sub'>{E(cut(q.get('t', 'Banking awareness'), 60))}</p>"
            f"<div class='q' style='font-size:{fs}px'>{E(q['q'])}</div>{opts_html(q)}"
            f"<p class='note' style='text-align:center'>Comment your answer · Answer tonight</p>")
    opts = "\n".join(f"{'ABCD'[i]}) {o}" for i, o in enumerate(q["o"]))
    cap = f"Question of the day 🧠\n\n{q['q']}\n\n{opts}\n\nComment A, B, C or D. Answer with explanation tonight.\n\n{TAGS['quiz']}"
    return [page(label, body)], cap


def s_answer(day, st, label):
    qz = st.get("quiz") or {}
    qs = {q["id"]: q for q in load(ROOT / "data/questions.json", {}).get("questions", [])}
    q = qs.get(qz.get("id")) if qz.get("date") == day.isoformat() else None
    if q and qz.get("reel"):
        return s_fact(day, st, label)  # the quiz Reel already revealed the answer
    if q and qz.get("answered"):
        return None  # tonight's answer is already out
    if not q:
        return s_fact(day, st, label)
    st["quiz"]["answered"] = True
    body = (f"<h1>Today's <em>answer</em></h1><p class='sub'>{E(cut(q['q'], 110))}</p>{opts_html(q, True)}"
            f"<p class='note' style='font-size:27px'>{E(cut(q.get('e', ''), 260))}</p>")
    cap = (f"Answer: {'ABCD'[q['a']]}) {q['o'][q['a']]} ✅\n\nQ: {q['q']}\n\n{q.get('e','')}\n\n"
           f"{('Source: ' + q['src'] + chr(10) + chr(10)) if q.get('src') else ''}How many got it right? A new question every day at 1:15 PM.\n\n{TAGS['answer']}")
    return [page(label, body)], cap


def s_lastdate(day, st, label):
    done = st.setdefault("last_done", {})
    soon = [j for j in open_jobs(day) if (dt.date.fromisoformat(j["last"]) - day).days <= 7]
    soon = [j for j in soon if done.get(j["id"]) != j["last"] or j["last"] == day.isoformat()]
    soon = [j for j in soon if done.get(j["id"] + "@today") != day.isoformat()]
    if not soon:
        return s_fact(day, st, label)
    soon.sort(key=lambda j: j["last"])
    j = soon[0]
    days = (dt.date.fromisoformat(j["last"]) - day).days
    when = "today" if days == 0 else "tomorrow" if days == 1 else f"in {days} days"
    done[j["id"]] = j["last"]
    if days == 0:
        done[j["id"] + "@today"] = day.isoformat()
    c = j["card"]
    big = f"<div class='big'>{E(j['n'])}</div>" if j["n"] else ""
    body = (f"<h1>Closes <em>{when}</em></h1>{big}"
            f"<p class='sub' style='font-size:40px;color:#fff;margin-top:8px'><b>{E(j['bank'])}</b></p>"
            f"<p class='note' style='margin-top:0'>{E(cut(j['post'], 140))}</p>"
            + f"<div class='card' style='margin-top:24px'><div class='bank' style='font-size:34px'>Last date: {E(fdate(j['last']))}</div>"
              f"<div class='post'>Apply on the bank's official careers page only</div></div>")
    cap = (f"⏰ Last date {when}: {j['bank']} – {cut(j['post'], 120)}"
           f"{' (' + j['n'] + (' post' if j['n']=='1' else ' posts') + ')' if j['n'] else ''}\n\n"
           f"Last date: {fdate(j['last'])}. Apply only on the bank's official website.\n\n{cta()}\n\n{TAGS['lastdate']}")
    return [page(label, body)], cap


def s_weekly(day, st, label):
    alljobs = sorted(open_jobs(day), key=lambda j: j["last"])
    jobs = alljobs[:8]
    if not jobs:
        return s_fact(day, st, label)
    end = day + dt.timedelta(days=6)
    pages = [page(label, f"<h1>Bank jobs <em>this week</em></h1><p class='sub'>{len(alljobs)} openings · swipe for details →</p>"
                  + "".join(job_html(j, 50) for j in jobs[:4])
                  + (f"<p class='note' style='text-align:center'>+ {len(alljobs) - 4} more · swipe</p>" if len(alljobs) > 4 else ""))]
    for j in jobs:
        c = j["card"]
        rows = [("Posts", f"{j['n']} · {cut(j['post'], 110)}" if j["n"] else cut(j["post"], 120)),
                ("Last date", fdate(j["last"]))]
        for k, h in (("experience", "Experience"), ("age", "Age"), ("education", "Qualification")):
            if c.get(k):
                rows.append((h, cut(c[k], 150)))
        pages.append(page(label, f"<h1 style='font-size:64px'>{E(j['bank'])}</h1><p class='sub'>Closes {E(fdate(j['last']))}</p>"
                          f"<div class='kv'>{''.join(f'<div><small>{E(a)}</small>{E(b)}</div>' for a, b in rows[:5])}</div>"))
    lines = "\n".join(f"• {j['bank']} – {cut(j['post'], 70)} – apply by {fdate(j['last'])}" for j in jobs)
    cap = (f"Bank jobs open this week ({day.strftime('%-d %b')} – {end.strftime('%-d %b')}) 👇\n\n{lines}\n\n"
           f"Swipe for eligibility at a glance. Dates are checked against each official notice. {cta()}\n\n{TAGS['weekly']}")
    return pages[:10], cap


SLOTS = {"jobs": ("7:15 AM · JOBS", s_jobs), "rbi": ("8:45 AM · RBI UPDATE", s_rbi),
         "quiz": ("1:15 PM · QUIZ", s_quiz), "lastdate": ("6:30 PM · LAST DATE", s_lastdate),
         "answer": ("9:30 PM · ANSWER", s_answer), "weekly": ("SUNDAY · ROUNDUP", s_weekly)}
SUN = {"rbi": "8:30 AM · RBI UPDATE", "quiz": "1:30 PM · QUIZ", "lastdate": "5:30 PM · LAST DATE",
       "answer": "9:00 PM · ANSWER", "weekly": "10:30 AM · WEEKLY"}


async def shoot(pages, files):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        exe = os.environ.get("CHROME", "/usr/bin/google-chrome")
        b = await p.chromium.launch(executable_path=exe)
        pg = await b.new_page(viewport={"width": 1080, "height": 1350})
        for h, f in zip(pages, files):
            await pg.set_content(h)
            await pg.wait_for_timeout(200)
            await pg.screenshot(path=str(f), type="jpeg", quality=92)
        await b.close()


def render(slot):
    day = today()
    st = load(STATE, {})
    label, fn = SLOTS[slot]
    if day.weekday() == 6 and slot in SUN:
        label = SUN[slot]
    res = fn(day, st, label)
    if not res:
        print("Already posted for this slot today. Nothing to post.")
        return
    pages, cap = res
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.jpg"):  # keep two weeks of images
        if old.stat().st_mtime < time.time() - 14 * 86400:
            old.unlink()
    files = [OUT / f"{day.isoformat()}-{slot}{'-' + str(i + 1) if len(pages) > 1 else ''}.jpg" for i in range(len(pages))]
    asyncio.run(shoot(pages, files))
    cap = hing(cap, "fact" if cap.startswith("Revision fact") else slot)
    PLAN.write_text(json.dumps({"slot": slot, "date": day.isoformat(), "caption": cap[:2150],
                                "files": [str(f.relative_to(ROOT)) for f in files], "state": st}, ensure_ascii=False, indent=1))
    print(cap)
    print("files:", *files)


# ---------------------------------------------------------------- Instagram API
def call(method, path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    req = urllib.request.Request(url + ("?" + data.decode() if method == "GET" else ""),
                                 data=None if method == "GET" else data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            err = json.loads(body).get("error", {})
        except Exception:
            err = {"message": body[:300]}
        if err.get("code") == 190:
            sys.exit("Instagram token is no longer valid (expired or revoked). Make a new Page token and update the IG_TOKEN secret.")
        raise SystemExit(f"Instagram API error on {path}: {err.get('message')} (code {err.get('code')})")


def wait_ready(cid, tries=30):
    for _ in range(tries):
        s = call("GET", cid, fields="status_code").get("status_code")
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Instagram could not process the image (status {s})")
        time.sleep(5)
    raise SystemExit("Instagram took too long to process the image")


def five_tags(c):
    """Instagram allows five hashtags per caption: keep the first five."""
    n = iter(range(10 ** 6))
    return re.sub(r"[ \t]*(?<!\w)#\w+", lambda m: m.group(0) if next(n) < 5 else "", c).rstrip()


def publish(sha, dry=False):
    plan = load(PLAN, None)
    if not plan:
        sys.exit("No plan to publish")
    plan["caption"] = five_tags(plan.get("caption") or "")
    ig = __import__("ig_id").resolve()
    me = call("GET", ig, fields="username")
    print("Posting as @" + me.get("username", "?"))
    urls = [f"https://raw.githubusercontent.com/{REPO}/{sha}/{f}" for f in plan["files"]]
    if dry:
        print("Dry run: token works, nothing posted.", *urls, sep="\n")
        return
    if plan.get("story"):
        cid = call("POST", f"{ig}/media", media_type="STORIES", image_url=urls[0])["id"]
        wait_ready(cid)
    elif len(urls) == 1 and urls[0].endswith(".mp4"):
        cid = call("POST", f"{ig}/media", media_type="REELS", video_url=urls[0], caption=plan["caption"], share_to_feed="true")["id"]
        wait_ready(cid, 90)
    elif len(urls) == 1:
        cid = call("POST", f"{ig}/media", image_url=urls[0], caption=plan["caption"])["id"]
    else:
        kids = [call("POST", f"{ig}/media", image_url=u, is_carousel_item="true")["id"] for u in urls]
        for k in kids:
            wait_ready(k)
        cid = call("POST", f"{ig}/media", media_type="CAROUSEL", children=",".join(kids), caption=plan["caption"])["id"]
    wait_ready(cid)
    mid = call("POST", f"{ig}/media_publish", creation_id=cid)["id"]
    link = "" if plan.get("story") else call("GET", mid, fields="permalink").get("permalink", "")
    print("Published:", link)
    st = plan["state"]
    st.setdefault("log", []).append({"at": dt.datetime.now(IST).isoformat(timespec="minutes"),
                                     "slot": plan["slot"], "id": mid, "link": link, **({"meta": plan["meta"]} if plan.get("meta") else {})})
    st["log"] = st["log"][-200:]
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))


def render_manual():
    """Post a ready-made file: insta/manual/next.json = {"files": [...], "caption": "..."} (used once, then cleared)."""
    m = load(ROOT / "insta/manual/next.json", None)
    qf = ROOT / "insta/manual/queue.json"
    if not m or not m.get("files"):   # else take the first due item of the queue
        q = load(qf, [])
        now = dt.datetime.now(IST)
        due = [x for x in q if x.get("at") and dt.datetime.fromisoformat(x["at"]) <= now]
        if due:
            m = due[0]
            q.remove(m)
            qf.write_text(json.dumps(q, ensure_ascii=False, indent=1))
            (ROOT / "insta/manual/next.json").write_text(json.dumps(m, ensure_ascii=False))
    if not m or not m.get("files"):
        print("Nothing in insta/manual/next.json. Nothing to post.")
        return
    st = load(STATE, {})
    PLAN.write_text(json.dumps({"slot": "manual", "date": today().isoformat(), "caption": m.get("caption", "")[:2150],
                                "files": m["files"], "story": bool(m.get("story")), "state": st}, ensure_ascii=False, indent=1))
    (ROOT / "insta/manual/next.json").unlink()
    print(m.get("caption", ""))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "manual":
        render_manual()
        sys.exit(0)
    if a and a[0] == "render":
        if "--date" in a:
            os.environ["POST_DATE"] = a[a.index("--date") + 1]
        render(a[1])
    elif a and a[0] == "publish":
        publish(a[1], "--dry" in a)
    else:
        sys.exit(__doc__)
