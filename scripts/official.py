"""Checks each bank's own recruitment page for officer / specialist notices (no AI).

Runs after update_jobs.py in the daily GitHub job. For every notice link on an official page that looks like an
officer-level recruitment (same scope rules as update_jobs.py):
  * if the opening is already in data/jobs.json, the official notice link is attached to it;
  * otherwise the notice PDF/page is read for the last date to apply. A new entry is added only if that date
    is today or later, so old notices on the page are never shown as open.

Usage: python scripts/official.py data/jobs.json [--dry]
"""
import datetime as dt
import hashlib
import io
import json
import re
import sys
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, "scripts")
from update_jobs import S, TODAY, BANKS, in_scope, kw, pdate, scale_of  # noqa: E402

try:
    from pypdf import PdfReader
except ImportError:  # still useful without PDF reading: only links are matched
    PdfReader = None

# bank name -> candidate recruitment pages (first that loads is used)
PAGES = {
    "Punjab & Sind Bank": ["https://punjabandsind.bank.in/content/recuitment", "https://punjabandsind.bank.in/content/recruitment",
                           "https://punjabandsindbank.co.in/content/recuitment"],
    "State Bank of India": ["https://sbi.bank.in/web/careers/current-openings", "https://sbi.co.in/web/careers/current-openings"],
    "Bank of Baroda": ["https://www.bankofbaroda.bank.in/career/current-opportunities", "https://www.bankofbaroda.in/career/current-opportunities"],
    "Union Bank of India": ["https://www.unionbankofindia.bank.in/en/details/recruitment", "https://www.unionbankofindia.co.in/en/details/recruitment"],
    "Punjab National Bank": ["https://pnb.bank.in/Recruitments.aspx", "https://www.pnbindia.in/Recruitments.aspx"],
    "Canara Bank": ["https://canarabank.bank.in/pages/Recruitment", "https://canarabank.com/pages/Recruitment"],
    "Bank of India": ["https://bankofindia.bank.in/career", "https://bankofindia.co.in/career"],
    "Indian Bank": ["https://indianbank.bank.in/career/", "https://www.indianbank.in/career/"],
    "Central Bank of India": ["https://centralbank.bank.in/en/recruitments", "https://www.centralbankofindia.co.in/en/recruitments"],
    "Bank of Maharashtra": ["https://bankofmaharashtra.bank.in/current-openings", "https://bankofmaharashtra.in/current-openings"],
    "Indian Overseas Bank": ["https://www.iob.bank.in/Careers", "https://www.iob.in/Careers"],
    "UCO Bank": ["https://uco.bank.in/Recruitment", "https://www.ucobank.com/Recruitment"],
    "Reserve Bank of India": ["https://opportunities.rbi.org.in/Scripts/Vacancies.aspx"],
    "SIDBI": ["https://www.sidbi.in/en/careers"],
    "EXIM Bank": ["https://www.eximbankindia.in/careers"],
    "NABARD": ["https://www.nabard.org/careers-notices1.aspx?cid=693&id=26"],
    "National Housing Bank": ["https://nhb.org.in/en/careers/"],
}
SLUG = {name: slug for _, name, slug in BANKS}
NOTICE = re.compile(r"recruit|engagement|appointment|advertisement|notification|vacanc|hiring|invites? applications|lateral", re.I)
SKIP = re.compile(r"\b(?:result|interview|call letter|admit|score|shortlist|list of|selected|provisional|merit|corrigendum|"
                  r"addendum|cancel|waiting|document verification|dv|answer key|empanel|vendor|tender|rfp|eoi|syllabus|onboarding)", re.I)
LASTPHRASE = re.compile(r"last\s*date\s*(?:for|of)?\s*(?:online\s*)?(?:submission|registration|receipt|applying|apply|application)[^0-9]{0,80}"
                        r"|closure\s*of\s*registration[^0-9]{0,60}|on\s*or\s*before[^0-9]{0,20}|last\s*date[^0-9]{0,40}", re.I)
