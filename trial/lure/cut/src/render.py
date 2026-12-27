"""Renders LURE.   LURE_H=540 (default) or 1080 decides the size of everything.
  render.py                       whole film, only the segments that are missing or whose code changed
  render.py 88 97                 only the segments that touch 88 to 97 seconds (always redone)
  render.py --join                only put the segments together with the sound
Segments are kept in CACHE/seg<height>/ and can be redone alone."""
import sys, os, time, json, hashlib, importlib, subprocess, traceback
from core import *
MODS=[('s01_surface',0.),('s03_fall',13.219),('s04_throat',34.30),('s05_silence',52.406),('s07_hunt',89.906),('s10_stare',112.406),('s11_eye',118.406),('s12_line',136.406),(None,148.0)]
NEED=dict(s01_surface=1.6,s03_fall=2.6,s04_throat=3.2,s05_silence=2.2,s07_hunt=1.8,s10_stare=2.2,s11_eye=2.4,s12_line=1.4)   # GB one segment takes
STEP=float(os.environ.get('LURE_STEP','4'))
DIR=CACHE+f'seg{H}/'; HERE=os.path.dirname(os.path.abspath(__file__))+'/'
def segments():
    out=[]
    for (m,a),(_,b) in zip(MODS,MODS[1:]):
        fa,fb=fr(a),fr(b); n=max(1,round((fb-fa)/30/STEP)); e=[fa+round((fb-fa)*k/n) for k in range(n+1)]; out+=[(m,x,y) for x,y in zip(e,e[1:])]
    return out
def tag(m):
    s=open(HERE+'core.py').read()+open(HERE+m+'.py').read()+(open(HERE+'s03_fall.py').read() if m=='s04_throat' else ''); return hashlib.md5(s.encode()).hexdigest()[:10]
def work(a):
    m,x,y=a; t=time.time(); p=DIR+f'{x:04d}_{y:04d}.mp4'
    try:
        M=importlib.import_module(m); s=M.Scene([i/30 for i in range(x,y)]); q=Pipe(p+'.part.mp4',crf=13 if H<=540 else 9 if m=='s12_line' else 14,preset='medium')
        for i in range(x,y):
            r=s.frame(i); im,g=r if isinstance(r,tuple) else (r,1.0); q.put(np.clip(grain(im.astype(np.float32),i,g)+.5,0,255).astype(np.uint8))
        q.close(); os.replace(p+'.part.mp4',p); open(p+'.tag','w').write(tag(m)); return x,y,m,time.time()-t,None
    except Exception: return x,y,m,time.time()-t,traceback.format_exc()
def join(out):
    S_=segments(); L=DIR+'list.txt'; open(L,'w').write(''.join(f"file '{DIR}{x:04d}_{y:04d}.mp4'\n" for _,x,y in S_)); snd=CACHE+'sound.wav'
    if not os.path.exists(snd): import sound; sound.make(snd)
    subprocess.run(['ffmpeg','-y','-nostdin','-v','error','-f','concat','-safe','0','-i',L,'-i',snd,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','320k','-ar','48000','-t','148','-movflags','+faststart',out],check=True)
if __name__=='__main__':
    if '--one' in sys.argv:
        x,y,m,d,e=work((sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))); print(f'{x/30:7.2f}-{y/30:7.2f} {m:12s} {d:6.1f}s {d/(y-x):.2f} s/frame'+('\n'+e if e else ''),flush=True); sys.exit(1 if e else 0)
    os.makedirs(DIR,exist_ok=True); os.makedirs(CACHE+'cache',exist_ok=True); A=[a for a in sys.argv[1:] if a[0]!='-']; J=segments(); out=os.environ.get('LURE_OUT',CACHE+f'film{H}.mp4')
    if '--join' in sys.argv: join(out); sys.exit()
    if A: J=[j for j in J if j[1]/30<float(A[1]) and j[2]/30>float(A[0])]
    else: J=[j for j in J if not (os.path.exists(DIR+f'{j[1]:04d}_{j[2]:04d}.mp4') and os.path.exists(DIR+f'{j[1]:04d}_{j[2]:04d}.mp4.tag') and open(DIR+f'{j[1]:04d}_{j[2]:04d}.mp4.tag').read()==tag(j[0]))]
    t=time.time(); bad=0; print(len(J),'segments at',W,'x',H,flush=True)
    free=int([l.split()[1] for l in open('/proc/meminfo') if 'MemAvailable' in l][0])/1e6*.88; k_=1.35 if H>720 else 1.; slots=int(os.environ.get('LURE_WORKERS','4')); run={}; todo=list(J); tries={}
    while todo or run:                                                     # each segment is its own process, started when there is a core and the memory for it
        used=sum(NEED[r[0]]*k_ for r in run.values())
        for j in sorted(todo,key=lambda q:-NEED[q[0]]):
            if len(run)<slots and (not run or used+NEED[j[0]]*k_<=free):
                q=subprocess.Popen([sys.executable,HERE+'render.py','--one',j[0],str(j[1]),str(j[2])],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True); run[q]=j; todo.remove(j); used+=NEED[j[0]]*k_
        time.sleep(.2)
        for q in [q for q in run if q.poll() is not None]:
            j=run.pop(q); msg=q.stdout.read().strip(); print(msg or f'{j} stopped with code {q.returncode}',flush=True)
            if q.returncode:
                tries[j]=tries.get(j,0)+1
                if q.returncode<0 and tries[j]<3: todo.append(j)            # killed for want of memory: again, later
                else: bad+=1
    print(f'done in {time.time()-t:.0f}s, {bad} failed',flush=True)
    if not bad and all(os.path.exists(DIR+f'{a:04d}_{b:04d}.mp4') for _,a,b in segments()): join(out); print(out)
