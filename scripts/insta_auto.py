"""Decide which Instagram slot is due now. Runs every 30 minutes, so a missed or late GitHub schedule is caught up.

Prints the slot name (or "none"). Each slot posts at most once a day, is tried at most twice, waits until its start time,
gives up after its end time, and keeps at least 25 minutes between two posts. The try count is saved in insta/state.json.
Times are IST. Sunday uses the second set of times. On Wednesday and Saturday the 8 PM slot is a cast Reel
(scripts/insta_cast.py) while episodes remain; the engage post is the fallback if it fails twice.
"""
import datetime as dt, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta_post as ip  # noqa: E402

#            slot        Mon-Sat start/end      Sunday start/end     log names that count as "posted"
SLOTS = [("jobs",      "07:15", "11:30",      None, None,          {"jobs"}),
         ("weekly",    None, None,            "10:30", "14:00",    {"weekly"}),
         ("quiz",      "13:15", "17:30",      "13:30", "17:30",    {"quiz"}),
         ("story",     "13:35", "18:30",      "13:50", "18:30",    {"story"}),
         ("detail",    "15:30", "18:00",      "15:30", "18:00",    {"detail"}),
         ("lastdate",  "18:30", "21:00",      "17:30", "21:00",    {"lesson"}),
         ("cast",      "20:00", "22:30",      None, None,          {"cast"}),
         ("engage",    "20:00", "22:30",      "20:00", "22:30",    {"engage"}),
         ("answer",    "21:30", "23:59",      "21:00", "23:59",    {"countdown", "answer", "fact"})]


def cast_left(st):
    try:
        return st.get("cast_next", 0) < len(json.loads((ip.ROOT / "insta/cast/episodes.json").read_text()))
    except (OSError, ValueError):
        return False


def main():
    now = dt.datetime.now(ip.IST)
    day, hm = now.date().isoformat(), now.strftime("%H:%M")
    sun = now.weekday() == 6
    st = ip.load(ip.STATE, {})
    auto = st.get("auto") if (st.get("auto") or {}).get("date") == day else {"date": day, "tries": {}}
    log = [l for l in st.get("log", []) if l.get("at", "")[:10] == day]
    posted = {l["slot"] for l in log}
    last = max((dt.datetime.fromisoformat(l["at"]) for l in log), default=None)
    if last and (now - last).total_seconds() < 25 * 60:
        print("none"); return
    # queued ready-made posts (insta/manual/queue.json, each with an "at" time in IST) go first once due
    try:
        q = json.loads((ip.ROOT / "insta/manual/queue.json").read_text())
    except (OSError, ValueError):
        q = []
    due = [x for x in q if x.get("at") and dt.datetime.fromisoformat(x["at"]) <= now]
    if due and auto["tries"].get("q:" + due[0]["at"], 0) < 2:
        if "--peek" not in sys.argv:
            k = "q:" + due[0]["at"]
            auto["tries"][k] = auto["tries"].get(k, 0) + 1
            st["auto"] = auto
            ip.STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
        print("manual"); return
    for slot, a, b, sa, sb, names in SLOTS:
        start, end = (sa, sb) if sun else (a, b)
        if not start or not (start <= hm <= end):
            continue
        if posted & names or auto["tries"].get(slot, 0) >= 2:
            continue
        if slot == "story" and "quiz" not in posted:
            continue
        cast_day = now.weekday() in (2, 5) and cast_left(st)
        if slot == "cast" and not cast_day:
            continue
        if slot == "engage" and ("cast" in posted or (cast_day and auto["tries"].get("cast", 0) < 2)):
            continue
        if "--peek" not in sys.argv:
            auto["tries"][slot] = auto["tries"].get(slot, 0) + 1
            st["auto"] = auto
            ip.STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
        print(slot); return
    print("none")


if __name__ == "__main__":
    main()
