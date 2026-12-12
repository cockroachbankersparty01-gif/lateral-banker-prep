"""Daily update of data/jobs.json for the Lateral Banker Prep app (runs on GitHub Actions, no AI).

Scope: officer-level / specialist / lateral posts at public sector banks, IBPS (CRP SPL, RRB Scale II/III),
RBI, SIDBI, EXIM Bank, NABARD, SEBI, PFRDA, IRDAI and National Housing Bank.
Source: FreeJobAlert listing pages; each article's Important Links give the official notice and apply links.
Entries are never deleted while recent; finished ones drop off after 6 months.
"""
import datetime as dt
import json
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

DATA = sys.argv[1] if len(sys.argv) > 1 else "data/jobs.json"
FJA = "https://www.freejobalert.com/"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
TODAY = dt.datetime.now(IST).date()
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36 LBP-updater"

# board text pattern -> (display name, id prefix)
BANKS = [
    (r"\bsbi\b|state bank of india", "State Bank of India", "sbi"),
    (r"\bbob\b|bank of baroda", "Bank of Baroda", "bob"),
    (r"union bank", "Union Bank of India", "ubi"),
    (r"\bpnb\b|punjab national bank", "Punjab National Bank", "pnb"),
    (r"canara bank", "Canara Bank", "canara"),
    (r"\bboi\b|bank of india", "Bank of India", "boi"),
    (r"indian bank", "Indian Bank", "indianbank"),
    (r"central bank of india", "Central Bank of India", "cbi"),
    (r"punjab ?(?:&|and)? ?sind|\bpsb\b(?! ?(?:bank )?(?:clerk|po)\b)", "Punjab & Sind Bank", "psb"),
    (r"bank of maharashtra", "Bank of Maharashtra", "bom"),
    (r"\biob\b|indian overseas bank", "Indian Overseas Bank", "iob"),
    (r"\buco\b", "UCO Bank", "uco"),
    (r"\bibps\b", "IBPS", "ibps"),
    (r"\brbi\b|reserve bank", "Reserve Bank of India", "rbi"),
    (r"\bsidbi\b", "SIDBI", "sidbi"),
    (r"\bexim\b", "EXIM Bank", "exim"),
    (r"\bnabard\b", "NABARD", "nabard"),
    (r"\bsebi\b", "SEBI", "sebi"),
    (r"\bpfrda\b", "PFRDA", "pfrda"),
    (r"\birdai\b", "IRDAI", "irdai"),
    (r"\bnhb\b|national housing bank", "National Housing Bank", "nhb"),
]
OFFICER = re.compile(r"officer|manager|specialist|\bso\b|\bsco\b|grade ?[ab]\b|scale ?(?:ii|iii|2|3)\b|"
                     r"executive|head|consultant|expert|lateral|\blbo\b|\bcbo\b|chief|analyst|scientist|"
                     r"management trainee|\bgm\b|\bdgm\b|\bagm\b|vice president|\bvp\b", re.I)
HARD_EXCLUDE = re.compile(r"clerk|junior associate|office assistant|apprentice|attendant|development assistant|"
                          r"sub.?staff|peon|driver|guard|probationary officer|\bpo\b|officer scale ?(?:i|1)\b(?!i)|"
                          r"multi.?purpose|retired|pharmacist|doctor|counsellor|medical officer", re.I)
SOFT_EXCLUDE = re.compile(r"\bassistants?\b(?! (?:manager|general|vice|director))", re.I)
GENERIC = {"officer", "officers", "specialist", "manager", "managers", "cadre", "regular", "posts", "post", "various",
           "result", "admit", "card", "exam", "the", "and", "for", "bank", "india", "recruitment", "online", "phase",
           "final", "interview", "score", "marks", "call", "letter", "2026", "2027", "advt"}


def in_scope(text):
    if HARD_EXCLUDE.search(text) or not OFFICER.search(text):
        return False
    return not SOFT_EXCLUDE.search(text) or re.search(r"manager", text, re.I)
