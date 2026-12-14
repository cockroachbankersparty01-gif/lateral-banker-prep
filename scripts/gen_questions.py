"""Weekly exam-standard questions written by Google Gemini with Google Search grounding (no Claude).

Runs in GitHub Actions; needs the repository secret GEMINI_API_KEY (free tier is enough: ~8 requests a week).
Every question is checked automatically before it is added to data/questions.json; anything that fails is dropped.
"""
import datetime as dt
import difflib
import hashlib
import json
import os
import re
import sys
import time

import requests

KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
PATH = "data/questions.json"
PER_CALL = 25
CALLS = int(os.environ.get("CALLS", "8"))
MODELS = [m for m in os.environ.get("GEMINI_MODELS", "").split(",") if m]
TOPICS = [
    "RBI monetary policy tools (repo, SDF, MSF, CRR, SLR, OMO, LAF)", "SARFAESI Act 2002 and recovery of NPAs",
    "Insolvency and Bankruptcy Code 2016 for banks", "KYC, AML and PMLA norms for banks", "Priority sector lending targets and categories",
    "Basel III capital framework and CRAR", "IRAC norms: asset classification, NPA and provisioning", "Credit appraisal and project finance",
    "FEMA, forex and trade finance basics", "Digital payments: UPI, NEFT, RTGS, IMPS, NPCI", "Financial inclusion schemes (PMJDY, PMSBY, PMJJBY, APY, MUDRA)",
    "Banking Regulation Act 1949 and RBI Act 1934", "Risk management: credit, market, operational risk and ALM", "Negotiable Instruments Act and cheques",
    "Customer service, Banking Ombudsman / RBI Integrated Ombudsman Scheme", "Deposit insurance (DICGC) and deposit products",
    "Government securities, T-bills and money market", "MSME finance and CGTMSE", "Agricultural and rural finance (KCC, NABARD, RRBs)",
    "Ethics, corporate governance and fraud risk management in banks",
]
LEVELS = [("Scale I officer", ["I"]), ("Scale II–III officer", ["II", "III"]), ("Scale IV and above / promotion", ["III", "IV"])]

PROMPT = """You are a senior question-setter for Indian bank officer exams
(IBPS SO, RRB Officer Scale I-III, SBI SO/CBO, RBI Grade B Phase 1, JAIIB/CAIIB, PSB promotion exams).
Write {n} NEW multiple-choice questions on: {topic}
for level: {level}, difficulty mix 40% easy, 40% moderate, 20% hard.
Rules:
- Exam standard and wording; exactly one correct answer; 4 options, all plausible.
- Facts must be stable and verifiable from RBI, Government of India or the statute itself; no rumours,
  no facts newer than {date}. Use Google Search to confirm figures and current limits.
- Each question: a 2-3 sentence explanation citing the Act/section, RBI Master Direction or official source.
- Do not repeat or closely resemble these existing questions:
{existing}
Return JSON only, no other text:
[{{"q":"...","o":["...","...","...","..."],"a":0,"e":"...","src":"official source name or URL","lvl":"easy|moderate|hard"}}]"""

BAD_OPT = re.compile(r"all of the above|none of the above|both (a|b)|^(a|b|c|d)\)$", re.I)


def norm(s):
    return re.sub(r"[^a-z0-9 ]+", " ", str(s).lower()).strip()


def too_similar(q, stems):
    n = norm(q)
    return any(difflib.SequenceMatcher(None, n, s).ratio() > 0.82 for s in stems)


def valid(x, cutoff_year):
    if not isinstance(x, dict) or not isinstance(x.get("q"), str) or len(x["q"]) < 25:
        return "question text"
    o = x.get("o")
    if not isinstance(o, list) or len(o) != 4 or any(not isinstance(v, str) or not v.strip() for v in o):
        return "options"
    if len({norm(v) for v in o}) != 4 or any(BAD_OPT.search(v.strip()) for v in o):
        return "duplicate/forbidden option"
    if not isinstance(x.get("a"), int) or not 0 <= x["a"] < 4:
        return "answer index"
    if not isinstance(x.get("e"), str) or len(x["e"]) < 40:
        return "explanation"
    years = [int(y) for y in re.findall(r"\b(20\d\d)\b", x["q"] + " " + x["e"])]
    if years and max(years) > cutoff_year:
        return "future date"
    return ""


def call(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.7}}
    r = requests.post(url, headers={"x-goog-api-key": KEY, "Content-Type": "application/json"}, json=body, timeout=180)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: " + " ".join(r.text.split())[:900])
    j = r.json()
    cand = (j.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
    links = [c.get("web", {}).get("uri", "") for c in (cand.get("groundingMetadata") or {}).get("groundingChunks", [])]
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise RuntimeError("no JSON in reply")
    return json.loads(m.group(0)), [u for u in links if u]


def main():
    if not KEY:
        print("GEMINI_API_KEY secret is not set yet - nothing to do.")
        return
    try:
        d = json.load(open(PATH, encoding="utf-8"))
    except Exception:
        d = {"questions": []}
    qs = d.get("questions", [])
    stems = [norm(q["q"]) for q in qs]
    today = dt.date.today()
    week = today.isocalendar()[1]
    added = dropped = 0
    for k in range(CALLS):
        topic = TOPICS[(week * CALLS + k) % len(TOPICS)]
        level, scales = LEVELS[(week + k) % len(LEVELS)]
        sample = [q["q"] for q in qs if q.get("t") == topic][-40:] or [q["q"] for q in qs][-40:]
        prompt = PROMPT.format(n=PER_CALL, topic=topic, level=level, date=today.isoformat(),
                               existing="\n".join("- " + s[:160] for s in sample) or "- (none yet)")
        try:
            items, links = call(prompt)
        except Exception as e:
            print(f"[{topic}] failed: {e}")
            time.sleep(20)
            continue
        for x in items:
            why = valid(x, today.year)
            if not why and too_similar(x["q"], stems):
                why = "too similar to an existing question"
            if why:
                dropped += 1
                print(f"  drop ({why}): {str(x.get('q', ''))[:80]}")
                continue
            qid = "ai-" + hashlib.sha1(norm(x["q"]).encode()).hexdigest()[:12]
            src = x.get("src") or (links[0] if links else "")
            qs.append({"id": qid, "q": x["q"].strip(), "o": [v.strip() for v in x["o"]], "a": x["a"], "e": x["e"].strip(),
                       "src": str(src)[:200], "t": topic.split(" (")[0].split(":")[0], "s": scales,
                       "lv": {"easy": "Easy", "hard": "Hard"}.get(str(x.get("lvl", "")).lower(), "Moderate"),
                       "added": today.isoformat()})
            stems.append(norm(x["q"]))
            added += 1
        print(f"[{topic} | {level}] total now {len(qs)}")
        time.sleep(12)          # stay well inside the free-tier rate limit
    d = {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "count": len(qs), "questions": qs}
    json.dump(d, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"added {added}, dropped {dropped}, total {len(qs)}")


if __name__ == "__main__":
    sys.exit(main())
