import sys,os,numpy as np,onnxruntime as ort
from PIL import Image
from cuts import *
k=int(sys.argv[1]); o=ort.SessionOptions(); o.intra_op_num_threads=1
s=ort.InferenceSession(os.environ["SR_MODEL"],o,providers=["CPUExecutionProvider"]); nm=s.get_inputs()[0].name
for i,f,cx,z,cy,n in list(frames())[k::4]:
    L=left(cx); p=f"sr/{f:04d}_{L}.jpg"
    if os.path.exists(p): continue
    im=Image.open(f"src/{f+0:04d}.png").convert("RGB").crop((L,0,L+CW+2*M,H))
    q=im if n==0 else im.resize((round(im.width*2/3),480),Image.LANCZOS)   # 2/3 input: same detail, half the time
    y=s.run(None,{nm:np.asarray(q).astype(np.float32).transpose(2,0,1)[None]/255})[0][0]
    Y=Image.fromarray((y.clip(0,1).transpose(1,2,0)*255).astype(np.uint8)).resize(((CW+2*M)*3,H*3),Image.LANCZOS)
    b=im.resize(Y.size,Image.LANCZOS); Image.blend(b,Y,.70).save(p+".tmp","JPEG",quality=95,subsampling=0); os.rename(p+".tmp",p)
print("done",k)
