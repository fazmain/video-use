"""Scene 11: the iris becomes matter, then twenty-six animals, then the pupil takes everything. 118.406 - 136.406"""
from core import *
RI,RO=138.,508.
def ring(f,box,turn=0,bands=2,ov=.16,L=2400,V=420):
    """cut the picture into bands, lay them end to end round the circle and dissolve every joint into the next; light evened round the ring so no joint shows"""
    h0,w0=f.shape[:2]; x0,y0,x1,y1=[int(v*q) for v,q in zip(box,(w0,h0,w0,h0))]; f=f[y0:y1,x0:x1]
    if turn: f=np.ascontiguousarray(np.rot90(f,turn))
    f=f.astype(np.float32); h,w=f.shape[:2]; bh=h//bands; n=int(w*ov); B=[f[i*bh:(i+1)*bh] for i in range(bands)]
    lv=[max(8,np.percentile(b.max(2),75)) for b in B]; m=np.exp(np.mean(np.log(lv))); B=[b*np.clip(m/l,.6,1.7) for b,l in zip(B,lv)]
    prof=np.stack([cv2.GaussianBlur(b.max(2).mean(0)[None],(0,0),w*.09)[0] for b in B]); B=[b*np.clip((p.mean()/np.maximum(p,6))**.75,.55,1.9)[None,:,None] for b,p in zip(B,prof)]
    a=sm(np.linspace(0,1,n),0,1)[None,:,None].astype(np.float32); out=[]
    for i,b in enumerate(B):
        g=b[:,:w-n].copy(); p=B[i-1][:,w-n:]; q=b[:,:n]; mix=q*a+p*(1-a); g[:,:n]=.5*mix+.5*np.maximum(q*np.minimum(1,2*a),p*np.minimum(1,2-2*a)); out.append(g)    # half dissolve, half lighter-of-two: no dark slit where one side is black
    R=np.concatenate(out,1); R=cv2.resize(R,(L,V),interpolation=cv2.INTER_AREA if R.shape[1]>L else cv2.INTER_CUBIC); return np.clip(np.concatenate([R[:,-4:],R,R[:,:4]],1),0,255)
def shade(R,Y_,ri=RI,ro=RO):
    u=(R-ri)/(ro-ri); return (sm(R,ri-4,ri+7)*(1-sm(R,ro-48,ro+6))*(.62+.78*np.exp(-((u-.16)/.2)**2))*(1-.72*sm(u,.5,1.0))*(.90+.20*np.clip(-Y_/ro,-1,1)))[:,:,None]
def matter(Q,R,T,Y_,rot,flip,level,gain=1.2,bl=16,ri=RI,ro=RO):
    u=(R-ri)/(ro-ri); v=np.clip(u if flip else 1-u,0,1); L,V=Q.shape[1]-8,Q.shape[0]
    im=cv2.remap(Q,((((T-rot)%TAU)/TAU)*L+3.5).astype(np.float32),(v*(V-1)).astype(np.float32),cv2.INTER_LINEAR).astype(np.float32)
    im=np.clip((im-bl)*gain*205/max(level,60),0,None); mx=im.max(2,keepdims=True)+1e-3; return im*(roll(mx,175,1.25)/mx)*1.12*shade(R,Y_,ri,ro)

S16=.1875; TA,TB,TC,TD,TE=118.406,121.406,125.531,130.406,136.406; T0,T1=TA,TE
B_=(.06,.06,.94,.90)
# sixteenths held, (clip, time, crop, quarter turns, bands, flip). Every animal and every place once. Three, three, two against the beat; then twos; then ones
IR=[(3,('A012',18.45,(0,0,1,1),0,3,0)),(3,('A105',19,(0,0,1,1),0,2,0)),(2,('A074',37,(.2,0,.55,1),1,2,0)),
(3,('A103',8.5,B_,0,2,0)),(3,('A035',44,(.2,.1,.8,.9),0,2,0)),(2,('A002',33,(.2,.1,.8,.9),0,2,0)),
(3,('A074',28,(0,0,1,.95),0,2,0)),(3,('A064',37.9,B_,0,2,0)),(2,('A022',10.5,(.0,.5,.75,.95),0,1,1)),
(2,('A080',6.17,B_,0,1,0)),(2,('A074',31,(.35,.3,1,1),0,2,0)),(2,('A046',43,(.22,.14,1,1),0,2,0)),(2,('A056',197,(.2,.35,.65,.9),0,1,0)),(2,('A074',22,B_,0,2,0)),
(1,('A114',9,(0,.3,1,1),0,2,0)),(1,('A040',30,(0,.1,1,.85),0,2,0)),(1,('A117',28.2,(.1,.15,1,1),0,2,0)),(1,('A097',16,(0,.05,1,.95),0,2,0))]
# under the growing ring, dimmed
UN=[(4,('A102',26,B_,0,2,0)),(8,('A074',75.5,(0,0,.8,1),0,2,0)),(4,('A056',40,(0,0,1,1),0,2,0)),(4,('A026',20,B_,0,2,0)),(6,('A082',45.5,(0,0,1,1),0,2,0))]
CELLS=[]; _t=TA
for n,a in IR: CELLS.append((_t,n*S16,a)); _t+=n*S16
assert abs(_t-TC)<1e-6
for n,a in UN: CELLS.append((_t,n*S16,a)); _t+=n*S16
assert abs(_t-TD)<1e-6

