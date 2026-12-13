# 根据 out/sfx.json（render.py 导出的音效时间点）合成音效 → out/audio.wav
import json, numpy as np, wave
from scipy.signal import butter, lfilter
d=json.load(open('out/sfx.json')); SR=44100; N=int(SR*d['dur'])
L=np.zeros(N); R=np.zeros(N); rng=np.random.default_rng(3)
def bp(x,lo,hi,o=2):
    b,a=butter(o,[lo/(SR/2),min(hi/(SR/2),.99)],'band');return lfilter(b,a,x)
def hp(x,f):b,a=butter(2,f/(SR/2),'high');return lfilter(b,a,x)
def lp(x,f):b,a=butter(2,f/(SR/2),'low');return lfilter(b,a,x)
def env(n,atk,dec):t=np.arange(n)/SR;return np.minimum(t/atk,1)*np.exp(-t*dec)
def add(t,s,g=1,pan=0):
    i=int(t*SR);s=s[:max(0,N-i)];l=np.sqrt((1-pan)/2);r=np.sqrt((1+pan)/2)
    L[i:i+len(s)]+=s*g*l;R[i:i+len(s)]+=s*g*r
def key(v=.5,soft=0):
    n=int(.14*SR);t=np.arange(n)/SR
    hit=bp(rng.standard_normal(n),1800,7000)*env(n,.0005,140)
    thock=np.sin(2*np.pi*(140+v*40)*t)*env(n,.001,45)*.9
    clack=bp(rng.standard_normal(n),600,2200)*env(n,.0008,70)*.7
    rattle=np.zeros(n);k=int(.035*SR);rattle[k:]=bp(rng.standard_normal(n-k),2500,6000)*env(n-k,.001,180)*.35
    return (hit*1.2+thock+clack+rattle)*(.35 if soft else 1)
def space():
    n=int(.1*SR);return bp(rng.standard_normal(n),300,1500)*env(n,.001,60)*.7+np.sin(2*np.pi*110*np.arange(n)/SR)*env(n,.001,40)*.5
def ratchet(dur):
    n=int(dur*SR);s=np.zeros(n);step=int(.032*SR)
    for k in range(0,n,step):
        m=min(int(.03*SR),n-k);s[k:k+m]+=bp(rng.standard_normal(m),1500,5000)*env(m,.0005,200)*(.6+.4*rng.random())
    return s+lp(rng.standard_normal(n),900)*.25*np.sin(np.linspace(0,np.pi,n))
def ret():
    n=int(.45*SR);t=np.arange(n)/SR
    zip_=bp(rng.standard_normal(n),800,4000)*np.sin(np.linspace(0,np.pi,n))**.5*.5
    clunk=np.zeros(n);k=int(.36*SR);m=n-k;clunk[k:]=(np.sin(2*np.pi*90*t[:m])*1.2+bp(rng.standard_normal(m),400,2000))*env(m,.001,35)
    return zip_+clunk
def ding():
    n=int(2.2*SR);t=np.arange(n)/SR
    return sum(a*np.sin(2*np.pi*f*t)*np.exp(-t*dk) for f,a,dk in[(2637,1,2.2),(5274,.35,4),(3951,.25,3.2),(7120,.15,6)])
def stamp():
    n=int(.25*SR);t=np.arange(n)/SR
    return np.sin(2*np.pi*70*t)*env(n,.001,22)*1.3+lp(rng.standard_normal(n),1200)*env(n,.001,40)*.8+bp(rng.standard_normal(n),2000,6000)*env(n,.001,90)*.3
def swish():
    n=int(.35*SR);return bp(rng.standard_normal(n),900,5000)*np.sin(np.linspace(0,np.pi,n))**2*.6
def drop():
    n=int(.18*SR);return lp(rng.standard_normal(n),1500)*env(n,.001,45)*.9+np.sin(2*np.pi*120*np.arange(n)/SR)*env(n,.001,40)*.5
def box():
    n=int(.4*SR);t=np.arange(n)/SR;return np.sin(2*np.pi*85*t)*env(n,.002,14)*1.2+lp(rng.standard_normal(n),700)*env(n,.001,25)
def riffle():
    n=int(.5*SR);s=np.zeros(n)
    for k in np.linspace(0,.4,7):i=int(k*SR);m=int(.05*SR);s[i:i+m]+=bp(rng.standard_normal(m),1500,7000)*env(m,.001,90)
    return s*.8
def tape():
    n=int(.28*SR);x=bp(rng.standard_normal(n),1200,8000)
    crackle=(rng.random(n)<.02)*rng.standard_normal(n)*3
    return (x*.5+hp(crackle,2000))*np.sin(np.linspace(0,np.pi,n))**.6*.8
def pop():
    n=int(.12*SR);t=np.arange(n)/SR;f=900*np.exp(-t*30)+300;return np.sin(2*np.pi*np.cumsum(f)/SR)*env(n,.001,30)*.8
def pencil(dur):
    n=int(dur*SR);x=bp(rng.standard_normal(n),2500,8000)
    return x*(.5+.5*np.abs(np.sin(np.linspace(0,dur*14*np.pi,n))))*.35
def shutter():
    n=int(.16*SR);s=np.zeros(n);m=int(.03*SR)
    for k in [0,int(.07*SR)]:s[k:k+m]+=bp(rng.standard_normal(m),1000,7000)*env(m,.0005,150)
    return s*1.2
G={'key':.55,'space':.4,'feed':.5,'ret':.5,'ding':.32,'stamp':.6,'swish':.4,'drop':.45,'box':.6,'riffle':.5,'tape':.45,'pop':.35,'pencil':.5,'shutter':.6}
F={'space':space,'ret':ret,'ding':ding,'stamp':stamp,'swish':swish,'drop':drop,'box':box,'riffle':riffle,'tape':tape,'pop':pop,'shutter':shutter}
for e in d['sfx']:
    n=e['name'];t=e['t'];pan=float(rng.uniform(-.35,.35))
    if n=='key':s=key(e.get('v',.5),e.get('soft',0));pan=float(rng.uniform(-.15,.15))
    elif n=='feed':s=ratchet(e['d'])
    elif n=='pencil':s=pencil(e['d'])
    else:s=F[n]()
    add(t,s,G[n],pan)
# 拼贴阶段开始后的八音盒旋律 + 很轻的房间底噪
D=d['T']['D']
room=lp(rng.standard_normal(N),400)*.012;L+=room;R+=room
mel=[784,659,587,523,587,659,784,880,784,659,523,587,659,587,523,392]
for i,k in enumerate(np.arange(D-.2,d['dur']-1.2,.3)):
    f=mel[i%len(mel)];n=int(1.6*SR);t=np.arange(n)/SR
    s=(np.sin(2*np.pi*f*t)+.4*np.sin(2*np.pi*2*f*t)+.15*np.sin(2*np.pi*3.01*f*t))*np.exp(-t*3)
    add(k,s,.06*min(1,(k-D+.4)/1.2),pan=float(np.sin(i)*.4))
    if i%4==0:add(k,np.sin(2*np.pi*f/2*t)*np.exp(-t*2),.05)
st=np.stack([L,R],1)
fade=np.ones(N);m=int(1.0*SR);fade[-m:]=np.linspace(1,0,m);st*=fade[:,None]
st=np.tanh(st/np.max(np.abs(st))*1.4)/np.tanh(1.4)*.9
w=wave.open('out/audio.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((st*32767).astype(np.int16).tobytes());w.close()
print('ok',d['dur'])
