"""Scene 4: the throat. Six animals, each inside the next. Nothing is punched out: every animal's own flesh is pushed aside from its own mouth,
bright ribs and arms holding on longer than the thin skin between them, and the lips pass the lens. 34.40 - 52.406"""
from core import *
import s03_fall
from scipy.ndimage import gaussian_filter1d as gf, uniform_filter1d as uf
T0,T1=34.30,52.406
# clip, in, rate, size (part of picture width that fills the height), key, mouth: how far from the hub the flesh gives way (part of its radius), ragged: how uneven the lip, n: turn so arms differ
A_=[
 dict(c='A043',t=.6,t2=3.0,r=.62,hub=(.692,.530),d=.42,k=dict(floor=10,thr=.8,gain=1.12),rag=.62,flesh=1.02,torn=.40),
 dict(c='A126',t=11.2,t2=14.0,r=.8,hub=(.274,.432),d=.36,k=dict(floor=16,thr=1.05,gain=1.5),reach=.215,comb=1.3,rag=.16,flesh=.24,torn=.7),
 dict(c='A013',t=185.5,t2=187.3,r=.45,hub=(.515,.318),d=.62,k=dict(floor=8,thr=.9,gain=1.55),rag=.20,flesh=.80,torn=.70,sym=1,soft=.20,bf=(30,12,4),bg=1.3),
 dict(c='A013',t=152.3,t2=153.8,r=.40,hub=(.455,.33),d=.60,k=dict(floor=22,thr=1.0,gain=1.25),bf=(20,20,2),soft=.20,rag=.40,flesh=.50,torn=.6),
 dict(c='A048',t=18.7,t2=19.9,r=.33,hub=(.342,.335),d=.32,k2=dict(floor=14,thr=1.05,gain=1.2,spill=.8),reach=.27,rag=.22,flesh=.38,torn=.66),
 dict(c='A039',t=5.1,t2=7.9,r=.75,hub=(.638,.600),d=.26,k2=dict(floor=12,gain=1.15,spill=.7),reach=.23,comb=1.5,rag=.20,flesh=.58,torn=.62),
]
HS=[]
for h in HITS:
    if 34.406-.01<=h<52.3 and (not HS or h-HS[-1]>.3): HS.append(h)
LZ=math.log(4.6); PER=(len(A_)+.52)*LZ/len(HS)
def depth(t):
    """how far we have fallen: a surge on every kick, a slow drift between"""
    v=0
    for h in HS:
        if t>=h: v+=PER*.70*(1-math.exp(-(t-h)/.15))+PER*.30*min((t-h)/.75,1)
    return v-1.35*LZ*.50
