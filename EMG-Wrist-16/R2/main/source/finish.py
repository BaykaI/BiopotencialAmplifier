"""Widen supply runs, remove overlapping paths and add return vias. Python 3 + Shapely 2."""
from critical import *
from shapely import union_all,line_merge,get_parts,points,dwithin,distance
import numpy as np
dest=Path(sys.argv[1])
raw=[r.split() for r in (dest/'routed.txt').read_text('utf8').splitlines()]
V=[(n,float(x),float(y)) for s,n,x,y in (r for r in raw if r[0]=='V')]
T=[]
for s,n,l,w,x,y,u,v in (r for r in raw if r[0]=='T'):
 x,y,u,v,w=map(float,(x,y,u,v,w))
 if n=='SW_BST' and (x,y,u,v)==(30.09,27.23,30.09,28.02):continue
 if n=='SW_BST' and (x,y,u,v)==(30.09,28.02,27.76,28.02):
  T.append((n,0,.5,30.09,27.23,30.09,28.02))
  # T branch at winding pad
 if n=='SW_BST' and (x,y,u,v)==(30.09,27.23,30.09,29.9225):y=28.02
 if n=='DVDD' and (x,y,u,v) in [(23.3,2.85,23.05,3.1),(23.05,3.1,23.05,3.85),(31.5,11.7,31.5,12.9)]:continue
 if n=='AVDD' and (x,y,u,v)==(18.8,21.15,17,21.15):u=17.65
 # Leave room for paired ground returns at U2.DRDY and R604.CS1.
 if n=='CLK2' and (u,v)==(26.1,24.15):
  T.append((n,1,w,x,y,x,22.4));y=22.4;v=24.45
 if n=='CLK2' and (x,y)==(26.1,24.15):y=24.45
 if n=='SCK' and (u,v)==(33.95,14.6):v=14.75
 if n=='SCK' and (x,y)==(33.95,14.6):
  T.extend([(n,1,w,x,14.75,32.45,16.25),(n,1,w,32.45,16.25,32.3,16.25)]);x=32.3;y=16.25
 T.append((n,int(l),w,x,y,u,v))
V.extend([('GND',26.60,23.105),('GND',33.32,14.56)])
# LT3042 output power enters In2. OUTS returns on F directly to the C509 land.
def change(net,l,old,new):
 idx=[i for i,(n,layer,w,x,y,u,v) in enumerate(T) if n==net and l==layer and (x,y,u,v)==old]
 assert len(idx)==1,(net,l,old)
 T.pop(idx[0])
 T.extend((net,l,*a)for a in new)
def shift(n,x,y,u,v):
 V[V.index((n,x,y))]=(n,u,v)
change('AVDD',0,(29.8,4.6,29.8,5.1),[])
change('AVDD',0,(28.3,4.45,29.25,5.4),[(.30,29.8,5.1,30.1,5.4),(.35,29.8,5.1,29.2,5.1),(.35,29.2,5.1,28.79,5.51)])
change('AVDD',0,(29.25,5.4,31.8,5.4),[(.30,30.1,5.4,31.8,5.4)])
change('AVDD',0,(24.15,4.45,28.3,4.45),[(.15,24.15,4.45,25.35,4.45),(.20,25.35,4.45,26.4,3.4),(.35,26.4,3.4,27.6,3.4)])
T.extend([('AVDD',1,.45,28.79,5.51,26.68,3.4),('AVDD',1,.45,26.68,3.4,26.4,3.4)])
V.extend([('AVDD',28.79,5.51),('AVDD',26.4,3.4)])
change('BAT_BST',0,(32.2375,31.95,32.2375,33.6),[(.48,32.2375,31.95,32.2375,33.15),(.48,32.2375,33.15,32.6875,33.6)])
change('BAT_BST',0,(32.2375,33.6,33.4275,33.6),[(.48,32.6875,33.6,33.4275,33.6)])
# Open narrow necks in the GND reference between antipads.
shift('DVDD',38.3,26,38.15,25.85)
change('DVDD',0,(38.3,26,39.1,26),[(.2,38.15,25.85,38.3,26),(.2,38.3,26,39.1,26)])
change('DVDD',3,(32.75,20.45,38.3,26),[(.15,32.75,20.45,38.15,25.85)])
change('DVDD',3,(38.3,26,40.65,23.65),[(.15,38.15,25.85,40.35,23.65),(.15,40.35,23.65,40.65,23.65)])
shift('VBAT_ADC',39.8,9.65,39.93,9.78)
change('VBAT_ADC',0,(40.4,9.2,39.95,9.65),[(.15,40.4,9.2,39.93,9.67),(.15,39.93,9.67,39.93,9.78)])
change('VBAT_ADC',0,(39.95,9.65,39.8,9.65),[])
change('VBAT_ADC',3,(39.8,9.65,39.8,9.55),[(.15,39.93,9.78,39.93,9.68)])
change('VBAT_ADC',3,(39.8,9.55,39.1,8.85),[(.15,39.93,9.68,39.1,8.85)])
# Conservative shape tests in millimetres. Original pads include rectangular corners.
pads=[(n,0,box(x-w/2,y-h/2,x+w/2,y+h/2),0)for n,x,y,w,h in P.values()]
pads.extend([('-',0,Point(x,y).buffer(.97),0) for x,y in [(13.86,19.71),(47.57,1.6),(47.43,28.7)]])
def geo():
 return pads+[(n,-1,Point(x,y),.30) for n,x,y in V]+[(n,l,LineString([(x,y),(u,v)]),w/2) for n,l,w,x,y,u,v in T]
def index():
 global D,S
 D=geo();S=STRtree([g for n,l,g,w in D])
