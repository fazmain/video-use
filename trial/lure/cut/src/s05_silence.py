"""Scenes 5 and 6 and the bolt: three quiet shots, then the pupil. 52.406 - 89.906"""
from core import *
from s06_drop import Drop,A as DA,E_ as DE
from scipy.ndimage import gaussian_filter1d as gf
T0,T1=52.406,89.906
HAL0,HAL1=14.30,22.7; BOLT=88.406
def _pupils():
    """where the black of the halibut's eye is, in every picture"""
    f0=CACHE+'cache/pupil.npy'
    if os.path.exists(f0): return np.load(f0)
    F=load('A104',HAL0,HAL1); P=[]; x,y,r=None,None,None; th=np.linspace(0,TAU,96,endpoint=False).astype(np.float32); ct,st=np.cos(th),np.sin(th)
    def fit(g,c,R,step):                                                 # the circle with the sharpest dark-inside, light-outside edge
        best=(-9,c)
        for dx in np.arange(-R,R+.1,step):
            for dy in np.arange(-R,R+.1,step):
                for q in np.arange(-6,6.1,step/1.5):
                    x,y,r=c[0]+dx,c[1]+dy,min(max(c[2]+q,74),83); f=lambda k:cv2.remap(g,(x+(r+k)*ct)[None].astype(np.float32),(y+(r+k)*st)[None].astype(np.float32),cv2.INTER_LINEAR)[0].astype(np.float32); v=np.clip(f(4)-f(-4),-10,45).mean()
                    if v>best[0]: best=(v,(x,y,r))
        return best[1]
    c=(.372*1280,.61*720,78); K0=int((20.72-HAL0)*29.97); prev=None
    for i,f in enumerate(F):
        g=cv2.GaussianBlur(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),(0,0),1.5)
        if i<K0: c=fit(g,c,24 if i==0 else 9,3); c=fit(g,c,2,1); prev=g
        elif i<(21.64-HAL0)*29.97:                                        # the bolt: the whole eye is followed from picture to picture
            x,y,r=c; x0,y0,x1,y1=[int(v) for v in(max(0,x-150),max(0,y-130),min(1280,x+150),min(720,y+130))]; T=prev[y0:y1,x0:x1]; a,b_=max(0,x0-90),max(0,y0-90); q=cv2.matchTemplate(cv2.copyMakeBorder(g,90,90,90,90,cv2.BORDER_REPLICATE)[y0:y1+180,x0:x1+180],T,cv2.TM_CCOEFF_NORMED); _,_,_,l=cv2.minMaxLoc(q); c=(x+l[0]-90,y+l[1]-90,r); prev=g
        P.append(c)
    P=np.array(P); k=int((20.72-HAL0)*29.97); P[:k]=gf(P[:k],3,axis=0,mode='nearest'); np.save(f0,P); return P
