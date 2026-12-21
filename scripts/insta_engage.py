"""8 PM "share and save" post: a relatable banker-life post (Mon, Wed, Fri, Sun) or a cheat-sheet carousel (Tue, Thu, Sat).

  python scripts/insta_engage.py render
Content comes from insta/engage.json (written by hand; cheat-sheet facts from the study notes). The RBI rates sheet is
filled live from data/rbi.json. Posts rotate in order and repeat only after the whole list has been used.
"""
import asyncio, html, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta_post as ip  # noqa: E402
import insta_bold as ib  # noqa: E402

ROOT, OUT, PLAN, STATE = ip.ROOT, ip.OUT, ip.PLAN, ip.STATE
E = html.escape
FD = (ROOT / "insta/assets/fonts").as_uri()
BASE = f"""@font-face{{font-family:Anton;src:url('{ib.FONT}')}}@font-face{{font-family:Inter;src:url('{FD}/Inter-ExtraBold.otf');font-weight:800}}
@font-face{{font-family:Inter;src:url('{FD}/Inter-SemiBold.otf');font-weight:600}}*{{box-sizing:border-box;margin:0}}
body{{width:1080px;height:1350px;overflow:hidden;font-family:Inter;position:relative}}
.brand{{position:absolute;bottom:34px;left:0;right:0;text-align:center;font:800 30px Inter;letter-spacing:.06em}}.brand img{{width:46px;height:46px;border-radius:12px;vertical-align:middle;margin-right:12px}}"""


def relatable_html(r):
    return f"""<html><head><meta charset='utf-8'><style>{BASE}
body{{background:#fff;color:#111}}.top{{padding:90px 70px 0;font:800 66px/1.2 Inter}}
.pan{{display:flex;gap:26px;margin:46px 70px 0}}.p{{flex:1;border-radius:28px;padding:34px;font:800 50px/1.25 Inter;min-height:760px;display:flex;flex-direction:column;justify-content:space-between}}
.p small{{font:600 34px Inter;opacity:.8}}.a{{background:#e9f7ef}}.b{{background:#fdecec}}.e{{font-size:200px;text-align:center}}
.q{{margin:50px 70px 0;font:800 40px Inter;color:#d7261e}}.brand{{color:#12306b}}</style></head><body>
<div class='top'>{E(r['title'])}</div>
<div class='pan'><div class='p a'><small>{E(r['l_lab'])}</small><div class='e'>{E(r['l_em'])}</div>{E(r['l_txt'])}</div>
<div class='p b'><small>{E(r['r_lab'])}</small><div class='e'>{E(r['r_em'])}</div>{E(r['r_txt'])}</div></div>
<div class='q'>{E(r['cta'])}</div><div class='brand'><img src='{ib.ICON}'>@LATERAL_BANKER_PREP</div></body></html>"""


def sheet_html(title, rows, n, tot):
    r = "".join(f"<div class='r'><b>{E(a)}</b><span>{E(b)}</span><i>{E(c)}</i></div>" for a, b, c in rows)
    pg = f"<div class='pg'>{n}/{tot} · swipe →</div>" if tot > 1 and n < tot else (f"<div class='pg'>{n}/{tot}</div>" if tot > 1 else "")
    return f"""<html><head><meta charset='utf-8'><style>{BASE}
body{{background:#0f1729;color:#fff}}.hd{{padding:70px 60px 10px}}.hd small{{display:inline-block;background:#ffd21f;color:#0f1729;font:800 28px Inter;border-radius:30px;padding:6px 22px}}
.hd h1{{font:400 100px/1 Anton;margin-top:20px;text-transform:uppercase}}.hd h1 em{{font-style:normal;color:#ffd21f}}
.r{{display:grid;grid-template-columns:300px 1fr;gap:8px 22px;background:#fff;color:#0f1729;border-radius:24px;margin:22px 60px 0;padding:30px}}
.r b{{font:800 40px Inter;color:#12306b;grid-row:span 2}}.r span{{font:600 33px/1.25 Inter}}.r i{{font:800 31px Inter;color:#1a8f5a;font-style:normal}}
.pg{{position:absolute;top:70px;right:60px;font:800 28px Inter;opacity:.75}}.brand{{color:#ffd21f}}</style></head><body>
{pg}<div class='hd'><small>SAVE FOR YOUR EXAM 🔖</small><h1>{title}</h1></div>{r}
<div class='brand'><img src='{ib.ICON}'>@LATERAL_BANKER_PREP</div></body></html>"""