DATE = r"(\d{1,2}[./-]\d{1,2}[./-]20\d{2}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\.?,?\s+20\d{2}|[A-Za-z]{3,9}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+20\d{2})"


def fetch(url, n=2):
    for i in range(n):
        try:
            r = S.get(url, timeout=40)
            if r.status_code == 200:
                time.sleep(0.6)
                return r
            print("    ", r.status_code, url)
        except requests.RequestException as e:
            print("     error", type(e).__name__, url)
        time.sleep(2 * (i + 1))
    return None


def notice_links(page_url, html):
    soup = BeautifulSoup(html, "html.parser")
    for bad in soup.find_all(["nav", "header", "footer", "script", "style"]):
        bad.decompose()
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = urljoin(page_url, a["href"].strip())
        if not href.startswith("http") or href in seen or href.rstrip("/") == page_url.rstrip("/"):
            continue
        own = " ".join(a.get_text(" ", strip=True).split())
        box = a.find_parent(["tr", "li"])
        row = " ".join(box.get_text(" ", strip=True).split()) if box else ""
        # the row (table line / list item) only counts when it is short, i.e. one notice and not a whole menu
        text = row if 12 <= len(row) <= 350 else own
        if len(text) < 12 or SKIP.search(text) or not NOTICE.search(text) or not in_scope(text):
            continue
        seen.add(href)
        out.append((text, href))
    return out


def recent_hint(text, href):
    """True when the link or its row carries a date from the last ~90 days (PSB-style upload timestamps count)."""
    lo = TODAY - dt.timedelta(days=90)
    for m in re.finditer(r"(20\d{2})(\d{2})(\d{2})", href):
        try:
            if dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) >= lo:
                return True
        except ValueError:
            pass
    for m in re.finditer(DATE, text):
        x = pdate(m.group(1))
        if x and x >= lo:
            return True
    return bool(re.search(r"\b%d-%02d\b|/%d/" % (TODAY.year, TODAY.year % 100 + 1, TODAY.year), text + " " + href))


def text_of(url):
    r = fetch(url, 1)
    if not r:
        return ""
    ct = r.headers.get("content-type", "")
    if "pdf" in ct or url.lower().endswith(".pdf"):
        if not PdfReader:
            return ""
        try:
            rd = PdfReader(io.BytesIO(r.content))
            return " ".join((p.extract_text() or "") for p in rd.pages[:4])
        except Exception as e:  # noqa: BLE001
            print("     pdf error", e)
            return ""
    return BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)[:20000]


LABEL = re.compile(r"last\s*(?:date|day)|closing\s*date|closure\s*of|on\s*or\s*before|close[sd]?\s*on", re.I)
NOTAPPLY = re.compile(r"print|admit|call\s*letter|exam(?!ination\s*fee)|interview|refund|eligib|\bage\b|cut.?off|experience|result|hard\s*copy", re.I)


def last_date_in(text):
    """Earliest closing date for applications stated in the text; None if not stated."""
    text = " ".join(text.split())
    found = []
    for m in LABEL.finditer(text):
        win = text[m.end():m.end() + 220]
        d = re.search(DATE, win)
        if not d:
            continue
        gap = text[m.start():m.end() + d.start()]
        if NOTAPPLY.search(gap) or not re.search(r"appl|regist|submi|fee|online|receipt|resume", gap + " " + text[max(0, m.start() - 40):m.start()], re.I):
            continue
        x = pdate(d.group(1))
        # "08.08.2026 to 24.08.2026": the closing date is the second one
        r = re.match(r"\s*(?:to|till|-|–)\s*" + DATE, win[d.end():])
        if r and pdate(r.group(1)):
            x = pdate(r.group(1))
        if x:
            found.append(x)
    # "Online Registration 08.08.2026 to 24.08.2026"
    for m in re.finditer(r"(?:online\s*registration|registration\s*of\s*application|online\s*application)[^0-9]{0,40}" + DATE + r"\s*(?:to|till|-|–)\s*" + DATE, text, re.I):
        x = pdate(m.group(2))
        if x:
            found.append(x)
    found = [d for d in found if TODAY - dt.timedelta(days=200) <= d <= TODAY + dt.timedelta(days=120)]
    return min(found) if found else None


