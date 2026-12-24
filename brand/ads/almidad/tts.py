import os,sys,wave,numpy as np,onnxruntime as ort,time
from tokenizers import Tokenizer
D=os.environ["CHATTERBOX_DIR"].rstrip("/")+"/"
def rd(p):
    w=wave.open(p); return np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
def wr(p,x):
    w=wave.open(p,"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((np.clip(x,-1,1)*32767).astype(np.int16).tobytes()); w.close()
S=lambda n: ort.InferenceSession(D+"onnx/"+n+".onnx",providers=["CPUExecutionProvider"])
tok=Tokenizer.from_file(D+"tokenizer.json"); enc=S("speech_encoder"); emb=S("embed_tokens"); lm=S("language_model_q4"); dec=S("conditional_decoder")
ref=rd("friend_ref.wav")[None]; cond,ptok,xv,pf=enc.run(None,{"audio_values":ref})
def gen(text,seed,temp,ex):
    rng=np.random.default_rng(seed)
    ids=np.array([tok.encode("[hi]"+text).ids],dtype=np.int64)
    pos=np.where(ids>=6561,0,np.arange(ids.shape[1])[None]-1).astype(np.int64)
    inp={"input_ids":ids,"position_ids":pos,"exaggeration":np.array([ex],np.float32)}
    g=[6561]; past={f"past_key_values.{l}.{k}":np.zeros((1,16,0,64),np.float32) for l in range(30) for k in("key","value")}
    for i in range(280):
        e=emb.run(None,inp)[0]
        if i==0: e=np.concatenate((cond,e),1); att=np.ones((1,e.shape[1]),np.int64)
        lo,*pr=lm.run(None,dict(inputs_embeds=e,attention_mask=att,**past)); s=lo[0,-1].astype(np.float64)
        u=np.unique(g); s[u]=np.where(s[u]<0,s[u]*1.25,s[u]/1.25)
        if temp>0:
            s=s/temp; p=np.exp(s-s.max()); p/=p.sum(); p[p<0.05*p.max()]=0; p/=p.sum(); n=int(rng.choice(len(p),p=p))
        else: n=int(s.argmax())
        g.append(n)
        if n==6562: break
        inp["input_ids"]=np.array([[n]],np.int64); inp["position_ids"]=np.array([[i+1]],np.int64)
        att=np.concatenate([att,np.ones((1,1),np.int64)],1); past=dict(zip(past,pr))
    st=np.array([g[1:-1] if g[-1]==6562 else g[1:]],np.int64)
    w=dec.run(None,{"speech_tokens":np.concatenate([ptok,st],1),"speaker_embeddings":xv,"speaker_features":pf})[0].squeeze()
    return w
if __name__=="__main__":
    T="अभी अल-मिदाद से राब्ता करो, और कम ख़र्च में मक़ाला मुकम्मल करके जमा कराओ!"
    print(tok.encode("[hi]"+T).tokens)
    for i,(seed,temp,ex) in enumerate([(0,0,.5),(1,.7,.5),(2,.7,.6),(3,.8,.5),(4,.6,.4),(5,.7,.5)]):
        t=time.time(); w=gen(T,seed,temp,ex); wr(f"v{i}.wav",w)
        x2=enc.run(None,{"audio_values":w[None].astype(np.float32)})[2].ravel(); x1=xv.ravel()
        print(i,round(len(w)/24000,2),"s sim",round(float(x1@x2/np.linalg.norm(x1)/np.linalg.norm(x2)),3),"took",round(time.time()-t,1),flush=True)