def rates_rows():
    r = ip.load(ROOT / "data/rbi.json", {})
    x, m = r.get("rates", {}), r.get("mpc", {})
    p = lambda v: f"{v:.2f}%" if isinstance(v, (int, float)) else "–"
    when = ip.fdate(m.get("date", ""))
    return [("Repo rate", "RBI lends to banks against securities", p(x.get("repo"))),
            ("SDF", "Floor of the corridor: banks park funds", p(x.get("sdf"))),
            ("MSF = Bank Rate", "Ceiling: emergency borrowing", p(x.get("msf"))),
            ("CRR", "Cash kept with RBI (% of NDTL)", f"{x.get('crr', 0):g}%"),
            ("SLR", "Liquid assets kept (% of NDTL)", f"{x.get('slr', 0):g}%"),
            ("Stance", f"MPC meeting of {when}", m.get("stance", "") or "–")]


async def shoot(pages, files):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=ip.os.environ.get("CHROME", "/usr/bin/google-chrome"))
        for h, f in zip(pages, files):
            t = Path(str(f) + ".html"); t.write_text(h)
            pg = await b.new_page(viewport={"width": 1080, "height": 1350})
            await pg.goto(t.resolve().as_uri()); await pg.wait_for_timeout(500)
            await pg.screenshot(path=str(f), type="jpeg", quality=92); t.unlink(); await pg.close()
        await b.close()


def render():
    day = ip.today()
    st = ip.load(STATE, {})
    if PLAN.exists():
        PLAN.unlink()
    if st.get("engage_done") == day.isoformat():
        print("Already posted today."); return
    data = ip.load(ROOT / "insta/engage.json", {})
    kind = "sheet" if day.weekday() in (1, 3, 5) else "relatable"
    OUT.mkdir(parents=True, exist_ok=True)
    if kind == "relatable":
        k = st.get("rel_next", 0) % len(data["relatable"]); r = data["relatable"][k]
        pages, files = [relatable_html(r)], [OUT / f"{day.isoformat()}-relatable.jpg"]
        cap = (f"{r['title']}\n\n{r['cta']}\n\nBankers, kaun kaun relate kar raha hai? 😂 Apne colleague ko tag karo!\n\n"
               f"Follow @lateral_banker_prep for bank jobs, RBI updates and a daily quiz 🔔\n\n"
               f"#bankerlife #bankers #bankmemes #bankjobs #sbi #bankofficer #bankpromotion #jaiib #caiib #bankingjobs")
        st["rel_next"] = k + 1
    else:
        k = st.get("sheet_next", 0) % len(data["sheets"]); s = data["sheets"][k]
        rows = rates_rows() if s["rows"] == "RATES" else s["rows"]
        n = -(-len(rows) // 4)                                  # at most 4 rows per slide, split evenly
        size = -(-len(rows) // n)
        chunks = [rows[i:i + size] for i in range(0, len(rows), size)]
        pages = [sheet_html(s["title"], c, i + 1, len(chunks)) for i, c in enumerate(chunks)]
        files = [OUT / f"{day.isoformat()}-sheet{'-' + str(i + 1) if len(chunks) > 1 else ''}.jpg" for i in range(len(chunks))]
        plain = s["title"].replace("<em>", "").replace("</em>", "")
        cap = (f"🔖 {plain}\n\n" + "\n".join(f"• {a}: {b} ({c})" for a, b, c in rows) +
               f"\n\nSave this for your exam and share it with your exam group 📲\n\nExam se pehle ek baar zaroor dekh lena 📚\n\n"
               f"Follow @lateral_banker_prep for one banking concept every day 🔔\n\n{ip.TAGS['fact']} #cheatsheet")
        st["sheet_next"] = k + 1
    asyncio.run(shoot(pages, files))
    st["engage_done"] = day.isoformat()
    PLAN.write_text(json.dumps({"slot": "engage", "date": day.isoformat(), "caption": cap[:2150],
                                "files": [str(f.relative_to(ROOT)) for f in files], "state": st}, ensure_ascii=False, indent=1))
    print(cap)


if __name__ == "__main__":
    if sys.argv[1:2] != ["render"]:
        sys.exit(__doc__)
    render()