SOCIAL = re.compile(r"whatsapp|t\.me|telegram|play\.google|freejobalert\.com|facebook|instagram|youtube|twitter|x\.com")


def get(url):
    for n in range(3):
        try:
            r = S.get(url, timeout=40)
            if r.status_code == 200:
                time.sleep(0.8)
                return BeautifulSoup(r.text, "html.parser")
            print("  ", r.status_code, url)
        except requests.RequestException as e:
            print("  error", e, url)
        time.sleep(3 * (n + 1))
    return None


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def pdate(s):
    """Parses 25-11-2026, 25/11/2026, 25.11.2026, 2026-11-25, 25 November 2026, 25th Nov 2026, November 25, 2026."""
    s = (s or "").strip()
    m = re.search(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b", s)
    if m:
        try:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    m = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(20\d{2})\b", s) or \
        re.search(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b", s)
    if m:
        a, b, y = m.groups()
        day, mon = (a, b) if a.isdigit() else (b, a)
        mo = MONTHS.get(mon[:3].lower())
        if mo:
            try:
                return dt.date(int(y), mo, int(day))
            except ValueError:
                return None
    return None


LASTROW = re.compile(r"last\s*date|closing\s*date|end\s*date|closes|extended", re.I)
GOODROW = re.compile(r"apply|application|registration|online|submission|fee", re.I)
BADROW = re.compile(r"print|admit|call letter|exam|interview|result|edit|correction|age|eligibility|cut.?off|hard ?copy|start|open", re.I)


def article_last_date(soup):
    """Reads the closing date for applications from the article's Important Dates table (not the listing column,
    which sometimes shows the print-application or addendum date). Returns (date, extended?)."""
    best, ext = None, False
    for t in soup.find_all("table"):
        for tr in t.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            if len(cells) < 2:
                continue
            label, value = cells[0], " ".join(cells[1:])
            if not LASTROW.search(label) or (BADROW.search(label) and not GOODROW.search(label)) or re.search(r"print", label, re.I):
                continue
            d = pdate(value)
            if not d:
                continue
            score = 2 if GOODROW.search(label) else 1
            if re.search(r"extend", label + " " + value, re.I):
                ext, score = True, score + 2
            if best is None or score > best[0] or (score == best[0] and d < best[1]):   # same kind of row: earliest wins
                best = (score, d)
    text = soup.get_text(" ", strip=True)[:6000]
    m = re.search(r"(?:has (?:now )?been|now|is) extended (?:to|till|up ?to|until)\s+([^.;]{6,30})", text, re.I)
    if m and pdate(m.group(1)):
        d = pdate(m.group(1))
        if best is None or d > best[1]:
            best, ext = (9, d), True
    return (best[1] if best else None), ext


def kw(t):
    return set(re.findall(r"[a-z0-9]{3,}", t.lower())) - GENERIC


def rows(soup, need):
    for t in soup.find_all("table"):
        trs = t.find_all("tr")
        if not trs:
            continue
        hdr = [c.get_text(" ", strip=True) for c in trs[0].find_all(["th", "td"])]
        if need not in " ".join(hdr):
            continue
        for tr in trs[1:]:
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            a = next((x["href"] for x in tr.find_all("a", href=True) if "/articles/" in x["href"]), None)
            if a:
                yield dict(zip(hdr, cells)), a


def bank_of(text):
    for pat, name, slug in BANKS:
        if re.search(pat, text, re.I):
            return name, slug
    return None, None


def links(url, soup=None):
    soup = soup or get(url)
    if not soup:
        return None, None
    found = []
    for h in soup.find_all(["h2", "h3"]):
        if "important links" in h.get_text(" ", strip=True).lower():
            t = h.find_next("table")
            if t:
                found = [(a.get_text(" ", strip=True), a["href"]) for a in t.find_all("a", href=True)]
            break
    found = [(t, h) for t, h in found if h.startswith("http") and (not SOCIAL.search(h) or "img2.freejobalert" in h)]
    notice = next((h for t, h in found if re.search(r"notification|notice|advertisement|advt|result|admit|pdf", t, re.I)
                   or h.lower().endswith(".pdf")), None)
    other = next((h for t, h in found if h != notice and re.search(r"apply|official|website|login|portal", t, re.I)), None)
    return notice, other or next((h for t, h in found if h != notice), None)


