# (src_in, src_out, [(t,cx),...], zoom_start, zoom_end, cy)  cx = crop centre (0..1 of source width)
FPS=24; W,H=1280,720; CW=405; M=20
CUTS=[
 (1.50,4.25,[(1.5,.235),(4.25,.215)],1.00,1.05,.5),
 (4.25,6.04,[(4.25,.225),(6.04,.20)],1.18,1.24,.36),
 (6.12,7.96,[(6.12,.755),(6.9,.735),(7.27,.67),(7.6,.605),(7.96,.625)],1.0,1.0,.5),
 (9.04,9.96,[(9.04,.66),(9.96,.60)],1.0,1.04,.5),
 (10.12,11.50,[(10.12,.31),(11.5,.29)],1.0,1.03,.5),
 (11.50,14.30,[(11.5,.84),(11.8,.80),(12.1,.70),(12.6,.62),(13.1,.635),(14.3,.645)],1.0,1.03,.5),
 (14.30,16.875,[(14.3,.30),(16.875,.315)],1.0,1.06,.5),
 (16.875,17.4167,[(16.875,.30),(17.4167,.29)],1.2,1.22,.33),
 (17.4167,20.00,[(17.4167,.67),(18.1,.68),(18.6,.595),(19.1,.56),(19.6,.575),(20.0,.575)],1.0,1.05,.5),
]
import numpy as np
def frames():
    """yield (out_i, src_frame, cx, zoom, cy, cut_no)"""
    o=0
    for n,(a,b,k,z0,z1,cy) in enumerate(CUTS):
        fa,fb=round(a*FPS),min(round(b*FPS),480)
        for f in range(fa,fb):
            t=f/FPS; u=(f-fa)/max(1,fb-fa-1)
            ts=[x for x,_ in k]; cs=[y for _,y in k]
            # smooth cx: average of linear interpolation over a 0.35 s window
            cx=float(np.mean([np.interp(t+d,ts,cs) for d in np.linspace(-.18,.18,13)]))
            yield o,f,cx,z0+(z1-z0)*u,cy,n; o+=1
def left(cx):
    c=min(max(cx*W,CW/2),W-CW/2); return max(0,min(W-CW-2*M,int(round(c-CW/2-M))))
