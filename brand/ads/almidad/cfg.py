import json,os
from cuts import *
N=[0]
for a,b,*_ in CUTS: N.append(N[-1]+min(round(b*FPS),480)-round(a*FPS))
def o(src,cut): return N[cut]/FPS+src-round(CUTS[cut][0]*FPS)/FPS
live=N[-1]/FPS; T0=o(19.42,8); VO=T0+.62; C0=VO+4.75; END=C0+3.9
caps=[(o(1.70,0),o(2.6,0),'یہ کیا ہے؟'),(o(2.62,0),o(4.24,0),'حوالہ جات بھی <b>غلط</b> ہیں!'),(o(4.40,1),o(6.04,1),'مقالہ بھی <b>نامکمل</b> ہے!'),
(o(12.36,5),o(13.08,5),'کیا ہوا یار؟'),(o(13.12,5),o(14.28,5),'اتنے پریشان کیوں؟'),(o(14.44,6),o(15.06,6),'وقت کم ہے،'),(o(15.08,6),o(16.87,6),'سر نے پھر مقالہ <b>واپس</b> کر دیا'),
(o(16.88,7),o(17.41,7),'اب کیا کروں؟'),(o(17.42,8),o(18.5,8),'بس اتنی سی بات؟'),(o(18.86,8),T0+.12,'یہ دیکھو!'),
(VO-.03,VO+1.62,'ابھی <b>المداد</b> سے رابطہ کرو'),(VO+1.64,VO+3.6,'کم خرچ میں مقالہ <b>مکمل</b> کر کے'),(VO+3.62,C0+.05,'جمع کراؤ!')]
if __name__=="__main__":
    c=dict(contact=os.environ.get("CONTACT",""),caps=caps,t0=T0,vo=VO,cta=C0,beat=[N[2]/FPS+.35,N[4]/FPS-.1],frames=round(END*FPS))
    json.dump(c,open("cfg.json","w"),ensure_ascii=False); print(live,T0,VO,C0,END,c["beat"])
