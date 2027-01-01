"""Returns the Instagram account id to use. If IG_USER_ID holds something else (e.g. the Facebook Page id),
finds the Instagram account linked to the token's Page, and accepts it only if it is our own account."""
import json, os, urllib.error, urllib.parse, urllib.request
API = "https://graph.facebook.com/v23.0"
OURS = "lateral_banker_prep"

def _get(path, tok, **q):
    q["access_token"] = tok
    try: return json.load(urllib.request.urlopen(f"{API}/{path}?{urllib.parse.urlencode(q)}", timeout=40))
    except (urllib.error.URLError, ValueError): return {}

def resolve(ig=None, tok=None):
    ig = (ig or os.environ.get("IG_USER_ID", "")).strip(); tok = (tok or os.environ.get("IG_TOKEN", "")).strip()
    if not tok or (ig and _get(ig, tok, fields="username").get("username")): return ig
    f = "instagram_business_account{id,username}"
    found = [_get("me", tok, fields=f)] + _get("me/accounts", tok, fields=f).get("data", [])
    for x in found:
        a = x.get("instagram_business_account") or {}
        if a.get("username") == OURS: return a["id"]
    return ig
