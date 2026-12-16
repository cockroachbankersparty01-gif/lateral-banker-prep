"""Monthly banking capsule, built from RBI's own press releases (rbi.org.in) and PIB items the app collects.

Gemini (free tier, no Claude) picks the exam-relevant releases and writes a one-line headline and a 2–3 sentence
description for each, in its own words. Every number in a headline/description must appear in that release's text,
otherwise the description is dropped and only RBI's own title is kept.
Usage: python scripts/capsule.py [YYYY-MM ...]   (default: this month, plus last month during the first 3 days)
Output: data/capsules/YYYY-MM.json and data/capsules/index.json
"""
import datetime as dt
import json
import os
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODELS = [m for m in os.environ.get("GEMINI_MODELS", "gemini-flash-latest,gemini-flash-lite-latest").split(",") if m]
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36"}
DIR = "data/capsules"
PR = "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid={}"
SECTIONS = ["Monetary policy", "RBI regulation", "Forex and markets", "Payments and digital", "Committees and reports",
            "Government and schemes", "Banks and NBFCs", "Penalties", "Appointments", "Data and surveys"]
ROUTINE = re.compile(r"money market operations|auction|treasury bills|state government securities|government of india dated|"
                     r"result of|underwriting|cut-off|reserve money|weekly statistical|statement of position|lending and deposit rates|"
                     r"sovereign gold bond.*(redemption price|premature)|variable rate (reverse )?repo|vrr|liquidity|overnight|"
                     r"switch|conversion|buyback|ways and means|foreign exchange turnover|rbi bulletin|calendar|"
                     r"directions under section 35 a.*extension|extension of.*directions|sectoral deployment|"
                     r"data on|issue of|market borrowing|sdl|g-sec|t-bill|o\s?m\s?o", re.I)
MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def get(url, tries=2):
    for k in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=40)
            if r.status_code == 200:
                return r.text
        except Exception:
            pass
        time.sleep(2 + 3 * k)
    return ""


def release(prid):
    html = get(PR.format(prid))
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    text = " ".join(soup.get_text(" ").split())
    m = re.search(r"Date\s*:\s*([A-Z][a-z]{2})\s+(\d{1,2}),\s*(\d{4})", text)
    if not m:
        return None
    d = dt.date(int(m.group(3)), MON[m.group(1).lower()], int(m.group(2)))
    title = ""
    for sel in ["td.tableheader b", "td.tableheader", "b"]:
        for el in soup.select(sel):
            t = " ".join(el.get_text(" ").split())
            if len(t) > 12 and not t.startswith("Date"):
                title = t
                break
        if title:
            break
    body = text[m.end(): m.end() + 6000]
    if title and body.startswith(title):
        body = body[len(title):]
    return {"prid": prid, "d": d.isoformat(), "t": title[:300], "text": body.strip(), "u": PR.format(prid)}


def latest_prid():
    txt = get("https://rbi.org.in/pressreleases_rss.xml") or get("https://www.rbi.org.in/pressreleases_rss.xml")
    ids = [int(x) for x in re.findall(r"prid=(\d+)", txt)]
    if ids:
        return max(ids)
    try:   # fall back to the newest RBI link the app already collected
        n = json.load(open("data/news.json", encoding="utf-8"))
        n = n.get("items", n) if isinstance(n, dict) else n
        return max(int(x) for i in n for x in re.findall(r"prid=(\d+)", i.get("u", "")))
    except Exception:
        return 0


