"""Full vacancy detail graphic (posts and category table, eligibility rows, pay, last date, test pattern, fees).

Rendered by insta_bold.py for kind "detail". Category-wise vacancies and the test pattern appear only when the
job card has them (read from the official notice and checked by scripts/ai_jobs.py).
"""
import re, html, datetime as dt
from pathlib import Path
import insta_post as ip
import insta_bold as ib

E = html.escape
FD = (ip.ROOT / "insta/assets/fonts").as_uri()


def cta_line():
    c = ip.cfg()
    if c["app_live"]:
        return "Full details & daily alerts: Lateral Banker Prep app (link in bio)"
    try:
        d = dt.date.fromisoformat(c.get("launch_date", ""))
        return "Daily bank job alerts · App launching " + d.strftime("%-d %b %Y")
    except ValueError:
        return "Daily bank job alerts · Follow for updates"


def inr(v):
    v=str(v);h=re.sub(r"(\d)(?=(\d\d)+$)",r"\1,",v[:-3]);return (h+"," if h else "")+v[-3:]
def pay_range(p):
    n=[int(x) for x in re.findall(r"\d{5,7}",(p or "").replace(",",""))]
    return f"₹{inr(min(n))} – ₹{inr(max(n))}" if len(n)>1 else (f"₹{inr(n[0])}" if n else "")
def fees(f):
    """Parse the fee text from the notice into (category, base fee, GST, total). Handles the usual wordings."""
    f = (f or "").replace("/-", "").strip().rstrip(".")
    parts = [x for x in re.split(r";\s*|\s+and\s+(?=no fee|nil\b)", f, flags=re.I) if x.strip()]
    if len(parts) == 1:
        parts = [x for x in re.split(r",\s*(?=[A-Za-z][A-Za-z/ &()-]{1,40}:\s*(?:Rs|₹|INR|Nil))", f) if x.strip()]
    rows = []
    for part in parts:
        amt = re.search(r"(?:Rs\.?|₹|INR)\s*([\d,]+)", part)
        nil = re.search(r"\b(nil|no fee|exempt)", part, re.I)
        if not amt and not nil:
            continue
        total = amt.group(1).replace(",", "") if amt else "0"
        br = re.search(r"(?:fee:?\s*)?(?:Rs\.?|₹)?\s*([\d,]+)\s*\+\s*(?:GST:?\s*)?(?:Rs\.?|₹)?\s*([\d,]+)", part, re.I)
        base, gst = (br.group(1).replace(",", ""), br.group(2).replace(",", "")) if br and br.group(1).replace(",", "") != total else ("", "")
        m = re.match(r"\s*([^:]{2,60}?):", part)
        cat = (m.group(1) if m and not re.search(r"(Rs|₹|\d)", m.group(1)) else None) or \
              (re.search(r"\bfor\s+(.+?)(?:\s+candidates)?\s*$", part, re.I) or [None, None])[1] or \
              (re.search(r"\(([^)]+)\)", part) or [None, None])[1]
        if cat:
            cat = re.sub(r"\s+candidates$", "", cat.strip(" ,."), flags=re.I)
            rows.append((cat[:1].upper() + cat[1:], base, gst, total))
    return rows


