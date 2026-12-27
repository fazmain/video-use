"""Scenes 7, 8, 9: three hunters, the hook, one line, ten thousand, a knot. 89.906 - 112.406"""
from core import *
from s06_drop import Drop
from gold_mask import outline
from s12_line import true
T0,T1=89.906,112.406
def _g(h,w): g=np.mgrid[0:h,0:w].astype(np.float32); return g[1]/w,g[0]/h
BLOCK={631:(203,178),632:(189,179),633:(159,183),634:(143,185),635:(105,188),636:(93,188)}
def gold(f,t,n):
    """A129: a dark fish with a gold flank curls and shoots off. It is cut out whole, along outlines drawn by hand for every picture (gold_mask.py); of the
    water only a dim blue rim stays, so that the black of its body can be seen against the black of the frame"""
    f=f.astype(np.float32); h,w=f.shape[:2]; m=outline(n,w,h,7.); q=cv2.GaussianBlur(f,(0,0),1.6); water=np.maximum(sm(q[:,:,0]-1.45*q[:,:,2],14,62),sm(q[:,:,1]-1.22*q[:,:,2],10,34))
    if n in BLOCK:                                                        # one square of the clip's coding stands on its cheek
        x,y=BLOCK[n]; gy,gx=np.mgrid[0:h,0:w].astype(np.float32); k=np.exp(-(((gx-x*w/560)/30)**2+((gy-y*h/315)/30)**2)**2)[:,:,None]; f=f*(1-k)+cv2.GaussianBlur(f,(0,0),sigmaX=13,sigmaY=6)*k
    hot=sm(f.min(2),120,235)[:,:,None]; f=f*(1-hot*np.array([.40,.17,.03],np.float32))
    near=cv2.GaussianBlur(cv2.dilate(m,np.ones((25,25))),(0,0),30)**1.6; keep=m*(1-.80*water)+(1-m)*.20*near
    return roll(f*1.4*keep[:,:,None],165,1.12)
def eel(f,t):
    f=f.astype(np.float32); q=cv2.GaussianBlur(f,(0,0),2.2); m=sm((q[:,:,2]+q[:,:,0])/2-q[:,:,1],1,9); m=big(clean(m,5,41,1.8),.12)
    f=sat(f,1.25); return np.clip((f-26)*1.38*m[:,:,None],0,255)
def cape(f,t):
    f=f.astype(np.float32); q=cv2.GaussianBlur(f,(0,0),.9); m=clean(sm(q[:,:,2]-q[:,:,0]*.30,14,50),5,9,2.4); m=big(m,.02)
    o=f.copy(); o[:,:,0]=np.minimum(f[:,:,0],np.maximum(f[:,:,1]*1.15,f[:,:,2]*.18)); return roll(np.clip(o-10,0,None)*1.42*m[:,:,None],190,1.15)
def hook(f,t):
    """white on black: only what is brighter than the blue behind it"""
    f=f.astype(np.float32); f=cv2.GaussianBlur(f,(0,0),1.0); l=f@np.array([.16,.44,.40],np.float32); h,w=l.shape; GX,GY=_g(h,w); b=cv2.resize(cv2.GaussianBlur(cv2.erode(cv2.resize(l,(160,90),interpolation=cv2.INTER_AREA),np.ones((7,7))),(0,0),4),(w,h))
    o=np.clip(l-b*1.06-15,0,None); lamp=1-sm(-np.hypot(GX-.285,(GY-.10)*.5625),-.21,-.15); floor=1-sm(GY,.60,.68); o=o*floor*lamp; warm=np.clip(f[:,:,2]-np.maximum(f[:,:,0],f[:,:,1]),0,None)*floor
    gear=(GX-.466)*16/9*.8+(.385-GY)*.6; gear=1-.985*sm(gear,-.01,.068); o=o*gear; warm=warm*gear                # the tube and the cone it hangs from sink into the black: only the hook is left
    c=o[:,:,None]*np.array([1.03,1.02,1.0],np.float32)*1.75; c+=warm[:,:,None]*np.array([.62,.62,.62],np.float32); return 246*(1-np.exp(-(c/150)**1.35))
def dark(bl,gain,s=.95):
    def F(f,t): f=sat(f.astype(np.float32),s); return roll((f-np.array([bl*2.0,bl*1.05,bl*.9],np.float32))*gain,165,1.15)
    return F
def school(f,t):
    f=f.astype(np.float32); f=np.clip((sat(f,1.0)-np.array([80,48,42],np.float32))*2.05,0,None); return roll(f,165,1.15)
def knot(f,t):
    """the pale arms stay, the brown sponge they grip and the green water behind go to black"""
    f=f.astype(np.float32); l=lum(f); q=cv2.GaussianBlur(l,(0,0),.7); loc=cv2.GaussianBlur(q,(0,0),34); m=sm(q,112+.25*(loc-120),205+.25*(loc-120)); red=sm(cv2.GaussianBlur(f[:,:,2]-f[:,:,1],(0,0),5),16,40); m*=(1-.55*red); g=sat(f,.72)*np.array([.97,1.0,1.03],np.float32)
    return roll(np.clip(g-34,0,None)*1.45*(m**1.25)[:,:,None],180,1.25)
