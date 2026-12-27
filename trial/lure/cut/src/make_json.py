"""Writes edit/timeline.json (or whatever file is named) from the same lists the renderer uses, so the file says what is truly on screen."""
import json,sys
from core import *
import s07_hunt as h7, s10_stare as h10, s11_eye as h11, s12_line as h12, s03_fall as h3, s04_throat as h4
B=json.load(open(ROOT+'screenplay/shots.json')); base={s['id']:s for s in B['shots']}; out=[]
src=lambda c,a,b: {'clip':c+'.mp4','in':round(a,3),'out':round(b,3)}
def add(i,t0,t1,sources,**k): d=dict(base.get(i,{})); d.pop('cells',None); d.update(id=i,t0=t0,t1=t1,sources=sources,**k); d.setdefault('graphic',''); out.append(d)
add('s01',0,6.406,[src('A005',46.4,48.85),src('A005',17.96,18.05)],speed='0.45x, steadied',transition_in='from plain white',why='White until 1.406, then the light drops and one line is there, upright, dead centre. It darkens and widens. From 6.0 the two halves of the real ice slide apart.')
add('s02',6.406,10.406,[src('A005',46.4,48.85),src('A005',17.96,18.99)],speed='0.25x, new pictures between by optical flow',transition_in='no cut: the two halves of the ice move apart and the gap is underneath',why='The line has become the gap; it opens until black fills the frame.')
for i,t0,t1,a,b in (('s03',10.406,11.156,45.606,46.1),('s04',11.156,11.906,47.21,47.7),('s05',11.906,12.656,48.58,49.1),('s06',12.656,13.219,49.96,50.4)):
    add(i,t0,t1,[src('A045',a,b)]+([src('A098',49.7,49.72)] if i=='s06' else []),speed='each photograph of the time-lapse held for two frames',**({'why':'The glow dies, the cable goes on alone, thins, bends and is the lure thread.'} if i=='s06' else {}))
add('s07',13.219,34.406,base['s07']['sources'],transition_in='the cable has already thinned and bent into the thread')
add('s08',34.406,52.406,[src(a['c'],a['t'],a['t2']) for a in h4.A_]+[src('A099',27.4,27.8)],transition_in='we fall into the pupil of the eye; it opens and passes us',why='The throat. Each animal is torn open from its own mouth, along its own arms and ribs, and the next is inside. Ends in black.')
for i in ('s09','s10','s11'): add(i,base[i]['t0'],base[i]['t1'],base[i]['sources'])
add('s12',81.906,88.406,[src('A094',12.0,18.5),src('A104',14.30,20.80)],speed='1x')
add('s13',88.406,89.906,[src('A104',20.77,20.8),src('A094',18.47,18.5),src('A121',24.02,24.12),src('A121',25.62,26.275),src('A121',26.275,26.65),src('A121',26.65,27.025)],why='The drop. White arms burst out of the pupil, where our light was, and fill the frame in three pictures; then the whole animal, its suckers and its skin, recoils and is yanked closer on 89.156 and 89.531.')
for a,b in zip(h7.C,h7.C[1:]):
    t0,c,x,r=a[0],a[1],a[2],a[3]; add(a[7],t0,b[0],[src(c,x,x+(b[0]-t0)*r)] if c else [],speed=f'{r}x',**({} if c else {'graphic':'black'}))
for k,c in enumerate(h10.ORDER): t=h10.IN.get(c,h10.EYE[c][0]); add(f's{34+k}',h10.h[k],h10.h[k+1],[src(c,t,t+h10.h[k+1]-h10.h[k])])
def cells(a,b): return [(t,d,q) for t,d,q in h11.CELLS if a-1e-6<=t<b-1e-6]
def js(L): return [dict(t=round(t,3),length=round(d,3),clip=q[0]+'.mp4',crop=list(q[2]),quarter_turns=q[3],bands=q[4],flip=bool(q[5]),**{'in':q[1]}) for t,d,q in L]
ring=[src(p[0],p[1],p[1]+h11.NF/props(p[0])[2]) for p in h11.PAL]
for i,a,b,e in (('s43',h11.TA,h11.TB,[]),('s44',h11.TB,h11.TC,[]),('s45',h11.TC,h11.TD,ring)):
    L=cells(a,b); add(i,a,b,[src(q[0],q[1],q[1]+d) for t,d,q in L]+e,cells=js(L),**({'ring_order':[p[0] for p in h11.PAL]} if e else {}),**({'why':'The eye goes on growing until it is larger than the frame. Every animal and every place once.'} if i=='s44' else {}))
add('s46',h11.TD,h11.TE,ring)
add('s47',h12.T0,148.0,[src('A098',h12.IN,53.55)],speed=f'{h12.RATE}x, one take, new pictures between by optical flow')
# what changed after the first review
NEW=dict(s09=dict(why="Our machine from outside, tiny. A hammerhead passes behind it and nothing announces it. Three printed marks are taken off its lid."),
 s15=dict(why="It strikes: one whole fish curls, flashes gold and is gone, out left."),s25=dict(why="A hook, white on black, small; what it hangs from has sunk into the dark."),
 s26=dict(why="Much closer."),s27=dict(why="Much closer."),s47=dict(graphic="the word LURE, 145.0 to 147.7",why="One thread on black. At 138.4 the camera goes down it: brow, blue eye. Held. The light leaves the fish, the thread stays lit, the word LURE. Black by 147.7."))
for d in out: d.update(NEW.get(d['id'],{}))
json.dump(dict(motifs=B['motifs'],shots=out),open(sys.argv[1],'w'),indent=1); print(len(out),'shots')
