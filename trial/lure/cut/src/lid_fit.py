"""Run once: fits the lid's shading at the three marks on every picture of A115 and calms it over time; writes it into lid.npz"""
import lid; from core import *; from s12_line import true
from scipy.ndimage import median_filter,gaussian_filter1d
s=true('A115',6.3,12.6); N=round(s.a*s.f); C=np.full((len(lid.A_),3,5,3),np.nan)
for i,f in enumerate(s.F):
    o={}; lid.unmark(f,i+N,None,o)
    for j,k in o.items(): C[i+N-lid.N0,j]=k
for j in range(3):
    for a in range(5):
        for b in range(3): v=C[:,j,a,b]; g=np.isfinite(v); v=np.interp(np.arange(len(v)),np.flatnonzero(g),v[g]); C[:,j,a,b]=gaussian_filter1d(median_filter(v,9,mode='nearest'),3,mode='nearest')
np.savez('lid.npz',A=lid.A_,N0=lid.N0,C=C)
