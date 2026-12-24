"""Gemini fact-check and quality check for capsules (monthly and subject), run before PDFs are built.

For every capsule item that has not been checked yet, Gemini (with Google Search grounding, plus the RBI
release text when the item links to one) checks the headline and description:
  ok   - facts are correct and the text is clear exam material: kept as is
  fix  - small factual or clarity problem: Gemini's corrected wording is used, if it passes our checks
  drop - wrong, unverifiable, duplicate or not useful for banking exams: removed
Verdicts are remembered in data/capsules/verify.json (keyed by a hash of the original text), so they are
re-applied after capsule.py rebuilds a month, and each item costs Gemini only once.

  python scripts/capsule_verify.py              # every capsule in index.json + topics.json
  python scripts/capsule_verify.py topic-kyc    # just these
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODELS = [m for m in os.environ.get("GEMINI_VERIFY_MODELS", "gemini-3.5-flash,gemini-flash-latest,gemini-flash-lite-latest").split(",") if m]
DIR = "data/capsules"
VF = f"{DIR}/verify.json"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36"}
BATCH = 6
MAX_CALLS = int(os.environ.get("VERIFY_MAX_CALLS", "90"))   # free-tier friendly; the rest is checked on the next run

PROMPT = """You are the fact-checker and editor for a study app for Indian bank officer, lateral-entry and promotion exams.
Today is {today}. Check each item below. Use Google Search and, when given, the SOURCE TEXT of the official release.
For each item decide:
- "ok": every fact (numbers, dates, names, limits, who issued it) is correct and the text is clear, neutral exam material.
- "fix": mostly right but a fact is wrong or outdated, a key condition is missing, or the wording is unclear. Give corrected
  "h" (max 18 words) and "desc" (2-4 short sentences, own words, no marketing language). Keep the same topic.
- "drop": the main claim is false, cannot be verified from official or reliable news sources, duplicates another item,
  or is not useful for banking exams.
