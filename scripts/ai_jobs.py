"""Once a day: Google Gemini (free tier) reads each new or changed official notice and fills a full job card.

No Claude involved. Needs the GEMINI_API_KEY repository secret. Output: data/jobs_ai.json, keyed by job id.
Every date and number Gemini gives must appear in the notice text itself; anything that doesn't is dropped and the
card is marked "check notice". The app always keeps showing the rule-based fields from data/jobs.json as the base.
"""
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
import time

import requests

KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODELS = [m for m in os.environ.get("GEMINI_MODELS", "gemini-flash-latest,gemini-flash-lite-latest").split(",") if m]
JOBS, OUT = "data/jobs.json", "data/jobs_ai.json"
MAX_PER_RUN = int(os.environ.get("MAX_JOBS", "15"))
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36"}
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}

PROMPT = """You extract facts from an Indian bank recruitment notice. Use ONLY the notice text below; never guess.
If something is not stated, leave it out (use null or omit the key). Dates as YYYY-MM-DD. Keep each value short.
"cats": category-wise vacancies added up across all posts, only if the notice gives a reservation table (PwBD is horizontal, inside the others).
"exam": the online/written test pattern (each test's name, number of questions, minutes, and the total marks), only if the notice states it.
Return JSON only:
{{"dept":"department / wing, e.g. Wealth Management","advt":"advertisement number",
 "summary":"one line, e.g. 837 posts · Scale II-V · Graduate + experience · apply by 07 Dec",
 "dates":{{"notified":"","start":"","last":"","fee_last":"","exam":"","interview":""}},
 "posts":[{{"name":"","scale":"","n":0}}],
 "education":"","experience":"","age":"","relaxation":"","posting":"","fee":"","pay":"","selection":"","type":"regular or contract (years)",
 "cats":{{"SC":0,"ST":0,"OBC":0,"EWS":0,"UR":0,"PwBD":0}},
 "exam":{{"marks":0,"tests":[{{"name":"","q":0,"min":0}}]}},
 "apply":"how to apply and documents, max 2 sentences"}}
Bank: {bank}
Post(s) as listed: {post}
NOTICE TEXT:
{text}"""


def fetch_text(url):
    r = requests.get(url, headers=UA, timeout=40)
    r.raise_for_status()
    ct = r.headers.get("content-type", "").lower()
    if "pdf" in ct or url.lower().split("?")[0].endswith(".pdf") or r.content[:4] == b"%PDF":
        from pypdf import PdfReader
        rd = PdfReader(io.BytesIO(r.content))
        return "\n".join((p.extract_text() or "") for p in rd.pages[:25])
    from bs4 import BeautifulSoup
    s = BeautifulSoup(r.text, "html.parser")
    for t in s(["script", "style", "nav", "footer", "header"]):
        t.decompose()
    return s.get_text("\n")


def dates_in(text):
    """Every calendar date written in the notice, in any common Indian format, as YYYY-MM-DD."""
    out = set()
    t = text.lower().replace(",", " ")
    for d, m, y in re.findall(r"\b(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4}|\d{2})\b", t):
        y = int(y) + (2000 if len(y) == 2 else 0)
        try:
            out.add(dt.date(y, int(m), int(d)).isoformat())
        except ValueError:
            pass
    for d, m, y in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s.-]*([a-z]{3})[a-z]*[\s.-]*(\d{4})\b", t):
        if m in MONTHS:
            try:
                out.add(dt.date(int(y), MONTHS[m], int(d)).isoformat())
            except ValueError:
                pass
    for m, d, y in re.findall(r"\b([a-z]{3})[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\s+(\d{4})\b", t):
        if m in MONTHS:
            try:
                out.add(dt.date(int(y), MONTHS[m], int(d)).isoformat())
            except ValueError:
                pass
    return out


def nums_in(text):
    return set(re.findall(r"\d+", text.replace(",", "")))


def numbers_ok(value, nums):
    """All numbers of 2+ digits in a value must appear in the notice (dates and ranges included)."""
    return all(n in nums for n in re.findall(r"\d{2,}", str(value).replace(",", "")))


def ask(prompt):
    last = ""
    for model in MODELS:
        for attempt in range(2):
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": KEY, "Content-Type": "application/json"},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}, timeout=150)
            if r.status_code == 200:
                c = (r.json().get("candidates") or [{}])[0]
                return "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []))
            last = f"{model} HTTP {r.status_code}: " + " ".join(r.text.split())[:200]
            if r.status_code in (429, 500, 503) and attempt == 0:
                time.sleep(30)
                continue
            break
    raise RuntimeError(last)


