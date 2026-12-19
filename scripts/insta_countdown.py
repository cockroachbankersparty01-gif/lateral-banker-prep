"""Launch countdown Reel, posted in the evening slot (9:30 PM Mon-Sat, 9:00 PM Sun) until the app launches.

  python scripts/insta_countdown.py render
Launch date: insta/config.json "launch_date". Each day shows a big animated number of days left and one app feature,
on a moving light background (silk and neon on alternate days), with the logo in the header and the app's opening
animation at the end. After launch, or when the date has passed, it falls back to the normal evening post.
"""
import asyncio, datetime as dt, html, json, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insta_post as ip  # noqa: E402
import insta_bold as ib  # noqa: E402

ROOT, OUT, PLAN, STATE, HERE = ip.ROOT, ip.OUT, ip.PLAN, ip.STATE, Path(__file__).resolve().parent
E = html.escape
FEATURES = [  # (emoji, title, line) — only things that are in the app
    ("💼", "Bank job alerts", "Every officer, specialist and lateral-entry opening, with last dates"),
    ("📋", "Full job details", "Posts, eligibility, age, pay, fee and dates from the official notice"),
    ("🎯", "Practice that never repeats", "Answered questions never come back. Fresh ones every week"),
    ("🧠", "A daily quiz", "One question a day in your notifications. Keep your streak going"),
    ("📈", "RBI policy rates", "Repo, SDF, MSF, CRR and SLR, updated after every MPC"),
    ("📰", "Daily banking updates", "RBI circulars, appointments, penalties, mergers and more"),
    ("📖", "Banking notes", "Notes made for promotion exams. The first 10 pages are free"),
    ("💬", "Ask Mentor", "Ask your banking and exam doubts inside the app"),
    ("❌", "My Mistakes", "Your wrong answers saved for quick revision"),
    ("📝", "Mock tests", "Timed tests to check where you stand"),
    ("📕", "The Banker's Red Book 2027", "Coming soon in the app: 166 pages, 34 chapters"),
    ("🏦", "Made for bankers", "Promotion exams, JAIIB, CAIIB and lateral entry in one app"),
    ("🎉", "New Year offer", "The first 100 users get our special launch offer"),
    ("🆓", "Free to start", "No sign-up. Download and start practising"),
]


def css():
    return (HERE / "insta_reel.css").read_text().replace("FONTURL", ib.FONT).replace("ICONURL", ib.ICON) + """
#bg,.blob{display:none}#neo{position:absolute;left:0;top:0;width:1080px;height:1920px}
.s1{animation:vis 0s 0s forwards,hide 0s 1.6s forwards}.s2{animation:vis 0s 1.6s forwards,hide 0s 4.8s forwards}
.s3{animation:vis 0s 4.8s forwards,hide 0s 8.2s forwards}.s4{animation:vis 0s 8.2s forwards}
.big{position:absolute;left:0;right:0;top:330px;text-align:center;font-family:Anton,Impact,sans-serif;line-height:1;
 font-size:560px;background:linear-gradient(180deg,#fff6cc 0%,#ffd21f 45%,#f29f1a 100%);-webkit-background-clip:text;color:transparent;
 filter:drop-shadow(0 0 40px rgba(255,190,40,.55)) drop-shadow(0 18px 0 rgba(120,60,0,.6))}
.roll{opacity:0;animation:roll .5s cubic-bezier(.2,1.5,.4,1) forwards}
@keyframes roll{0%{opacity:0;transform:translateY(-260px) scale(1.3)}100%{opacity:1;transform:none}}
.rg{opacity:0;animation:roll .3s cubic-bezier(.2,1.5,.4,1) forwards,gone .2s forwards}@keyframes gone{to{opacity:0;transform:translateY(240px) scale(.7)}}
.ring2{position:absolute;left:50%;top:560px;width:700px;height:700px;margin-left:-350px;border-radius:50%;border:10px solid rgba(255,210,31,.8);opacity:0;animation:ring .9s ease-out forwards}
@keyframes ring{0%{opacity:.9;transform:scale(.4)}100%{opacity:0;transform:scale(1.5)}}
.feat{position:absolute;left:60px;right:60px;top:430px;text-align:center}
.feat .em{font-size:200px;line-height:1}
.feat .t{font-family:Anton,Impact,sans-serif;text-transform:uppercase;font-size:110px;line-height:1.02;margin-top:30px;color:#fff}
.feat .l{font-size:50px;font-weight:800;line-height:1.35;margin-top:30px;color:#f3e9ff}
.day{display:inline-block;background:rgba(255,255,255,.12);border:3px solid rgba(255,255,255,.5);border-radius:40px;padding:10px 30px;font-size:38px;font-weight:800;letter-spacing:.06em}
"""


