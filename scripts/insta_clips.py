"""Separate acted voice clips: python scripts/insta_clips.py insta/tts/<name>/clips.json (one WAV per line, each with its own voice and direction)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import insta_tts
src = sys.argv[1]; d = os.path.dirname(src)
for c in json.load(open(src)):
    out = f"{d}/{c['id']}.wav"
    for k in range(4):
        try:
            insta_tts.tts(c["text"], out, c["voice"], c["style"])
            if os.path.exists(out): print("ok", c["id"]); break
        except (Exception, SystemExit) as e: print("retry", c["id"], str(e)[:160])
        time.sleep(20)
    time.sleep(5)
