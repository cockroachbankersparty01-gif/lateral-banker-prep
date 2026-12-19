# Original 4.6 s sound logo for the Reel ending (made from scratch): soft whoosh, logo chime, features ticks, welcome chime
import numpy as np, wave
SR=44100;T=4.6;N=int(SR*T);out=np.zeros(N);rng=np.random.default_rng(5);tt=lambda d:np.arange(int(d*SR))/SR
def add(s,st,a=1):
    i=int(st*SR);n=min(len(s),N-i);out[i:i+n]+=a*s[:n]
m=lambda k:440*2**((k-69)/12)
def chord(ks,st,a,dec=1.6):
    for j,k in enumerate(ks):
        t=tt(2.2);add(sum(np.sin(2*np.pi*m(k)*h*t)*np.exp(-t*(dec+h))/h for h in (1,2,3)),st+j*.07,a)
t=tt(.4);w=np.cumsum(rng.standard_normal(len(t)));w-=np.convolve(w,np.ones(25)/25,'same');add(w/np.abs(w).max()*(t/.4)**2,0,.25)
t=tt(1.0);add(np.sin(2*np.pi*(70*np.exp(-t*4)+38)*t)*np.exp(-t*4),.12,.6)
chord([72,76,79],.3,.2)
for x in (1.3,1.65,2.0): t=tt(.12);add(np.sin(2*np.pi*1760*t)*np.exp(-t*30),x,.18)
t=tt(.4);w=np.cumsum(rng.standard_normal(len(t)));w-=np.convolve(w,np.ones(25)/25,'same');add(w/np.abs(w).max()*(t/.4)**2,2.95,.18)
chord([76,79,84,88],3.35,.2,1.2)
t=tt(.5);add(np.sin(2*np.pi*2637*t)*np.exp(-t*6),3.9,.1)
f=np.minimum(1,(T-np.arange(N)/SR)/.5);out*=f;out=np.tanh(out*1.3);out/=np.abs(out).max()*1.05
d=np.int16(out*32767);x=wave.open('/tmp/sting.wav','wb');x.setnchannels(2);x.setsampwidth(2);x.setframerate(SR);x.writeframes(np.stack([d,d],1).tobytes());x.close()
