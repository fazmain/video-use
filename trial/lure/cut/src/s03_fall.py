"""Scene 3: the endless animal. Nine animals pinned end to end, and a camera that falls along them. 13.219 - 34.406 (the last eye runs on under scene 4)"""
from core import *
from scipy.ndimage import gaussian_filter1d as gf
T0,T1=13.219,34.406; SW,SH=960,540                         # all positions are in a 960x540 picture; the pictures themselves are full size
E=[
 dict(c='A098',t=49.7,t2=50.8,r=.4,a=(.70,.02),b=(.590,.575),ma='fix',mb='fix',s=1.0,wa=40,wb=9,tp=16,big=30,ov=0,k=dict(floor=14,gain=1.9)),
 dict(c='A004',t=9.6,t2=12.4,r=.7,a=(.39,.23),b=(.47,.985),ma='tipw',mb='row',s=.62,wa=60,wb=20,tp=10,big=150,ov=70,k=dict(floor=4,thr=1.1,gain=1.15)),
 dict(c='A101',t=44.7,t2=46.1,r=.3,a=(.352,.145),b=(.398,.985),ma='tip',mb='row',s=.75,wa=14,wb=16,tp=16,big=60,ov=12,k=dict(floor=8,gain=1.35)),
 dict(c='A027',t=60.05,t2=61.95,r=.4,a=(.555,0.02),b=(.514,.985),ma='row',mb='row',s=.95,wa=12,wb=16,tp=90,big=110,ov=12,k=dict(floor=6,gain=1.35)),
 dict(c='A079',t=34.0,t2=35.9,r=.4,a=(.54,.16),b=(.51,.985),ma='tip',mb='row',s=.80,wa=40,wb=16,tp=70,big=130,ov=14,k=dict(floor=10,gain=1.1)),
 dict(c='A023',t=34.0,t2=36.85,r=.5,a=(.785,0.02),b=(.68,.80),ma='row',mb='btip',s=.95,wa=30,wb=14,tp=230,big=170,ov=52,fade=64,k=dict(floor=6,thr=.5,gain=1.15)),
 dict(c='A024',t=6.6,t2=9.7,r=.6,a=(.405,.165),b=(.52,.93),ma='tip',mb='row',s=.80,wa=16,wb=16,tp=20,big=70,ov=14,k=dict(floor=6,thr=1.1,gain=1.35)),
 dict(c='A123',t=14.8,t2=17.75,r=.6,a=(.555,.27),b=(.52,.985),ma='tip',mb='row',s=.80,wa=14,wb=14,tp=26,big=60,ov=14,pair=(250,775),k=dict(floor=10,thr=1.1,gain=1.35)),
 dict(c='A099',t=23.4,t2=27.8,r=1.0,a=(.55,.20),b=(.52,.995),ma='tip',mb='fix',s=.95,wa=14,wb=170,tp=24,big=170,ov=60,k=dict(floor=14,thr=1.12,gain=1.35)),
]
# t (on a kick), place on the body (animal number + fraction), closeness (1 = one animal per screen), tilt in degrees
CAM=[(13.219,.50,1.75,-20),(14.156,1.25,1.1,-8),(14.906,1.33,2.5,14),(15.656,1.9,.9,-20),(16.219,2.35,2.1,-32),(17.156,2.62,1.6,24),
(17.906,3.1,.95,40),(18.656,3.5,2.1,72),(19.219,3.75,1.9,96),(20.156,3.4,.42,30),(20.906,4.2,1.4,-24),(21.656,4.35,2.0,-58),(22.406,4.45,2.0,-84),(23.156,4.85,1.0,-30),
(23.906,4.6,.215,-62),(24.656,5.25,.95,12),(25.219,5.85,1.2,52),(26.156,6.35,2.0,96),(26.906,6.85,.95,130),(27.469,7.2,2.2,168),(28.406,7.3,2.8,205),(29.156,6.5,.34,236),(29.906,7.55,1.5,285),
(30.656,7.15,2.4,322),(31.219,7.85,1.7,350),(32.156,8.0,1.05,372),(32.906,8.10,1.9,364),(33.656,8.212,2.32,359),(34.219,8.212,2.6,366)]
hs=[c[0] for c in CAM]
def _centroid(g,row,x0,win):
    r=slice(max(0,int(row)-5),min(SH,int(row)+6)); l,h=int(max(0,x0-win)),int(min(SW,x0+win)); v=g[r,l:h].mean(0); v=np.clip(v-v.max()*.45,0,None)
    return l+(v*np.arange(h-l)).sum()/v.sum() if v.sum()>0 else x0