# the ring of twenty-six, in order of colour: clip, time, crop, keying, head the other way round
PAL=[('A125',18.6,(.2,0,.9,.4),dict(floor=30,gain=1.4),0),('A018',12.0,(.25,.35,.6,.9),dict(floor=24,thr=1.1,gain=1.5),0),('A087',15.0,(.3,.2,1,1),dict(floor=24,gain=1.8),0),('A050',6.6,(.1,.05,.75,.85),dict(gain=1.3),1),('A106',34.0,(0,0,.8,1),dict(floor=40,thr=1.1,gain=1.1),0),
('A034',24.6,(.05,0,1,.8),dict(floor=30,thr=1.15,gain=1.1),0),('A111',8.0,(.05,.05,.95,.85),dict(floor=26,thr=1.1,gain=1.1),0),('A041',28.3,(0,.3,1,.95),dict(floor=26,gain=1.2,thr=1.1),0),('A014',28.0,(.15,.2,.6,.85),dict(floor=16,gain=1.4),0),('A020',20.5,(.55,0,1,.8),dict(floor=16),0),
('A015',29.0,(.3,0,.7,.9),dict(floor=60,thr=1.1,gain=1.3),1),('A028',35.0,(.3,.2,.9,.7),dict(floor=14,gain=1.6),0),('A053',34.8,(.05,.4,.6,1),dict(floor=20,gain=1.2),0),('A011',20.0,(.2,.12,.8,.8),dict(floor=14,gain=1.3),0),('A003',19.4,(.3,0,.9,1),dict(),0),
('A021',20.6,(0,.3,.75,1),{},0),('A081',10.0,(0,.3,1,1),dict(floor=20,gain=1.4),0),('A033',26.0,(.2,.1,.95,.75),dict(floor=14),1),('A093',34.6,(.4,.4,1,1),dict(floor=26,gain=1.5),0),('A122',12.0,(.2,.1,1,.85),dict(floor=24,gain=1.4),1),
('A089',15.0,(.2,.2,.7,1),dict(floor=24,gain=1.7),0),('A072',59.2,(.5,0,1,1),dict(thr=1.1,floor=14),1),('A112',21.0,(0,0,1,.7),dict(floor=30,thr=1.1,gain=1.4),0),('A042',26.6,(.2,.1,.8,1),dict(gain=1.4),0),('A016',12.3,(.3,0,.9,1),dict(floor=10),0),('A128',28.0,(.1,0,1,1),dict(floor=12),1)]
N=len(PAL); SL,SB,FILL=900,150,.95; NF=16
def strip(p):
    """one animal: lifted off its water, laid straight along its own length, 16 frames, at the clip's own size"""
    c,t,cr,k,fl=p; o=CACHE+f'cache/strip_{c}.npy'
    if os.path.exists(o): return np.load(o)
    F=load(c,t,t+NF/30+.05)[:NF]; h,w=F.shape[1:3]; q=w/960.; x0,y0,x1,y1=[int(v*s_) for v,s_ in zip(cr,(w,h,w,h))]
    ma=np.zeros((h,w),np.float32); ma[y0:y1,x0:x1]=1; ma=cv2.GaussianBlur(ma,(0,0),10*q); g=key(F[0],**k); m=cv2.GaussianBlur(g.max(2),(0,0),3*q)*ma; b=(m>max(40,m.max()*.28)).astype(np.uint8)
    n,l,st,_=cv2.connectedComponentsWithStats(b); b=l==1+np.argmax(st[1:,4]); ys,xs=np.nonzero(b); P=np.stack([xs,ys],1).astype(np.float64); mu=P.mean(0); d=np.linalg.eigh(np.cov((P-mu).T))[1][:,1]
    if d[0]<0: d=-d
    pr=(P-mu)@d; lo,hi=np.percentile(pr,[.5,99.5]); cen=mu+d*(lo+hi)/2; ln=hi-lo; ang=math.degrees(math.atan2(d[1],d[0])); so=cv2.GaussianBlur(cv2.dilate(b.astype(np.uint8),np.ones((int(41*q),)*2)).astype(np.float32),(0,0),9*q)
    return _lay([key(f,**k)*so[:,:,None]*ma[:,:,None] for f in F],cen,ln,ang,fl,o)
