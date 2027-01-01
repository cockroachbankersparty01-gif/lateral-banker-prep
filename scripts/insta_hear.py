"""Transcribes a voice clip so captions match what was really said."""
import base64, json, os, sys, urllib.request
audio = base64.b64encode(open(sys.argv[1], "rb").read()).decode()
q = ("Transcribe this Hindi/English audio exactly as spoken, in Roman letters. Skip nothing and add nothing. "
     "One line per phrase, each starting with its start and end time in seconds, like 1.2-2.5: words")
body = json.dumps({"contents": [{"parts": [{"inline_data": {"mime_type": "audio/wav", "data": audio}}, {"text": q}]}]}).encode()
for m in ("gemini-2.5-flash", "gemini-3-flash-preview", "gemini-flash-latest", "gemini-2.5-flash-lite"):
    try:
        r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", body,
                                   {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
        d = json.load(urllib.request.urlopen(r, timeout=120))
        for l in "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).splitlines():
            print("HEAR", l)
        break
    except Exception as e:
        print("skip", m, str(e)[:120])
