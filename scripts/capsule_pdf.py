"""Build capsule PDFs (A5) from data/capsules/*.json with headless Chrome.

  python scripts/capsule_pdf.py            # auto: every completed month + subject capsules that changed
  python scripts/capsule_pdf.py 2026-11 topic-kyc   # force these

Output: data/capsules/pdf/<id>.pdf and data/capsules/pdf/index.json (what was built from which data).
A month gets its PDF once the capsule is marked final (month complete)."""
import json, os, sys, subprocess, tempfile, html, shutil, datetime
from urllib.parse import urlparse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from capsule_figs import FIGS
CAP = os.path.join(ROOT, "data", "capsules"); OUT = os.path.join(CAP, "pdf")
FONT = "file://" + os.path.join(ROOT, "insta", "assets", "fonts")
CSS = """@font-face{font-family:I;src:url('%(f)s/Inter-Regular.otf');font-weight:400}@font-face{font-family:I;src:url('%(f)s/Inter-SemiBold.otf');font-weight:600}@font-face{font-family:I;src:url('%(f)s/Inter-ExtraBold.otf');font-weight:800}
@page{size:A5;margin:14mm 12mm 14mm}body{font-family:I,'Noto Color Emoji';color:#1b2333;font-size:10pt;line-height:1.5;margin:0}
.cov{background:#0f1729;color:#fff;margin:0 0 8mm;padding:9mm 8mm 7mm;border-radius:10px}.cov small{color:#f2a33a;font-weight:800;letter-spacing:.12em;font-size:8pt}.cov h1{font-size:24pt;margin:6px 0 4px;font-weight:800}.cov p{color:#c9d2e3;margin:0;font-size:9.5pt}
h2{font-size:12.5pt;color:#1f3b73;border-bottom:2px solid #f2a33a;padding-bottom:3px;margin:16px 0 6px;font-weight:800;break-after:avoid}h2 span{color:#8a93a6;font-size:9pt;font-weight:600}
.it{display:flex;gap:10px;padding:7px 0;border-bottom:1px solid #e3e8f0;break-inside:avoid}.d{flex:0 0 58px;color:#8a93a6;font-size:8.5pt;padding-top:2px}
h3{font-size:10.5pt;margin:0 0 3px;font-weight:600}p{margin:0}a{font-size:8pt;color:#1f3b73}.src{font-size:8pt;color:#8a93a6}.ft{margin-top:14px;font-size:8pt;color:#8a93a6}
figure{margin:8px 0 10px;padding:8px;background:#f8fafd;border:1px solid #e3e8f0;border-radius:10px;break-inside:avoid}figcaption{font-size:8pt;color:#5b6478;text-align:center;margin-top:2px}svg text{font-family:I,'Noto Color Emoji'}"""
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
def fdate(d):
    try: y, m, dd = d.split("-"); return f"{int(dd)} {MON[int(m)-1]} {y}"
    except Exception: return "Key idea" if not d else d
def render(c):
    e = html.escape; topic = c.get("kind") == "topic"; figs = FIGS.get(c["m"], {})
    out = [f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS % {'f': FONT}}</style></head><body>"]
    sub = f"{c['count']} exam-ready points · updated {fdate(c.get('upto',''))}" if topic else f"{c['count']} exam-ready points · {('complete month' if c.get('final') else 'up to ' + fdate(c.get('upto','')))}"
    if c.get("verified"): sub += f" · checked {fdate(c['verified'])}"
    out.append(f"<div class='cov'><small>LATERAL BANKER PREP · {'SUBJECT' if topic else 'MONTHLY'} CAPSULE</small><h1>{e(c['title'])}</h1><p>{sub}</p></div>")
    for s in c["sections"]:
        out.append(f"<h2>{e(s['h'])} <span>{len(s['items'])}</span></h2>")
        for x in s["items"]:
            link = ""
            if x.get("u"):
                link = f" <a href='{e(x['u'])}'>{e(urlparse(x['u']).netloc.replace('www.',''))}</a>"
            src = f"<div class='src'>Source: {e(x.get('src') or '')}{link}</div>" if (x.get("src") or link) else ""
            out.append(f"<div class='it'><div class='d'>{fdate(x.get('d',''))}</div><div><h3>{e(x['h'])}</h3><p>{e(x.get('desc',''))}</p>{src}</div></div>")
            for k, f in figs.items():
                if f and x["h"].startswith(k): out.append(f)
    out.append("<div class='ft'>Prepared by our small team from RBI, NPCI and Government of India sources. Items marked 'as reported' come from news reports – check the official circular before relying on a detail. Lateral Banker Prep.</div></body></html>")
    return "".join(out)
def chrome():
    for b in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(b): return b
    raise SystemExit("Chrome not found")
def build(c):
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        h = os.path.join(t, "c.html"); open(h, "w").write(render(c))
        pdf = os.path.join(OUT, c["m"] + ".pdf")
        subprocess.run([chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files",
                        "--no-pdf-header-footer", f"--print-to-pdf={pdf}", "file://" + h], check=True, capture_output=True, timeout=180)
    return pdf
def stamp(c): return {"title": c["title"], "kind": c.get("kind", "month"), "upto": c.get("upto"), "count": c["count"], "updated": c.get("updated"), "verified": c.get("verified")}
def main(args):
    idxp = os.path.join(OUT, "index.json")
    idx = json.load(open(idxp)) if os.path.exists(idxp) else {"pdfs": {}}
    want = []
    if args: want = args
    else:
        for e in json.load(open(os.path.join(CAP, "index.json")))["capsules"]:
            if e.get("final"): want.append(e["m"])
        tp = os.path.join(CAP, "topics.json")
        if os.path.exists(tp): want += [e["m"] for e in json.load(open(tp))["topics"]]
    built = 0
    for m in want:
        c = json.load(open(os.path.join(CAP, m + ".json")))
        if not args and c.get("kind") != "topic" and not c.get("final"): continue   # a month gets its PDF once complete
        st = stamp(c)
        if not args and idx["pdfs"].get(m, {}).get("data") == st and os.path.exists(os.path.join(OUT, m + ".pdf")): continue
        p = build(c); built += 1
        idx["pdfs"][m] = {"data": st, "file": "pdf/" + m + ".pdf", "bytes": os.path.getsize(p), "built": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}
        print("built", p, os.path.getsize(p))
    if built:
        idx["updated"] = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        json.dump(idx, open(idxp, "w"), ensure_ascii=False, indent=1)
    print("PDFs built:", built)
if __name__ == "__main__": main(sys.argv[1:])