from s12_line import true
from lid import unmark
K0=math.ceil((HAL0-.0005)*30000/1001-1e-3)                               # the halibut's first picture: the pupil's list starts there
class Scene:
    def __init__(s,ts):
        g=lambda a,b:any(a<=t<b for t in ts); lo,hi=min(ts),max(ts); s.S={}
        def part(n,c,t0,a,x,y):                                          # only the stretch this segment needs
            q=[t for t in ts if x<=t<y]
            if q: s.S[n]=true(c,max(a,a+min(q)-t0-.1),a+max(q)-t0+.15+(.25 if n=='hal' else 0))
        part('rov','A115',52.406,6.4,52.39,58.40); part('comb','A059',58.406,14.3,58.39,64.40); part('fish','A091',64.406,4.6,64.39,81.9)
        if g(88.39,90): s.D=Drop()
        if g(81.89,90): s.P=_pupils(); part('hal','A104',81.906,HAL0,81.89,90); part('rob','A094',81.906,12.0,81.89,89.1)
    def rov(s,t):
        R_=s.S['rov']; q=6.4+(t-52.406)*1.001; f=unmark(R_.near(q),int(round(R_.idx(q)))+round(R_.a*R_.f)); h,w=f.shape[:2]; gx=np.arange(w)/w; gy=np.arange(h)/h
        l=cv2.GaussianBlur(lum(f),(0,0),30)[:,:,None]; k=sm(l,30,82)                                # the lamp's own pool: away from it the floor falls to black
        o=np.clip(f-np.array([34,20,6],np.float32),0,None)*np.array([1.18,1.05,1.0],np.float32); o=o*(.30+.70*k)
        d=np.clip(f-cv2.GaussianBlur(f,(0,0),16)-1.5,0,60)*(1-k)*.8; o=o+d                           # keeps the shark, which is only a shade lighter than the water
        o=view(o,.465+.010*(t-52.4),.5,.93); return roll(o*1.12,190,1.1)*float(.25+.75*sm(t,52.36,52.75))
    def comb(s,t):                                                          # the dark water is full of coding blocks: where nothing is, it is only a smooth blue
        f=s.S['comb'].near(14.3+(t-58.406)*1.001).astype(np.float32); o=np.clip(f-np.array([20,7,5],np.float32),0,None); k=sm(cv2.GaussianBlur(o.max(2),(0,0),2.2),13,30)[:,:,None]; o=o*k+cv2.GaussianBlur(np.minimum(o,24),(0,0),26)*(1-k); u=(t-58.406)/6; o=view(o,.572,.44,.80-.05*u); return np.clip(o*1.32,0,255)
    def fish(s,t):
        f=s.S['fish'].near(4.6+(t-64.406)*1.001); u=quint((t-79.6)/2.0); o=np.clip(f.astype(np.float32)-np.array([14,8,7],np.float32),0,None)*1.06; o=view(o,.5+.27*u,.5+.0*u,1.0); return o*float(1-sm(t,81.45,81.75))
    def eye(s,t):
        src=HAL0+(t-81.906); d=t-BOLT+.02
        if d>0: src=HAL0+BOLT-81.906+.95*d+.24*(1-math.exp(-d/.05))        # on the drop it leaves at once
        f=s.S['hal'].near(src).astype(np.float32); S_=s.S['hal']; q=min(max(int(round(S_.idx(src)))+round(S_.a*S_.f)-K0,0),len(s.P)-1); P=s.P[q]
        warm=cv2.GaussianBlur(f[:,:,2]-f[:,:,0],(0,0),5); sand=sm(warm,17,31); sand=cv2.GaussianBlur(cv2.morphologyEx(cv2.morphologyEx(sand,cv2.MORPH_OPEN,np.ones((9,9))),cv2.MORPH_CLOSE,np.ones((31,31))),(0,0),7)
        gy,gx=np.mgrid[0:720,0:1280].astype(np.float32); d=np.hypot(gx-P[0],gy-P[1])/P[2]; keep=sm(d,2.6,3.4); sand*=keep if t<BOLT+.6 else 1
        h=f*(1-sand)[:,:,None]; g=h.mean(2,keepdims=True); h=(g+(h-g)*.30)*np.array([1.08,1.0,.92],np.float32); h=np.clip((h/255)**1.45*255*1.18,0,255)
        top=sm(P[0]-gx,260,330)*sm(P[1]-gy,270,340)                        # behind the eye our lamp has burnt the skin to a yellow and pink patch: it gets the skin's own grey, a little darker
        if top.max()>0: q_=cv2.GaussianBlur(h,(0,0),5); pk=(cv2.GaussianBlur(cv2.dilate(sm(q_[:,:,2]/(q_[:,:,0]+1),.82,.88)*sm(q_[:,:,1],70,100),cv2.getStructuringElement(2,(31,31))),(0,0),9)*top)[:,:,None]; h=h*(1-pk)+h.mean(2,keepdims=True)*np.array([1.125,1.005,.87],np.float32)*(1-.13*pk)*pk
        fall=1-.72*sm(np.hypot((gx-P[0])/1280,(gy-P[1])/1280),.20,.62); h*=(fall if t<BOLT else fall*(1-sm(t,BOLT,BOLT+.4))+1.0*sm(t,BOLT,BOLT+.4))[:,:,None]
        u=float(np.clip((t-81.906)/5.1,0,1)); u=1-(1-u)**2.4; z=math.exp(math.log(13)*(1-u)); base=W/1280*1.02; sc=base*z
        if t>BOLT-.02: px,py,pr=P                                                                     # at the drop the frame is held still and the animal leaves it
        else: px,py,pr=P
        hold=s.P[int((min(src,21.05)-HAL0)*29.97)]
        fx=W/2+(hold[0]*base-W/2)*u; fy=H/2+(hold[1]*base-H/2)*u; M=np.array([[sc,0,fx-hold[0]*sc],[0,sc,fy-hold[1]*sc]],np.float32)
        im=cv2.warpAffine(h,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
        ex,ey=fx+(px-hold[0])*sc,fy+(py-hold[1])*sc
        if src<21.58:
            D=np.hypot(xx-ex,yy-ey)/(pr*sc); im*=sm(D,.90,.985)[:,:,None]
            if 1:
                r=s.S['rob'].near(12.0+(t-81.906)); r=key(r,floor=10,gain=1.55); rs=z/13*1.6*W/960*1.33/1.33; rx,ry=.62*960,.55*540
                R=np.array([[rs,0,ex-rx*rs],[0,rs,ey-ry*rs]],np.float32); r_=cv2.warpAffine(cv2.GaussianBlur(r,(0,0),max(.01,.42/rs)) if rs<.8 else r,R,(W,H),flags=cv2.INTER_LINEAR if rs<1 else cv2.INTER_CUBIC)
                im=im+r_*(1+u*1.3)*sm(-D,-.92,-.80)[:,:,None]*float(sm(t,81.95,82.5))
        s.pu=(ex-W/2)/S,(ey-H/2)/S; return im*float(1-sm(src,21.95,22.28))
    def drop(s,i):
        """three pictures: the eye is torn past us while the arms come out of its pupil; from then on only the arms"""
        n=i-fr(DA); M_=48 if H>700 else 28
        if n>3: return crisp(s.D.shut(i),.3)
        e=s.eye(DA-.03); px,py=s.pu; cx,cy=W/2+px*S,H/2+py*S; r=0
        for j in range(M_):                                                  # one exposure: the eye rushes outward and leaves
            u=n+j/M_; z=math.exp(.62*u**1.35); r=r+cv2.warpAffine(e,np.array([[z,0,cx-cx*z+u*u*40*S],[0,z,cy-cy*z-u*u*22*S]],np.float32),(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        e=r/M_*(1.5,2.0,.8,.16)[n];                                         # one flash only: the light peaks on the second picture and then falls, never up again
        a=s.D.shut(i,px,py); al=np.clip(a.max(2,keepdims=True)/110,0,1); return e*(1-al)+a
    def frame(s,i):
        t=i/30.+.002
        if i<fr(58.406): return s.rov(t),1.2
        if i<fr(64.406): return s.comb(t),.8
        if i<fr(81.906): return s.fish(t),.7
        if i>=fr(DA): return s.drop(i),1.1
        return s.eye(t),1.0
