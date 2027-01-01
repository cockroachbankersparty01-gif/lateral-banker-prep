"""Read-only: public numbers of another business/creator account (Instagram Business Discovery).
Usage: python scripts/insta_watch.py <username> [max_posts].  Prints a report; posts nothing, saves nothing."""
import json, os, re, statistics as st, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
API = "https://graph.facebook.com/v23.0"
IST = timezone(timedelta(hours=5, minutes=30))
user = sys.argv[1]; cap = int(sys.argv[2]) if len(sys.argv) > 2 else 100
if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", user): sys.exit("bad username")
ig, tok = os.environ["IG_USER_ID"].strip(), os.environ["IG_TOKEN"].strip()
F = ["caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count,view_count",
     "caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count"]

def get(fields, after=""):
    m = f"media.limit(50){'.after(' + after + ')' if after else ''}{{{fields}}}"
    q = urllib.parse.urlencode({"fields": f"business_discovery.username({user}){{followers_count,media_count,{m}}}", "access_token": tok})
    try:
        return json.load(urllib.request.urlopen(f"{API}/{ig}?{q}", timeout=60))["business_discovery"]
    except urllib.error.HTTPError as e:
        msg = json.loads(e.read() or b"{}").get("error", {})
        print("API error:", msg.get("code"), msg.get("message", "")[:300]); return None

fields = F[0]; d = get(fields)
if d is None: fields = F[1]; d = get(fields)
if d is None: sys.exit(1)
items = d.get("media", {}).get("data", []); page = d
while len(items) < cap:
    a = page.get("media", {}).get("paging", {}).get("cursors", {}).get("after")
    page = get(fields, a) if a else None
    if not page or not page.get("media", {}).get("data"): break
    items += page["media"]["data"]
items = items[:cap]
for x in items: x["t"] = datetime.strptime(x["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(IST)
print(f"REPORT @{user} followers={d['followers_count']} posts={d['media_count']} read={len(items)} from {items[-1]['t']:%d %b %Y} to {items[0]['t']:%d %b %Y %H:%M}")
def line(x):
    c = re.sub(r"\s+", " ", x.get("caption") or "")[:110]
    return f"{x['t']:%a %d %b %H:%M} | {x.get('media_product_type')} | v={x.get('view_count')} l={x.get('like_count')} c={x.get('comments_count')} | {x['permalink']} | {c}"
key = lambda x: (x.get("view_count") or 0, x.get("like_count") or 0)
print("== NEWEST 30"); [print(line(x)) for x in items[:30]]
print("== FULL CAPTIONS")
for x in items[:22]: print(f"CAP {x['t']:%d %b %H:%M} v={x.get('view_count')} " + re.sub(r"\s+", " ", x.get("caption") or "")[:900])
print("== TOP 20"); [print(line(x)) for x in sorted(items, key=key, reverse=True)[:20]]
r = [x for x in items if x.get("media_product_type") == "REELS"]
print("== REELS", len(r), "median views", st.median([x.get("view_count") or 0 for x in r]) if r else 0, "median likes", st.median([x.get("like_count") or 0 for x in r]) if r else 0)
hrs, days = {}, {}
for x in items: hrs[x["t"].hour] = hrs.get(x["t"].hour, 0) + 1; days[f"{x['t']:%Y-%m-%d}"] = days.get(f"{x['t']:%Y-%m-%d}", 0) + 1
print("== HOURS", dict(sorted(hrs.items()))); print("== PER DAY", days)
print("== MINUTES", sorted(x["t"].strftime("%H:%M") for x in items))
tags = {}
for x in items:
    for h in set(re.findall(r"#\w+", (x.get("caption") or "").lower())): tags[h] = tags.get(h, 0) + 1
print("== TAGS", sorted(tags.items(), key=lambda z: -z[1])[:25])