def _lay(F,cen,ln,ang,fl,o):
    sc=SL/ln; ab=None; out=[]; A=ang+(180 if fl else 0)
    for f in F:
        M=cv2.getRotationMatrix2D((float(cen[0]),float(cen[1])),A,sc); M[0,2]+=SL/2-cen[0]; M[1,2]+=350-cen[1]; im=cv2.warpAffine(f,M,(SL,700),flags=cv2.INTER_AREA if sc<1 else cv2.INTER_CUBIC)
        if ab is None: r=np.where((im.max(2)>45).sum(1)>SL*.10)[0]; ab=(r[0],r[-1]) if len(r) else (260,440); lv=np.percentile(im[ab[0]:ab[1]+1].max(2),92)
        out.append(np.clip(cv2.resize(im[ab[0]:ab[1]+1],(SL,SB),interpolation=cv2.INTER_AREA)*(190/max(lv,40)),0,255).astype(np.uint8))
    out=np.array(out); np.save(o,out); return out
def dry(c,Z):
    """four animals brought their own water with them, teal or green: only what is red or pale may stay"""
    if c not in('A106','A034','A041','A053'): return Z
    out=[]
    for z in Z:
        q=cv2.GaussianBlur(z,(0,0),1.6).astype(np.float32); k=sm(q[:,:,2]-np.maximum(q[:,:,0],q[:,:,1]),2,26) if c!='A053' else np.maximum(1-sm(q[:,:,1]-q[:,:,2],3,16),sm(q.min(2),75,115)); out.append(z*k[:,:,None])
    return np.array(out).astype(np.uint8)
def cam(t):
    """how close, and where. Everything moves on a sixteenth."""
    if t<TC:                                                             # from the size of the last eye of the stare to larger than the frame, with a push on every new iris
        c=max((c[0] for c in CELLS if c[0]<=t+1e-4),default=TA); return math.exp(math.log(2.62)*((t-TA)/(TC-TA))**1.12)*(1+.06*math.exp(-max(0,t-c)/.05)*(c>TA+.01)),0,0
    if t<TD: return .98,0,0
    i=int((t-TD)/S16+1e-6); b,q=divmod(i,4)
    if t<TD+3:                                                           # one bar: the whole eye, then two looks from inside the ring
        if q<2: return 1.04+.05*q,0,0
        a=TAU*((b*.27+.08+(q-2)*.45)%1); return 2.2,math.sin(a)*268,-math.cos(a)*268
    p=t-TD-3; b=int(p/.75+1e-6); u=(p%.75)/.75; a_,b_=((1.12,1.24),(1.62,1.85),(2.65,3.2),(4.5,9.4))[min(b,3)]    # a jump on every beat, a creep between, and in the last beat the black comes over the edges
    return a_*math.exp(math.log(b_/a_)*(u if b<3 else min(1,u/.86)**2.2)),0,0
def shade2(R,Y_,ri=RI+3,ro=RO+30):
    u=(R-ri)/(ro-ri); return (sm(R,ri-4,ri+9)*(1-sm(R,ro-60,ro))*(.80+.62*np.exp(-((u-.18)/.22)**2))*(1-.42*sm(u,.55,1.0))*(.92+.16*np.clip(-Y_/ro,-1,1)))[:,:,None]
def whole(f,c):
    """this clip was filmed in half pictures: one half is kept, the lines between are made anew"""
    return cv2.resize(f[::2],(f.shape[1],f.shape[0]),interpolation=cv2.INTER_CUBIC) if c=='A103' else f
