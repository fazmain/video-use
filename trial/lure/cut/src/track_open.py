"""Measures, once: how the ice moves (A005) and where the cable is in every picture used (A045). Writes data/open.json"""
from core import *
import sys
out={}
def ice(a,b,ref_t):
    F=load('A005',a,b); G=[cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in F]; mask=np.full(G[0].shape,255,np.uint8); mask[int(.74*720):]=0
    M=[np.eye(3)]
    for g0,g1 in zip(G,G[1:]):
        p=cv2.goodFeaturesToTrack(g0,900,.004,9,mask=mask); q,st,_=cv2.calcOpticalFlowPyrLK(g0,g1,p,None,winSize=(31,31),maxLevel=4); k=st[:,0]==1
        A,inl=cv2.estimateAffinePartial2D(p[k],q[k],method=cv2.RANSAC,ransacReprojThreshold=1.5); M.append(np.vstack([A,[0,0,1]])@M[-1])
    return M
m=ice(46.4,48.95,None); out['crack']=[q[:2].tolist() for q in m]
def cable(a,b):
    F=load('A045',a,b,(1280,720)); R=[]
    for i,f in enumerate(F):
        f=f.astype(np.float32); y=np.minimum(f[:,:,1],f[:,:,2])-f[:,:,0]*1.02; y=np.where(np.abs(f[:,:,1]-f[:,:,2]*1.02)<70,y,0); P=[]
        for r in range(10,600,10):
            row=y[r-3:r+4,150:1000].mean(0); j=int(row.argmax())
            if row[j]>14:
                z=np.where(row>row[j]*.5)[0]; z=z[np.abs(z-j)<60]; P.append((r,150+z.mean(),len(z)))
        P=np.array(P) if P else np.zeros((0,3)); best=None
        if len(P)>8:
            rs=np.random.RandomState(1)
            for _ in range(200):
                i0,i1=rs.choice(len(P),2,False)
                if P[i0,0]==P[i1,0]: continue
                k=(P[i1,1]-P[i0,1])/(P[i1,0]-P[i0,0]); c=P[i0,1]-k*P[i0,0]; e=np.abs(P[:,1]-k*P[:,0]-c)<7; n=e.sum()
                if best is None or n>best[0]: best=(n,e)
            q=P[best[1]]; k,c=np.polyfit(q[:,0],q[:,1],1); R.append([a+i/24,float(c)/1280,float(k*720+c)/1280,float(np.median(q[:,2])),int(best[0])])
        else: R.append([a+i/24,None,None,99,0])
    return R
out['cable']=cable(45.4,46.6)+cable(47.0,51.8)
os.makedirs(os.path.dirname(__file__)+'/data',exist_ok=True); json.dump(out,open(os.path.dirname(__file__)+'/data/open.json','w'))
for r in out['cable']: print([round(v,3) if v is not None else None for v in r])
print(np.array(out['crack'][-1]).round(3))
