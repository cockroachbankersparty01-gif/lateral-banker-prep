"""Reply to new comments on recent posts (runs every 2 hours, 8 AM to 11 PM IST).

Quiz Reels: a comment that is just A, B, C or D gets "Correct!" or "Good try, watch till the end".
Questions get a friendly promise; everything else gets a short thank-you. Never replies twice to the same comment,
never replies to our own comments, at most 25 replies a run. Needs the instagram_manage_comments permission on
IG_TOKEN; without it, the run prints a note and does nothing.
"""
import json, random, re, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta_post as ip  # noqa: E402

API, STATE = ip.API, ip.STATE


def get(path, **q):
    q["access_token"] = ip.os.environ["IG_TOKEN"]
    with urllib.request.urlopen(f"{API}/{path}?{urllib.parse.urlencode(q)}", timeout=60) as r:
        return json.loads(r.read())


def post(path, **q):
    q["access_token"] = ip.os.environ["IG_TOKEN"]
    req = urllib.request.Request(f"{API}/{path}", data=urllib.parse.urlencode(q).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


THANKS = ["Thanks {u}! 🙌 Follow for daily bank jobs and RBI updates.", "Glad you liked it, {u}! 🔔 New post every day.",
          "Thank you {u}! 📚 Save it for your exam.", "🙏 Thanks {u}! Share it with a banker friend who needs this."]
QUESTION = ["Good question, {u}! 👍 We'll cover it in an upcoming post. Follow so you don't miss it 🔔",
            "Thanks for asking, {u}! We'll answer this soon in a lesson Reel 📚"]


def main():
    st = ip.load(STATE, {})
    me = ip.os.environ["IG_USER_ID"].strip()
    try:
        uname = get(me, fields="username")["username"]
        media = get(f"{me}/media", fields="id,timestamp,media_product_type", limit=15)["data"]
    except urllib.error.HTTPError as e:
        print("Cannot read posts:", e.read()[:200]); return
    quiz = {l["id"]: l.get("meta", {}).get("ans") for l in st.get("log", []) if l.get("slot") == "quiz" and l.get("meta")}
    done = set(st.setdefault("replied", []))
    sent = 0
    for m in media:
        try:
            cs = get(f"{m['id']}/comments", fields="id,text,username,replies{username}", limit=50).get("data", [])
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if "permission" in body.lower() or '"code":10' in body or '"code":200' in body:
                print("Comment permission (instagram_manage_comments) is not on the token yet. Nothing done."); return
            print("Skip", m["id"], body[:150]); continue
        for c in cs:
            if sent >= 25:
                break
            if c["id"] in done or c.get("username") == uname:
                continue
            if any(r.get("username") == uname for r in (c.get("replies") or {}).get("data", [])):
                done.add(c["id"]); continue
            u, t = "@" + c.get("username", ""), (c.get("text") or "").strip()
            ans = quiz.get(m["id"])
            pick = re.fullmatch(r"\W*(?:option\s*|ans(?:wer)?\s*[:\-]?\s*)?([abcdABCD])\W*", t)
            if ans and pick:
                msg = (f"Correct, {u}! 🎉 Well done." if pick.group(1).upper() == ans
                       else f"Good try, {u}! 👀 Watch till the end for the answer.")
            elif "?" in t:
                msg = random.choice(QUESTION).format(u=u)
            else:
                msg = random.choice(THANKS).format(u=u)
            try:
                post(f"{c['id']}/replies", message=msg)
                sent += 1
                print("Replied", c["id"], msg[:40])
            except urllib.error.HTTPError as e:
                print("Reply failed", c["id"], e.read()[:150])
            done.add(c["id"])
    st["replied"] = list(done)[-3000:]
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    print("Replies sent:", sent)


if __name__ == "__main__":
    main()
