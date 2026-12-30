import asyncio,sys,subprocess
from playwright.async_api import async_playwright
async def m(ts,out=None,fps=30,dur=26):
  async with async_playwright() as p:
    b=await p.chromium.launch();pg=await b.new_page(viewport={"width":1080,"height":1920})
    errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.goto("file:///home/claude/fraud/reel_b.html");await pg.wait_for_timeout(500)
    if out:
      ff=subprocess.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-framerate',str(fps),'-i','-','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',out],stdin=subprocess.PIPE)
      for i in range(int(dur*fps)):
        await pg.evaluate(f"render({i/fps})");ff.stdin.write(await pg.screenshot(type='jpeg',quality=92))
      ff.stdin.close();ff.wait()
    else:
      for t in ts:
        await pg.evaluate(f"render({t})");await pg.screenshot(path=f"f_{t}.jpg",type='jpeg',quality=80)
    print(errs[:3]);await b.close()
if __name__=="__main__":
  if sys.argv[1]=='full': asyncio.run(m(None,sys.argv[2]))
  else: asyncio.run(m([float(x) for x in sys.argv[1:]]))