def clean(ai, text, job):
    ds, nums, checks = dates_in(text), nums_in(text), {}
    card = {}
    dates = {k: v for k, v in (ai.get("dates") or {}).items() if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)}
    bad = [k for k, v in dates.items() if v not in ds]
    for k in bad:
        dates.pop(k)
    if job.get("lastDate") and dates.get("last") and dates["last"] != job["lastDate"]:
        bad.append("last≠list")             # keep the rule-based date as the one shown
        dates.pop("last")
    checks["dates"] = not bad and bool(dates)
    if dates:
        card["dates"] = dates
    posts = []
    for p in ai.get("posts") or []:
        if isinstance(p, dict) and str(p.get("name", "")).strip():
            n = p.get("n")
            n = int(n) if isinstance(n, (int, float)) or (isinstance(n, str) and n.isdigit()) else None
            if n is not None and str(n) not in nums:
                n = None
            posts.append({"name": str(p["name"]).strip()[:80], "scale": str(p.get("scale") or "")[:20], "n": n})
    total = sum(p["n"] for p in posts if p["n"]) if posts and all(p["n"] for p in posts) else None
    want = re.sub(r"\D", "", str(job.get("vacancies") or ""))
    checks["total"] = bool(total) and (str(total) == want if want else str(total) in nums)
    if posts:
        card["posts"] = posts[:30]
    cats = ai.get("cats") if isinstance(ai.get("cats"), dict) else {}
    cats = {k: int(v) for k, v in cats.items() if k in ("SC", "ST", "OBC", "EWS", "UR", "PwBD")
            and isinstance(v, (int, float)) and v > 0 and str(int(v)) in nums}
    vert = sum(cats.get(k, 0) for k in ("SC", "ST", "OBC", "EWS", "UR"))
    if cats and total and vert == total:            # category split must add up to the total posts
        card["cats"] = cats
    ex = ai.get("exam") if isinstance(ai.get("exam"), dict) else {}
    tests = [{"name": str(t.get("name", "")).strip()[:40], "q": int(t["q"]), "min": int(t.get("min") or 0)}
             for t in (ex.get("tests") or []) if isinstance(t, dict) and str(t.get("name", "")).strip()
             and isinstance(t.get("q"), (int, float)) and str(int(t["q"])) in nums
             and (not t.get("min") or str(int(t["min"])) in nums)]
    mk = ex.get("marks")
    if len(tests) >= 2 and isinstance(mk, (int, float)) and str(int(mk)) in nums:
        card["exam"] = {"marks": int(mk), "tests": tests}
    dropped = []
    for k in ["dept", "advt", "summary", "education", "experience", "age", "relaxation", "posting", "fee", "pay", "selection", "type", "apply"]:
        v = ai.get(k)
        if not isinstance(v, str) or not v.strip() or v.strip().lower() in ("null", "none", "not stated", "n/a"):
            continue
        v = " ".join(v.split())
        if len(v) > 420:                   # cut at a sentence or word end, never mid-word
            cut = v[:420]
            v = (cut[:cut.rfind(". ") + 1] if cut.rfind(". ") > 200 else cut[:cut.rfind(" ")].rstrip(",;") + "…")
        if k == "summary":            # summary may restate dates as '07 Dec': check numbers loosely against dates+numbers
            if not all(n in nums or any(n in d for d in ds) for n in re.findall(r"\d{2,}", v.replace(",", ""))):
                dropped.append(k)
                continue
        elif not numbers_ok(v, nums):
            dropped.append(k)
            continue
        card[k] = v
    checks["dropped"] = dropped + bad
    card["checks"] = checks
    return card


def main():
    if not KEY:
        print("GEMINI_API_KEY not set - skipping AI job cards.")
        return
    jobs = json.load(open(JOBS, encoding="utf-8"))
    jobs = jobs.get("jobs", jobs) if isinstance(jobs, dict) else jobs
    try:
        store = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        store = {}
    cards = store.get("cards", {})
    today = dt.date.today().isoformat()
    ids = {j["id"] for j in jobs}
    cards = {k: v for k, v in cards.items() if k in ids}          # forget jobs that left the list
    todo = []
    for j in jobs:
        if not j.get("link") or j.get("live"):
            continue
        h = hashlib.sha1(f"{j['link']}|{j.get('lastDate', '')}|{j.get('post', '')}|v2".encode()).hexdigest()[:12]
        if cards.get(j["id"], {}).get("hash") == h:
            continue
        if cards.get(j["id"], {}).get("fail_hash") == h and cards[j["id"]].get("tries", 0) >= 3:
            continue
        open_ = not j.get("lastDate") or j["lastDate"] >= today
        todo.append((0 if open_ else 1, j.get("addedAt", ""), j, h))
    todo.sort(key=lambda x: (x[0], [-ord(c) for c in x[1]]))
    first = [i for i in os.environ.get("FIRST_IDS", "").split(",") if i]
    todo.sort(key=lambda x: x[2]["id"] not in first)            # stable: requested ids first
    done = 0
    for _, _, j, h in todo[:MAX_PER_RUN]:
        try:
            text = fetch_text(j["link"])
            text = re.sub(r"\n\s*\n+", "\n", text)
            if len(text) < 300:
                raise RuntimeError("notice text too short (scanned PDF or blocked page)")
            raw = ask(PROMPT.format(bank=j.get("bank", ""), post=j.get("post", ""), text=text[:60000]))
            m = re.search(r"\{.*\}", raw, re.S)
            card = clean(json.loads(m.group(0)), text, j)
            card.update({"hash": h, "at": today, "src": j["link"]})
            cards[j["id"]] = card
            done += 1
            print(f"ok   {j['id']}: {card.get('summary', '')[:90]} | checks {card['checks']}", flush=True)
        except Exception as e:
            prev = cards.get(j["id"], {})
            tries = prev.get("tries", 0) + 1 if prev.get("fail_hash") == h else 1
            keep = {k: v for k, v in prev.items() if prev.get("hash")}  # keep an older good card if there is one
            keep.update({"fail_hash": h, "tries": tries})
            cards[j["id"]] = keep
            print(f"skip {j['id']}: {str(e)[:160]}", flush=True)
        time.sleep(13)
    json.dump({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "cards": cards},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"AI cards updated: {done}; total cards {sum(1 for c in cards.values() if c.get('hash'))}")


if __name__ == "__main__":
    sys.exit(main())
