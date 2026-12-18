# Original energetic track made from scratch for the Reel: 120 bpm, hits synced to the cuts
import numpy as np, wave
SR=44100; T=15.0; N=int(SR*T); out=np.zeros(N); beat=0.5
rng=np.random.default_rng(7); m=lambda k:440*2**((k-69)/12)
def add(sig,start,amp=1):
    i=int(start*SR); n=min(len(sig),N-i)
    if n>0: out[i:i+n]+=amp*sig[:n]
def tt(d): return np.arange(int(d*SR))/SR
def kick():
    t=tt(.35); return np.sin(2*np.pi*(150*np.exp(-t*25)+48)*t)*np.exp(-t*9)
def clap():
    t=tt(.2); return rng.standard_normal(len(t))*np.exp(-t*28)*(1+np.sin(2*np.pi*1200*t))*.5
def hat():
    t=tt(.05); x=rng.standard_normal(len(t)); return np.diff(np.r_[0,x])*np.exp(-t*120)
def saw(f,d):
    t=tt(d); return sum(np.sin(2*np.pi*f*k*t)/k for k in range(1,9))
def impact():
    t=tt(1.2); return (np.sin(2*np.pi*(60*np.exp(-t*3)+30)*t)*np.exp(-t*3.5)+.6*rng.standard_normal(len(t))*np.exp(-t*14))
def riser(d):
    t=tt(d); x=rng.standard_normal(len(t)); y=np.cumsum(x); y-=np.convolve(y,np.ones(30)/30,'same'); return y/np.abs(y).max()*(t/d)**2
prog=[(57,[69,72,76]),(53,[69,72,77]),(48,[67,72,76]),(55,[67,71,74])]
for b in range(int(T/2)+1):
    root,ch=prog[b%4]; s=b*2.0
    for q in range(4):
        add(kick(),s+q*beat,.9)
        add(hat(),s+q*beat+beat/2,.18)
        if q in (1,3): add(clap(),s+q*beat,.35)
        # bass on 8ths
        for e in (0,1):
            t=tt(.22); add(np.sin(2*np.pi*m(root-12)*t)*np.minimum(1,t/.005)*np.exp(-t*7)+.3*np.sin(2*np.pi*m(root)*t)*np.exp(-t*9),s+q*beat+e*beat/2,.38)
    # stab chords on off-beats
    for q in (0.75,1.75,2.5,3.5):
        for k in ch: add(saw(m(k),.18)*np.exp(-tt(.18)*14),s+q*beat,.05)
    # pluck melody
    mel=[ch[0],ch[1],ch[2],ch[1]+12-12,ch[2],ch[1],ch[0],ch[2]]
    for j,k in enumerate(mel): t=tt(.2); add((np.sin(2*np.pi*m(k+12)*t)+.3*np.sin(2*np.pi*m(k+24)*t))*np.exp(-t*12),s+j*beat/2,.09)
for h in (0.1,3.05,5.55,9.05,11.85): add(impact(),h,.7)
for h in (3.05,5.55,9.05,11.55): add(riser(1.0),h-1.0,.25)
# sidechain-ish pump
pump=1-.35*np.exp(-((np.arange(N)/SR)%beat)*14); out*=pump
fade=np.minimum(1,np.minimum(np.arange(N)/SR/0.05,(T-np.arange(N)/SR)/1.2)); out*=fade
out=np.tanh(out/np.abs(out).max()*1.6); out/=np.abs(out).max()*1.05
d=np.int16(out*32767); w=wave.open("music2.wav","wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.stack([d,d],1).tobytes()); w.close()
