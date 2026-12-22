"""Make a voiceover with Gemini text-to-speech (free tier, GEMINI_API_KEY).

  python scripts/insta_tts.py <text-file> <out.wav> [voice]
Writes a 24 kHz mono WAV. Tries the TTS models in GEMINI_TTS_MODELS in order.
"""
import base64, json, os, sys, time, wave
import requests

MODELS = os.environ.get("GEMINI_TTS_MODELS", "gemini-2.5-flash-preview-tts,gemini-2.5-flash-tts,gemini-2.5-pro-preview-tts").split(",")


STYLE = "Read this as a friendly, confident Indian banker explaining to young colleagues, clear and energetic, at a brisk pace: "


def tts(text, out, voice="Kore", style=None):
    style = style if style is not None else os.environ.get("TTS_STYLE", STYLE)
    last = ""
    for attempt in range(3):
        for m in MODELS:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                  headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"},
                                  json={"contents": [{"parts": [{"text": style + text}]}],
                                        "generationConfig": {"responseModalities": ["AUDIO"],
                                                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
                                  timeout=120)
                if r.status_code != 200:
                    last = f"{m}: HTTP {r.status_code} {r.text[:200]}"
                    print(last)
                    continue
                parts = r.json()["candidates"][0]["content"]["parts"]
                pcm = b"".join(base64.b64decode(p["inlineData"]["data"]) for p in parts if "inlineData" in p)
                with wave.open(out, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
                print("voice ok:", m, round(len(pcm) / 48000, 1), "s")
                return out
            except Exception as e:
                last = f"{m}: {e}"
                print(last)
        time.sleep(20)
    raise SystemExit("TTS failed: " + last)


def tts_dialog(lines, out, voices, how=""):
    """Two-speaker dialogue in one call. lines = [(speaker, text)], voices = {speaker: voice name}."""
    names = " and ".join(voices)
    text = f"TTS the following conversation between {names}{how}:\n" + "\n".join(f"{s}: {t}" for s, t in lines)
    cfg = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
        {"speaker": s, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}} for s, v in voices.items()]}}
    last = ""
    for attempt in range(3):
        for m in MODELS:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                  headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"},
                                  json={"contents": [{"parts": [{"text": text}]}],
                                        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": cfg}}, timeout=180)
                if r.status_code != 200:
                    last = f"{m}: HTTP {r.status_code} {r.text[:200]}"; print(last); continue
                cand = (r.json().get("candidates") or [{}])[0]
                if "content" not in cand:
                    last = f"{m}: no audio ({cand.get('finishReason')})"; print(last); continue
                parts = cand["content"]["parts"]
                pcm = b"".join(base64.b64decode(p["inlineData"]["data"]) for p in parts if "inlineData" in p)
                with wave.open(out, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
                print("voice ok:", m, round(len(pcm) / 48000, 1), "s"); return out
            except Exception as e:
                last = f"{m}: {e}"; print(last)
        time.sleep(20)
    raise SystemExit("TTS failed: " + last)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0].endswith(".dialog.txt"):   # lines "Speaker: text"; voices from DIALOG_VOICES="Chintu=Puck,Banker=Kore"
        lines = [tuple(x.split(":", 1)) for x in open(a[0]).read().splitlines() if ":" in x]
        voices = dict(v.split("=") for v in os.environ.get("DIALOG_VOICES", "Chintu=Puck,Banker=Kore").split(","))
        tts_dialog([(s.strip(), t.strip()) for s, t in lines], a[1], voices)
    else:
        tts(open(a[0]).read().strip(), a[1], a[2] if len(a) > 2 else "Kore")
