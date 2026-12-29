"""Rule-card Reels with the cast: a customer asks, Tara explains an RBI rule on animated cards.

  python scripts/insta_rule.py <episode-id> [out.mp4]
Episodes: insta/rule/episodes.json. Voice: the dialog wav made by the Voiceover workflow
(insta/tts/<id>.dialog-Duo.wav). Nothing is posted by this script.
"""
import sys, re, json, asyncio, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import insta_lesson as L, insta_bold as ib, insta_post as ip  # noqa: E402
from insta_cast import FACE  # noqa: E402

CAST = (ROOT / 'insta/characters/cast').as_uri()
EPS = ROOT / 'insta/rule/episodes.json'


def face_data(poses, paths=None, faces=None):
    from PIL import Image
    out = {}
    for p in poses:
        im = Image.open((paths or {}).get(p) or ROOT / f'insta/characters/cast/{p}.png').convert('RGBA')
        f = (faces or {}).get(p) or FACE.get(p)
        d = dict(w=im.width, h=im.height)
        if f:
            mx, my, mw, lx, ly, rx, ry, er = f
            def avg(pts):
                c = [im.getpixel((int(x), int(y))) for x, y in pts]; c = [q for q in c if q[3] > 200] or [(200, 150, 120, 255)]
                return '#%02x%02x%02x' % tuple(sum(q[k] for q in c) // len(c) for k in range(3))
            d.update(f=f, skin=avg([(mx - mw * .75, my - mw * .1), (mx + mw * .75, my - mw * .1), (mx, my + mw * .45), (mx - mw * .5, my + mw * .3), (mx + mw * .5, my + mw * .3)]),
                     lid=avg([(lx, ly - er * 1.6), (rx, ry - er * 1.6), (lx - er * 1.3, ly), (rx + er * 1.3, ry)]))
        out[p] = d
    return out


def overlay(p, d):
    if 'f' not in d: return ""
    mx, my, mw, lx, ly, rx, ry, er = d['f']
    return (f"<svg class='ov' viewBox='0 0 {d['w']} {d['h']}' preserveAspectRatio='none'>"
            f"<defs><filter id='b_{p}' x='-50%' y='-50%' width='200%' height='200%'><feGaussianBlur stdDeviation='{mw*.08:.1f}'/></filter></defs>"
            f"<g class='mg' style='display:none'><ellipse cx='{mx}' cy='{my}' rx='{mw*.66:.1f}' ry='{mw*.42:.1f}' fill='{d['skin']}' filter='url(#b_{p})'/>"
            f"<ellipse class='mo' cx='{mx}' cy='{my}' rx='{mw*.4:.1f}' ry='2' fill='#5b1a1f' stroke='#2b0d0d' stroke-width='{max(1.5,mw*.06):.1f}'/>"
            f"<ellipse class='tg' cx='{mx}' cy='{my}' rx='{mw*.22:.1f}' ry='1' fill='#d45a63'/>"
            f"<rect class='th' x='{mx-mw*.3:.1f}' y='{my}' width='{mw*.6:.1f}' height='{mw*.09:.1f}' rx='2' fill='#fff'/>"
            f"<path class='cl' d='M{mx-mw*.38:.1f} {my:.1f} Q{mx} {my+mw*.16:.1f} {mx+mw*.38:.1f} {my:.1f}' stroke='#3b1a12' stroke-width='{max(1.5,mw*.07):.1f}' fill='none' stroke-linecap='round'/></g>"
            "<g class='lids' style='display:none'>"
            + "".join(f"<ellipse cx='{x}' cy='{y}' rx='{er*1.35:.1f}' ry='{er*1.15:.1f}' fill='{d['lid']}'/><path d='M{x-er*1.3:.1f} {y+er*.2:.1f} Q{x} {y+er*.9:.1f} {x+er*1.3:.1f} {y+er*.2:.1f}' stroke='#2a1a14' stroke-width='2.2' fill='none'/>" for x, y in ((lx, ly), (rx, ry)))
            + "</g></svg>")


CSS = r"""
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:Inter,sans-serif;background:#f3efe6}
@font-face{font-family:Inter;src:url('FD/Inter-ExtraBold.otf');font-weight:800}
@font-face{font-family:Anton;src:url('AD/Anton-Regular.ttf')}
.view{position:absolute;inset:0;opacity:0}
/* counter scene */
#vC{background:linear-gradient(#eef4ec 0,#e3ecdf 62%,#c9a77a 62%,#b48d5f 100%)}
#vC .sign{position:absolute;top:245px;left:50%;transform:translateX(-50%);background:#12306b;color:#ffd21f;font:800 40px Inter;letter-spacing:.12em;padding:14px 36px;border-radius:14px;border:4px solid #ffd21f}
#vC .win{position:absolute;top:400px;left:120px;width:240px;height:300px;border-radius:16px;background:linear-gradient(#cfe7ff,#eaf5ff);border:10px solid #fff;box-shadow:0 6px 20px rgba(0,0,0,.08)}
#vC .shelf{position:absolute;top:470px;right:110px;width:260px;height:180px;border-radius:14px;background:#fff;box-shadow:0 6px 20px rgba(0,0,0,.08)}
#vC .shelf i{position:absolute;left:24px;right:24px;height:26px;border-radius:6px;background:#e9d9b8}
#vC .desk{position:absolute;left:0;right:0;top:1180px;height:70px;background:#8a6239;box-shadow:0 -6px 0 #a57a4c inset}
/* boards */
.board{background:radial-gradient(circle at 50% 30%,var(--c1) 0,var(--c2) 70%)}
.board .rays{position:absolute;inset:-400px;background:repeating-conic-gradient(from 0deg at 50% 45%,rgba(255,255,255,.10) 0 8deg,transparent 8deg 16deg)}
.board .ground{position:absolute;left:0;right:0;top:1250px;bottom:0;background:var(--c3)}
#vM{--c1:#f9fbe9;--c2:#cfe3b4;--c3:#2f6b34}#vA{--c1:#f3fae6;--c2:#c3e0a6;--c3:#2f6b34}#vB{--c1:#fff6dc;--c2:#f0d58a;--c3:#8a6414}#vX{--c1:#fdeeee;--c2:#f2b8b5;--c3:#8f1d1d}#vE{--c1:#eef4ff;--c2:#c9dbff;--c3:#12306b}
.bt{position:absolute;top:300px;left:50%;transform:translateX(-50%);white-space:nowrap;background:#fff;border:5px solid #1d2433;border-radius:22px;padding:12px 34px;font:800 54px Inter;color:#1d2433;box-shadow:0 8px 0 #1d2433}
/* note */
.note{position:absolute;height:250px;width:520px;border-radius:14px;border:6px solid rgba(0,0,0,.25);overflow:hidden;box-shadow:0 14px 30px rgba(0,0,0,.18)}
.note .face{position:absolute;inset:0;display:flex;align-items:center;padding-left:40px;font:800 110px Inter;color:#2d2a24}
.note .face:after{content:"";position:absolute;right:120px;top:20px;bottom:20px;width:14px;background:rgba(0,90,60,.55)}
.n500{background:linear-gradient(135deg,#d8d2c4,#bfb7a6)}.n20{background:linear-gradient(135deg,#e6efb0,#c9d97a)}
.ghost{position:absolute;border:5px dashed #6b7280;border-radius:14px;height:250px}
.ruler{position:absolute;left:170px;width:740px;top:905px;height:70px;background:#ffd21f;border:5px solid #1d2433;border-radius:10px}
.ruler span{position:absolute;bottom:4px;font:800 22px Inter;color:#1d2433;transform:translateX(-50%)}
.ruler i{position:absolute;top:0;width:4px;height:26px;background:#1d2433}
#scan{position:absolute;width:8px;background:#e11d2a;top:570px;height:420px;border-radius:4px;box-shadow:0 0 12px rgba(225,29,42,.6)}
#pct{position:absolute;top:485px;font:800 64px Inter;color:#e11d2a;transform:translateX(-50%)}
/* rows */
.rows{position:absolute;left:70px;right:70px;top:430px}
.row{display:flex;align-items:center;gap:22px;background:#fff;border:5px solid #1d2433;border-radius:24px;height:150px;padding:0 22px;margin-bottom:26px;box-shadow:0 8px 0 rgba(29,36,51,.9);opacity:0}
.mini{position:relative;width:200px;height:96px;border-radius:10px;border:4px dashed #9ca3af;flex:none;overflow:hidden}
.mini b{position:absolute;left:0;top:0;bottom:0;overflow:hidden;white-space:nowrap;border-radius:6px;display:flex;align-items:center;padding-left:12px;font:800 38px Inter;color:#2d2a24}
.row .lb{flex:1;font:800 46px Inter;color:#1d2433;white-space:nowrap}
.bd{flex:none;font:800 46px Inter;color:#fff;border-radius:18px;padding:12px 22px;border:4px solid rgba(0,0,0,.2);opacity:0;transform:scale(.3)}
.g{background:#16a34a}.a{background:#ea8a0c}.r{background:#dc2626}
/* props + icon rows */
.prop{position:absolute;left:330px;right:330px;top:528px;background:#fff;border:5px solid #1d2433;border-radius:22px;box-shadow:0 10px 0 #1d2433;text-align:center;padding:10px 12px;font:800 32px/1.2 Inter;color:#1d2433}
.prop .big{font-size:60px;line-height:1.05}.prop .red{color:#dc2626}.prop small{display:block;font-size:24px;color:#5b6475;margin-top:6px}
.ic{width:110px;height:110px;flex:none;border-radius:50%;background:#f3f4f6;border:4px solid #1d2433;display:grid;place-items:center;font-size:60px}
.row .lb{white-space:normal;line-height:1.12;font-size:42px}
/* end */
.endc{position:absolute;left:70px;right:70px;top:300px;background:#12306b;border:6px solid #ffd21f;border-radius:36px;color:#fff;text-align:center;padding:40px 30px;box-shadow:0 18px 40px rgba(18,48,107,.3)}
.endc .e1{font:800 60px/1.2 Inter}.endc .e2{margin-top:22px;font:800 42px/1.3 Inter;color:#ffd21f}
/* people */
.pz{position:absolute;display:none;transform-origin:50% 100%}.pz img{display:block;width:100%;height:100%}
.ov{position:absolute;left:0;top:0;width:100%;height:100%}
.nm{position:absolute;font:800 34px Inter;padding:6px 20px;border-radius:30px;background:#12306b;border:3px solid #ffd21f;color:#fff;display:none;z-index:9}
#card{position:absolute;left:90px;right:90px;top:335px;background:#fff;border:5px solid #1d2433;border-radius:30px;text-align:center;padding:26px 20px;font:800 58px/1.15 Inter;color:#1d2433;box-shadow:0 10px 0 #1d2433;z-index:9;opacity:0}
#card em{font-style:normal;color:#dc2626}
#rx{position:absolute;font-size:110px;width:160px;height:160px;line-height:160px;text-align:center;background:#fff;border-radius:50%;box-shadow:0 8px 24px rgba(0,0,0,.25);z-index:8;display:none}
/* chrome */
.brand{position:absolute;top:60px;left:50%;transform:translateX(-50%);background:#fff;border-radius:40px;padding:14px 36px;font:800 40px Inter;color:#12306b;letter-spacing:.06em;white-space:nowrap;box-shadow:0 6px 20px rgba(18,48,107,.18);z-index:20}
.brand .l{color:#F29F1A}.brand .p{color:#3AA7E8;letter-spacing:.18em}
.tag{position:absolute;top:165px;left:50%;transform:translateX(-50%);white-space:nowrap;background:#d7261e;color:#fff;border-radius:30px;padding:8px 26px;font:800 32px Inter;letter-spacing:.06em;z-index:20}
.cap{position:absolute;left:46px;right:46px;top:1640px;text-align:center;font:800 50px/1.25 Inter;color:#fff;z-index:20;text-shadow:0 3px 0 rgba(0,0,0,.35)}
.cap .w{color:#ffd21f}.cap b{color:#ffd21f}
.capbg{position:absolute;left:0;right:0;top:1600px;bottom:0;background:linear-gradient(transparent,rgba(10,18,36,.82) 22%);z-index:19}
#bar{position:absolute;left:0;top:0;height:12px;background:#d7261e;z-index:30}
"""


def build(ep, out):
    wav = ROOT / ep['wav']
    dur, gl, env = L.gaps(wav)
    lines = ep['lines']
    B = L.timing([{"say": l['say']} for l in lines], dur, gl)
    if ep.get('at'): B = ep['at']   # hand-checked line starts (seconds) when pause-matching picks wrong
    segs = [dict(l, a=B[i], b=(B[i + 1] if i < len(lines) - 1 else dur + 0.6)) for i, l in enumerate(lines)]
    total = dur + 0.6
    poses = sorted({p for l in lines for p in (l.get('L'), l.get('R')) if p})
    fd = face_data(poses)
    imgs = "".join(f"<div class='pz' id='p_{p}' data-w='{d['w']}' data-h='{d['h']}'><img src='{CAST}/{p}.png'>{overlay(p, d)}</div>" for p, d in fd.items())
    F = {p: d['f'] for p, d in fd.items() if 'f' in d}
    desk_html = ""; DK = None
    if ep.get('desk'):
        dk = ep['desk']; dpath = ROOT / dk['img']
        dd = face_data(['desk'], {'desk': dpath}, {'desk': tuple(dk['face'])})['desk']
        inner = f"<img src='{dpath.as_uri()}' style='display:block;width:100%;height:100%'>" + overlay('desk', dd)
        sc = 1080 / dd['w']
        lx, ly, lr = dk['logo']
        logo = open(ROOT / 'insta/rule/desk/logo.svg').read()
        desk_html = (f"<div class='view' id='vD'><div class='dk' id='dkF' style='position:absolute;left:0;top:0;width:{dd['w']}px;height:{dd['h']}px;transform-origin:0 0'>{inner}</div>" + dk.get('overlay', '') +
                     f"<div style='position:absolute;left:{lx*sc-lr}px;top:{ly*sc-lr}px;width:{2*lr}px;height:{2*lr}px;border-radius:50%;background:#0F1729;border:5px solid #F29F1A;display:grid;place-items:center;box-shadow:0 6px 18px rgba(0,0,0,.3)'>{logo}</div></div>"
                     f"<div id='dkB' style='position:absolute;right:36px;top:1170px;width:400px;height:400px;border-radius:50%;overflow:hidden;border:8px solid #fff;box-shadow:0 10px 28px rgba(0,0,0,.35);display:none;z-index:7;background:#cfd6e6'>"
                     f"<div class='dk' id='dkb' style='position:absolute;left:0;top:0;width:{dd['w']}px;height:{dd['h']}px;transform-origin:0 0'>{inner.replace('b_desk','b_desk2')}</div></div>")
        cx, cy, bs = dk['bubble']
        DK = dict(f=list(dk['face']), sc=sc, bs=bs, bx=200 - cx * bs, by=200 - cy * bs, who=dk['who'])
    css = CSS.replace('FD', (ROOT / 'insta/assets/fonts').as_uri()).replace('AD', (ROOT / 'insta/assets').as_uri())
    keys = ep.get('keys', []) + ["Lateral Banker Prep"]
    KRE = "(" + "|".join(re.escape(k) for k in keys) + ")"

    def note(cls, amt, x, y, keep, scale=1.0):
        w = 520 * scale
        tear = " ".join(f"{(keep*100 + (4 if i % 2 else -3)):.1f}% {i*100/10:.0f}%" for i in range(11))
        return (f"<div class='ghost' style='left:{x}px;top:{y}px;width:{w}px;height:{250*scale}px'></div>"
                f"<div class='note {cls}' style='left:{x}px;top:{y}px;width:{w}px;height:{250*scale}px;clip-path:polygon(0 0,{tear},0 100%)'>"
                f"<div class='face' style='font-size:{110*scale}px'>₹{amt}</div></div>")

    def rows(rs):
        h = "<div class='rows'>"
        for r in rs:
            if r.get('ic'):
                left = f"<div class='ic'>{r['ic']}</div>"
            else:
                txt = '₹' + r['amt'] if r['keep'] >= 40 else ''
                left = f"<div class='mini'><b style='width:{r['keep']}%;background:{r['bg']}'>{txt}</b></div>"
            h += f"<div class='row'>{left}<div class='lb'>{r['lb']}</div><div class='bd {r['c']}'>{r['bd']}</div></div>"
        return h + "</div>"

    prop = lambda h: f"<div class='prop'>{h}</div>"
    nC = prop(ep['prop1']) if ep.get('prop1') else note('n500', ep.get('amt1', ''), 342, 560, 0.72, 0.76)
    nC2 = prop(ep['prop2']) if ep.get('prop2') else note('n20', ep.get('amt2', ''), 342, 560, 0.6, 0.76)
    H = f"""<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>
<div class='view' id='vC'><div class='sign'>{ep['sign']}</div><div class='win'></div><div class='shelf'><i style='top:30px'></i><i style='top:80px'></i><i style='top:130px'></i></div><div class='desk'></div>
 </div><div id='cn1' style='position:absolute;inset:0;z-index:8;pointer-events:none'>{nC}</div><div id='cn2' style='position:absolute;inset:0;z-index:8;display:none'>{nC2}</div>
<div class='view board' id='vM'><div class='rays'></div><div class='ground'></div><div class='bt'>{ep.get('measure', '')}</div>
 <div style='position:absolute;left:0;top:0'>{note('n500', ep.get('amt1', ''), 280, 600, 0.78, 1.0)}</div>
 <div class='ruler' id='ruler'>{''.join(f"<i style='left:{k*25}%'></i><span style='left:{k*25}%'>{k*25}%</span>" for k in range(5))}</div>
 <div id='scan'></div><div id='pct'>0%</div></div>
<div class='view board' id='vA'><div class='rays'></div><div class='ground'></div><div class='bt'>{ep['boardA']['title']}</div>{rows(ep['boardA']['rows'])}</div>
<div class='view board' id='vB'><div class='rays'></div><div class='ground'></div><div class='bt'>{ep['boardB']['title']}</div>{rows(ep['boardB']['rows'])}</div>
{("<div class='view board' id='vX'><div class='rays'></div><div class='ground'></div><div class='bt'>"+ep['boardC']['title']+"</div>"+rows(ep['boardC']['rows'])+"</div>") if ep.get('boardC') else ''}
<div class='view board' id='vE'><div class='rays'></div><div class='ground'></div><div class='endc'><div class='e1'>{ep['end1']}</div><div class='e2'>{ep['end2']}</div></div></div>
{desk_html}<div id='card'></div><div id='people'>{imgs}</div><div id='rx'></div><div class='nm' id='nL'></div><div class='nm' id='nR'></div>
<div class='brand'><span class='l'>LATERAL</span> BANKER <span class='p'>PREP</span></div><div class='tag'>{ep['tag']}</div>
<div class='capbg'></div><div class='cap' id='cap'></div><div id='bar'></div>
<script>const ENV={json.dumps([round(x, 3) for x in env])},S={json.dumps(segs, ensure_ascii=False)},F={json.dumps(F)},T={total:.2f};
const DK={json.dumps(DK)};const K=new RegExp({json.dumps(KRE)},'gi');const $=id=>document.getElementById(id);const sm=x=>x<0?0:x>1?1:x*x*(3-2*x);
function person(p,side,big,talk,en,t,since,enter){{const el=$('p_'+p);if(!el)return null;el.style.display='block';
  const nw=+el.dataset.w,nh=+el.dataset.h,H0=big?(window.__H0||620):560,sc0=H0/nh,w=nw*sc0;el.style.width=w+'px';el.style.height=H0+'px';
  const base=big?1250:1600;const x=side=='L'?(big?Math.max(10,300-w/2):Math.max(0,200-w/2)):(big?Math.min(1070-w,790-w/2):Math.min(1080-w,880-w/2));
  const off=(side=='L'?-1:1)*700*sm(1-enter/0.5);
  const lean=talk?Math.sin(t*2.1)*2+(side=='L'?1.2:-1.2)*en:Math.sin(t*1.3)*0.8;
  const sc=talk?1.02+en*0.03:0.95,bob=Math.sin(t*3+(side=='L'?0:1.6))*4-(talk?en*8:0);
  el.style.left=x+'px';el.style.top=(base-H0)+'px';el.style.zIndex=talk?7:5;
  el.style.transform=`translate(${{off}}px,${{bob}}px) rotate(${{lean}}deg) scale(${{sc}})`;el.style.filter=talk?'drop-shadow(0 10px 22px rgba(0,0,0,.3))':'saturate(.9)';
  const mg=el.querySelector('.mg');if(mg){{if(talk&&enter>0.5){{mg.style.display='';const f=F[p],mw=f[2];const op=en>0.06?Math.min(1,en*1.7):0;
    const mo=mg.querySelector('.mo'),tg=mg.querySelector('.tg'),th=mg.querySelector('.th'),cl=mg.querySelector('.cl');const ry=op*mw*0.34*(0.75+0.25*Math.abs(Math.sin(t*23)));
    mo.setAttribute('ry',Math.max(0.1,ry));mo.style.display=op>0?'':'none';cl.style.display=op>0?'none':'';tg.setAttribute('cy',f[1]+ry*0.5);tg.setAttribute('ry',ry*0.35);tg.style.display=op>0.3?'':'none';
    th.setAttribute('y',f[1]-ry+1);th.style.display=op>0.25?'':'none';}}else mg.style.display='none';}}
  const lids=el.querySelector('.lids');if(lids){{const ph=(t+(side=='L'?0:1.7))%3.4;lids.style.display=ph<0.13?'':'none';}}
  const n=$('n'+side);n.style.display=big?'block':'none';n.textContent=side=='L'?S[0].nameL:S[0].nameR;n.style.left=side=='L'?'90px':'auto';n.style.right=side=='L'?'auto':'90px';n.style.top='1268px';n.style.opacity=talk?1:.6;
  return {{x,w,top:base-H0}};}}
window.setT=t=>{{let k=0;while(k<S.length-1&&t>=S[k+1].a)k++;const s=S[k],since=t-s.a,len=s.b-s.a,pr=since/len;
 const i0=Math.min(ENV.length-1,Math.floor(t*30)),en=((ENV[i0]||0)+(ENV[i0+1]||0))/2;
 const vid={{counter:'vC',measure:'vM',A:'vA',B:'vB',C:'vX',end:'vE',desk:'vD'}}[s.view];
 let vs=k;while(vs>0&&S[vs-1].view==s.view)vs--;const inV=t-S[vs].a;
 document.querySelectorAll('.view').forEach(v=>{{v.style.opacity=v.id==vid?Math.min(1,inV/0.25):0;}});
 document.querySelectorAll('.pz').forEach(x=>x.style.display='none');
 const big=s.view=='counter'||s.view=='end';window.__H0=s.view=='end'?540:(S[0].prop?560:620);
 const firstScene=vs==0||S[vs-1].view!=s.view;const enter=big?inV:9;
 const talkL=s.sp==S[0].nameL,talkR=!talkL;
 if(s.L)person(s.L,'L',big,talkL,en,t,since,enter);if(s.R)person(s.R,'R',big,talkR,en,t,since,enter);
 if(!big){{$('nL').style.display='none';$('nR').style.display='none';}}
 // desk close-up + face-cam bubble
 if(DK){{const dt=DK.who==s.sp;const F0=$('dkF'),B0=$('dkB');
   const z=1+0.03*Math.min(1,inV/len)+(dt?en*0.004:0);F0.style.transform=`scale(${{DK.sc*z}}) translate(${{-(z-1)*540/DK.sc}}px,0)`;
   B0.style.display=(s.view=='A'||s.view=='B'||s.view=='C')?'block':'none';$('dkb').style.transform=`translate(${{DK.bx}}px,${{DK.by+Math.sin(t*2)*3}}px) scale(${{DK.bs}})`;
   [F0,$('dkb')].forEach(el=>{{const mg=el.querySelector('.mg');if(!mg)return;const f=DK.f,mw=f[2];
     if(dt&&en>0.04){{mg.style.display='';const op=Math.min(1,en*1.7);const mo=mg.querySelector('.mo'),tg=mg.querySelector('.tg'),th=mg.querySelector('.th'),cl=mg.querySelector('.cl');mo.setAttribute('rx',mw*0.52);tg.setAttribute('rx',mw*0.28);
       const ry=op*mw*0.2*(0.7+0.3*Math.abs(Math.sin(t*23)));mo.setAttribute('ry',Math.max(0.1,ry));mo.style.display=op>0?'':'none';cl.style.display=op>0?'none':'';
       tg.setAttribute('cy',f[1]+ry*0.5);tg.setAttribute('ry',ry*0.35);tg.style.display=op>0.3?'':'none';const tw=mw*0.62*Math.sqrt(Math.max(0,1-0.72*0.72));th.setAttribute('x',f[0]-tw);th.setAttribute('width',2*tw);th.setAttribute('y',f[1]-ry*0.72);th.setAttribute('height',Math.max(2,ry*0.28));th.style.display=op>0.25?'':'none';}}
     else mg.style.display='none';
     const lids=el.querySelector('.lids');if(lids)lids.style.display=(t%3.7)<0.13?'':'none';}});
   const dv=s.view=='desk';document.querySelector('.brand').style.opacity=dv?0:1;document.querySelector('.tag').style.opacity=dv?0:1;$('card').style.top=dv?'26px':'';$('card').style.fontSize=dv?'50px':'';}}
 {{const sc=document.getElementById('scr');if(sc)sc.style.opacity=s.scr?Math.min(0.92,since/0.15):0;}}
 // counter extras
 $('cn1').style.display=s.note==2?'none':'';$('cn2').style.display=s.note==2?'':'none';
 const cnote=s.note==2?$('cn2'):$('cn1');cnote.style.transform=`translateY(${{-30*sm(inV/0.4)+Math.sin(t*2)*6}}px) rotate(${{-4+Math.sin(t*1.5)*2}}deg)`;cnote.style.opacity=s.view=='counter'?Math.min(1,inV/0.25):0;if(s.view!='counter'){{$('cn1').style.display='none';$('cn2').style.display='none';}}
 const c=$('card');if(s.card){{const pp=sm(since/0.22);c.style.opacity=pp;c.style.transform=`scale(${{0.85+0.15*pp}})`;c.innerHTML=s.card;}}else c.style.opacity=0;
 // measuring
 if(s.view=='measure'){{const g=sm(Math.min(1,since/(len*0.8)))*0.78;const x0=170,wR=740;$('scan').style.left=(x0+wR*g-4)+'px';$('pct').style.left=(x0+wR*g)+'px';$('pct').textContent=Math.round(g*100)+'%';}}
 // rows and badges
 ['vA','vB','vX'].forEach(v=>{{if(v!==vid)return;const rs=[...document.querySelectorAll('#'+v+' .row')];
   rs.forEach((r,i)=>{{let st=null;for(let j=vs;j<=k;j++){{if((S[j].rows||0)>i){{st=S[j].a+((S[j].rowAt||{{}})[i]||0)*(S[j].b-S[j].a);break;}}}}
     const a=st==null?0:sm((t-st)/0.3);r.style.opacity=a;r.style.transform=`translateX(${{(1-a)*-60}}px)`;
     const b=r.querySelector('.bd');let bt=null;for(let j=vs;j<=k;j++){{const at=(S[j].badge||{{}})[i];if(at!=null){{bt=S[j].a+at*(S[j].b-S[j].a);break;}}}}
     const ba=bt==null?0:sm((t-bt)/0.2);b.style.opacity=ba;b.style.transform=`scale(${{0.3+0.7*ba+(ba>0&&ba<1?0.25*Math.sin(ba*Math.PI):0)}})`;}});}});
 // reaction
 const rx=$('rx');if(s.react&&pr>(s.reactAt||0)){{const q=sm((pr-(s.reactAt||0))*len/0.2);rx.style.display='block';rx.textContent=s.react;rx.style.left=(s.reactSide=='R'?820:100)+'px';rx.style.top=(big?640:1180)+'px';rx.style.transform=`scale(${{q}})`;}}else rx.style.display='none';
 let ct=s.show;{{const parts=s.show.match(/[^.!?]+[.!?]*\\s*/g)||[s.show];if(ct.length>95&&parts.length>1){{const tot=parts.reduce((a,p)=>a+p.length,0);let acc=0,pick=parts[parts.length-1];
   const groups=[];let cur='';parts.forEach(p=>{{if((cur+p).length>95&&cur){{groups.push(cur);cur=p;}}else cur+=p;}});if(cur)groups.push(cur);
   for(const g of groups){{acc+=g.length;if(pr<=acc/tot){{pick=g;break;}}}}ct=pick.trim();}}}}
 $('cap').innerHTML='<span class="w">'+s.sp+':</span> '+ct.replace(K,'<b>$1</b>');
 $('bar').style.width=(t/T*100)+'%';}};
</script></body></html>"""
    fr = Path('/tmp/rulefr'); fr.mkdir(exist_ok=True)
    for p in fr.glob('*.jpg'): p.unlink()
    (fr / 'reel.html').write_text(H)
    if out is None: return H, total
    asyncio.run(ib.shoot_reel(H, str(fr), secs=round(total, 2)))
    tmp = str(out) + '.tmp.mp4'
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", f"{fr}/%04d.jpg", "-i", str(wav), "-stream_loop", "-1",
                    "-i", str(ROOT / "insta/assets/beat1.m4a"), "-filter_complex",
                    "[1:a]aresample=44100,apad=pad_dur=1[v];[2:a]aresample=44100,volume=0.10[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0,aformat=channel_layouts=stereo[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-t", f"{total:.2f}", "-movflags", "+faststart", tmp], check=True)
    Path(tmp).rename(out)
    ib.add_outro(Path(out), ip.today())
    return total


if __name__ == "__main__":
    eid = sys.argv[1]
    ep = next(e for e in json.loads(EPS.read_text()) if e['id'] == eid)
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / f"insta/out/rule-{eid}.mp4"
    print("reel:", out, round(build(ep, out), 1), "s")