def detail_html(j,L,cats=None,exam=None):
    c=j["card"];cats=cats if cats is not None else c.get('cats');exam=exam if exam is not None else c.get('exam');p0=(c.get("posts") or [{}])[0]
    n=j["n"];scale=L.get("badge") or p0.get("scale","")
    head=f"Recruitment for <b>{E(n)}</b> {E(L['post'])}{'s' if n and n!='1' and not L['post'].endswith('s') else ''}{(' ('+E(scale)+')') if scale else ''}"
    total=n or "–"
    cat_h=cat_r=""
    pw=None
    if cats:
        cats=dict(cats);pw=cats.pop("PwBD",None)
        cat_h="".join(f"<th>{E(k)}</th>" for k in cats);cat_r="".join(f"<td>{E(str(v))}</td>" for v in cats.values())
    ptable=f"""<table class='t'><tr><th>Post</th><th>Scale</th><th>Type</th>{cat_h}<th>Total</th></tr>
<tr><td>{E(L['post'])}</td><td>{E(scale.replace('Scale ',''))}</td><td>{'Permanent' if c.get('type')=='regular' else 'Contract' if c.get('type') else '–'}</td>{cat_r}<td class='tot'>{E(total)}</td></tr></table>"""+(f"<div style='margin:4px 30px 0;font:600 20px Inter;color:#5b6680'>Includes {pw} posts for PwBD</div>" if pw else "")
    rows=[("🎓","Qualification",L["qual"]),("💼","Experience",L["exp"]),("🎂","Age limit",L["age"]),("💰","Pay scale",pay_range(c.get("pay"))),("✅","Selection",(c.get("selection") if len(c.get("selection",""))<=44 else L["select"])),("📍","Posting",L["posting"])]
    rows=[r for r in rows if r[2]]
    info="".join(f"<div class='row'><span class='ic'>{a}</span><span class='k'>{E(b)}</span><span class='v'>{E(v)}</span></div>" for a,b,v in rows)
    last=dt.date.fromisoformat(j["last"]).strftime("%d.%m.%Y")
    fr=fees(c.get("fee"))
    ftable=("<div class='fh'>Application fee (non-refundable)</div><table class='t f'><tr><th>Category</th><th>Total</th></tr>"+
            "".join(f"<tr><td>{E(a)}</td><td><b>{'₹'+E(t) if t!='0' else 'Nil'}</b>{('<br><small>₹'+E(b)+' + ₹'+E(g)+' GST</small>') if b and g else ''}</td></tr>" for a,b,g,t in fr)+"</table>") if fr else ""
    ex=""
    if exam:
        tests=[(t["name"],t["q"],t["min"]) if isinstance(t,dict) else t for t in exam["tests"]];tq=sum(int(b) for a,b,t in tests);tt=sum(int(t) for a,b,t in tests)
        ex=("<div class='fh'>Online test pattern</div><table class='t e'><tr><th>Test</th><th>Questions</th><th>Time</th></tr>"+"".join(f"<tr><td>{E(a)}</td><td>{b}</td><td>{(str(t)+' min') if t else '–'}</td></tr>" for a,b,t in tests)+
            f"<tr><td><b>Total · {exam['marks']} marks</b></td><td><b>{tq}</b></td><td><b>{(f"{tt//60} h {tt%60} min" if tt%60 else f"{tt//60} hours") if tt>=60 else (f"{tt} min" if tt else "–")}</b></td></tr></table>")
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>
@font-face{{font-family:Anton;src:url('{ib.FONT}')}}@font-face{{font-family:Inter;src:url('{FD}/Inter-ExtraBold.otf');font-weight:800}}@font-face{{font-family:Inter;src:url('{FD}/Inter-SemiBold.otf');font-weight:600}}@font-face{{font-family:Inter;src:url('{FD}/Inter-Regular.otf');font-weight:400}}
*{{box-sizing:border-box;margin:0}}body{{width:1080px;height:1350px;background:linear-gradient(180deg,#fff 0,#eef4ff 100%);font-family:Inter,sans-serif;color:#0b1736;position:relative;overflow:hidden}}
.top{{display:flex;align-items:center;gap:22px;padding:34px 40px 18px;border-bottom:6px solid #ffd21f}}
.logo{{width:96px;height:96px;border-radius:22px}}.bk{{flex:1}}
.bk h1{{font-family:Anton;font-size:76px;line-height:1;color:#12306b;letter-spacing:.5px}}
.bk p{{display:inline-block;margin-top:10px;background:#12306b;color:#fff;border-radius:30px;padding:8px 24px;font-weight:600;font-size:30px}}.bk p b{{color:#ffd21f;font-weight:800}}
.t{{width:calc(100% - 60px);margin:18px 30px 0;border-collapse:collapse;font-size:27px;text-align:center}}
.t th{{background:#12306b;color:#fff;font-weight:800;padding:10px 6px;border:2px solid #fff}}.t td{{background:#fff;padding:10px 6px;border:2px solid #c9d6f0;font-weight:600}}.t .tot{{font-weight:800;color:#d7261e}}
.rows{{margin:18px 30px 0}}.row{{display:flex;align-items:center;gap:16px;background:#dfe9fb;border-radius:40px;margin-bottom:8px;padding:6px 22px}}
.ic{{font-size:36px;width:48px;text-align:center}}.k{{font-weight:800;color:#12306b;width:220px;font-size:29px;border-right:3px solid #12306b}}.v{{font-weight:600;font-size:28px;flex:1;line-height:1.25}}
.ld{{display:flex;align-items:center;gap:16px;margin:4px 30px 0;padding:0 22px}}.ld .k{{border:0}}.ld b{{background:#12306b;color:#fff;font-size:46px;font-weight:800;border-radius:40px;padding:6px 34px}}
.fh{{margin:16px auto 0;width:max-content;background:#12306b;color:#fff;font-weight:800;font-size:26px;border-radius:16px 16px 0 0;padding:8px 26px}}.two{{display:flex;gap:16px;margin:4px 30px 0}}.two .t{{width:100%;margin-left:0;margin-right:0}}.c1{{flex:1.35}}.c2{{flex:1}}.t.f,.t.e{{margin-top:0;font-size:21px}}.fh{{font-size:22px !important}}.t.e td:first-child{{text-align:left}}.t.e td,.t.f td{{padding:6px}}.t.f td:first-child{{text-align:left}}
.cta{{position:absolute;left:0;right:0;bottom:0}}
.cta .y{{margin:0 auto 12px;font-size:28px !important;width:max-content;background:#ffd21f;border-radius:40px;padding:10px 36px;font-weight:800;font-size:32px}}
.cta .n{{background:#12306b;color:#fff;text-align:center;padding:16px 0;font-family:Anton;font-size:48px;letter-spacing:.5px}}.cta .n span{{color:#ffd21f}}
.src{{position:absolute;right:30px;bottom:108px;font-size:16px;color:#5b6680}}
</style></head><body>
<div class='top'><img class='logo' src='{ib.ICON}'><div class='bk'><h1>{E(j['bank'])}</h1><p>{head}</p></div></div>
{ptable}<div class='rows'>{info}</div><div class='ld'><span class='ic'>📅</span><span class='k'>Last date</span><b>{last}</b></div>
<div class='two'><div class='c1'>{ex}</div><div class='c2'>{ftable}</div></div>
<div class='cta'><div class='y'>{E(cta_line())}</div><div class='n'>Follow <span>@lateral_banker_prep</span> 🔔</div></div>
</body></html>"""
