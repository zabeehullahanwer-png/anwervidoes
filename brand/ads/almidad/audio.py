import os,sys,subprocess,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,"..","..")); import make_sfx as S
from cfg import *
SR=48000; rng=np.random.default_rng(5)
def dec(p,af="anull"):
    r=subprocess.run(["ffmpeg","-v","error","-i",p,"-af",af,"-ac","1","-ar","48000","-f","f32le","-"],capture_output=True,check=True).stdout; return np.frombuffer(r,np.float32).astype(np.float64)
L=int(END*SR); dlg=np.zeros(L); vo=np.zeros(L); fx=np.zeros(L); amb=np.zeros(L)
def put(b,x,t,g=1):
    i=int(t*SR); x=x[:max(0,L-i)]; b[i:i+len(x)]+=x*g
def peak(x,db): return x/np.abs(x).max()*10**(db/20)
def fade(x,a=.012,b=.012):
    x=x.copy(); n,m=int(a*SR),int(b*SR); x[:n]*=np.linspace(0,1,n); x[-m:]*=np.linspace(1,0,m); return x
src=dec("../../raw/ad.mp4","highpass=f=75")
for n,(a,b,*_) in enumerate(CUTS):
    a2,b2,t=round(a*FPS)/FPS,min(round(b*FPS),480)/FPS,N[n]/FPS
    if n==3: continue                                   # only the musical sting lives here
    if n==2: b2=6.78                                    # sting starts at 6.83
    if n==4: t+=10.2-a2; a2=10.2                        # sting tail ends at 10.16
    put(dlg,fade(src[int(a2*SR):int(b2*SR)]),t)
v=dec(os.path.join(HERE,"vo.flac"),"highpass=f=75"); act=lambda x:np.sqrt((x[np.abs(x)>.02]**2).mean())
fr=np.concatenate([src[int(12.4*SR):int(14.1*SR)],src[int(17.46*SR):int(19.35*SR)]])
v=v*act(fr)/act(v)*1.12; put(vo,fade(v,.01,.05),VO)
# small corridor reflection so the new line sits in the same place as the old ones
for d,g in((.017,.10),(.031,.07),(.053,.05)): put(vo,v,VO+d,g)
# room tone: office, then corridor
n1=S.lp(rng.normal(0,1,L),.035); n1/=n1.std(); n2=S.lp(rng.normal(0,1,L),.10); n2/=n2.std()
tt=np.arange(L)/SR; k=np.clip((tt-(N[4]/FPS-.15))/.3,0,1); out=np.clip((C0+.4-tt)/.6,0,1)
amb=(n1*(1-k)*.0030+n2*k*.0026)*out*np.clip(tt/.2,0,1)
def step(h):
    d=.16; t=S.t_(d); x=np.sin(2*np.pi*(78+h)*t)*S.env(d,.003,.03)+.55*S.lp(rng.normal(0,1,len(t)),.18)*S.env(d,.001,.018); return x
b1=N[2]/FPS
put(fx,peak(S.page(),-18),b1+.10); put(fx,peak(S.page(),-15),b1+.75); put(fx,peak(S.page(),-22),b1+1.25)
for i in range(3): put(fx,peak(step(-6),-24),b1+1.35+.42*i)
d1=N[3]/FPS+.42; put(fx,peak(S.snap(),-20),d1); put(fx,peak(S.tok(),-26),d1+.06); put(fx,peak(S.thud(),-20),d1+.30)
for i in range(3):
    x=peak(step(8*(i%2)),-20); t=N[4]/FPS+.12+.50*i; put(fx,x,t)
    for d,g in((.045,.25),(.09,.14),(.15,.08)): put(fx,x,t+d,g)
put(fx,peak(S.whoosh(),-21),T0-.12)
for s,g in((1.8,-22),(2.95,-21),(3.2,-21)): put(fx,peak(S.mouse_click(),g),VO+s)
put(fx,peak(S.thud(),-15),VO+3.6); put(fx,peak(S.swoosh(),-23),C0+.05); put(fx,peak(S.mouse_click(),-21),C0+1.05)
sp=dlg+vo; mix=sp+amb+fx
subprocess.run(["ffmpeg","-v","error","-y","-f","f32le","-ar","48000","-ac","1","-i","-","-af","acompressor=threshold=-22dB:ratio=2.2:attack=8:release=140:makeup=1,alimiter=limit=0.9","-ar","48000","mix0.wav"],input=mix.astype(np.float32).tobytes(),check=True)
r=subprocess.run(["ffmpeg","-i","mix0.wav","-af","loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json","-f","null","-"],capture_output=True,text=True).stderr
j=json.loads(r[r.rindex("{"):]); print(j)
g=-14-float(j["input_i"])
def out(g): subprocess.run(["ffmpeg","-v","error","-y","-i","mix0.wav","-af",f"volume={g}dB,aresample=192000,alimiter=limit=0.82:attack=3:release=60:level=false,aresample=48000","-ac","2","-c:a","pcm_s16le","mix.wav"],check=True)
def lufs():
    r=subprocess.run(["ffmpeg","-i","mix.wav","-af","loudnorm=print_format=json","-f","null","-"],capture_output=True,text=True).stderr; return json.loads(r[r.rindex("{"):])
out(g); m=lufs(); g+=-14-float(m["input_i"]); out(g); m=lufs(); print("final",m["input_i"],"LUFS",m["input_tp"],"dBTP")
