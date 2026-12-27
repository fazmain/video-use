"""LURE: shared tools. One setting decides the size of everything: LURE_H (540, 1080...)."""
import os, math, json, subprocess, functools
for _k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'): os.environ.setdefault(_k,'1')
import numpy as np, cv2
cv2.setNumThreads(1)
H=int(os.environ.get('LURE_H','540')); W=H*16//9; S=H/1080.          # S: pixels of output per pixel of a 1080 frame
ROOT=os.environ.get('LURE_ROOT','/root/trial/fall/')
CACHE=os.environ.get('LURE_CACHE','cache/')
FPS=30; N_ALL=4440
HITS=json.load(open(ROOT+'music/map.json'))['hits']
fr=lambda t:int(math.floor(t*FPS+1e-4))                               # the frame a cut at t lands on: at or just before the hit
yy,xx=np.mgrid[0:H,0:W].astype(np.float32)
X=(xx-(W-1)/2)/S; Y=(yy-(H-1)/2)/S; RR=np.hypot(X,Y); TH=np.arctan2(X,-Y)%(2*math.pi)   # centred, in 1080 units; TH 0=up, clockwise
TAU=2*math.pi
def sm(x,a,b):
    u=np.clip((x-a)/(b-a),0,1); return u*u*(3-2*u)
def quint(u):
    u=float(np.clip(u,0,1)); return u*u*u*(u*(6*u-15)+10)
@functools.lru_cache(None)
def props(clip):
    o=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,r_frame_rate','-of','csv=p=0',ROOT+f'clips/{clip}.mp4'],capture_output=True,text=True).stdout.strip().split(',')
    a,b=o[2].split('/'); return int(o[0]),int(o[1]),float(a)/float(b)
INTERLACED=set('A009 A014 A015 A021 A022 A023 A024 A029 A033 A037 A041 A049 A053 A057 A059 A065 A066 A080 A081 A089 A109 A111 A112 A114 A116 A120 A123 A125 A126 A128'.split())   # measured: two half-pictures per frame
def load(clip,a,b,size=None):
    """every source frame from a to b seconds, at the clip's own size and rate (BGR uint8)"""
    w,h,f=props(clip); vf=[]
    fl=['bwdif=mode=send_frame:parity=tff:deint=all'] if clip in INTERLACED else []
    if size: fl.append(f'scale={size[0]}:{size[1]}:flags=lanczos'); w,h=size
    if fl: vf=['-vf',','.join(fl)]
    n=int(round((b-a)*f))+1
    r=subprocess.run(['ffmpeg','-nostdin','-v','error','-threads','2','-ss',f'{max(a-.0005,0):.4f}','-i',ROOT+f'clips/{clip}.mp4','-frames:v',str(n)]+vf+['-f','rawvideo','-pix_fmt','bgr24','-'],capture_output=True).stdout
    k=len(r)//(w*h*3); return np.frombuffer(r[:k*w*h*3],np.uint8).reshape(k,h,w,3)
