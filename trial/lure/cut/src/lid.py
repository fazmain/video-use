"""The robot seen from above (A115): the emblem and the two printed marks are taken off its lid. The lid was followed once, picture by picture (lid.npz: for each picture the
affine map from one reference crop to that picture); each mark is filled from its own edges inwards, and gets the fine structure of clean lid beside it"""
from core import *
Z=np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),'lid.npz')); N0=int(Z['N0']); A_=Z['A']
MARKS=[((87,86.5),(24.5,11.5),(-60,8)),((17.3,139.5),(13.8,11.8),(3,-26)),((101.5,139.5),(13.,6.8),(-1,-16))]   # centre, half size, where clean lid lies; pixels of the reference crop
def unmark(f,n,C=Z['C'] if 'C' in Z else None,out=None):
    """C: the shading of the lid at each mark, fitted on every picture and calmed over time (lid_fit.py), so that nothing flickers"""
    M=A_[min(max(n-N0,0),len(A_)-1)].reshape(2,3); L=M[:,:2]; I=np.linalg.inv(L); f=f.astype(np.float32).copy(); soft=cv2.GaussianBlur(f,(0,0),1.4)
    for j,(c,r,sh) in enumerate(MARKS):
        c=(c[0]-(0,2.5,5)[j]*float(sm(n-N0,140,172)),c[1])                    # the curved lid turns away a little at the end
        o=L@np.array(c,float)+M[:,2]; x0,y0=[max(0,int(v)-42) for v in o]; x1,y1=min(f.shape[1],int(o[0])+42),min(f.shape[0],int(o[1])+42)
        if x1-x0<20 or y1-y0<20: continue
        gy,gx=np.mgrid[y0:y1,x0:x1].astype(np.float32); dx,dy=gx-M[0,2],gy-M[1,2]; u=(I[0,0]*dx+I[0,1]*dy-c[0])/r[0]; v=(I[1,0]*dx+I[1,1]*dy-c[1])/r[1]; d=(u**4+v**4)**.25
        p=f[y0:y1,x0:x1]; ring=(d>1.02)&(d<1.6)&(u*r[0]+c[0]<112); B=np.stack([np.ones_like(u),u,v,u*v,v*v],2); X=B[ring]; Y=p[ring]; l=lum(Y); w=(np.abs(l-np.percentile(l,60))<22).astype(np.float32)
        for _ in range(8 if C is None else 0):                                                 # the lid's own shading, a smooth surface through the clean blue around the mark; dark hem, hinges and cable are left out
            k=np.linalg.lstsq(X*w[:,None],Y*w[:,None],rcond=None)[0]; e=np.abs(Y-X@k).max(1); w=np.clip(1-(e/9)**2,0,1)
        if out is not None: out[j]=k
        if C is not None: k=C[min(max(n-N0,0),len(A_)-1),j]
        s_=L@np.array(sh,float); mx,my=gx+np.float32(s_[0]),gy+np.float32(s_[1]); g=cv2.remap(f,mx,my,cv2.INTER_CUBIC)-cv2.remap(soft,mx,my,cv2.INTER_LINEAR)
        k_=(1-sm(d,.86,1.10))[:,:,None]; f[y0:y1,x0:x1]=p*(1-k_)+(B@k+np.clip(g,-5,5))*k_
    return np.clip(f,0,255)