def pair(e,fr_,A,B):
    """two feelers that end apart in open water: only their solid part is used, stretched to the old length, and drawn together so that both arrive at the same point"""
    q=fr_.shape[2]/SW; dy,y1=e['pair']; L=[]; ys=np.arange(fr_.shape[1])
    for f,(ax,ay) in zip(fr_,A):
        g=cv2.GaussianBlur(key(f,**e['k']),(0,0),1.2); m=(g[:,:,2]>95)&(g[:,:,0]<.72*g[:,:,1])&(g[:,:,1]>.45*g[:,:,2]); r0=int(ay*q+dy); P=[]
        for y in range(r0+10,y1,3):
            x=np.flatnonzero(m[y,int(ax*q)-190:int(ax*q)+90])
            if len(x)>8: P.append((y,x[0]+int(ax*q)-190,x[-1]+int(ax*q)-190))
        P=np.array(P,float); c=[np.poly1d(np.polyfit((P[:,0]-700)/200,P[:,j],2)) for j in(1,2)]; L.append([c[0]((ys-700)/200)+9,c[1]((ys-700)/200)-7])
    L=gf(np.array(L),4,axis=0); out=[]; X_=np.arange(fr_.shape[2],dtype=np.float32)[None]; Y_=ys.astype(np.float32); end=B[0][1]*q
    for i,(ax,ay) in enumerate(A):
        r0=ay*q+dy; k=(end-r0)/(y1-r0); u=np.clip((Y_-r0)/(end-r0),0,1.2); src=np.where(Y_<r0,Y_,r0+(end-r0)*(u*(1/k)+(1-1/k)*u*(1-u)**2)); a,b=[np.interp(src,ys,L[i][j]) for j in(0,1)]; mid=(a+b)/2; w=sm(u,.30,.97)
        sl=np.maximum(0,(mid-a)-6)*w; sr=np.maximum(0,(b-mid)-5)*w; my=np.repeat(src[:,None].astype(np.float32),X_.shape[1],1)
        out.append(((X_-sl[:,None]).astype(np.float32),(X_+sr[:,None]).astype(np.float32),my,sm(X_,mid[:,None]-1.2,mid[:,None]+1.2)[:,:,None])); B[i]=(np.interp(end-4,ys,mid)/q+3.6,B[i][1])
    return out,gf(B,2,axis=0)
