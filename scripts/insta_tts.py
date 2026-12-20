"""Make a voiceover with Gemini text-to-speech (free tier, GEMINI_API_KEY).

  python scripts/insta_tts.py <text-file> <out.wav> [voice]
Writes a 24 kHz mono WAV. Tries the TTS models in GEMINI_TTS_MODELS in order.
"""
import base64, json, os, sys, time, wave
import requests

MODELS = os.environ.get("GEMINI_TTS_MODELS", "gemini-2.5-flash-preview-tts,gemini-2.5-flash-tts,gemini-2.5-pro-preview-tts").split(",")


STYLE = ("You are a warm, experienced Indian bank officer in your thirties, chatting with junior colleagues over a cup of tea. "
         "Speak naturally in Indian English, conversational and relaxed, with a light smile in your voice, natural pauses and varied pitch. "
         "Sound like a real person talking, not an announcer or a narrator. Say the following: ")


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


if __name__ == "__main__":
    a = sys.argv[1:]
    tts(open(a[0]).read().strip(), a[1], a[2] if len(a) > 2 else "Kore")