def main():
    path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "data/jobs.json"
    dry = "--dry" in sys.argv
    d = json.load(open(path, encoding="utf-8"))
    jobs = d["jobs"]
    known = {u for j in jobs for u in (j.get("link"), j.get("official"), j.get("src")) if u}
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    added = linked = pages_ok = 0
    for bank, urls in PAGES.items():
        r = None
        for u in urls:
            r = fetch(u)
            if r:
                page = u
                break
        if not r:
            print(f"{bank}: page not reachable")
            continue
        pages_ok += 1
        items = notice_links(page, r.text)
        print(f"{bank}: {page} -> {len(items)} officer-level notice links")
        reads = 0
        for text, href in items:
            if href in known:
                continue
            open_same = [j for j in jobs if j["bank"] == bank and j.get("stageType") not in ("final", "result")
                         and (not j.get("lastDate") or j["lastDate"] >= (TODAY - dt.timedelta(days=60)).isoformat())
                         and len(kw(text) & kw(j["post"])) >= 2]
            if open_same:
                j = open_same[0]
                if not j.get("official"):
                    j["official"] = href
                    if not str(j.get("link", "")).startswith(urlparse(href).scheme + "://" + urlparse(href).netloc):
                        j["link"] = href
                    print(f"   linked official notice to {j['id']}: {text[:70]}")
                    linked += 1
                known.add(href)
                continue
            last = last_date_in(text)
            if not last:
                if not recent_hint(text, href) or reads >= 8:
                    continue
                reads += 1
                body = text_of(href)
                last = last_date_in(body)
                if not last and "--dry" in sys.argv:
                    flat = " ".join(body.split())
                    for m in list(re.finditer(r"(?i)last\s*date|closure|on or before|schedule|important dates", flat))[:6]:
                        print("      ctx:", flat[max(0, m.start() - 60):m.start() + 160])
            else:
                body = ""
            print(f"   checked: {text[:90]} | last date: {last}")
            if not last or last < TODAY:
                continue
            twin = next((j for j in jobs if j["bank"] == bank and j.get("lastDate") == last.isoformat()), None)
            if twin:   # same bank, same closing date: the opening is already listed
                if not twin.get("official"):
                    twin["official"] = href
                    linked += 1
                    print(f"   linked official notice to {twin['id']} (same last date)")
                known.add(href)
                continue
            post = re.sub(r"\s+", " ", re.split(r"\s(?:last date|dated?|advt|ref)\b", text, flags=re.I)[0]).strip(" -–:|")[:140]
            jid = f"{SLUG.get(bank, 'bank')}-off-{hashlib.md5(href.encode()).hexdigest()[:7]}"
            m = re.search(r"(\d[\d,]*)\s*(?:posts?|vacanc)", text + " " + body[:3000], re.I)
            j = {"id": jid, "addedAt": now_iso, "bank": bank, "post": post, "scale": scale_of(post),
                 "notified": "", "lastDate": last.isoformat(), "dateFrom": "official", "link": href, "official": href,
                 "note": "Found on the bank's own recruitment page. Read the notice for eligibility."}
            if m:
                j["vacancies"] = m.group(1)
            jobs.append(j)
            known.add(href)
            added += 1
            print(f"   ADDED {jid}: {post[:70]} (last date {last})")
    print(f"official pages reachable: {pages_ok}/{len(PAGES)} | linked: {linked} | added: {added}")
    if not dry and (added or linked):
        d["updated"] = now_iso
        json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
