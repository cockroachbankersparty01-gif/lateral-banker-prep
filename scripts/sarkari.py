"""Uses sarkariresult.com.cm as a lead source, then verifies every item on the official site before using it (no AI).

* New openings: the post page's links are read; only links on an official domain (the bank / IBPS / regulator) count.
  The official notice (and any official date-extension notice) is downloaded and its own last date is used.
  Nothing is added unless an official document states a last date that is today or later.
* Admit cards / interview letters / results: they only update the stage of an opening already in data/jobs.json,
  and only when the post page links to an official page that loads.

Usage: python scripts/sarkari.py data/jobs.json [--dry]
"""
import datetime as dt
import json
import re
import sys
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

sys.path.insert(0, "scripts")
from update_jobs import TODAY, bank_of, in_scope, kw, pdate, scale_of  # noqa: E402
from official import fetch, last_date_in, text_of  # noqa: E402

SITE = "https://sarkariresult.com.cm/"
LISTS = {"home": [""], "job": ["latest-jobs/"], "admit": ["admit-card/"], "result": ["result/"]}
OFFICIAL = [
    "sbi.bank.in", "sbi.co.in", "bankofbaroda.bank.in", "bankofbaroda.in", "unionbankofindia.bank.in", "unionbankofindia.co.in",
    "pnb.bank.in", "pnbindia.in", "canarabank.bank.in", "canarabank.com", "bankofindia.bank.in", "bankofindia.co.in",
    "indianbank.bank.in", "indianbank.in", "centralbank.bank.in", "centralbankofindia.co.in", "punjabandsind.bank.in",
    "punjabandsindbank.co.in", "bankofmaharashtra.bank.in", "bankofmaharashtra.in", "iob.bank.in", "iob.in", "uco.bank.in",
    "ucobank.com", "ibps.in", "rbi.org.in", "sidbi.in", "eximbankindia.in", "nabard.org", "sebi.gov.in", "pfrda.org.in",
    "irdai.gov.in", "nhb.org.in", "nhb.gov.in",
]
APPLY_ONLY = re.compile(r"ibpsreg\.|/apply|registration", re.I)


def official(u):
    h = urlparse(u).netloc.lower().split(":")[0]
    return any(h == d or h.endswith("." + d) for d in OFFICIAL)


def listing(kind):
    out = []
    for p in LISTS[kind]:
        r = fetch(SITE + p)
        if not r:
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = urljoin(SITE, a["href"])
            t = " ".join(a.get_text(" ", strip=True).split())
            if urlparse(href).netloc != urlparse(SITE).netloc or len(t) < 10 or href.rstrip("/") + "/" == SITE:
                continue
            if re.search(r"/(category|tag|page|latest-jobs|result|admit-card|answer-key|syllabus|admission)/?$", href):
                continue
            if (href, t) not in out:
                out.append((href, t))
        if out:
            break
    return out


def post_page(url):
    r = fetch(url)
    if not r:
        return None, [], ""
    soup = BeautifulSoup(r.text, "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"])
        row = a.find_parent("tr")
        label = " ".join((row.get_text(" ", strip=True) if row else a.get_text(" ", strip=True)).split())
        if href.startswith("http") and official(href):
            links.append((label, href))
    text = " ".join(soup.get_text(" ", strip=True).split())
    return soup, links, text