def one(clip,t,size=None): return load(clip,t,t,size)[0]
_dis=None
def flow(a,b,scale=.5):
    global _dis
    if _dis is None: _dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    g=[cv2.cvtColor(cv2.resize(np.clip(q,0,255).astype(np.uint8),None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY) for q in (a,b)]
    f=_dis.calc(g[0],g[1],None); f=cv2.GaussianBlur(f,(0,0),1.5)
    return cv2.resize(f,(a.shape[1],a.shape[0]))/scale
def tween(a,b,u,scale=.5,fl=None):
    """the picture u of the way from a to b, moved along optical flow; where the two flows disagree it blends instead"""
    u=float(u)
    if u<.02: return a.astype(np.float32)
    if u>.98: return b.astype(np.float32)
    fab,fba=fl if fl is not None else (flow(a,b,scale),flow(b,a,scale)); h,w=a.shape[:2]
    gy,gx=np.mgrid[0:h,0:w].astype(np.float32)
    A=cv2.remap(a,gx-u*fab[:,:,0],gy-u*fab[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    B=cv2.remap(b,gx-(1-u)*fba[:,:,0],gy-(1-u)*fba[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    back=cv2.remap(fba,gx+fab[:,:,0],gy+fab[:,:,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    bad=sm(np.hypot(*(np.moveaxis(fab+back,2,0))),1.5,5.)[:,:,None].astype(np.float32); bad=cv2.GaussianBlur(bad,(0,0),3)[:,:,None]
    pl=a.astype(np.float32)*(1-u)+b.astype(np.float32)*u
    return (A*(1-u)+B*u)*(1-bad)+pl*bad
class Src:
    """a stretch of a clip; at(t) gives the picture at clip time t, between frames if asked"""
    def __init__(s,clip,a,b,size=None): s.c,s.a,s.f=clip,a,props(clip)[2]; s.F=load(clip,a,b+.05,size); s.h,s.w=s.F.shape[1:3]; s._fl={}
    def idx(s,t): return float(min(max((t-s.a)*s.f,0),len(s.F)-1))
    def near(s,t): return s.F[int(round(s.idx(t)))]
    def mid(s,t,scale=.5):
        q=s.idx(t); k=min(int(q),len(s.F)-2); u=q-k
        if k not in s._fl:
            s._fl={k:(flow(s.F[k],s.F[k+1],scale),flow(s.F[k+1],s.F[k],scale))}
        return tween(s.F[k],s.F[k+1],u,scale,s._fl[k])
def view(im,cx,cy,w,ang=0,W_=None,H_=None,border=cv2.BORDER_CONSTANT,dx=0,dy=0):
    """crop: centre cx,cy and width w as fractions of the picture; returns float at output size. dx,dy: where the centre lands (fractions of frame, 0=centre)"""
    W_=W_ or W; H_=H_ or H; h0,w0=im.shape[:2]; s=W_/(w*w0); M=cv2.getRotationMatrix2D((cx*w0-.5,cy*h0-.5),ang,s); M[0,2]+=(W_-1)/2-(cx*w0-.5)+dx*W_; M[1,2]+=(H_-1)/2-(cy*h0-.5)+dy*H_
    if s<.75: im=cv2.GaussianBlur(im,(0,0),.42/s)
    return cv2.warpAffine(im,M,(W_,H_),flags=cv2.INTER_LINEAR if s<.75 else cv2.INTER_CUBIC,borderMode=border,borderValue=(0,0,0)).astype(np.float32)
def mag1080(clip,w): return 1920/(w*props(clip)[0])                   # how many times a source pixel is enlarged in a 1920 finish
def sat(f,k): g=f.mean(2,keepdims=True); return g+(f-g)*k
def lum(f): return f@np.array([.11,.59,.30],np.float32)
def clean(m,o=5,c=25,b=2.5):
    m=(np.clip(m,0,1)*255).astype(np.uint8)
    if o: m=cv2.morphologyEx(m,cv2.MORPH_OPEN,cv2.getStructuringElement(2,(o,o)))
    if c: m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,cv2.getStructuringElement(2,(c,c)))
    return cv2.GaussianBlur(m,(0,0),b).astype(np.float32)/255
def big(m,keep=.12,grow=9):
    b=(m>.4).astype(np.uint8); n,l,s,_=cv2.connectedComponentsWithStats(b)
    if n<2: return m
    mx=s[1:,4].max(); lut=np.zeros(n,np.float32); lut[1:]=s[1:,4]>mx*keep
    return m*cv2.GaussianBlur(cv2.dilate(lut[l],np.ones((grow,grow))),(0,0),2)
def bgmap(g):
    s=cv2.resize(g,(64,36),interpolation=cv2.INTER_AREA); s=cv2.erode(s,np.ones((9,9))); s=cv2.GaussianBlur(s,(0,0),6); return cv2.resize(s,(g.shape[1],g.shape[0]))
def key(f,thr=1.0,gain=1.0,floor=6):
    """background to black: take away a smooth local minimum of the picture"""
    g=f.astype(np.float32); return np.clip(np.clip(g-bgmap(g)*thr-floor,0,None)*gain,0,255)
def key2(f,thr=1.0,floor=10,ramp=60,spill=.45,gain=1.0):
    g=f.astype(np.float32); bg=bgmap(g); d=(g-bg*thr-floor).max(2); a=np.clip(d/ramp,0,1); a=(a*a*(3-2*a))[:,:,None]
    return np.clip((g-bg*spill)*a*gain,0,255)
def roll(f,k=165.,p=1.15): return 255*(1-np.exp(-(np.clip(f,0,None)/k)**p))
def crisp(im,amt=.35,r=1.1):
    return np.clip(im+amt*(im-cv2.GaussianBlur(im,(0,0),r*H/540)),0,255)
_G=None
def grain(im,i,amt=1.0):
    """fine even grain, stronger in the mid tones, almost nothing in true black"""
    global _G
    if _G is None:
        r=np.random.RandomState(7); g=r.normal(0,1,(H+256,W+256)).astype(np.float32)
        if H>720: g=cv2.GaussianBlur(g,(0,0),.75); g/=g.std()
        _G=g
    r=np.random.RandomState(1000+i); a,b=r.randint(0,256,2); g=_G[a:a+H,b:b+W]
    l=im.max(2); k=(.35+3.4*np.sqrt(np.clip(l,0,255)/255)*(1-.45*l/255))*(l>1.2)
    return im+(g*k*amt)[:,:,None]
class Pipe:
    def __init__(s,path,crf=15,preset='medium',audio=None):
        s.p=subprocess.Popen(['ffmpeg','-y','-nostdin','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-threads','2','-crf',str(crf),'-preset',preset,'-g','60','-video_track_timescale','30000',path],stdin=subprocess.PIPE)
    def put(s,f): s.p.stdin.write(f.tobytes())
    def close(s): s.p.stdin.close(); assert s.p.wait()==0
def sheet(ims,cols,path,labels=None,w=320,gap=3,q=88):
    h=w*9//16; rows=(len(ims)+cols-1)//cols; Sx=np.zeros((rows*(h+gap),cols*(w+gap),3),np.uint8)+30
    for i,im in enumerate(ims):
        im=cv2.resize(np.clip(im,0,255).astype(np.uint8),(w,h),interpolation=cv2.INTER_AREA)
        if labels:
            for c,th in(((0,0,0),3),((255,255,255),1)): cv2.putText(im,str(labels[i]),(4,12),0,.38,c,th,cv2.LINE_AA)
        a,b=(i//cols)*(h+gap),(i%cols)*(w+gap); Sx[a:a+h,b:b+w]=im
    cv2.imwrite(path,Sx,[1,q])