def page(days, feat, bg, launch, live):
    em, title, line = feat
    js = (HERE / f"insta_bg_{bg}.js").read_text()
    word = "day" if days == 1 else "days"
    when = launch.strftime("%-d %B %Y")
    nums = "".join(f"<div class='big rg' style='animation-delay:{1.65 + 0.32 * i:.2f}s,{1.65 + 0.32 * i + 0.27:.2f}s'>{d}</div>"
                   for i, d in enumerate(range(days + 3, days, -1)))
    if days == 0:
        hook, mid, sub = ("It's here 🚀", "Today", "Launching today on Google Play") if not live else ("It's here 🚀", "Out now", "Download free on Google Play")
        bignum = f"<div class='big roll' style='font-size:300px;top:520px;animation-delay:1.65s'>{E(mid)}</div>"
        nums = ""
        under = f"<div class='sub A up' style='top:900px;font-size:90px;animation-delay:2.1s'>{E(sub)}</div>"
    else:
        hook = "The wait is almost over" if days <= 7 else "Something big is coming"
        bignum = f"<div class='big roll' style='animation-delay:{1.65 + 0.32 * 3:.2f}s'>{days}</div><div class='ring2' style='animation-delay:{1.65 + 0.32 * 3:.2f}s'></div>"
        under = f"<div class='sub A up' style='top:930px;font-size:120px;animation-delay:{2.0 + 0.32 * 3:.2f}s'>{word} to go</div>"
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{css()}</style></head><body>
<canvas id='neo' width='1080' height='1920'></canvas><div id='bg'></div><div id='bar'></div><div class='brand'>LATERAL BANKER <b>PREP</b></div>
<div class='sc s1'><div class='sub A slam' style='top:560px;font-size:{140 if len(hook) < 20 else 118}px;animation-delay:.05s'>{E(hook)}</div>
 <div class='sub up' style='top:{760 if len(hook) < 20 else 900}px;animation-delay:.6s'><span class='day'>LATERAL BANKER PREP · LAUNCH</span></div></div>
<div class='sc s2'>{nums}{bignum}{under}</div>
<div class='sc s3'><div class='feat'><div class='em pop' style='animation-delay:4.9s'>{em}</div><div class='t up' style='animation-delay:5.2s'>{E(title)}</div><div class='l up' style='animation-delay:5.6s'>{E(line)}</div></div></div>
<div class='sc s4'><div class='sub A slam' style='top:420px;font-size:120px;animation-delay:8.25s'>Lateral Banker Prep</div>
 <div class='sub A up' style='top:580px;font-size:80px;color:#ffd21f;animation-delay:8.6s'>{"Out now on Google Play" if live and days == 0 else "On Google Play · " + E(when)}</div>
 <div class='sub A pop' style='top:760px;animation-delay:9.0s'><span class='pulse' style='display:inline-block;background:#d7261e;border:6px solid #fff;border-radius:24px;padding:16px 40px;font-size:80px'>Follow to stay updated 🔔</span></div>
 <div class='sub up' style='top:960px;font-size:50px;font-weight:800;line-height:1.35;animation-delay:9.4s'>The <span style='color:#ffd21f'>first 100 users</span> get our<br>special <span style='color:#ffd21f'>New Year offer 🎉</span></div></div>
<script>{js}</script><script>window.setT=t=>{{neo(t);document.getAnimations().forEach(a=>{{a.pause();a.currentTime=t*1000}});}}</script></body></html>"""


def render():
    day = ip.today()
    c = ip.cfg()
    try:
        launch = dt.date.fromisoformat(c.get("launch_date", ""))
    except ValueError:
        launch = None
    days = (launch - day).days if launch else -1
    st = ip.load(STATE, {})
    if days < 0 or st.get("countdown_done") == day.isoformat():  # one countdown Reel a day
        print("No countdown today; posting the normal evening post.")
        ip.render("answer")
        return
    if PLAN.exists():
        PLAN.unlink()
    feat = FEATURES[(len(FEATURES) - 1 - days) % len(FEATURES)] if days else FEATURES[-2]
    bg = "silk" if day.toordinal() % 2 == 0 else "neon"
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"{day.isoformat()}-countdown.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(ib.shoot_reel(page(days, feat, bg, launch, c["app_live"]), tmp, secs=11.5))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{tmp}/%04d.jpg", "-i", str(ROOT / "insta/assets/beat1.m4a"),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-af", "afade=t=out:st=10.7:d=0.8", "-t", "11.5", "-movflags", "+faststart", str(f)], check=True)
    ib.add_outro(f, day)
    st["countdown_done"] = day.isoformat()
    when = launch.strftime("%-d %B %Y")
    if days:
        head = f"⏳ {days} {'day' if days == 1 else 'days'} to go! Lateral Banker Prep launches on Google Play on {when}."
    else:
        head = "🚀 Launch day! Lateral Banker Prep is " + ("out now on Google Play (link in bio)." if c["app_live"] else "launching today on Google Play.")
    cap = (f"{head}\n\nToday's sneak peek: {feat[0]} {feat[1]} – {feat[2]}.\n\n"
           f"Launch ka countdown shuru 🔥 Follow karo taaki miss na ho!\n\n"
           f"🔔 Follow @lateral_banker_prep to stay updated. The first 100 users get our special New Year offer 🎉\n\n"
           f"Send this to a banker friend who's preparing for promotion 🔁\n\n"
           f"#lateralbankerprep #comingsoon #bankpromotion #jaiib #caiib #bankjobs #sbipromotion #bankers #bankingawareness #newyear2027")
    PLAN.write_text(json.dumps({"slot": "countdown", "date": day.isoformat(), "caption": cap[:2150],
                                "files": [str(f.relative_to(ROOT))], "state": st}, ensure_ascii=False, indent=1))
    print(cap)


if __name__ == "__main__":
    if sys.argv[1:2] != ["render"]:
        sys.exit(__doc__)
    render()
