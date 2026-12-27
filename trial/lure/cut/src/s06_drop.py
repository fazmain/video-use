"""The drop, 88.406 - 90.656. Our light, seen in the halibut's eye, is seized: white arms burst out of the pupil and fill the frame. Played by scenes 5 and 7."""
import core; core.INTERLACED.add('A121')
from core import *
A,E_=88.406,90.656
# from which hit: clip time, rate, width of the crop, turn, where the hub lands (fractions from the centre). A yank on every accent
Y_=[(88.406,24.02,1.2,.42,0,-.20,-.03),(88.501,25.62,1.0,.56,6,-.06,-.02),(89.156,26.275,1.0,.33,-10,-.03,-.02),(89.531,26.65,1.0,.27,9,-.02,-.02),(89.906,27.025,1.0,.52,14,-.03,-.06),(90.281,27.40,1.0,.36,-10,-.02,-.05)]
# the first burst lasts three pictures; then, inside its own smear, the clip jumps to where the arms are no longer burnt white and runs on without a gap
# lower edge of the robot in A121: clip time, left end, right end (fractions of the picture); everything above goes to black
RIG=np.array([(22.1,.235,.36,.12),(22.6,.225,.30,.21),(23.1,.262,.31,.262),(23.35,.292,.33,.245),(23.6,.292,.33,.222),(23.85,.292,.36,.20),(24.1,.243,.38,.165),(24.35,.236,.39,.145),(24.6,.215,.40,.135),(24.85,.20,.42,.115),(25.1,.198,.44,.105),(25.35,.238,.45,.115),(25.6,.27,.47,.125),(25.85,.282,.48,.145),(26.1,.31,.5,.185),(26.35,.35,.5,.205),(26.6,.375,.52,.24),(26.85,.415,.53,.285),(27.1,.415,.53,.29),(27.35,.42,.55,.30),(27.6,.42,.55,.30),(27.9,.42,.55,.295)])
HUB=np.array([(22.85,.055,.585),(23.1,.08,.60),(23.35,.10,.575),(23.6,.125,.565),(23.85,.14,.55),(24.1,.163,.51),(24.35,.20,.49),(24.6,.243,.47),(25.1,.29,.43),(25.35,.30,.43),(25.6,.33,.44),(25.85,.35,.46),(26.1,.377,.51),(26.35,.405,.53),(26.6,.43,.60),(26.85,.455,.643),(27.1,.485,.645),(27.35,.505,.655),(27.6,.52,.68),(27.9,.545,.705)])   # where the arms meet
TAIL=np.array([(25.0,.47,.75),(25.5,.51,.75),(26.0,.555,.79),(26.35,.58,.86),(26.6,.60,.89),(26.85,.62,.91),(27.1,.645,.91),(27.35,.66,.935),(27.6,.665,.955),(27.9,.672,.985)])   # the tip of the tail
def squid(f,t):
    f=f.astype(np.float32); h,w=f.shape[:2]; g=np.mgrid[0:h,0:w].astype(np.float32); GX,GY=g[1]/w,g[0]/h
    y0,x1,y1=[np.interp(t,RIG[:,0],RIG[:,j]) for j in(1,2,3)]; edge=y0+(y1-y0)*GX/x1; lim=.12*sm(t,26.3,26.7); below=sm(GY-edge,.012,.05)*(1-sm(GX,.60+lim,.68+lim))
    q=cv2.GaussianBlur(f,(0,0),1.6); lo=q.min(2); loc=cv2.GaussianBlur(cv2.erode(cv2.resize(lo,(240,135),interpolation=cv2.INTER_AREA),np.ones((15,15))),(0,0),8); loc=cv2.resize(loc,(w,h))
    li0=float(sm(t,26.7,27.0))*sm(np.hypot((GX-np.interp(t,HUB[:,0],HUB[:,1]))*16/9,GY-np.interp(t,HUB[:,0],HUB[:,2])),.10,.17); white=sm(lo-loc,55,105); red=sm(q[:,:,2]-q[:,:,1]-.10*(q[:,:,0]-q[:,:,1]),9+li0*9,26+li0*12); hx=np.interp(t,HUB[:,0],HUB[:,1]); red=np.maximum(red,clean(red*below,3,131,3.)*sm(GX,hx+.055,hx+.085)*.9); tx,ty=[np.interp(t,TAIL[:,0],TAIL[:,j]) for j in(1,2)]; hy=np.interp(t,HUB[:,0],HUB[:,2]); u_,v_=(tx-hx)*16,(ty-hy)*9; l_=math.hypot(u_,v_); pa=((GX-hx)*16*u_+(GY-hy)*9*v_)/l_/l_; pe=np.abs((GX-hx)*16*v_-(GY-hy)*9*u_)/l_; rr=q[:,:,2]-.55*q[:,:,0]; far=cv2.resize(cv2.GaussianBlur(cv2.erode(cv2.resize(rr,(240,135),interpolation=cv2.INTER_AREA),np.ones((21,21))),(0,0),8),(w,h))
    body=clean(sm(rr-far,10,24)*sm(pa,-.02,.06)*(1-sm(pa,1.02,1.10))*(1-sm(pe,.75,1.05)),3,41,2.); red=np.maximum(red,body*sm(t,25.0,25.4)); m=big(clean(np.maximum(white,red)*below,3,9,1.3),.05)    # the grey back of the body is closed, the gaps between the arms are not
    if t>25.6:                                                             # what no longer hangs on the animal is left out
        n_,l_c=cv2.connectedComponents(cv2.dilate((m>.35).astype(np.uint8),np.ones((13,13),np.uint8))); x_,y_=int(hx*w),int(hy*h); c_=np.bincount(l_c[y_-60:y_+60,x_-60:x_+60].ravel(),minlength=n_); c_[0]=0; m=m*cv2.GaussianBlur((l_c==c_.argmax()).astype(np.float32),(0,0),2)
    # the arms were burnt white by our lamp. One rising curve gives most of the range to what the clip still holds above 150;
    # where it holds nothing (pure white) the arm is only shaded round, a little darker to its edges
    o=np.clip(f-loc[:,:,None]*np.array([1.0,.86,.80],np.float32)*.8*(1-sm(f.min(2),130,235))[:,:,None],0,None); fine=f-cv2.GaussianBlur(f,(0,0),4); mx=o.max(2,keepdims=True)+1e-3
    y=np.interp(mx,[0,60,150,215,256],[0,72,140,182,240]).astype(np.float32); li=float(sm(t,25.3,26.4)); y=y*(1-li)+li*np.interp(mx,[0,25,60,150,215,256],[0,42,96,168,205,242]).astype(np.float32); o=o/mx*y+np.clip(fine,-45,45)*.45

    dn=float(sm(t,25.45,25.6))                                              # after the burst the arms are taken well down: most of the range goes to the little the clip holds between bright and burnt, and their own fine structure is raised
    if dn>0:
        l3=f.mean(2); wide=np.clip(l3-cv2.GaussianBlur(l3,(0,0),14),-60,40); y2=np.interp(mx,[0,40,90,150,200,235,256],[0,42,80,110,128,138,146]).astype(np.float32); hue=np.clip(f/(f.max(2,keepdims=True)+1e-3),0,1)**1.7*(1-sm(f.min(2),215,250)[:,:,None]*np.array([.03,.12,.0],np.float32))
        n_g=cv2.GaussianBlur(np.random.default_rng(int(t*30)).normal(0,1,(h,w)).astype(np.float32),(0,0),1.1)*9; w2=sm(q.min(2),95,170)[:,:,None]; o2=hue*y2+(fine*.95+(wide*.42+n_g)[:,:,None])*w2+fine*.45*(1-w2); o=o*(1-dn*w2)+np.clip(o2,0,190)*dn*w2
    q_=cv2.GaussianBlur(f.min(2),(0,0),1.5); d=cv2.distanceTransform((q_>140).astype(np.uint8),cv2.DIST_L2,5); w_=cv2.GaussianBlur(cv2.dilate(d,np.ones((61,61))),(0,0),16); v=np.clip(cv2.GaussianBlur(d,(0,0),2.5)/np.maximum(w_*.95,9),0,1); k=cv2.GaussianBlur(sm(cv2.GaussianBlur((f.min(2)>247).astype(np.float32),(0,0),9),.12,.6),(0,0),4)
    rd=1-k*.55*(1-np.sqrt(1-(1-v)**2)); tint=1-k[:,:,None]*(1-v)[:,:,None]*np.array([.02,.13,.05],np.float32); end=1-sm(pa,.80,1.0) if 25.5<t<26.272 else 1.                             # after the burst the tail lies in the open, and the clip has no clean tip for it: it goes into the dark
    return np.clip(o,0,242)*rd[:,:,None]*tint*np.array([1.0,.975,.97],np.float32)*(m*end)[:,:,None]
