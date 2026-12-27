"""Scene 10: nine eyes, one pupil, always the same size in the same place. 112.406 - 118.406"""
from core import *
from scipy.ndimage import gaussian_filter1d as gf
T0,T1=112.406,118.406
RP=138                                                                   # radius of the pupil in 1080 units; scenes 11 and 12 use the same number
h=[112.406,113.156,113.906,114.656,115.031,115.781,116.344,116.906,117.656,118.406]
ORDER=['A109','A116','A073','A075','A057','A070','A049','A067','A069']
# clip: reference time, eye place (fraction of frame), and pupil centre and radius measured on a 480x360 tile
EYE={'A109':(18.5,.327,.585,.028,263,199,70),'A116':(30,.508,.275,.026,244,174,71),'A073':(41,.53,.355,.032,237,190,84),'A075':(92.3,.38,.555,.038,252,174,64),'A057':(27.5,.46,.66,.034,256,180,60),'A070':(30,866.7/1920,502/1080,46/1920,240,180,88),'A049':(35,.488,.60,.035,215,188,58),'A067':(45,.466,.515,.024,237,193,90),'A069':(78.8,.655,.42,.07,246,169,60)}
IN={'A069':78.55}
FULL=(1920,1080)
EDGE={'A073':(.8,.6,760,1000),'A049':(1,.12,700,960),'A057':(0,-1,420,590),'A070':(-1,-.25,560,800)}   # direction and distance over which the light dies on one side: teeth, gravel, a strip of water
def geom(c): t,x,y,r,px,py,pr=EYE[c]; s0=88/(r*1920); return x*1920+(px-240)/s0,y*1080+(py-180)/s0,pr/s0
def track(c,n):
    p=CACHE+f'cache/eye_{c}.npy'
    if os.path.exists(p): return np.load(p)
    t=EYE[c][0]; t0=IN.get(c,t); cx,cy,pR=geom(c); g=lambda f:cv2.GaussianBlur(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),(0,0),1.); ref=g(one(c,t,FULL)); b=int(pR*1.7); X0,Y0=int(max(0,cx-b)),int(max(0,cy-b)); T=ref[Y0:int(cy+b),X0:int(cx+b)]; P=[]
    for f in load(c,t0,t0+n/30.+.1,FULL):
        a,bb=max(0,X0-130),max(0,Y0-130); w=g(f)[bb:Y0+T.shape[0]+130,a:X0+T.shape[1]+130]; m=cv2.matchTemplate(w,T,cv2.TM_CCOEFF_NORMED); _,v,_,l=cv2.minMaxLoc(m); lx,ly=l
        if 0<lx<m.shape[1]-1 and 0<ly<m.shape[0]-1:                       # finer than a pixel
            q=m[ly,lx-1:lx+2]; lx+=(q[0]-q[2])/(2*(q[0]-2*q[1]+q[2])+1e-9); q=m[ly-1:ly+2,l[0]]; ly+=(q[0]-q[2])/(2*(q[0]-2*q[1]+q[2])+1e-9)
        P.append((a+lx+cx-X0,bb+ly+cy-Y0,v))
    P=np.array(P); P[:,:2]=gf(P[:,:2],1.6,axis=0,mode='nearest'); np.save(p,P); return P