def prepare(a,i):
    f0=CACHE+f"cache/throat_{i}_{a['c']}.npz"
    if os.path.exists(f0): return np.load(f0)
    F=load(a['c'],a['t'],a['t2']); h,w=F.shape[1:3]; G=[cv2.cvtColor(cv2.resize(f,(960,540),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY) for f in F]
    x,y=a['hub'][0]*960,a['hub'][1]*540; r=int(max(26,a['d']*960*.16)); P=[(x,y)]                        # follow the hub from picture to picture
    for g0,g1 in zip(G,G[1:]):
        m=np.zeros_like(g0); cv2.circle(m,(int(P[-1][0]),int(P[-1][1])),r,255,-1); p=cv2.goodFeaturesToTrack(g0,80,.01,3,mask=m); d=(0,0)
        if p is not None:
            q,st,_=cv2.calcOpticalFlowPyrLK(g0,g1,p,None,winSize=(17,17),maxLevel=3); k=st[:,0]==1; d=np.median((q-p)[k][:,0],0) if k.sum()>3 else (0,0)
        P.append((P[-1][0]+d[0],P[-1][1]+d[1]))
    P=gf(np.array(P),3,axis=0)/np.array([960,540]); K=[]
    gy,gx=np.mgrid[0:h,0:w].astype(np.float32)
    for f,(hx,hy) in zip(F,P):
        if a.get('comb'): f=cv2.GaussianBlur(f,(0,0),sigmaX=a['comb']*.6,sigmaY=a['comb'])      # old video: teeth on every slanted edge
        g=key2(f,**a['k2']) if 'k2' in a else key(f,**a['k'])
        if a.get('bf'): g=np.clip(g-np.array(a["bf"],np.float32),0,None)*np.array([a.get("bg",1),1,1],np.float32)
        if a.get('reach'): g=g*(1-sm(np.hypot(gx-hx*w,gy-hy*h),a['reach']*w*.9,a['reach']*w))[:,:,None]
        if a.get('sym'):                                    # the top of the wheel is outside the picture: it is completed by its own opposite side
            pd=int(h*.45); M=cv2.getRotationMatrix2D((hx*w,hy*h+pd),180,1); B=cv2.copyMakeBorder(g,pd,0,0,0,cv2.BORDER_CONSTANT); Q=cv2.warpAffine(B,M,(B.shape[1],B.shape[0])); wt=np.clip((np.arange(B.shape[0])-pd-10*h/540)/(70*h/540),0,1)[:,None,None]; g=B*wt+Q*(1-wt)
        e=np.zeros(g.shape[:2],np.float32); b=int(.026*h); e[b:-b,b:-b]=1; e=cv2.GaussianBlur(e,(0,0),b*.62)
        if a.get('soft'):                                   # threads that leave the clip's picture thin out one by one, each at its own length: the edge draws no line
            yy_,xx_=np.mgrid[0:g.shape[0],0:w].astype(np.float32); X0_,Y0_=hx*w,hy*h+(int(h*.45) if a.get('sym') else 0); th=np.arctan2(yy_-Y0_,xx_-X0_); v_=.5+.5*np.clip(sum(np.sin(n_*th+p_) for n_,p_ in((9,.4),(14,2.1),(23,4.),(37,1.)))/2.4,-1,1)
            q_=np.minimum.reduce([d_*max(1,.43*h/max(D_-.18*h,1)) for d_,D_ in((xx_,X0_),(w-1-xx_,w-X0_),(yy_,Y0_),(g.shape[0]-1-yy_,g.shape[0]-Y0_))])/h; lo_=.02+.17*v_; e=e*sm(q_,lo_,lo_+a['soft'])**1.3
        g=g*e[:,:,None]; K.append(np.clip(g,0,255).astype(np.uint8))
    P=P*np.array([w,h]); P[:,1]+=int(h*.45) if a.get('sym') else 0
    # the lip: where round the hub is the flesh strong (bright) and where thin (dark)?
    L=[]
    for g,(hx,hy) in list(zip(K,P))[::6]:
        R0=a['d']*w/2; th=np.linspace(0,TAU,720,endpoint=False); rr=np.linspace(.06,.45*a['flesh']+.1,24)[:,None]*R0; q=cv2.remap(cv2.GaussianBlur(g.max(2),(0,0),1.5),(hx+rr*np.sin(th)).astype(np.float32),(hy-rr*np.cos(th)).astype(np.float32),cv2.INTER_LINEAR).astype(np.float32); L.append(q.mean(0))
    l=gf(np.mean(L,0),5,mode='wrap'); l=l-gf(l,60,mode='wrap'); l=np.clip(l/(np.abs(l).max()*.8+1e-6),-1,1); os.makedirs(CACHE+'cache',exist_ok=True)
    np.savez(f0,K=np.array(K),P=P,lip=l.astype(np.float32)); return np.load(f0)
def _wob(i):
    r=np.random.RandomState(40+i); th=np.linspace(0,TAU,720,endpoint=False); return sum(r.uniform(.5,1)/n**.75*np.sin(n*th+r.uniform(0,TAU)) for n in (2,3,4,5,7))*.45
class Scene:
    def __init__(s,ts):
        s.fall=s03_fall.Scene(ts) if any(t<34.95 for t in ts) else None; s.a=[]
        for i,a in enumerate(A_):
            z=prepare(a,i); s.a.append(dict(a,K=z['K'],P=z['P'],lip=z['lip'],wob=_wob(i),f=props(a['c'])[2],w=props(a['c'])[0]))
    def pic(s,i,k,u):
        a=s.a[i]
        if a.get('c_')!=(k,u): a['p_']=tween(a['K'][k],a['K'][k+1],u,.4); a['c_']=(k,u)
        return a['p_']
    def layer(s,i,t,rel):
        a=s.a[i]; age=max(0,t-s.born(i)); N=len(a['K'])-1; q=age*a['r']*a['f']; q=q%(2*N); q=q if q<=N else 2*N-q; k=min(int(q),N-1); u=q-k
        im=s.pic(i,k,round(u*8)/8); hx,hy=a['P'][k]*(1-u)+a['P'][k+1]*u
        sc=math.exp(rel)*1080*.95/(a['d']*a['w']); s.use.append((a['c'],sc)); rot=math.radians((t-34.406)*7+i*20); half=math.exp(rel)*1080*.95/2            # half: radius of the animal on screen, in 1080 units
        op=np.clip((rel+.10)/1.15,0,1); op=op*op*(3-2*op); th=(TH-rot)%TAU; ix=th/TAU*720
        prof=np.interp(ix.ravel(),np.arange(721),np.append(a['lip'],a['lip'][0])).reshape(TH.shape).astype(np.float32); wb=np.interp(ix.ravel(),np.arange(721),np.append(a['wob'],a['wob'][0])).reshape(TH.shape).astype(np.float32)
        Rm=op*.80*half*(.78 if a['flesh']>.5 else .62); lip=Rm*(1-a['rag']*prof*(.55+.45*(1-op))-.11*wb*(1-.5*op)); lip=np.maximum(lip,0); fl=max(half*a['flesh'],1); out=np.maximum(fl,lip*1.0+half*.30)
        rs=RR.copy()
        if Rm>.5: v=np.clip((RR-lip)/np.maximum(out-lip,1),0,1); r0=fl*a.get('torn',.62)*op**.8; rs=np.where(RR<out,r0+(out-r0)*v,RR)              # part of the skin is torn away, the rest is pushed outward
        k_=rs/np.maximum(RR,.01)/sc; c,n=math.cos(rot),math.sin(rot); x=X*k_; y=Y*k_; mx=(hx+c*x+n*y).astype(np.float32); my=(hy-n*x+c*y).astype(np.float32)
        if sc*S<.8: im=cv2.GaussianBlur(im,(0,0),.42/(sc*S))
        o=cv2.remap(im,mx,my,cv2.INTER_LINEAR if sc*S<1 else cv2.INTER_CUBIC).astype(np.float32); al=np.ones((H,W),np.float32)
        if Rm>.5:
            e=RR-lip; w=2+half*.012; al=sm(e,-w,w); thick=half*.05*op+2; shade=.38+.62*sm(e,0,thick*2.2); rim=np.exp(-((e-thick*.9)/(thick*.55))**2)*op; g=o.max(2,keepdims=True)
            o=o*(shade+.42*rim)[:,:,None]*al[:,:,None]                                                   # the lip turns away from the light, then catches it
        near=max(0,rel-.75)
        if near>0: o=cv2.GaussianBlur(o,(0,0),near*15*S); al=cv2.GaussianBlur(al,(0,0),near*15*S)
        o*=np.clip((rel+2.9)/.7,0,1); return np.clip(o,0,255),al,op
    _b={}
    def born(s,i):
        if i not in s._b:
            t=34.0
            while depth(t)-i*LZ<-2.9 and t<53: t+=1/30
            s._b[i]=t
        return s._b[i]
    def tube(s,t):
        z=depth(t); acc=np.zeros((H,W,3),np.float32); s.use=[]
        for i in range(len(A_)-1,-1,-1):
            rel=z-i*LZ
            if rel<-2.9 or rel>2.35: continue
            o,al,op=s.layer(i,t,rel); acc=acc*(1-al)[:,:,None]+o if op>0 else o
        return acc
    def enter(s,t):
        """the squid's pupil opens round the web"""
        d=t-34.219; f=s.fall.shutter(t); g=math.exp(4.6*max(0,d-.10)); R=10*(math.exp(max(0,(t-34.30))*6.4)-1); w=_wob(9); th=TH/TAU*720; wb=np.interp(th.ravel(),np.arange(721),np.append(w,w[0])).reshape(TH.shape).astype(np.float32)
        lip=R*(1+.10*wb); out=lip*1.9+70*g; v=np.clip((RR-lip)/np.maximum(out-lip,1),0,1); rs=np.where(RR<out,out*v*(.6+.4*v),RR); k=(rs/np.maximum(RR,.01)).astype(np.float32)
        f=cv2.remap(f,((X*k)*S+(W-1)/2).astype(np.float32),((Y*k)*S+(H-1)/2).astype(np.float32),cv2.INTER_LINEAR)
        if R<=0: return f
        # first its own darkness widens, soft; then the web comes up inside it, dim and as blurred as the eye, and gets its edge and its light only as it fills the picture
        q=RR/(R*(1+.10*wb)+1e-3); dark=sm(RR,lip*.75,lip*2.0+16*g**.6); f=f*(1-(1-dark)*sm(t,34.28,34.42))[:,:,None]; u=float(sm(t,34.36,34.86)); web=s.tube(t); bl=(13*(1-u)**1.4)*S
        if bl>.4: web=cv2.GaussianBlur(web,(0,0),bl)
        seen=(1-sm(q,.30+.35*u,1.05+.5*u))[:,:,None]; o=float(1-sm(t,34.80,34.93)); return web*(seen*o+(1-o))*(.10+.90*u)+f*o
    def frame(s,i):
        t=i/30.+.002
        if t<34.93: return s.enter(t)
        v=depth(t+.008)-depth(t-.008) if t>34.5 else 0; n=1 if v<.004 else int(np.clip(v*H*.9/2.6,2,14)); r=sum(s.tube(t+(j/max(n-1,1)-.5)*.016*(n>1)) for j in range(n))/n; return crisp(r,.2) if n==1 else r
if __name__=='__main__':
    for i,a in enumerate(A_):
        z=prepare(a,i); K,P=z['K'],z['P']; im=[]
        for j in (0,len(K)//2,len(K)-1):
            q=K[j].copy(); cv2.circle(q,(int(P[j][0]),int(P[j][1])),6,(255,0,255),2); im.append(cv2.resize(q,(640,int(640*q.shape[0]/q.shape[1])))[:360])
        im=[cv2.copyMakeBorder(q,0,360-len(q),0,0,0) for q in im]; cv2.imwrite(CACHE+f'sheets/hub{i}.jpg',np.hstack(im))
    print(len(HS),PER,[round(depth(t),2) for t in (34.41,36,40,44,48,50,51,52,52.4)])
