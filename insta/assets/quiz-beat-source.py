# Original quiz-reel track (made from scratch): driving beat, ticking countdown, reveal ding. Timed to the quiz-reel layout.
import numpy as np, wave
SR=44100; T=13.0; N=int(SR*T); out=np.zeros(N); rng=np.random.default_rng(11)
m=lambda k:440*2**((k-69)/12); tt=lambda d:np.arange(int(d*SR))/SR
def add(sig,start,amp=1):
    i=int(start*SR); n=min(len(sig),N-i)
    if n>0: out[i:i+n]+=amp*sig[:n]
kick=lambda:(lambda t:np.sin(2*np.pi*(150*np.exp(-t*25)+48)*t)*np.exp(-t*9))(tt(.35))
hat=lambda:(lambda t:np.diff(np.r_[0,rng.standard_normal(len(t))])*np.exp(-t*120))(tt(.05))
clap=lambda:(lambda t:rng.standard_normal(len(t))*np.exp(-t*28))(tt(.2))
def tick(f=1800):
    t=tt(.08); return np.sin(2*np.pi*f*t)*np.exp(-t*60)
def ding():
    t=tt(1.6); return sum(np.sin(2*np.pi*f*t)*np.exp(-t*d)/(i+1) for i,(f,d) in enumerate([(1318,2.5),(1975,3.2),(2637,4),(3951,5)]))
def impact():
    t=tt(1.0); return np.sin(2*np.pi*(60*np.exp(-t*3)+30)*t)*np.exp(-t*3.5)+.5*rng.standard_normal(len(t))*np.exp(-t*14)
def riser(d):
    t=tt(d); y=np.cumsum(rng.standard_normal(len(t))); y-=np.convolve(y,np.ones(30)/30,'same'); return y/np.abs(y).max()*(t/d)**2
beat=0.5; prog=[57,53,48,55]
for b in range(7):
    s=b*2.0; root=prog[b%4]
    for q in range(4):
        tq=s+q*beat
        quiet=4.4<=tq<9.0
        add(kick(),tq,.35 if quiet else .9)
        if not quiet:
            add(hat(),tq+beat/2,.18)
            if q in (1,3): add(clap(),tq,.3)
        for e in (0,1):
            t=tt(.22); add(np.sin(2*np.pi*m(root-12)*t)*np.exp(-t*7),tq+e*beat/2,.15 if quiet else .35)
for k in range(5): add(tick(2000 if k<4 else 2400),4.4+k*0.92,.55); add(tick(1200),4.4+k*0.92+0.46,.25)
add(impact(),0.0,.7); add(impact(),1.2,.45); add(riser(.9),8.1,.3); add(ding(),9.0,.9); add(impact(),9.0,.5)
for i in range(4): add(tick(900),3.0+0.35*i,.35)  # option pops
fade=np.minimum(1,np.minimum(np.arange(N)/SR/0.03,(T-np.arange(N)/SR)/1.0)); out*=fade
out=np.tanh(out/np.abs(out).max()*1.5); out/=np.abs(out).max()*1.05
d=np.int16(out*32767); w=wave.open("qmusic.wav","wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.stack([d,d],1).tobytes()); w.close()
