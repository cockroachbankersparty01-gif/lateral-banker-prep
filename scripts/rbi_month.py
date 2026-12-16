"""List RBI press releases for a given month from RBI's own archive (rbi.org.in). Used to build monthly capsules."""
import re
import sys

import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36"}
PAGES = ["https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx", "https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx"]


def month_list(year, month):
    s = requests.Session()
    s.headers.update(UA)
    last = None
    for page in PAGES:
        try:
            r = s.get(page, timeout=40)
            soup = BeautifulSoup(r.text, "html.parser")
            form = {i.get("name"): i.get("value", "") for i in soup.select("input[type=hidden]") if i.get("name")}
            form.update({"hdnYear": str(year), "hdnMonth": str(month), "UsrFontCntr$txtSearch": "", "UsrFontCntr$btn": ""})
            r2 = s.post(page, data=form, timeout=60)
            out = parse(r2.text, page)
            if out:
                return out
            last = f"no rows (status {r2.status_code}, {len(r2.text)} bytes)"
        except Exception as e:
            last = str(e)
    raise RuntimeError(last)


def parse(html, base):
    soup = BeautifulSoup(html, "html.parser")
    out, day = [], ""
    for tr in soup.select("table tr"):
        h = tr.find(class_=re.compile("tableheader", re.I))
        if h and re.search(r"\d{4}", h.get_text()):
            day = " ".join(h.get_text().split())
            continue
        a = tr.find("a", href=re.compile(r"prid=\d+", re.I))
        if a:
            href = a["href"]
            if not href.startswith("http"):
                href = "https://www.rbi.org.in/Scripts/" + href.lstrip("/")
            out.append({"day": day, "t": " ".join(a.get_text().split()), "u": href})
    return out


if __name__ == "__main__":
    y, m = int(sys.argv[1]), int(sys.argv[2])
    rows = month_list(y, m)
    print(len(rows), "releases")
    for r in rows[:8]:
        print(r)
