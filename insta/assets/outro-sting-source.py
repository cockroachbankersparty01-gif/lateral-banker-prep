# Original 2.5 s sound logo for the outro: whoosh, impact, bright chord chime
import numpy as np, wave
SR=44100;T=2.5;N=int(SR*T);out=np.zeros(N);rng=np.random.default_rng(5);tt=lambda d:np.arange(int(d*SR))/SR
def add(s,st,a=1):
    i=int(st*SR);n=min(len(s),N-i);out[i:i+n]+=a*s[:n]
t=tt(.35);w=np.cumsum(rng.standard_normal(len(t)));w-=np.convolve(w,np.ones(25)/25,'same');add(w/np.abs(w).max()*(t/.35)**2,0,.35)
t=tt(1.2);add(np.sin(2*np.pi*(70*np.exp(-t*4)+38)*t)*np.exp(-t*4),.1,.8)
m=lambda k:440*2**((k-69)/12)
for j,k in enumerate([72,76,79,84]):
    t=tt(2.0);add(sum(np.sin(2*np.pi*m(k)*h*t)*np.exp(-t*(2+h))/h for h in (1,2,3)),.55+j*.1,.22)
t=tt(.6);add(np.sin(2*np.pi*2637*t)*np.exp(-t*6),1.05,.12)
f=np.minimum(1,(T-np.arange(N)/SR)/.6);out*=f;out=np.tanh(out*1.3);out/=np.abs(out).max()*1.05
d=np.int16(out*32767);x=wave.open('sting.wav','wb');x.setnchannels(2);x.setsampwidth(2);x.setframerate(SR);x.writeframes(np.stack([d,d],1).tobytes());x.close()
