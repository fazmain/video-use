"""strip.py out.jpg cols w a b [step]   every picture from a to b seconds, straight from the scenes, whatever scene it belongs to"""
import sys, importlib
from core import *
from render import segments
o,c,w,a,b=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5]); st=int(sys.argv[6]) if len(sys.argv)>6 else 1
I=list(range(int(round(a*30)),int(round(b*30))+1,st)); S={}; F=[]; mod={}
for m,x,y in segments():
    for i in I:
        if x<=i<y: mod[i]=m
for m in dict.fromkeys(mod.values()):
    s=importlib.import_module(m).Scene([i/30 for i in I if mod[i]==m])
    for i in I:
        if mod[i]==m: r=s.frame(i); im,g=r if isinstance(r,tuple) else (r,1.); F.append(np.clip(grain(im,i,g),0,255).astype(np.uint8))
print('mean light',[(f'{i/30:.2f}',round(float(f.mean()),1)) for i,f in zip(I,F)])
sheet(F,c,o,[f'{i/30:.2f}' for i in I],w)