class Scene:
    def __init__(s,ts):
        s.C={}
        for i,(t0,d,a) in enumerate(CELLS):
            if any(fr(t0)<=int(t*30+.5)<fr(t0+d) for t in ts):
                n=max(2,round(d*30)+1); f=props(a[0])[2]; F=[whole(x,a[0]) for x in load(a[0],a[1],a[1]+n/30.)]; z=max(1,cam(t0+d-.02)[0]*S) if t0<TC-.01 else 1; s.C[i]=(a,f,[ring(x,a[2],a[3],a[4],L=int(2400*z),V=int(420*z)).astype(np.uint8) for x in F]); s.C[i]+=(np.percentile(s.C[i][2][0][::6,::12].max(2),90),)
        fe=(sm(np.arange(SB),0,20)*(1-sm(np.arange(SB),SB-21,SB-1)))[None,:,None,None]
        s.T=[(dry(p[0],strip(p))*fe).astype(np.uint8) for p in PAL] if any(t>=TC-.05 for t in ts) else None; s._t={}
    def tex(s,t,k,flash,sb):
        """all the animals side by side: rows go round the ring, columns go outwards"""
        key_=(int(t*30),k,round(flash,3),sb)
        if key_ in s._t: return s._t[key_]
        h=int(round(sb/FILL)); X_=np.zeros((N*h,SL//(2 if sb<100 else 1),3),np.uint8); p=(h-sb)//2
        for i in range(k):
            j=int((t*30+i*5)%(2*NF-2)); j=min(j,2*NF-2-j); j=min(j,len(s.T[i])-1); f=s.T[i][j]
            f=cv2.resize(f,(X_.shape[1],sb),interpolation=cv2.INTER_AREA) if sb!=SB else f; f=f.astype(np.float32)*(1+flash) if i==k-1 and flash>0 else f; X_[i*h+p:i*h+p+sb]=np.clip(f,0,255)
        X_=np.concatenate([X_[-h:],X_,X_[:h]]); s._t={key_:X_}; return X_
    def petals(s,t,k,rot,R,T,flash=0.,z=1.,sweep=0.):
        sb=SB if z*S>1.3 else int(110*max(S,.5)) if S>.6 else 60; X_=s.tex(t,k,flash,sb); h=int(round(sb/FILL)); u=(R-RI-6)/(RO+16-RI-6); L=X_.shape[1]; b=int(abs(sweep)/TAU*N*h)
        if b>2: X_=cv2.GaussianBlur(X_,(1,2*b+1),sigmaX=.01,sigmaY=b*.38)      # the turn of the ring during one exposure
        im=cv2.remap(X_,(u*(L-1)).astype(np.float32),((((T-rot+TAU/N/2)%TAU)/TAU*N+1)*h-.5).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT).astype(np.float32); return im
    def ring_at(s,t):
        """the closed ring: it turns one tooth on every sixteenth, fast at first, then stands"""
        z,cx,cy=cam(t); x,y=X/z+cx,Y/z+cy; R=np.hypot(x,y); T=np.arctan2(x,-y)%TAU; g=lambda v: TAU/N*(int((v-TD)/S16+1e-6)+1-(1-min(1,((v-TD)%S16)/.11))**3)
        a,b=g(t),g(t+.018) if int((t+.018-TD)/S16+1e-6)==int((t-TD)/S16+1e-6) else g(t); hit=max(0,1-(t-TD)/.35)*.45+max(0,1-((t-TD)%.75)/.15)*.14
        return s.petals(t,N,(a+b)/2,R,T,z=z,sweep=b-a)*shade2(R,y)*(1.15+hit)
    def frame(s,i):
        t=(i+1)/30.-.001                                                 # a hit inside this frame has already happened
        if i>=fr(TD): return s.ring_at(max(t,TD+1e-4)),1.1
        z,cx,cy=cam(t); x,y=X/z,Y/z; R=np.hypot(x,y); T=np.arctan2(x,-y)%TAU; j=max(q for q,c in enumerate(CELLS) if fr(c[0])<=i); t0,d,_=CELLS[j]; a,f,Q,lev=s.C[j]; q=Q[min(int(round(max(0,t-t0)*f)),len(Q)-1)]
        im=matter(q,R,T,y,j*2.4+.5*(t-t0),a[5],lev)
        if t<TC: return im,1.1
        k=min(N,int(max(0,t-TC)/S16+1e-6)+1); fl=max(0,1-(max(0,t-TC)%S16)/.09)*.55; p=s.petals(t,k,0,R,T,fl); w=TAU/N; e=np.clip(((T+w/2)%TAU)/w,0,99); cov=(sm(e,0,.12)*(1-sm(e,k-.12,k)) if k<N else np.ones_like(e))[:,:,None]
        return p*shade2(R,y)*1.12*cov+im*.55*(1-cov),1.1
if __name__=='__main__':
    for p in PAL:
        if os.path.exists(CACHE+f'cache/strip_{p[0]}.npy'): os.remove(CACHE+f'cache/strip_{p[0]}.npy')
    from concurrent.futures import ThreadPoolExecutor as TP
    with TP(3) as ex: Z=list(ex.map(strip,PAL))
    sheet([np.pad(cv2.resize(z[0],(480,120)),((75,75),(0,0),(0,0))) for z in Z],5,CACHE+'sheets/strips.jpg',[p[0] for p in PAL],480)
