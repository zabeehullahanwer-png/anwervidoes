"""python3 compose.py [--still t1,t2,..]  -> base (SR crops + grade) + overlay PNGs -> mp4"""
import sys,os,subprocess,numpy as np
from PIL import Image,ImageFilter,ImageDraw
from cfg import *
OW,OH=1080,1920; F=list(frames()); TOT=round(END*FPS)
yy,xx=np.mgrid[0:OH,0:OW]; vig=1-.30*np.clip(((xx/OW-.5)**2*1.5+(yy/OH-.46)**2*1.5)-.10,0,1)
low=np.clip((np.arange(OH)-1180)/420,0,1)[:,None]*.34; vig=(vig*(1-low))[...,None].astype(np.float32)   # darker floor under the captions
lut=np.linspace(0,1,256); lut=lut+.055*np.sin((lut-.5)*2*np.pi)*1.0+.012; LUT=np.clip(lut,0,1).astype(np.float32)
rng=np.random.default_rng(3); grain=[rng.normal(0,1.6/255,(OH,OW,1)).astype(np.float32) for _ in range(6)]
def base(i):
    _,f,cx,z,cy,n=F[min(i,len(F)-1)]; L=left(cx); im=Image.open(f"sr/{f:04d}_{L}.jpg")
    w=CW/z; h=H/z; c=min(max(cx*W,CW/2),W-CW/2)
    x0=min(max(c-w/2-L,0),CW+2*M-w); y0=min(max(cy*H-h/2,0),H-h)
    im=im.resize((OW,OH),Image.LANCZOS,box=(x0*3,y0*3,(x0+w)*3,(y0+h)*3))
    a=LUT[np.asarray(im)]; g=a.mean(2,keepdims=True); a=g+(a-g)*1.08
    if n<=3: a=a*np.array([1.05,1.04,1.02],np.float32)            # lift the dim office a little
    return a
last=None
def frame(i):
    global last
    t=i/FPS; k=(t-T0)/.45
    if i<len(F): a=base(i)
    else:
        if last is None: last=base(len(F)-1)
        a=last
    if k>0:                                                        # behind the phone: soft, dark corridor
        k=min(k,1); im=Image.fromarray((a.clip(0,1)*255).astype(np.uint8)); a=np.asarray(im.filter(ImageFilter.GaussianBlur(26*k))).astype(np.float32)/255*(1-.42*k)
    a=(a*vig+grain[i%6]).clip(0,1); im=Image.fromarray((a*255+.5).astype(np.uint8)).convert("RGBA")
    p=f"ov/{i:04d}.png"
    if os.path.exists(p): im.alpha_composite(Image.open(p).convert("RGBA"))
    return im.convert("RGB")
if __name__=="__main__":
    if sys.argv[1]=="--still":
        for t in sys.argv[2].split(","): frame(round(float(t)*FPS)).save(f"st_{t}.jpg",quality=90)
    else:
        a,b,o=int(sys.argv[1]),min(int(sys.argv[2]),TOT),sys.argv[3]
        p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1080x1920","-r","24","-i","-","-vf","scale=out_color_matrix=bt709:out_range=tv","-c:v","libx264","-crf","10","-preset","veryfast","-pix_fmt","yuv420p","-threads","1",o],stdin=subprocess.PIPE)
        for i in range(a,b): p.stdin.write(frame(i).tobytes())
        p.stdin.close(); p.wait(); print(o,b-a)