def main():
    path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "data/jobs.json"
    dry = "--dry" in sys.argv
    d = json.load(open(path, encoding="utf-8"))
    jobs = d["jobs"]
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    added = staged = 0

    def twin_of(bank, title, last=None):
        cands = [j for j in jobs if j["bank"] == bank and j.get("stageType") != "final"]
        if last:
            same = [j for j in cands if j.get("lastDate") == last.isoformat()]
            if same:
                return same[0]
        cands = [(len(kw(title) & kw(j["post"])), j) for j in cands]
        cands = [c for c in cands if c[0] >= 2]
        return max(cands, key=lambda c: c[0])[1] if cands else None

    # 1) new openings
    allitems = []
    for k in LISTS:
        allitems += [x for x in listing(k) if x not in allitems]
    if "--dry" in sys.argv:
        for h, t in allitems:
            if bank_of(t)[0]:
                print("   lead:", t[:90], "|", urlparse(h).path)
    items = {h: t for h, t in allitems if not re.search(r"result|admit|answer|interview|syllabus|score|call letter", t, re.I)}
    print("job leads:", len(items))
    for href, title in items.items():
        bank, slug = bank_of(title)
        if not bank or not in_scope(title) or re.search(r"result|admit|answer|interview|syllabus", title, re.I):
            continue
        if any(j.get("lead") == href for j in jobs):
            continue
        _, links, text = post_page(href)
        docs = [(l, u) for l, u in links if not APPLY_ONLY.search(u) and re.search(r"notif|notice|advert|extend|addend|corrig|\.pdf", l + " " + u, re.I)]
        dates = []
        for l, u in docs[:4]:
            body = text_of(u)
            x = last_date_in(body)
            if x:
                dates.append((x, bool(re.search(r"extend|addend|corrig", l + " " + u, re.I))))
        if not dates:
            print(f"  not verified (no date in official notice): {title[:70]}")
            continue
        ext = [x for x, e in dates if e]
        last = max(ext) if ext else min(x for x, _ in dates)
        print(f"  verified: {title[:70]} | official last date {last}{' (extended)' if ext else ''}")
        if last < TODAY:
            continue
        tw = twin_of(bank, title, last)
        if tw:
            tw["lead"] = href
            if not tw.get("official"):
                tw["official"] = docs[0][1]
            if tw.get("lastDate") != last.isoformat() and ext:
                print(f"   {tw['id']}: last date {tw.get('lastDate')} -> {last} (official extension notice)")
                tw["lastDate"] = last.isoformat()
                if "extended" not in tw.get("note", "").lower():
                    tw["note"] = "Last date extended. " + tw.get("note", "")
            continue
        notice = docs[0][1]
        site = next((u for l, u in links if re.search(r"official website", l, re.I)), "")
        post = re.sub(r"\s*(online form|apply online|notification|recruitment)\b.*$", "", title, flags=re.I).strip() or title
        m = re.search(r"(?:total\s*(?:post|vacanc)\w*\s*:?\s*)(\d[\d,]*)", text, re.I)
        j = {"id": f"{slug}-sr-{re.sub(r'[^a-z0-9]+', '-', urlparse(href).path.lower()).strip('-')[:40]}", "addedAt": now_iso,
             "bank": bank, "post": post, "scale": scale_of(post), "notified": "", "lastDate": last.isoformat(),
             "dateFrom": "official", "link": notice, "official": notice, "lead": href,
             "note": "Verified against the official notice." + (f" Official site: {site}" if site else "")}
        if m:
            j["vacancies"] = m.group(1)
        if ext:
            j["note"] = "Last date extended. " + j["note"]
        jobs.append(j)
        added += 1
        print(f"   ADDED {j['id']}")

    # 2) admit cards / interview letters / results -> stage of an existing opening
    def tags(t):
        t = t.lower()
        g = {k for k, p in [("so", r"\bso\b|specialist|\bsco\b|\bspl\b"), ("lbo", r"\blbo\b|local bank officer"),
                            ("ga", r"grade.?a\b|assistant manager"), ("gb", r"grade.?b\b"), ("rrb", r"\brrb|regional rural"),
                            ("cbo", r"\bcbo\b|circle based"), ("mt", r"management trainee")] if re.search(p, t)}
        r = set(re.findall(r"\b(xi{0,3}v?|xv|xvi|xvii|xviii|xix|xx)\b", t)) - {"x", ""}
        return g, r

    for kind in ("admit", "result"):
        pat = r"admit|interview|call letter" if kind == "admit" else r"result|score|marks|merit"
        items = [(h, t) for h, t in allitems if re.search(pat, t, re.I)]
        print(f"{kind} leads:", len(items))
        for href, title in items:
            bank, _ = bank_of(title)
            if not bank or not in_scope(title):
                continue
            g, r = tags(title)
            if not g:
                continue
            cands = []
            for j in jobs:
                if j["bank"] != bank or j.get("stageType") == "final" or (j.get("lastDate") and j["lastDate"] >= TODAY.isoformat()):
                    continue
                jg, jr = tags(j["post"] + " " + j.get("scale", ""))
                if not (g & jg) or (r and jr and not (r & jr)):
                    continue
                cands.append(j)
            if len(cands) != 1:   # none, or ambiguous: leave it
                continue
            tw = cands[0]
            m = re.search(r"((?:stage-?\s*[iv12]+|phase-?\s*[iv12]+|pre|prelims?|mains|final|interview)\s+)?(result|admit card|interview letter|call letter|score card)", title, re.I)
            what = (m.group(0) if m else ("result" if kind == "result" else "admit card")).strip()
            word = re.sub(r"(?i)\s*(letter|card)$", "", what.split()[-1]).lower()
            if tw.get("stageLead") == href or re.search(re.escape(what), tw.get("stage", ""), re.I) or \
               (re.search(word + r"\w*\s+(?:out|declared|released|published)", tw.get("stage", ""), re.I) and not re.search(r"mains|final|interview", what, re.I)):
                continue
            _, links, _ = post_page(href)
            want = r"admit|call letter|interview|download" if kind == "admit" else r"result|score|marks|merit|selected|list"
            ok = next((u for l, u in links if re.search(want, l, re.I) and not re.search(r"official website", l, re.I)), None)
            if not ok or not fetch(ok, 1):
                print(f"  not verified (no working official link): {title[:70]}")
                continue
            final = kind == "result" and re.search(r"final|merit|selection", title, re.I)
            tw["stage"] = f"{what[0].upper() + what[1:]} out – see the official site"
            tw["stageType"] = "final" if final else "in-process"
            tw["resultDate"] = TODAY.isoformat()
            tw["resultLink"] = ok
            tw["stageLead"] = href
            staged += 1
            print(f"   stage {tw['id']}: {tw['stage']} (verified on {urlparse(ok).netloc}) <- {title[:60]}")

    print(f"sarkariresult leads: added {added}, stages updated {staged}")
    if not dry and (added or staged):
        d["updated"] = now_iso
        json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