index()
goal={'GND':.27,'BAT_SAFE':.42,'DVDD':.32,'AVDD':.32,'BOOST':.32,'VIN_A':.32}
for i,(n,l,w,x,y,u,v) in enumerate(T):
 if n not in goal or w>=goal[n]:continue
 if n=='GND' and x<11:continue
 a=LineString([(x,y),(u,v)])
 width=min(goal[n],2*(min(x,u,49.34-x,49.34-u,y,v,38-y,38-v)-.407))
 for j in S.query(a,predicate='dwithin',distance=.9):
  N,L,g,r=D[j]
  if N==n or L not in (l,-1):continue
  # reserve room for each side of a pair of supplies
  free=g.distance(a)-r-.156
  width=min(width,(free+w/2) if N in goal and r>0 and L!=-1 else 2*free)
 z=max(w,math.floor(width*40)/40)
 T[i]=(n,l,z,x,y,u,v)
index()
def freevia(n,x,y):
 if not(.76<=x<=48.63 and .76<=y<=37.24):return False
 a=Point(x,y)
 for j in S.query(a,predicate='dwithin',distance=.83):
  N,L,g,r=D[j]
  if L==-1 and g.distance(a)<.79999:return False
  if (N!=n and g.distance(a)<r+.462)or(j<len(pads) and g.distance(a)<.355):return False
 return True
# Extra power plane connections under the converters and ADC rails
for nn,X,Y in [('AVDD',19.35,6.1),('AVDD',17,32.45),('AVDD',19.35,12.3),('AVDD',29.5,5.4),('AVDD',24.6,4.45),('DVDD',42,31.5),('DVDD',40,29),('DVDD',43.3,8.5)]:
 cand=set()
 for n,l,w,x,y,u,v in T:
  if n!=nn or l!=0:continue
  steps=math.ceil(max(abs(x-u),abs(y-v))/.05)
  for j in range(steps+1):
   a=round(x+(u-x)*j/steps,3);b=round(y+(v-y)*j/steps,3)
   if math.hypot(X-a,Y-b)<2.3:cand.add((math.hypot(X-a,Y-b),a,b))
 if any(n==nn and math.hypot(x-X,y-Y)<1.24 for n,x,y in V):continue
 for _,a,b in sorted(cand):
  if freevia(nn,a,b):
   print('PWR',nn,a,b);V.append((nn,a,b));index();break
# Candidate stitching positions on .10 grid. Every added via is outside every paste aperture.
q=np.mgrid[.8:48.64:.1,.8:37.25:.1].reshape(2,-1).T
q=np.vstack([q,np.mgrid[12:26:.02,.71:.82:.025].reshape(2,-1).T,np.mgrid[12:26:.02,37.18:37.30:.025].reshape(2,-1).T]+[np.mgrid[x-1.99:x+2:.04,y-1.99:y+2:.04].reshape(2,-1).T for x,y in [(29.75,12.9),(34.8,15.85),(26.65,27.35),(30.9,25.4),(17.95,16.3),(26.95,25.05),(26.65,28.10)]])
q=np.round(q,3);pts=points(q)
i,j=S.query(pts,predicate='dwithin',distance=.82)
dist=distance(pts[i],np.array([a[2] for a in D])[j])
limits=np.array([.76 if l==-1 else (.31 if n=='GND'and t<len(pads) else 0 if n=='GND' else .452+r) for t,(n,l,g,r) in enumerate(D)])
ok=(q[:,0]>10.5)|((q[:,0]<3.2)&(q[:,1]>18)&(q[:,1]<20))
ok[i[dist<limits[j]-1e-6]]=False
q=q[ok]
G=[(x,y) for n,x,y in V if n=='GND']
def stitch(x,y,rad,lim,link=None):
 global q
 if min(math.hypot(u-x,v-y)for u,v in G)<=rad:return
 d=(q[:,0]-x)**2+(q[:,1]-y)**2
 cand=np.where(d<=lim*lim+.00001)[0]
 for a in cand[np.argsort(d[cand])]:
  u,v=q[a]
  if link:
   path=LineString([(x,y),(u,v)])
   if any(D[j][0]!='GND' and D[j][1] in (0,-1) and path.distance(D[j][2])<D[j][3]+.232 for j in S.query(path,predicate='dwithin',distance=.6)):continue
   T.append(('GND',0,.15,x,y,u,v))
  V.append(('GND',u,v));G.append((u,v))
  q=q[(q[:,0]-u)**2+(q[:,1]-v)**2>.586]
  break
for k,(n,x,y,w,h) in P.items():
 if k.startswith('C') and n=='GND' and x>10.5:stitch(x,y,1.,1.,True)
for n,x,y in V[:]:
 if n!='GND':stitch(x,y,1.72,1.99)
for y in [1.05,10,19,28,36.95]:
 for x in range(12,49,4):stitch(x,y,3.45,1.3)
for y in range(3,37,3):stitch(48.35,y,2.4,1.1)
for x,y in [(14,5),(14,14),(14,24),(14,33),(21,7),(21,12),(21,26),(21,31),(28,31),(32,30),(32,32),(35,30),(29,32),(33,33),(31,26)]:stitch(x,y,2.35,1.45)
with (dest/'final.txt').open('w',encoding='utf8')as f:
 for n,x,y in V:print('V',n,x,y,file=f)
 for n,l,w,x,y,u,v in T:print('T',n,l,w,x,y,u,v,file=f)
print(len(T),'tracks',len(V),'vias',len(G),'GND')
print('GND >2mm',[(n,x,y)for n,x,y in V if n!='GND'and min(math.hypot(x-u,y-v)for u,v in G)>2])

