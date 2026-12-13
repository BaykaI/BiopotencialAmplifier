from pathlib import Path
import math,csv,os,collections,json,re,sys
from shapely.geometry import LineString,Point,box
from shapely.strtree import STRtree
src=Path(__file__).resolve().parent
root=src.parent
with (root/'pins.csv').open(encoding='utf-8-sig')as f:
 P={}
 for a,b,n,x,y,u,v,ang in list(csv.reader(f,delimiter=';'))[1:]:
  if int(ang)%180:u,v=v,u
  if not n:n='NC_'+a+'_'+b
  P[a+'.'+b]=(n,float(x),float(y),float(u),float(v))
track=[];via=[]
def add(n,*points,w=.15,layer=0):
 pts=[]
 for pt in points:
  if type(pt)==str:
   if P[pt][0]!=n:raise ValueError((n,pt))
   pt=P[pt][1:3]
  if not pts or math.dist(pt,pts[-1])>.0001:pts.append(pt)
 for (x,y),(X,Y)in zip(pts,pts[1:]):
  track.append([n,layer,w,round(x,5),round(y,5),round(X,5),round(Y,5)])
def drill(n,x,y):
 via.append([n,round(x,6),round(y,6)])
def wire(p,*rest,w=.15):add(P[p][0],p,*rest,w=w)
for bank,y0 in [(1,9.5),(2,28.5)]:
 for j in range(16):
  s=bank*100+4*(7-j//2)+(2-j%2);s2=bank*100+4*(7-j//2)+3
  p='R'+str(s);a='C'+str(s);c='C'+str(s2)+'.'+str(2-j%2)
  u='U%d.%d'%(bank,1+j)
  d='D%d.'%(bank*100+4-j//4)
  m=[1,2,4,5][j%4]
  y=P[p+'.1'][2];yc=P[c][2];yd=P[d+str(m)][2];dy=abs(yd-y)
  wire('J%d.%d'%(bank,j+1),(2.43 if dy>.1 else 3.18,y),((2.43 if dy>.1 else 3.18)+dy,yd),d+str(m),d+str(11-m),(4.69 if dy>.1 else 4.77,yd),((4.69 if dy>.1 else 4.77)+dy,y),p+'.1')
  if j%4==0:
   yy=P[d+'3'][2];drill('GND',2.93,yy)
   add('GND',(2.93,yy),d+'3',d+'8')
  sg=1 if j<8 else -1
  yt=y-.535*sg
  wire(p+'.2',a+'.1',(8.575,yt),(9.99,yt),(9.99+abs(yc-yt),yc),c)
  drill('GND',9.73,y);wire(a+'.2',(9.73,y))
  z=min(j,15-j)
  yu=P[u][2]
  xa=[12.86,12.41,11.96,11.51,11.90,11.56,11.48,11.29][z]
  out=[13.11,13.07,13.03,12.99,12.32,11.96,12.12,11.63][z]
  turn=10.95
  if z<4:wire(c,(turn,yc),(xa,yc+sg*(xa-turn)),(xa,yu-sg*(out-xa)),(out,yu),u)
  else:wire(c,(turn,yc),(turn+abs(yu-yc),yu),u)
# short high-current connections
wire('L1.2',(30.09,29.9225),'U5.1',w=.5)
wire('L1.2',(30.09,28.02),'D1.2',w=.55)
wire('L1.1',(32.09,29.9025),'U5.5','U5.4',(32.2375,33.6),'FB1.2',w=.48)
wire('U5.5',(32.4675,29.82),'C503.1',w=.45)
wire('D1.1',(27.76,32.93),'C505.1',w=.35)
wire('R501.2','R502.1',w=.17)
wire('C505.1',(28.76,33.16),(29.75,34.15),'C504.1',w=.26)
wire('R501.1',(29.83,34.23),'C504.1',w=.18)
wire('R501.2',(30.85,34.29),'C504.2',(30.71,32.6975),'U5.3',w=.18)
wire('Q1.2',(37.5825,33.6),'FB1.1',w=.43)
wire('Q1.3',(39.6375,33.4625),'J4.1',w=.4)
drill("GND",12.05,18.55);wire("C145.2",(12.05,18.55))
for i,y in [(609,11.68),(610,12.88),(613,14.08),(614,15.28),(615,16.48)]:
 k='R%d.1'%i
 y=round(y*20)/20;drill(P[k][0],29.75,y);wire(k,(29.75,y))
drill("START",24.2,29.75);wire("U2.38",(24.2,29.75))
drill("DRDY1_M",31.85,6.20);wire("R181.2",(31.85,6.20))
drill("CS1",34.8,15.85);wire("R604.2",(34.8,15.85))
def check():
 geo=[];ids=[]
 for k,(n,x,y,w,h)in P.items():
  g=Point(x,y).buffer(w/2)if k.startswith(('FID','TP')) else box(x-w/2,y-h/2,x+w/2,y+h/2)
  geo.append(g);ids.append((k,n))
 for i,(n,x,y) in enumerate(via):
  ids.append(('via%d'%i,n));geo.append(Point(x,y).buffer(.30))
 for i,(n,l,w,x,y,u,v)in enumerate(track):
  ids.append(('s%d'%i,n));geo.append(LineString([(x,y),(u,v)]).buffer(w/2))
 st=STRtree(geo)
 bad=collections.Counter()
 for i,g in enumerate(geo):
  for j in st.query(g,predicate='dwithin',distance=.14998):
   if j>=i or ids[i][1]==ids[j][1]or i<len(P):continue
   if 'A2_' in str(ids[i])+str(ids[j])and 'A1_' not in str(ids[i])+str(ids[j]):continue
   k1=ids[i][0];k2=ids[j][0]
   if k1[0]=='s':k1=tuple(track[int(k1[1:])][3:])
   if k2[0]=='s':k2=tuple(track[int(k2[1:])][3:])
   bad[ids[i][1],k1,ids[j][1],k2,round(g.distance(geo[j]),4)]+=1
 print('conflicts',len(bad))
 for n in list(bad)[:30]:print(*n)
if __name__=='__main__':check()

