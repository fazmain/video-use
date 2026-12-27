"""peek.py out.jpg cols w module t t t ...   (a:b:n for a run; tN = consecutive frames from t)   look at frames without rendering the film"""
import sys, importlib
from core import *
if __name__=='__main__':
    o,c,w,m=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]; I=[]
    for q in sys.argv[5:]:
        if ':' in q: a,b,n=q.split(':'); I+=[int(round(v*30)) for v in np.linspace(float(a),float(b),int(n))]
        elif '+' in q: a,n=q.split('+'); I+=[int(round(float(a)*30))+k for k in range(int(n))]
        else: I.append(int(round(float(q)*30)))
    M=importlib.import_module(m); s=M.Scene([i/30 for i in I]); F=[]
    for i in I:
        r=s.frame(i); im,g=r if isinstance(r,tuple) else (r,1.0); F.append(np.clip(grain(im,i,g),0,255).astype(np.uint8))
    if len(F)==1: cv2.imwrite(o,F[0])
    else: sheet(F,c,o,[f'{i/30:.2f}' for i in I],w)