def scale_of(title):
    t = title.lower()
    for pat, s in [(r"grade ?a\b.*grade ?b|grade ?a ?(?:&|and) ?b", "Grade A / B"), (r"grade ?b", "Grade B"),
                   (r"grade ?a", "Grade A"), (r"scale ?(?:ii|2).*(?:iii|3)", "Scale II / III"),
                   (r"scale ?(?:iii|3)", "Scale III"), (r"scale ?(?:ii|2)", "Scale II"),
                   (r"management trainee", "MT"), (r"contract|consultant", "Contract"),
                   (r"specialist|\bso\b|\bsco\b", "Specialist"), (r"local bank officer|\blbo\b", "JMGS-I")]:
        if re.search(pat, t):
            return s
    return "Officer"


def main():
    d = json.load(open(DATA, encoding="utf-8"))
    jobs = d["jobs"]
    by_id = {j["id"]: j for j in jobs}
    have_art = {j.get("src") for j in jobs} - {None}
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    added = staged = 0

    # 1) new notifications
    seen = set()
    for path in ["bank-jobs/", "latest-notifications/", "government-jobs/"]:
        soup = get(FJA + path)
        if not soup:
            continue
        for c, art in rows(soup, "Last Date"):
            if art in seen or art in have_art:
                continue
            seen.add(art)
            board = c.get("Recruitment Board", "")
            title = c.get("Exam / Post Name", "")
            bank, slug = bank_of(board) if bank_of(board)[0] else bank_of(title)
            if not bank:
                continue
            if not in_scope(title):
                continue
            last, posted = pdate(c.get("Last Date")), pdate(c.get("Post Date"))
            if not last or last < TODAY - dt.timedelta(days=30):
                continue
            asoup = get(art)
            if asoup:
                real, ext = article_last_date(asoup)
                if real:
                    if real != last:
                        print(f"  date fix: {title[:60]} listing {last} -> notice {real}")
                    last = real
            else:
                ext = False
            if last < TODAY:
                continue
            m = re.search(r"(\d[\d,]*)\s*Posts?", title, re.I)
            post = re.sub(r"\s*[–-]\s*\d[\d,]*\s*Posts?\s*$", "", title).strip()
            jid = f"{slug}-{re.search(r'(\d+)$', art.rstrip('/')).group(1)}"
            if jid in by_id or any(j["bank"] == bank and j.get("lastDate") == last.isoformat() for j in jobs):
                continue
            # same recruitment already listed (seed or earlier article)? update it instead of adding a duplicate
            twin = next((j for j in jobs if j["bank"] == bank and j.get("stageType") != "final"
                         and len(kw(post) & kw(j["post"])) >= 2
                         and abs((dt.date.fromisoformat((j.get("notified") or j.get("addedAt", "")[:10] or TODAY.isoformat())) - (posted or TODAY)).days) <= 75), None)
            if twin:
                if twin.get("lastDate") != last.isoformat():
                    twin["lastDate"] = last.isoformat()
                    if ext:
                        twin["note"] = "Last date extended. " + twin.get("note", "")
                twin.setdefault("src", art)
                continue
            notice, site = links(art, asoup)
            j = {"id": jid, "addedAt": now_iso, "bank": bank, "post": post, "scale": scale_of(post),
                 "notified": posted.isoformat() if posted else "", "lastDate": last.isoformat(),
                 "dateFrom": "notice" if asoup else "listing",
                 "link": notice or site or art, "src": art,
                 "note": ("Official notification linked above." + (f" Apply / details: {site}" if site and notice else ""))
                 if notice else "Details from a job-news listing; confirm on the official site."}
            if m:
                j["vacancies"] = m.group(1)
            if ext:
                j["note"] = "Last date extended. " + j["note"]
            jobs.append(j)
            by_id[jid] = j
            added += 1
    print("new notifications:", added)

    # 1b) re-read the notice page of entries that are open or closed in the last 5 days (catches extensions)
    fixed = 0
    for j in jobs:
        src = j.get("src") or ""
        ld = pdate(j.get("lastDate"))
        if "freejobalert.com/articles/" not in src or not ld or ld < TODAY - dt.timedelta(days=5):
            continue
        asoup = get(src)
        if not asoup:
            continue
        real, ext = article_last_date(asoup)
        # an already verified date only moves when the notice clearly says it was extended
        if real and real != ld and (ext or j.get("dateFrom") != "notice"):
            print(f"  corrected {j['id']}: {ld} -> {real}{' (extended)' if ext else ''}")
            j["lastDate"] = real.isoformat()
            j["dateFrom"] = "notice"
            if ext and "extended" not in j.get("note", "").lower():
                j["note"] = "Last date extended. " + j.get("note", "")
            fixed += 1
    print("dates corrected:", fixed)

    # 1c) drop exact duplicates of one recruitment (keep the entry with the official notice link)
    keep = []
    for j in sorted(jobs, key=lambda x: (0 if x.get("src") else 1, x.get("addedAt", ""))):
        dup = next((k for k in keep if k["bank"] == j["bank"] and len(kw(j["post"]) & kw(k["post"])) >= 3
                    and not j.get("stage") and not k.get("stage")), None)
        if dup:
            if (j.get("lastDate") or "") > (dup.get("lastDate") or "") and not dup.get("src"):
                dup["lastDate"] = j["lastDate"]
            print("  merged duplicate:", j["id"], "into", dup["id"])
            continue
        keep.append(j)
    jobs[:] = keep

    # 2) progress: admit cards and results for banks already in the list
    for path, need, kind in [("admit-card/", "Post/Exam Name", "admit"), ("exam-results/", "Post/Exam Name", "result")]:
        soup = get(FJA + path)
        if not soup:
            continue
        for c, art in rows(soup, need):
            posted = pdate(c.get("Post Date"))
            if not posted or (TODAY - posted).days > 4:
                continue
            board = c.get("Recruitment Board", "")
            exam = c.get("Post/Exam Name", "")
            bank, _ = bank_of(board) if bank_of(board)[0] else bank_of(exam)
            if not bank or not in_scope(exam):
                continue
            words = kw(exam)
            cands = [j for j in jobs if j["bank"] == bank and j.get("stageType") != "final"]
            best = max(cands, key=lambda j: len(words & kw(j["post"] + " " + j.get("scale", ""))), default=None)
            if not best or len(words & kw(best["post"] + " " + best.get("scale", ""))) < 2:
                continue
            if best.get("resultDate", "") >= posted.isoformat() and best.get("_last") == art:
                continue
            url, _ = links(art)
            ds = posted.strftime("%d.%m.%Y")
            if kind == "admit":
                best["stage"], best["stageType"] = f"Admit card out ({ds}) – {exam}", "in-process"
            else:
                final = re.search(r"final|selection|merit", exam, re.I)
                best["stage"] = f"{'Final result' if final else 'Result'} out ({ds}) – {exam}"
                best["stageType"] = "final" if final else "result"
            best["resultDate"] = posted.isoformat()
            best["resultLink"] = url or art
            best["_last"] = art
            staged += 1
    print("progress updates:", staged)

    # 3) keep the last ~6 months
    cutoff = (TODAY - dt.timedelta(days=180)).isoformat()
    def recent(j):
        latest = max(j.get("resultDate") or "", j.get("lastDate") or "", j.get("notified") or "", j.get("addedAt", "")[:10])
        return latest >= cutoff
    d["jobs"] = sorted([j for j in jobs if recent(j)], key=lambda j: j["id"])
    d["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print("total:", len(d["jobs"]))


if __name__ == "__main__":
    main()
