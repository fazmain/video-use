"""Scene 12: one thread on black, what hangs from it, the word. 136.406 - 148.0. One take, a quarter of its speed, from beginning to end."""
from core import *
from PIL import Image,ImageDraw,ImageFont
T0,T1=136.406,148.0; IN,RATE=50.85,.245
FONT=os.environ.get('LURE_FONT','/mnt/skills/examples/canvas-design/canvas-fonts/Italiana-Regular.ttf')
def steady(F):
    """each picture averaged with its two neighbours on either side, moved onto it by optical flow: takes the coding noise out, keeps the detail"""
    out=[]; n=len(F)
    for i in range(n):
        a=F[i].astype(np.float32); ac=a.copy(); w=np.ones(a.shape[:2],np.float32)[:,:,None]; gy,gx=np.mgrid[0:a.shape[0],0:a.shape[1]].astype(np.float32)
        for d in(-2,-1,1,2):
            if not 0<=i+d<n: continue
            f=flow(F[i],F[i+d],1.0); b=cv2.remap(F[i+d],gx+f[:,:,0],gy+f[:,:,1],cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32); k=np.exp(-(cv2.GaussianBlur(np.abs(b-a).max(2),(0,0),1.5)/7.)**2)[:,:,None]*(.9 if abs(d)==1 else .7); ac+=b*k; w+=k
        out.append(np.clip(ac/w+.5,0,255).astype(np.uint8))
    return np.array(out)
def true(c,a,b):
    """a stretch that starts exactly on a picture of the clip, so that two segments never disagree by a picture"""
    f=props(c)[2]; return Src(c,math.floor(a*f+1e-3)/f,b)
def specks(f):
    """snow far from the fish and its threads goes to black"""
    a=(f.max(2)>5).astype(np.uint8); n,l,_,_=cv2.connectedComponentsWithStats(cv2.dilate(a,np.ones((11,11),np.uint8))); c=np.bincount(l[a>0],minlength=n); k=(c>140).astype(np.float32); k[0]=1
    return f*cv2.GaussianBlur(k[l],(0,0),1.2)[:,:,None]
class Scene:
    def __init__(s,ts):
        a,b=[IN+(t-T0)*RATE for t in(min(ts),max(ts))]; a=max(49.8,a-.12); s.S=true('A098',a,min(b+.15,53.58)); s.S.F=steady(s.S.F); w=np.zeros((1080,1920),np.uint8); p=Image.new('L',(W,H)); d=ImageDraw.Draw(p); f=ImageFont.truetype(FONT,int(round(150*S)))
        for x,c in zip((264,461,670,880),'LURE'): d.text((x*S,300*S),c,font=f,fill=255,anchor='mm')
        s.W=np.array(p).astype(np.float32)[:,:,None]/255*np.array([232,205,168],np.float32)
    def frame(s,i):
        t=i/30.+.004; st=min(IN+(t-T0)*RATE,53.5); f=s.S.mid(st,1.0); f=np.clip(f-np.array([22,11,9],np.float32),0,None)*1.1; f=specks(f)
        u=quint((t-138.4)/4.4); cx=835*(1-u)+694*u; cy=150*(1-u)+385*u; w=(600+9*(t-T0))*(1-u)+1180*u; im=view(f,cx/1280,cy/720,w/1280)
        b=1-quint((t-144.2)/1.5)
        if t>144.2:
            v=(st-50.85)/2.65; q=np.array([(x+58*(v-.925)*max(0,(262-y)/209)**1.2,y) for x,y in((764,436),(766,429),(783,348),(802,260),(822,226),(857,159),(888,107),(923,53),(948,12),(962,-10))],np.float64); z=W/w; q=(q-[cx,cy])*z+[W/2,H/2]; m=np.zeros((H,W),np.uint8); cv2.polylines(m,[np.round(q*16).astype(np.int32)],False,255,max(1,int(30*S)),cv2.LINE_AA,4)
            m=cv2.GaussianBlur(m,(0,0),7*S).astype(np.float32)[:,:,None]/255; m*=(1-sm(yy/S,520,612))[:,:,None]; im=im*(b+(1-b)*m*1.5)
        g=quint((t-144.95)/.6)
        if g>0: im=np.maximum(im,s.W*g)
        return crisp(im,.45,.9)*(1-quint((t-147.02)/.7))*float(sm(t,T0-.05,T0+.12)),.35