def prepare(e):
    """key every picture, follow its two ends, cut the animal out with a sleeve that is narrow at the ends; stored full size, cropped"""
    f0=CACHE+f"cache/fall_{e['c']}.npz"
    if os.path.exists(f0) and os.path.getmtime(f0)>os.path.getmtime(__file__)-1e9:
        try: z=np.load(f0); return z
        except Exception: pass
    fr_=load(e['c'],e['t'],e['t2']); h0,w0=fr_.shape[1:3]; q=w0/SW; A=[];B=[]; ax,ay=e['a'][0]*SW,e['a'][1]*SH; bx,by=e['b'][0]*SW,e['b'][1]*SH
    for f in fr_:
        m=key(cv2.resize(f,(SW,SH),interpolation=cv2.INTER_AREA),**e['k']).max(2)
        if e['ma']!='fix':                                 # specks of snow must not be taken for the end of an animal
            n_,l_,st_,_=cv2.connectedComponentsWithStats((m>45).astype(np.uint8)); keep=np.zeros(n_,np.float32); keep[1:]=st_[1:,4]>220; m=m*keep[l_]
        if e['ma'] in('tip','tipw'):
            win=60 if e['ma']=='tip' else 90; l=int(max(0,ax-win)); sub=m[:,l:int(ax+win)]; rows=[r for r in np.where((sub>70).sum(1)>=3)[0] if abs(r-ay)<60]
            if rows: ay=.7*ay+.3*rows[0]; ax=.6*ax+.4*_centroid(m,rows[0]+6,ax,win)
        elif e['ma']=='row': ax=.6*ax+.4*_centroid(m,ay,ax,70)
        if e['mb']=='row': bx=.6*bx+.4*_centroid(m,by,bx,60)
        elif e['mb']=='btip':
            l=int(max(0,bx-70)); sub=m[:,l:int(bx+70)]; rows=[r for r in np.where((sub>60).sum(1)>=3)[0] if abs(r-by)<70]
            if rows: by=.7*by+.3*rows[-1]; bx=.6*bx+.4*_centroid(m,rows[-1]-5,bx,60)
        A.append((ax,ay)); B.append((bx,by))
    A=gf(np.array(A),4,axis=0); B=gf(np.array(B),4,axis=0); mp=None
    if e.get('pair'): mp,B=pair(e,fr_,A,B)
    gy,gx=np.mgrid[0:h0,0:w0].astype(np.float32); gy=(gy+.5)/q-.5; gx=(gx+.5)/q-.5; out=[]
    for j_,(f,(ax,ay),(bx,by)) in enumerate(zip(fr_,A,B)):
        g=key(f,**e['k'])
        if mp: l_,r_,y_,w_=mp[j_]; g=cv2.remap(g,l_,y_,cv2.INTER_CUBIC)*(1-w_)+cv2.remap(g,r_,y_,cv2.INTER_CUBIC)*w_
        ay2=ay-(8 if e['ma']!='row' else 0); v=gy-ay2; v1=by-gy; axis=ax+(bx-ax)*np.clip(v/(by-ay2),0,1); tp=e['tp']/e['s']
        ta=sm(v,0,tp); tb=sm(v1,0,tp); wa,wb,bg=[z/e['s'] for z in (e['wa'],e['wb'],e['big'])]
        hw=np.minimum(wa+(bg-wa)*ta,wb+(bg-wb)*tb); soft=8+24*np.minimum(ta,tb); cxl=np.where(v<v1,ax+(axis-ax)*ta,bx+(axis-bx)*tb)
        m=np.clip((hw-np.abs(gx-cxl))/soft,0,1)*sm(v,-4,e.get('fade',8))*np.clip((v1+4)/16,0,1)
        out.append((g*m[:,:,None]).clip(0,255).astype(np.uint8))
    out=np.array(out); mx=out.max((0,3)); r=np.where(mx.max(1)>3)[0]; c=np.where(mx.max(0)>3)[0]; y0,y1,x0,x1=r[0],r[-1]+1,c[0],c[-1]+1
    os.makedirs(CACHE+'cache',exist_ok=True); np.savez(f0,K=out[:,y0:y1,x0:x1],A=A,B=B,o=np.array([x0,y0,q])); return np.load(f0)
# Joins that let go when the two animals move apart. Where an end really is, measured by hand picture by picture: (picture, x, y) from the followed end (A or B), in pixels of the stored picture
TIP24=[(0,-2,8),(3,36,-7),(6,26,-10),(9,8,3),(12,7,10),(15,12,9),(18,18,1),(21,16,-10),(24,14,-14),(30,16,-12),(39,15,-10),(42,14,-6),(45,6,-3),(48,18,-8),(51,24,5),(54,40,23),(57,30,29),(60,27,1),(63,28,-16),(66,17,-15),(69,8,-10),(72,-1,-4),(75,-7,0),(78,-10,-4),(81,-17,-5),(84,-22,-9),(87,-25,-10),(90,-36,-6),(93,-41,-5)]
TAIL23=[(42,11,-50),(48,5,-50),(54,2,-46),(60,3,-48),(66,2,-46),(72,-6,-48),(78,-5,-46),(85,-4,-50)]
POLE04=[(0,-53,208),(5,-69,201),(11,-83,180),(16,-83,168),(22,-84,141),(28,-69,109),(33,-51,63),(39,-47,36),(45,-43,31)]
EYE99=[(58.3,-49.7,222.4),(62.2,-51.9,222.7),(66.1,-54.4,222.8),(70,-54.6,223),(73.9,-56.7,224),(78.7,-58,223.6)]
# from, to, animal whose end is bent (its number, which end, where its tip really is, how much of it bends), the animal it must reach (number, end, where), length of the fade at the tip
BENDS=[(14.906,16.45,0,'B',[(0,9,-6)],260,1,'A',POLE04,0),(23.906,24.656,0,'B',[(0,9,-6)],260,1,'A',POLE04,0),(25.219,26.95,6,'A',TIP24,215,5,'B',TAIL23,26),(29.156,34.4,7,'B',[(0,-9,0)],300,8,'A',[(0,10,60)],0)]
def spot(e,T,end,k,u):
    """a hand-measured point in the picture k+u of an animal, in its own 960x540 frame"""
    T=np.array(T,float); x=k+u; return e[end][k]*(1-u)+e[end][k+1]*u+np.array([np.interp(x,T[:,0],T[:,1]),np.interp(x,T[:,0],T[:,2])])/e['o'][2]