If SOURCE TEXT is given it is the official release and is authoritative: never contradict it, and do not
"fix" an item to numbers that are not in it. Status words matter: say "proposed", "draft" or "deferred" if something is not in force. Do not invent numbers.
Return JSON only, no markdown: [{{"i":<index>,"verdict":"ok|fix|drop","h":"","desc":"","issue":"<short reason if fix/drop>"}}]
ITEMS:
{block}"""


def key(x):
    return hashlib.sha1((x.get("h", "") + "\n" + x.get("desc", "")).encode()).hexdigest()[:16]


def source_text(u):
    if not u or "rbi.org.in" not in u:
        return ""
    try:
        r = requests.get(u, headers=UA, timeout=40)
        if r.status_code != 200:
            return ""
        t = " ".join(BeautifulSoup(r.text, "html.parser").get_text(" ").split())
        i = t.find("Date :")
        return t[i if i > 0 else 0:][:2500]
    except Exception:
        return ""


calls = 0
used_model = ""


SEARCH_OK = [True]
DEAD = set()


def ask(prompt):
    """Google Search grounding while the free grounding quota lasts; then check against the official source text."""
    global calls, used_model
    errs = []
    modes = ([{"google_search": {}}] if SEARCH_OK[0] else None, None) if SEARCH_OK[0] else (None,)
    for tools in modes:
        for model in MODELS:
            if model in DEAD:
                continue
            for attempt in range(3):
                calls += 1
                body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0}}
                if tools: body["tools"] = tools
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": KEY, "Content-Type": "application/json"}, json=body, timeout=300)
                if r.status_code == 200:
                    c = (r.json().get("candidates") or [{}])[0]
                    used_model = model + ("+search" if tools else "")
                    return "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []))
                errs.append(f"{model}{'+search' if tools else ''} HTTP {r.status_code}: " + " ".join(r.text.split())[:120])
                print("  ", errs[-1])
                if r.status_code in (400, 404):
                    if not tools: DEAD.add(model)
                    break
                if r.status_code == 429 and tools:
                    SEARCH_OK[0] = False      # grounding quota used up for today
                    break
                if attempt < 2:
                    time.sleep(65 if r.status_code == 429 else 25)   # per-minute limits on the free tier
                    continue
                break
            if tools and not SEARCH_OK[0]:
                break
    raise RuntimeError(errs[-1] if errs else "no model")


def parse(txt):
    txt = txt.strip()
    m = re.search(r"\[.*\]", txt, re.S)
    return json.loads(m.group(0)) if m else []


def nums(t):
    return set(re.findall(r"\d+(?:\.\d+)?", t.replace(",", "")))


def safe_fix(x, r, src, searched):
    """A correction may not bring in numbers that neither the official source nor the original text has
    (unless Gemini checked it with Google Search and there is no official source to hold it to)."""
    new = {n for n in nums(r.get("h", "") + " " + r.get("desc", "")) if len(n) >= 2 or "." in n}
    if src:
        return new <= nums(src)
    return searched or new <= nums(x.get("h", "") + " " + x.get("desc", ""))


def good_text(h, d):
    return 15 <= len(h) <= 170 and 60 <= len(d) <= 900 and not re.search(r"(?i)as an ai|i cannot|\[|\]|http", h + d)


def check(items, today):
    block = []
    for i, x in enumerate(items):
        src = source_text(x.get("u", ""))
        x["_src"] = src
        block.append(f"[{i}] date {x.get('d') or 'n/a'} | source {x.get('src', '')} {x.get('u', '')}\nH: {x['h']}\nDESC: {x.get('desc', '')}"
                     + (f"\nSOURCE TEXT: {src}" if src else ""))
    return parse(ask(PROMPT.format(today=today, block="\n\n".join(block))))


def main(args):
    if not KEY:
        print("GEMINI_API_KEY not set - skipping verification.")
        return
    today = dt.date.today().isoformat()
    vf = json.load(open(VF, encoding="utf-8")) if os.path.exists(VF) else {}
    ids = args or [e["m"] for e in json.load(open(f"{DIR}/index.json"))["capsules"]] + \
        ([e["m"] for e in json.load(open(f"{DIR}/topics.json"))["topics"]] if os.path.exists(f"{DIR}/topics.json") else [])
    report = []
    for cid in ids:
        p = f"{DIR}/{cid}.json"
        c = json.load(open(p, encoding="utf-8"))
        todo = [x for s in c["sections"] for x in s["items"] if key(x) not in vf]
        for k in range(0, len(todo), BATCH):
            if calls >= MAX_CALLS:
                print("call budget reached - rest next run")
                break
            batch = todo[k:k + BATCH]
            try:
                res = check(batch, today)
            except Exception as e:
                for x in batch:
                    x.pop("_src", None)
                print(cid, "verify failed:", e)
                break
            for r in res:
                try:
                    x = batch[int(r["i"])]
                except Exception:
                    continue
                v = r.get("verdict")
                src = x.pop("_src", "")
                searched = used_model.endswith("+search")
                if v == "fix" and not (good_text(r.get("h", ""), r.get("desc", "")) and safe_fix(x, r, src, searched)):
                    v = "flag"          # correction unusable or unsupported: keep original, report it for our team
                if v == "drop" and (src or not searched):
                    v = "flag"          # never drop an item built from an official release, or without a search check
                if v not in ("ok", "fix", "drop", "flag"):
                    continue
                vf[key(x)] = {"v": v, "h": r.get("h", ""), "desc": r.get("desc", ""), "issue": r.get("issue", ""),
                              "on": today, "by": used_model, "cap": cid}
            for x in batch:
                x.pop("_src", None)
            time.sleep(12)
        # apply remembered verdicts
        n0 = c["count"]
        stats = {"ok": 0, "fix": 0, "drop": 0, "flag": 0, "unchecked": 0}
        for s in c["sections"]:
            keep = []
            for x in s["items"]:
                r = vf.get(key(x))
                if not r:
                    stats["unchecked"] += 1
                    keep.append(x)
                    continue
                stats[r["v"]] += 1
                if r["v"] == "drop":
                    report.append({"cap": cid, "v": "drop", "h": x["h"], "issue": r["issue"]})
                    continue
                if r["v"] == "fix":
                    report.append({"cap": cid, "v": "fix", "h": x["h"], "new": r["h"], "issue": r["issue"]})
                    x = dict(x, h=r["h"], desc=r["desc"])
                    vf[key(x)] = {"v": "ok", "on": r["on"], "by": r["by"], "cap": cid, "h": "", "desc": "", "issue": "corrected"}
                if r["v"] == "flag":
                    report.append({"cap": cid, "v": "flag", "h": x["h"], "issue": r["issue"]})
                x["verified"] = r["on"]
                keep.append(x)
            s["items"] = keep
        c["sections"] = [s for s in c["sections"] if s["items"]]
        c["count"] = sum(len(s["items"]) for s in c["sections"])
        if not stats["unchecked"]:
            c["verified"] = today if c.get("verified") is None or c["count"] != n0 or stats["fix"] else c["verified"]
        json.dump(c, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print(cid, stats, "count", n0, "->", c["count"])
    json.dump(vf, open(VF, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    # keep the index files' counts in step
    for f, lk in (("index.json", "capsules"), ("topics.json", "topics")):
        fp = f"{DIR}/{f}"
        if not os.path.exists(fp):
            continue
        ix = json.load(open(fp, encoding="utf-8"))
        for e in ix[lk]:
            try:
                e["count"] = json.load(open(f"{DIR}/{e['m']}.json", encoding="utf-8"))["count"]
            except Exception:
                pass
        json.dump(ix, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump({"run": today, "calls": calls, "changes": report}, open(f"{DIR}/verify-report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Gemini calls:", calls, "| changes:", len(report))
    for r in report:
        print(" ", r)


if __name__ == "__main__":
    main(sys.argv[1:])
