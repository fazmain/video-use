"""Scenes 1 and 2: plain white, a crack, a gap, black; then the cable at night. 0 - 13.219"""
from core import *
T0,T1=0.,13.219
DATA=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/data/open.json'))
ANG=-63.; PT=(.605*1280,.547*720)                       # a point on the crack at 48.19 s and the turn that stands it upright
def _white(f,lo,hi,red=True):
    """ice to near white; the ship's red bow and everything outside the picture is white too"""
    f=f.astype(np.float32); r=f[:,:,2]-np.maximum(f[:,:,0],f[:,:,1]); m=cv2.GaussianBlur(cv2.dilate(sm(r,14,34),np.ones((61,61))),(0,0),30)[:,:,None]
    g=np.clip((sat(f,.38)-lo)/(hi-lo),0,1.02); g=g**1.15*250; return g*(1-m)+250*m
class Scene:
    def __init__(s,ts):
        if any(t<7.9 for t in ts): s.crack=Src('A005',46.4,48.9); s._seams()
        if any(5.4<t<10.45 for t in ts): s.gap=Src('A005',17.96,19.9)
        if any(t>=10.39 for t in ts): s.cab=Src('A045',45.4,51.85)
        e=np.ones((720,1280),np.float32); e[:70]=0; e[:,:70]=0; e[:,-70:]=0; e[-60:]=0; s.edge=sm(cv2.GaussianBlur(e,(0,0),45),.1,.95)
    # ---- the crack
    def mat(s,k,z,turn=0.):
        M=[np.vstack([m,[0,0,1]]) for m in DATA['crack']]; q=min(max(k,0),len(M)-1.001); i=int(q); u=q-i; Mk=M[i]*(1-u)+M[i+1]*u
        ref=M[int(1.79*23.976)]; p=np.linalg.inv(ref)@np.array([PT[0],PT[1],1.])                       # the point in the first frame
        R=np.vstack([cv2.getRotationMatrix2D((float(p[0]),float(p[1])),ANG+turn,z*S),[0,0,1]]); R[0,2]+=(W-1)/2-p[0]; R[1,2]+=(H-1)/2-p[1]
        return R@np.linalg.inv(Mk)
    def _seams(s):
        """the exact course of the crack down the screen, in 1080 units at zoom 1, read off eight frames"""
        s.kk=list(range(1,57,8)); prev=None; R=[]
        for k in s.kk[::-1]: prev=s._trace(k,prev); R.append(prev)
        s.sy=((np.arange(H)-(H-1)/2)/S/1.2).astype(np.float32); s.seam=np.array(R[::-1])
    def _trace(s,k,prev):
        f=lum(s.crack.F[k].astype(np.float32)); g=cv2.warpAffine(f,s.mat(k,1.2)[:2],(W,H),flags=cv2.INTER_AREA,borderValue=255); g=cv2.GaussianBlur(g,(0,0),2*S)
        c=g-cv2.GaussianBlur(g,(0,0),36*S); r=300 if prev is None else 60; a,b=int(W/2-r*S),int(W/2+r*S)
        base=np.zeros(H) if prev is None else prev*S*1.2
        c=np.stack([c[y,int(a+base[y]):int(a+base[y])+b-a] for y in range(H)]); D=c.copy(); P=np.zeros(c.shape,int)
        for y in range(1,H):
            q=np.stack([np.roll(D[y-1],1),D[y-1],np.roll(D[y-1],-1)]); q[0,0]=q[2,-1]=9e9; j=q.argmin(0); D[y]+=q.min(0); P[y]=np.arange(c.shape[1])+j-1
        x=[int(D[-1].argmin())]
        for y in range(H-1,0,-1): x.append(int(P[y,x[-1]]))
        x=np.array(x[::-1],np.float32); x=x+np.array([int(a+v) for v in base])-(W-1)/2; return cv2.GaussianBlur(x[:,None],(1,0),0,sigmaX=1,sigmaY=3*S).ravel()/S/1.2 if False else x/S/1.2
    def ice(s,t):
        z=float(np.interp(t,[1.4,7.4],[2.05,2.75])); z=2.05*math.exp((t-1.4)/6*math.log(2.75/2.05)); src=46.4+(min(t,7.8)-1.4)*2.45/5.6; k=(src-46.4)*23.976
        f=s.crack.mid(src); lo=60+20*sm(t,1.4,6); hi=np.interp(t,[1.4,2.2,6.4],[168,172,182]); im=_white(f,lo,hi); A=s.mat(k,z)[:2]
        im=250-cv2.warpAffine((250-im)*s.edge[:,:,None],A,(W,H),flags=cv2.INTER_CUBIC,borderValue=(0,0,0))
        q=np.clip(np.interp(k,s.kk,range(len(s.kk))),0,len(s.kk)-1.001); j=int(q); sx=s.seam[j]*(1-(q-j))+s.seam[j+1]*(q-j)
        c=(np.interp(Y[:,0]/z,s.sy,sx).astype(np.float32)*z)[:,None]; r=np.interp(t,[1.4,2.6,5.5],[170,300,900]); far=sm(np.abs(X-c),r*.35,r)*np.interp(t,[1.4,3,6],[.97,.80,.35]); far=np.maximum(far,sm(np.abs(X),620,930)*.9)[:,:,None]
        return im*(1-far)+250*far,c
    def crackframe(s,t):
        if t<1.4: return np.full((H,W,3),250,np.float32)
        d=float(1.0*sm(t,2.2,4.6)+3.0*sm(t,4.2,6.0)+9*sm(t,5.4,6.4)+1150*np.clip((t-6.0)/1.85,0,1)**2.6)        # half the width of the opening
        im,c=s.ice(t)
        if t<5.9: # the line itself darkens and thickens
            q=np.abs(X-c); return im*(1-(1-sm(q,d*.6,d+1.6))*min(1,d/1.5))[:,:,None]
        ys=np.repeat(np.arange(H,dtype=np.float32)[:,None],W,1); xs=np.repeat(np.arange(W,dtype=np.float32)[None],H,0); par=.0
        L=cv2.remap(im,xs+d*S,ys,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); R_=cv2.remap(im,xs-d*S,ys,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        n=2.2*np.sin(Y/7.)+3*np.sin(Y/23.+1); al=1-sm(X,c-d-1.2+n*min(1,d/30),c-d+1.2+n*min(1,d/30)); ar=sm(X,c+d-1.2-n*min(1,d/30),c+d+1.2-n*min(1,d/30))
        under=s.gapframe(t); q=np.minimum(X-(c-d),(c+d)-X); under=under*(.35+.65*sm(q,0,34))[:,:,None]
        return under*(1-np.maximum(al,ar))[:,:,None]+L*al[:,:,None]+R_*ar[:,:,None]
    def gapframe(s,t):
        u=np.clip((t-6.0)/(10.4-6.0),0,1); src=17.96+1.03*u**1.05; f=s.gap.mid(min(src,19.8)).astype(np.float32); w=.62-.06*u; cx=np.interp(src,[17.96,18.3,18.7,19.2,19.8],[.425,.405,.36,.33,.33]); cy=.34+.02*u
        r=f[:,:,2]-np.maximum(f[:,:,0],f[:,:,1]); m=cv2.GaussianBlur(cv2.dilate(sm(r,14,34),np.ones((15,15))),(0,0),7)[:,:,None]; f=f*(1-m)
        lo=np.interp(u,[0,.35,1],[78,100,128]); lo=lo+(46*sm(.34-np.arange(1280)/1280.,0,.30)*sm(u,.3,.7))[None,:,None]; g=np.clip((sat(f,.35)-lo)/(212-lo),0,1.02)**1.1*250; im=view(g,cx,cy,w)
        return np.clip(im,0,250)*(1-.0*u)
    # ---- the cable
    CUT=[(10.406,45.606,24),(11.156,47.21,24),(11.906,48.58,24),(12.656,49.96,24)]
    def cable(s,t):
        i=max(j for j,c in enumerate(s.CUT) if fr(c[0])<=int(t*30+.5) or j==0); t0,a,_=s.CUT[i]; n=int(t*30+.5)-fr(t0); P=[p for p in DATA['cable'] if p[1] is not None and p[4]>50 and p[3]<20 and p[0]>=a-.001]
        p=P[min(n//2,len(P)-1)]; im=s.cab.F[int(round((p[0]-45.4)*24))].astype(np.float32); x0,x1=p[1]*1920,p[2]*1920; ang=math.degrees(math.atan2(x1-x0,1080)); w=(.60,.60,.56,.56)[i]*(1-.02*n/22); cy=(.66,.665,.555,.55)[i]
        o=np.clip((im-20)*1.16,0,255); b=o[:,:,0]-np.maximum(o[:,:,1],o[:,:,2]); o[:,:,0]-=np.clip(b,0,None)*.35; q=cv2.GaussianBlur(np.maximum(o,0),(0,0),4); dk=sm(q[:,:,0]/(q[:,:,1]+8),1.25,2.1)*(1-sm(q[:,:,1],30,70)); o*=(1-.9*dk)[:,:,None]
        gh=(1-sm(q.max(2),45,80))*sm(q[:,:,2]/(q[:,:,1]+6),1.3,2.); o*=(1-gh)[:,:,None]
        o=view(o,(x0+(x1-x0)*cy)/1920,cy,w,-ang)
        z=1/w; q=np.abs(X); cab=(1-sm(q,12*z/1.6,26*z/1.6))[:,:,None]                            # the cable keeps its light when everything else goes
        up=1-.55*sm(-Y,120,560)[:,:,None]*(1-cab); o*=up
        if i==3:
            d=(n)/16.; k=1-sm(d,.10,.85); lit=o*cab; c=sm(d,.35,1.); g=lit.mean(2,keepdims=True)*np.array([1.18,.92,.62],np.float32)*.62; o=o*k*(1-cab)+lit*(1-c)*cab+g*c
            if c>0: o*=(1-c*sm(q,1.5+6*(1-c),4+18*(1-c)))[:,:,None]                            # it thins to a thread
            e=quint((t-12.78)/.38)                                                                # and hangs, as the lure's own thread does in the next frame
            if e>0:
                if not hasattr(s,'curve'):
                    import s03_fall; F=s03_fall.Scene([fr(13.219)/30.]).frame(fr(13.219)); F=F[0] if isinstance(F,tuple) else F; g=np.clip(F.max(2)-14,0,None); g[np.abs(X)>420]=0; xc=(g*X).sum(1)/(g.sum(1)+1e-3); ok=g.sum(1)>8*S; r=np.arange(H); s.curve=np.polyval(np.polyfit(r[ok],xc[ok],6),r); s.last=F
                o=cv2.remap(o.astype(np.float32),(xx-(s.curve*S*e)[:,None]).astype(np.float32),yy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); v=sm(t,12.98,13.19); o=o*(1-v)+s.last*v
        return o
    def frame(s,i):
        t=i/30.
        if i<fr(10.406): return (s.crackframe(t) if t<7.86 else s.gapframe(t)),1.0
        return s.cable(t),1.0