R2=lambda a:np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
class Scene:
    def __init__(s,ts):
        s.e=[]
        for e in E:
            z=prepare(e); s.e.append(dict(e,K=z['K'],A=z['A'],B=z['B'],o=z['o'],F=props(e['c'])[2],m={}))
    def at(s,e,t):                                         # back and forth inside the clean range
        N=len(e['K'])-1; q=(t*e['r']*e['F'])%(2*N); q=q if q<=N else 2*N-q; k=min(int(q),N-1); u=q-k; return k,u,e['A'][k]*(1-u)+e['A'][k+1]*u,e['B'][k]*(1-u)+e['B'][k+1]*u
    def pic(s,e,k,u):
        """the animal between two of its frames, moved by optical flow"""
        c=(k,round(u,2))
        if e['m'].get('c')!=c: e['m']=dict(c=c,p=np.clip(tween(e['K'][k],e['K'][k+1],u,.5),0,255).astype(np.uint8))
        return e['m']['p']
    def chain(s,t):
        """the body hangs, but it sways: every animal leans a little later than the one above"""
        J=[np.zeros(2)]; X_=[]; n=len(s.e); d0=None
        for j,e in enumerate(s.e):
            k,u,a,b=s.at(e,t+j*.37); lean=.34*math.sin(1.15*j-.85*(t-T0)+.4)*(1 if 0<j<n-1 else .45); d=(b-a)*e['s']; Rm=R2(lean); p=J[-1].copy()
            if j: p=p-d0*e['ov']
            dd=Rm@d; d0=dd/np.linalg.norm(dd); X_.append((k,u,a,Rm*e['s'],p)); J.append(p+dd)
        return X_,J
    def bend(s,j,t,Xs):
        """the last part of an animal is bent so that its tip lies inside the end of its neighbour; the rest of it does not move. Both source pictures are bent before
        they are tweened, so that a tip that flicks from one to the next stays one tip. Returns the picture and the border it was given"""
        for t0,t1,j_,end,T,R,n,nend,G,fade in BENDS:
            if j!=j_ or not t0<=t<t1: continue
            e=s.e[j]; k,u,sa,Rm,p=Xs[j]; k2,u2,sa2,Rm2,p2=Xs[n]; g=p2+Rm2@(spot(s.e[n],G,nend,k2,u2)-sa2); b=170; x0,y0,q=e['o']; to=(np.linalg.solve(Rm,g-p)+sa)*q-[x0,y0]+b; o=[]
            for c in(0,1):
                D=to-(spot(e,T,end,k,c)*q-[x0,y0]+b); src=cv2.copyMakeBorder(e['K'][k+c],b,b,b,b,cv2.BORDER_CONSTANT); gy,gx=np.mgrid[0:src.shape[0],0:src.shape[1]].astype(np.float32); d=np.hypot(gx-to[0],gy-to[1]); w=1-sm(d,0,R); sx=gx
                if j==7 and t>=30.656: sx=to[0]+(gx-to[0])*(1+.55*(1-sm(d,0,110)))       # seen close, the stalk narrows into the neck, so that no corner of it looks out
                f=cv2.remap(src,(sx-D[0]*w).astype(np.float32),(gy-D[1]*w).astype(np.float32),cv2.INTER_CUBIC)
                if fade:                                                   # and on six pictures the ribbon's tip lies in its own shadow, dark and green: it gets the light and the colour of the rest
                    dim=(sm(k+c,54.6,56.5)*(1-sm(k+c,60,63))*(1-sm(d,45,130)))[:,:,None]; f=f.astype(np.float32); f=f*(1-dim)+(f*.2+f.max(2,keepdims=True)*np.array([.80,.80,.76],np.float32))*2.6*dim
                    f=np.clip(f*(1-.45*(1-sm(d,0,fade)))[:,:,None],0,255).astype(np.uint8)
                o.append(f)
            if fade and 51<=k<=60: return o[int(u>=.5)],b                   # here the ribbon whips: two of its pictures cannot be mixed without showing two tails
            return np.clip(tween(o[0],o[1],u,.5),0,255).astype(np.uint8),b
        return None,0
    def cam(s,t):
        if t>=34.219: d=t-34.219; c=CAM[-1]; return [c[1],c[2]*math.exp(.35*d+4.6*max(0,d-.10)),c[3]]
        i=max(0,int(np.searchsorted(hs,t+1e-6))-1); C=CAM[i][1:]; P=CAM[i-1][1:] if i else (C[0]-.12,C[1],C[2]); d=t-hs[i]; T=(hs[i+1] if i+1<len(hs) else T1)-hs[i]
        if i==1: P=(P[0]+.2604,P[1]*.9,P[2]+4)                                   # start from where the last creep really ended, or the picture jumps back for one frame
        elif i: O=CAM[i-2][1:]; P=(P[0]+(0 if P[0]>8.2 else .16),P[1]*math.exp(.12),P[2]+7*(1 if P[2]>=O[2] else -1))
        u=1-math.exp(-d/.11); pr=[P[q]+(C[q]-P[q])*u for q in range(3)]          # slam to the new place, then keep creeping
        if i==0: pr=[C[0]-.10+.42*quint(d/T)*.62+.10*d/T,C[1]*(1-.10*d/T),C[2]+4*d/T]; return pr
        still=C[0]>8.2; pr[0]+=0 if still else .16*d/T; pr[1]*=math.exp(.12*d/T); pr[2]+=7*d/T*(1 if C[2]>=P[2] else -1); return pr
    def render(s,t):
        Xs,J=s.chain(t); q,z,a=s.cam(t); i=int(np.clip(math.floor(q),0,len(E)-1)); u=q-i; C=J[i]*(1-u)+J[i+1]*u
        if t>=33.656: C=C+np.array([-4.2,22.])*(1-math.exp(-(t-33.656)/.11))
        if t>34.219: k,u,sa,Rm,p=Xs[8]; w_=1-math.exp(-(t-34.219)/.10); C=C*(1-w_)+(p+Rm@(spot(s.e[8],EYE99,'A',k,u)-sa))*w_      # the push goes into the dark of the squid's own pupil
        zz=z*H/360; Rc=R2(math.radians(a)); acc=np.zeros((H,W,3),np.float32); s.use=[]
        for j,(e,(k,u,sa,Rm,p)) in enumerate(zip(s.e,Xs)):
            A=zz*Rc@Rm; tr=zz*Rc@(p-C)+np.array([W/2,H/2])-A@sa; x0,y0,q_=e['o']; h,w=e['K'].shape[1:3]
            box=np.array([[x0,x0+w,x0,x0+w],[y0,y0,y0+h,y0+h]])/q_; cor=(A@box).T+tr
            if cor[:,0].max()<0 or cor[:,0].min()>W or cor[:,1].max()<0 or cor[:,1].min()>H: continue
            A2=A/q_; t2=tr+A2@np.array([x0+.5,y0+.5]); M=np.hstack([A2,t2[:,None]]).astype(np.float64); sc=np.linalg.norm(A2[:,0]); s.use.append((e['c'],sc))
            src,pad=s.bend(j,t,Xs); M[:,2]-=A2@np.array([pad,pad])
            if src is None: src=s.pic(e,k,u) if sc>.25 else e['K'][k]
            if j==8 and 29.1<t<29.94: src=src*(1-sm(np.arange(src.shape[0],dtype=np.float32)/src.shape[0],.60,.96))[:,None,None]      # the clip cuts its body off; seen whole, it fades out before that
            if sc<.7: src=cv2.GaussianBlur(src,(0,0),.42/sc)
            acc=np.maximum(acc,cv2.warpAffine(src,M,(W,H),flags=cv2.INTER_LINEAR if sc<1 else cv2.INTER_CUBIC).astype(np.float32))
        return acc
    def shutter(s,t):
        """real motion blur: the slam is seen, not hidden"""
        a=s.cam(t); b=s.cam(t+1/60); sp=abs(a[0]-b[0])*350*a[1]+abs(math.log(b[1]/a[1]))*200+abs(b[2]-a[2])*3; px=abs(a[0]-b[0])*350*a[1]+(abs(math.log(b[1]/a[1]))+math.radians(abs(b[2]-a[2])))*950; N=1 if sp<3 else min(12 if H<700 else 48,2+int(px/(6 if H<700 else 1.7)))   # one look for every pixel and a half the picture's edge travels: no single one can be seen
        r=sum(s.render(t+j/N/60) for j in range(N))/N; return r if N>1 else crisp(r,.30)
    def frame(s,i): return s.shutter(i/30.+.002)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor as P
    with P(3) as p: list(p.map(_go:=prepare,E)) if False else [prepare(e) for e in E]
    # how much is each animal enlarged at 1920 in the middle of every camera position
    S_=Scene([]); 
    for i,h in enumerate(hs):
        t=(h+(hs[i+1] if i+1<len(hs) else T1))/2; S_.render(t); print(h,CAM[i][1:],[(c,round(q*1080/H,1)) for c,q in S_.use])
