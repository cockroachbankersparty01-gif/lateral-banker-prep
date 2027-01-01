"""Read-only health check of the Instagram secrets. Never prints the token."""
import json, os, time, urllib.error, urllib.parse, urllib.request
API = "https://graph.facebook.com/v23.0"
ig, tok = os.environ["IG_USER_ID"].strip(), os.environ["IG_TOKEN"].strip()
def get(path, **q):
    q["access_token"] = tok
    try: return json.load(urllib.request.urlopen(f"{API}/{path}?{urllib.parse.urlencode(q)}", timeout=40))
    except urllib.error.HTTPError as e:
        m = json.loads(e.read() or b"{}").get("error", {}); return {"error": f"{m.get('code')} {m.get('message', '')[:200]}"}
d = get("debug_token", input_token=tok).get("data", {})
exp = d.get("expires_at")
print("CHECK token type:", d.get("type"), "| valid:", d.get("is_valid"), "| expires:", "never" if exp == 0 else f"{(exp - time.time()) / 3600:.1f} hours" if exp else "unknown", "| scopes:", ",".join(d.get("scopes", [])))
me = get("me", fields="id,name"); print("CHECK token belongs to:", me.get("name") or me)
pg = get("me", fields="instagram_business_account{id,username}")
acc = pg.get("instagram_business_account")
if not acc:
    a = get("me/accounts", fields="name,instagram_business_account{id,username}").get("data", [])
    acc = next((x["instagram_business_account"] for x in a if x.get("instagram_business_account")), None)
print("CHECK linked Instagram:", (acc or {}).get("username"), "| IG_USER_ID matches:", bool(acc) and acc["id"] == ig, "| digits only:", ig.isdigit(), "| length", len(ig), "vs", len((acc or {}).get("id", "")))
print("CHECK IG_USER_ID equals the Facebook Page/profile id:", ig == me.get("id"))
u = get(ig, fields="id,username"); print("CHECK account behind IG_USER_ID:", u.get("username") or u.get("error") or "not an Instagram account")