class Drop:
    def __init__(s): s.S=Src('A121',23.95,27.9)
    def layer(s,j,n,u,px=0.,py=0.):
        """yank j, n pictures after its hit (u: inside one exposure). px,py: the pupil on the screen; the first burst starts there"""
        h,c0,r,w,a,dx,dy=Y_[j]; d=(n+u)/30.; st=c0+r*n/30.; k=round(st*29.97)
        if getattr(s,'k_',None)!=k: s.k_=k; s.o_=squid(s.S.near(st),st)*(sm(np.arange(1920)/1920.,.0,.11)[None,:,None] if j==0 and n<3 else 1)      # small in the pupil the arms end softly, not at the edge of the clip
        hx,hy=[np.interp(st,HUB[:,0],HUB[:,q]) for q in(1,2)]; sh=math.exp(-d/.10); q=1.
        if j==0: z=math.exp(np.interp(d,[0,.034,.067,.15,.30,.50],np.log([1.9,.60,.225,.25,.33,w]))); q=float(np.interp(d,[0,.067,.17],[0,.55,1])); a=-30*math.exp(-d/.08)+8*d; z*=math.exp(-.55*max(0,d-.50))
        elif j==1: z=math.exp(np.interp(d,[0,.04,.10,.22,.45],np.log([.25,.34,.46,.53,w])))*math.exp(-.35*max(0,d-.3)); a=-9+(a+9)*(1-math.exp(-d/.12))+6*d       # the recoil of the burst
        elif j==4: z=w*(1-.68*math.exp(-d/.045))*math.exp(-.18*d); a=a*1.-46*(1-math.exp(-d/.10))*.5-16*d       # flung open and round. The shake is slow (6 Hz): faster, the white arms flicker
        else: z=w*(1+.55*math.exp(-d/.03))*math.exp(-.35*d); a=a*(1+.5*sh)+10*d*np.sign(-a)
        X_=dx*q+.030*sh*math.sin(d*38+j)*q; X_=min(X_,hx/z-.5-.035) if q==1 else X_; Y1=dy*q+.045*sh*math.sin(d*31+1+j)*q
        return view(s.o_,hx,hy,z,a,dx=X_+px/1920*(1-q),dy=Y1+py/1080*(1-q))
    def shut(s,i,px=0.,py=0.):
        j=max(k for k in range(len(Y_)) if fr(Y_[k][0])<=i); n=i-fr(Y_[j][0]); N=(30 if H>700 else 20) if n<3 else 12 if n<5 else 4 if n<8 else 1
        return sum(s.layer(j,n,.5*q/N,px,py) for q in range(N))/N
