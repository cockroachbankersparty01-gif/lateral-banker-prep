#!/usr/bin/env python3
"""Keeps data/rbi.json up to date with RBI's current policy rates and the latest MPC decision.

Runs in GitHub Actions with the news job (no AI involved):
1. reads the "Current Rates" box on RBI's home page (repo, SDF, MSF, Bank Rate, CRR, SLR);
2. looks in RBI's press-release feed for the latest "Resolution of the Monetary Policy Committee"
   and reads the decision (repo, SDF, MSF, stance, meeting dates) from that press release;
3. merges with the previous file, so a failed fetch never wipes good data, and records rate changes.
"""
import html, json, os, re, sys, time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from news import fetch, items, IST  # same fetch helper and RSS parser as the news job

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "rbi.json")
HOME = ["https://www.rbi.org.in/home.aspx", "https://rbi.org.in/home.aspx", "https://www.rbi.org.in/"]
FEED = "https://rbi.org.in/pressreleases_rss.xml"
NUM = r"(\d{1,2}(?:\.\d{1,2})?)"


def text_of(raw):
    t = raw.decode("utf-8", "ignore")
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).replace("\xa0", " ")


def home_rates():
    labels = {
        "repo": r"Policy Repo Rate",
        "sdf": r"Standing Deposit Facility(?: \(SDF\))? Rate",
        "msf": r"Marginal Standing Facility(?: \(MSF\))? Rate",
        "bank": r"Bank Rate",
        "crr": r"\bCRR\b",
        "slr": r"\bSLR\b",
    }
    for url in HOME:
        try:
            t = text_of(fetch(url))
        except Exception as e:
            print("home page failed:", url, e, file=sys.stderr)
            continue
        found = {}
        for k, lab in labels.items():
            m = re.search(lab + r"\s*[:\-]?\s*" + NUM + r"\s*%", t, re.I)
            if m:
                found[k] = float(m.group(1))
        if "repo" in found:
            print("home page rates:", found, file=sys.stderr)
            return found
        print("home page had no rates box:", url, file=sys.stderr)
    return {}


def to_rate(m):
    return float(m.group(1)) if m else None


def latest_mpc():
    try:
        feed = items(fetch(FEED))
    except Exception as e:
        print("press release feed failed:", e, file=sys.stderr)
        return None
    for it in feed:
        if not re.search(r"resolution of the monetary policy committee|monetary policy statement", it["t"], re.I):
            continue
        url = it["u"].replace("http:", "https:", 1)
        mpc = {"title": it["t"], "url": url, "date": datetime.fromtimestamp(it["d"] / 1000, IST).strftime("%Y-%m-%d") if it["d"] else ""}
        try:
            t = text_of(fetch(url))
        except Exception as e:
            print("resolution page failed:", e, file=sys.stderr)
            return mpc
        mpc["repo"] = to_rate(re.search(r"policy repo rate[^.]{0,160}?(?:to|at)\s+" + NUM + r"\s*per ?cent", t, re.I))
        mpc["sdf"] = to_rate(re.search(r"standing deposit facility \(SDF\) rate[^.]{0,80}?" + NUM + r"\s*per ?cent", t, re.I))
        mpc["msf"] = to_rate(re.search(r"marginal standing facility \(MSF\) rate[^.]{0,80}?" + NUM + r"\s*per ?cent", t, re.I))
        ch = re.search(r"(reduce|cut|raise|increase|hike|keep)\w*[^.]{0,60}?policy repo rate[^.]{0,40}?(?:by\s+(\d{2,3})\s*(?:basis points|bps))?", t, re.I)
        if ch:
            verb = ch.group(1).lower()
            mpc["action"] = "unchanged" if verb == "keep" else ("cut" if verb in ("reduce", "cut") else "hike")
            if ch.group(2):
                mpc["bps"] = int(ch.group(2))
        st = re.search(r"(?:continue with|retain|change[d]? (?:its|the)? ?stance to|stance (?:from \w+ )?to)\s+(?:the|its)?\s*['‘\"]?([a-z ]{4,30}?)['’\"]?\s+stance", t, re.I)
        if st:
            mpc["stance"] = st.group(1).strip().capitalize()
        mt = re.search(r"(\d+(?:st|nd|rd|th))\s+meeting", t, re.I)
        if mt:
            mpc["meeting"] = mt.group(1)
        print("latest MPC:", mpc, file=sys.stderr)
        return mpc
    print("no MPC resolution in the feed right now", file=sys.stderr)
    return None


def main():
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        old = {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    today = datetime.now(IST).strftime("%Y-%m-%d")
    rates = dict(old.get("rates", {}))
    hist = list(old.get("history", []))
    mpc = dict(old.get("mpc", {}))

    got = home_rates()
    new_mpc = latest_mpc()
    if new_mpc and new_mpc.get("url") != mpc.get("url"):
        mpc = {k: v for k, v in new_mpc.items() if v not in (None, "")}
    elif new_mpc:
        mpc.update({k: v for k, v in new_mpc.items() if v not in (None, "")})
    # the MPC decision fills any rate the home page did not give
    for k in ("repo", "sdf", "msf"):
        if k not in got and mpc.get(k) and mpc.get("date", "") >= old.get("rates_asof", ""):
            got[k] = mpc[k]
    if "msf" in got and "bank" not in got:
        got["bank"] = got["msf"]

    changed = False
    if got:
        if got.get("repo") and got["repo"] != rates.get("repo"):
            hist.insert(0, {"date": mpc.get("date") or today, "repo": got["repo"],
                            "change_bps": round((got["repo"] - rates["repo"]) * 100) if rates.get("repo") else None})
            changed = True
        rates.update(got)
        data_asof = today
    else:
        data_asof = old.get("rates_asof", "")

    data = {
        "updated": now,
        "checked": now,
        "rates": rates,
        "rates_asof": data_asof,
        "rates_source": "RBI website (Current Rates) and the latest MPC resolution",
        "mpc": mpc,
        "history": hist[:20],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print(f"rates: {rates} (as of {data_asof}); repo changed: {changed}")


if __name__ == "__main__":
    main()
