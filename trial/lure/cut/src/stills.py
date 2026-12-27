"""stills.py outdir name:module:time ...   single frames at full size, exactly as the film would show them"""
import sys, importlib
from core import *
for a in sys.argv[2:]:
    n,m,t=a.split(':'); i=int(round(float(t)*30)); r=importlib.import_module(m).Scene([i/30]).frame(i); im,g=r if isinstance(r,tuple) else (r,1.)
    cv2.imwrite(f'{sys.argv[1]}/{n}.jpg',np.clip(grain(im.astype(np.float32),i,g)+.5,0,255).astype(np.uint8),[1,93]); print(n,flush=True)
