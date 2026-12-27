import sys; from s11_eye import *
from concurrent.futures import ThreadPoolExecutor as TP
exec(open(sys.argv[1]).read()); n0=int(sys.argv[4]) if len(sys.argv)>4 else 0
def go(a):
    f=one(a[0],a[1]); q=ring(f,a[2],a[3],a[4]); lev=np.percentile(q[::6,::12].max(2),90); return matter(q,RR,TH,Y,0,a[5],lev)
with TP(3) as ex: F=list(ex.map(go,L))
sheet(F,int(sys.argv[3]),sys.argv[2],[f'{i+n0} {a[0]} {a[1]}' for i,a in enumerate(L)],480)