def collect(month, cache):
    """Walk RBI release numbers downwards from the newest until we pass the start of `month`."""
    y, m = map(int, month.split("-"))
    start = dt.date(y, m, 1)
    end = (start.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    top = latest_prid()
    if not top:
        raise RuntimeError("could not find the latest RBI release number")
    out, misses, p = [], 0, top + 3
    while p > 0:
        r = cache.get(str(p))
        if r is None:
            r = release(p) or {}
            cache[str(p)] = r
            time.sleep(0.25)
        p -= 1
        if not r:
            misses += 1
            if misses > 40:
                break
            continue
        misses = 0
        d = dt.date.fromisoformat(r["d"])
        if d >= end:
            continue
        if d < start:
            # releases are mostly in order; stop after a run of older ones
            if d < start - dt.timedelta(days=4):
                break
            continue
        out.append(r)
    return out


def ask(prompt):
    last = ""
    for model in MODELS:
        for attempt in range(2):
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": KEY, "Content-Type": "application/json"},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}, timeout=240)
            if r.status_code == 200:
                c = (r.json().get("candidates") or [{}])[0]
                return "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []))
            last = f"{model} HTTP {r.status_code}: " + " ".join(r.text.split())[:200]
            if r.status_code in (429, 500, 503) and attempt == 0:
                time.sleep(35)
                continue
            break
    raise RuntimeError(last)


PROMPT = """You prepare a monthly current-affairs capsule for Indian bank officer and promotion exams.
For each RBI release below decide if a banking exam could ask about it (policy, regulation, directions, new schemes,
committees, reports with headline numbers, penalties, licence cancellations, banks added to or removed from the Second Schedule,\nappointments, MPC decisions). Keep every monetary penalty. Routine market operations and working papers are not relevant.
For relevant ones write, in your OWN words, using ONLY facts in that release:
- "h": headline, max 18 words, the key fact
- "desc": 2-3 short sentences: what changed, for whom, key numbers/dates, why it matters
- "sec": one of {sections}
For penalties, h = "<entity>, <place>: ₹<amount> penalty" and desc = the reason in one sentence.
Return JSON only: [{{"i":<index>,"keep":true|false,"sec":"","h":"","desc":""}}]
RELEASES:
{block}"""


def nums_ok(s, src):
    srcn = set(re.findall(r"\d+(?:\.\d+)?", src.replace(",", "")))
    return all(n in srcn for n in re.findall(r"\d+(?:\.\d+)?", s.replace(",", "")) if len(n) >= 2 or "." in n)


def write_items(rels):
    items = []
    for k in range(0, len(rels), 12):
        batch = rels[k:k + 12]
        block = "\n\n".join(f"[{i}] {r['d']} | {r['t']}\n{r['text'][:2200]}" for i, r in enumerate(batch))
        res = None
        for attempt in range(3):            # a slow or busy model: wait and try again before giving up
            try:
                res = json.loads(re.search(r"\[.*\]", ask(PROMPT.format(sections=", ".join(SECTIONS), block=block)), re.S).group(0))
                break
            except Exception as e:
                print(f"  batch try {attempt + 1} failed:", str(e)[:160], flush=True)
                time.sleep(60)
        if res is None:
            res = [{"i": i, "keep": True, "sec": "RBI regulation", "h": "", "desc": ""} for i in range(len(batch))]
        for x in res:
            try:
                r = batch[int(x["i"])]
            except Exception:
                continue
            if not x.get("keep"):
                continue
            h, desc = str(x.get("h") or "").strip(), str(x.get("desc") or "").strip()
            src = r["t"] + " " + r["text"]
            checked = bool(h and desc and nums_ok(h + " " + desc, src))
            if not checked:
                h, desc = r["t"], ""
            sec = x.get("sec") if x.get("sec") in SECTIONS else "RBI regulation"
            items.append({"d": r["d"], "sec": sec, "h": h[:220], "desc": desc[:600], "u": r["u"], "src": "RBI", "checked": checked})
        print(f"  wrote {len(items)} so far", flush=True)
        time.sleep(13)
    return items


def build(month, cache):
    rels = collect(month, cache)
    keep = [r for r in rels if r["t"] and not ROUTINE.search(r["t"])]
    print(f"{month}: {len(rels)} RBI releases, {len(keep)} after removing routine ones", flush=True)
    items = write_items(sorted(keep, key=lambda r: r["d"]))
    y, m = map(int, month.split("-"))
    title = dt.date(y, m, 1).strftime("%B %Y")
    today = dt.date.today()
    final = today >= (dt.date(y, m, 28) + dt.timedelta(days=4)).replace(day=1)
    secs = [{"h": s, "items": [i for i in items if i["sec"] == s]} for s in SECTIONS]
    cap = {"m": month, "title": title, "final": final, "upto": max([i["d"] for i in items], default=""),
           "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "count": len(items), "sections": [s for s in secs if s["items"]]}
    os.makedirs(DIR, exist_ok=True)
    json.dump(cap, open(f"{DIR}/{month}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return cap


def main():
    if not KEY:
        print("GEMINI_API_KEY not set - skipping capsules.")
        return
    today = dt.date.today()
    months = sys.argv[1:] or ([(today.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")] if today.day <= 3 else []) + [today.strftime("%Y-%m")]
    try:
        cache = json.load(open(f"{DIR}/.rbi_cache.json", encoding="utf-8"))
    except Exception:
        cache = {}
    for mo in months:
        build(mo, cache)
    os.makedirs(DIR, exist_ok=True)
    json.dump({k: v for k, v in cache.items() if v and v.get("d", "") >= (today - dt.timedelta(days=200)).isoformat()} | {k: v for k, v in cache.items() if not v},
              open(f"{DIR}/.rbi_cache.json", "w", encoding="utf-8"), ensure_ascii=False)
    idx = []
    for f in sorted(os.listdir(DIR)):
        if re.fullmatch(r"\d{4}-\d{2}\.json", f):
            c = json.load(open(f"{DIR}/{f}", encoding="utf-8"))
            idx.append({"m": c["m"], "title": c["title"], "final": c["final"], "upto": c["upto"], "count": c["count"]})
    json.dump({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "capsules": idx[::-1]},
              open(f"{DIR}/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("capsules:", [(i["m"], i["count"]) for i in idx])


if __name__ == "__main__":
    sys.exit(main())