def K(*k): k=np.array(k); return lambda t:[float(np.interp(t,k[:,0],k[:,j])) for j in (1,2,3)]
def KS(*k): k=np.array(k); from scipy.interpolate import CubicSpline; f=CubicSpline(k[:,0],k[:,1:],bc_type='natural'); return lambda t:[float(v) for v in f(min(max(t,k[0,0]),k[-1,0]))]      # the same without corners: one long move
C=[ # film time, clip, clip time, rate, treatment, camera over clip time (centre x, y, width), angle, id
(89.906,'A121',27.025,1,None,None,0,'s14'),                              # the last two yanks of the drop, see s06_drop
(90.656,'A129',20.84,1,gold,K((20.84,.545,.55,.52),(20.95,.53,.53,.52),(21.04,.51,.47,.58),(21.12,.49,.455,.60),(21.24,.485,.46,.60),(21.30,.53,.46,.60),(21.38,.62,.47,.60)),0,'s15'),
(91.219,'A090',4.45,1,eel,K((4.45,.375,.67,.62),(5.39,.365,.645,.575)),0,'s16'),
(92.156,'A090',5.387,1,eel,K((5.387,.42,.62,.52),(5.8,.46,.60,.51),(6.14,.48,.58,.50)),0,'s17'),
(92.906,'A090',6.137,1,eel,K((6.137,.49,.56,.42),(6.6,.50,.53,.41),(6.89,.505,.505,.40)),0,'s18'),
(93.656,'A090',6.887,1,eel,K((6.887,.515,.51,.33),(7.3,.50,.44,.34),(7.64,.44,.31,.36)),0,'s19'),
(94.406,'A100',75.2,1,cape,K((75.2,.60,.64,.70),(75.95,.62,.64,.66)),0,'s20'),
(95.156,'A100',76.5,1,cape,K((76.5,.62,.60,.50),(77.25,.60,.58,.48)),0,'s21'),
(95.906,'A100',77.6,1,cape,K((77.6,.61,.56,.37),(78.35,.62,.55,.355)),0,'s22'),
(96.656,'A100',78.7,1,cape,K((78.7,.625,.52,.315),(79.1,.625,.52,.305)),0,'s23'),
(97.031,None,0,0,None,None,0,'s24'),
(97.219,'A088',48.35,.66,hook,K((48.35,.440,.452,.640),(48.95,.440,.452,.615)),0,'s25'),
(98.156,'A088',48.97,.66,hook,K((48.97,.442,.453,.445),(49.45,.442,.453,.428)),0,'s26'),
(98.906,'A088',49.47,.66,hook,K((49.47,.443,.454,.312),(49.95,.443,.454,.300)),0,'s27'),
(99.656,'A088',49.97,.66,hook,K((49.97,.444,.455,.223),(50.3,.444,.455,.217)),0,'s28'),
(100.031,'A017',73.95,1,dark(34,1.3),K((73.95,.51,.492,.975),(75,.51,.492,.975)),0,'s29'),
(100.406,'A017',74.325,1,dark(34,1.3),KS((74.3,.585,.44,.77),(75.2,.58,.425,.765),(76.1,.54,.388,.74),(76.9,.445,.355,.68),(77.6,.43,.405,.63),(78.2,.475,.385,.59),(78.81,.555,.365,.555)),0,'s30'),
(104.906,'A068',102.4,1,dark(24,1.5),K((102.4,.6,.45,.8),(104,.6,.45,.74)),0,'s31'),
(106.406,'A006',25.5,1,school,K((25.5,.5,.5,.515),(30,.5,.5,.518)),80,'s32'),
(110.906,'A095',13.0,1,knot,K((13,.505,.50,.86),(13.75,.50,.50,.68),(14.5,.495,.50,.40)),0,'s33'),
(112.406,None,0,0,None,None,0,'')]
class Scene:
    def __init__(s,ts):
        s.S={}
        for i in range(len(C)-1):
            q=[t for t in ts if fr(C[i][0])<=int(t*30+.5)<fr(C[i+1][0])]
            if q and C[i][1]=='A121': s.D=Drop()
            elif q and C[i][1]: a=C[i][2]; s.S[i]=(true if C[i][1]=='A129' else Src)(C[i][1],max(0,a+(min(q)-C[i][0])*C[i][3]-.12),a+(max(q)-C[i][0])*C[i][3]+.12)
    def frame(s,i):
        k=max(j for j in range(len(C)-1) if fr(C[j][0])<=i); t0,c,a,r,L,cam,ang,_=C[k]; d=(i-fr(t0))/30.
        if c is None: return np.zeros((H,W,3),np.float32),0.
        if c=='A121': return crisp(s.D.shut(i),.3),1.1
        st=a+d*r+.004; f=s.S[k].mid(st) if r!=1 else s.S[k].near(st); cx,cy,w=cam(st); hit=1+.10*math.exp(-d/.045)*(1 if c not in('A006','A017','A095','A068') else 0); g=L(f,st) if c!='A129' else L(f,st,int(round(s.S[k].idx(st)))+round(s.S[k].a*s.S[k].f)); im=view(g,cx,cy,w*hit,ang)
        if c=='A095': u=d/1.5; im*=(1-(.35+.6*u)*sm(np.hypot(X*.8,Y),760-420*u,1150-560*u))[:,:,None]
        if c=='A006': im*=float(.55+.45*sm(d,0,.12)) if d<.12 else 1
        return crisp(im,.35 if mag1080(c,w)>3 else .15),1.15
if __name__=='__main__':
    for c in C[:-1]:
        if c[1] and c[5]: w=min(c[5](t)[2] for t in np.linspace(c[2],c[2]+1.5,8)); print(c[7],c[1],round(mag1080(c[1],w),1))