class Scene:
    def __init__(s,ts):
        s.E={}
        for i,c in enumerate(ORDER):
            q=[t for t in ts if fr(h[i])<=int(t*30+.5)<fr(h[i+1])]
            if q or os.environ.get('LURE_ALL'):
                n=fr(h[i+1])-fr(h[i]); t0=IN.get(c,EYE[c][0]); P=track(c,n); s.E[i]=(Src(c,t0,t0+n/30.+.05,FULL),P,t0,n); s.lev(i)
    def raw(s,i,j):
        S_,P,t0,n=s.E[i][:4]; c=ORDER[i]; q=S_.idx(t0+j/30.); f=S_.near(t0+j/30.); k=min(int(round(q)),len(P)-1); x,y=P[k][:2]; z=S*RP/geom(c)[2]*(1+.05*j/n)
        M=np.array([[z,0,(W-1)/2-x*z],[0,z,(H-1)/2-y*z]],np.float32); f=cv2.GaussianBlur(f,(0,0),.8)
        return cv2.warpAffine(f,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)
    def mask(s,c,im,z=1.):
        if c=='A067':                                                     # an octopus on olive mud: its outline is drawn by hand, it does not move
            P=(np.array([(1050,700),(1080,640),(1150,590),(1230,572),(1300,582),(1355,612),(1400,588),(1480,562),(1580,553),(1700,577),(1800,628),(1880,675),(1960,745),(1960,1200),(1010,1200),(1045,1060),(1062,990),(1092,900),(1102,835),(1072,785),(1050,740)],np.float64)-[1443,813])*2*z
            m=np.zeros((H,W),np.uint8); cv2.fillPoly(m,[np.round((P*S+[(W-1)/2,(H-1)/2])*16).astype(np.int32)],255,cv2.LINE_AA,4); return .05+.95*cv2.GaussianBlur(m,(0,0),11*S).astype(np.float32)[:,:,None]/255
        if c not in('A116','A057','A113'): return 1.
        q=cv2.GaussianBlur(cv2.resize(im,(960,540),interpolation=cv2.INTER_AREA),(0,0),5); b,g,r=q[:,:,0],q[:,:,1],q[:,:,2]; R=np.hypot(*(np.mgrid[0:540,0:960]-np.array([269.5,479.5])[:,None,None])).astype(np.float32)
        m=dict(A116=(r-g)/22+.25,A057=(b-g)/9-.1,A113=(r-1.22*g)/18+.2,A067=(r-1.13*g)/12+.1)[c]; m=np.where(R<RP*.5*(1.75 if c!='A067' else 2.1),1,np.clip(m,0,1)).astype(np.float32)
        m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,cv2.getStructuringElement(2,(41,41) if c!='A067' else (75,75))); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,cv2.getStructuringElement(2,(35,35) if c!='A067' else (71,71))); return cv2.resize(cv2.GaussianBlur(m,(0,0),4 if c!='A067' else 9),(W,H),interpolation=cv2.INTER_CUBIC)[:,:,None].clip(0,1)
    def lev(s,i):
        raw=s.raw(i,0); im=raw*s.mask(ORDER[i],raw); bl=np.percentile((raw if ORDER[i]=='A067' else im).mean(2),3); q=(RR>RP*1.05)&(RR<RP*2.4); s.E[i]=s.E[i]+(np.median(im[q].max(1)),bl)
    def frame(s,f):
        i=max(k for k in range(9) if fr(h[k])<=f); c=ORDER[i]; im=s.raw(i,f-fr(h[i])); im=im*s.mask(c,im,1+.05*(f-fr(h[i]))/s.E[i][3]); lev,bl=s.E[i][4:]
        im=np.clip((sat(im,.98)-bl*.8)*np.clip(135/max(lev-bl*.8,20),.7,2.2),0,None); mx=im.max(2,keepdims=True)+1e-3; im=.7*im*(roll(mx,150,1.32)/mx)+.3*roll(im,150,1.32)
        L=1.06-.70*np.clip((np.hypot(X/1920,Y/1920)-.12)/.46,0,1)**1.2; im*=L[:,:,None]; e=EDGE.get(c)
        if e: im*=(1-(1. if c=='A070' else .93)*sm(e[0]*X+e[1]*Y,e[2],e[3]))[:,:,None]
        # one light for all of them: it dies toward the edges, never a rim
        if c=='A075':                                                     # this fish's pupil is no circle: the black has its own shape, drawn by hand
            P=(np.array([(312,152),(334,159),(345,182),(345,260),(336,340),(327,400),(318,461),(290,456),(262,441),(246,412),(232,380),(224,418),(200,394),(182,350),(172,310),(177,260),(195,220),(225,184),(265,161)],np.float64)-300)*(1+.05*(f-fr(h[i]))/s.E[i][3]); m=np.zeros((H,W),np.uint8)
            cv2.fillPoly(m,[np.round((P*S+[(W-1)/2,(H-1)/2])*16).astype(np.int32)],255,cv2.LINE_AA,4); im*=(1-.97*cv2.GaussianBlur(m,(0,0),4*S).astype(np.float32)/255)[:,:,None]
        elif c!='A109': im*=(1-.97*np.clip((RP*.95-RR)/18,0,1))[:,:,None]
        return crisp(im,.4,1.3),1.2
if __name__=='__main__':
    for c in ORDER: print(c,'enlarged at 1920:',round(RP/geom(c)[2]*1920/props(c)[0],1))
