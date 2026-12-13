from fabcheck import *
src=Path(__file__).parent
g=ROOT/'fabrication/01_Gerber'
r=ROOT/'review'
V=[];T=[];D=[]
for row in (src/'route_final.txt').read_text('utf8').splitlines():
 s,n,*p=row.split()
 if s=='V':
  x,y=map(float,p);V.append((n,x,-y))
 else:
  l,w,x,y,u,v=map(float,p);T.append((n,int(l),w,x,-y,u,-v))
refs=[]
for suf in ['g1','g4']:
 o=layer(one(g,suf))
 geom=sh.union_all([i['geom'] for i in o if i['net']=='GND'])
 print(suf,geom.geom_type,geom.area,geom.bounds)
 refs.append(geom)
G=[(x,y)for n,x,y in V if n=='GND']
sig=[(n,x,y)for n,x,y in V if n!='GND']
print(len(G),len(sig),max((min(math.dist((x,y),p)for p in G),n,x,y)for n,x,y in sig))
rows=[]
for n in sorted(set(i[0]for i in T)-{'GND'}):
 vias=[(x,y)for ni,x,y in sig if ni==n]
 keepout=sh.union_all([Point(*p).buffer(.52)for p in vias])
 length=gap=rest=0;worst=0
 for ni,l,w,x,y,u,v in T:
  if ni!=n:continue
  t=LineString([(x,y),(u,v)])
  diff=t.difference(refs[0 if l in [0,1]else 1])
  extra=diff.difference(keepout)
  length+=t.length;gap+=diff.length;rest+=extra.length
  worst=max(worst,max((p.length for p in sh.get_parts(extra)),default=0))
 rows.append([n,len(vias),round(length,3),round(gap,3),round(rest,3),round(worst,3)])
print(len(rows),len([i for i in rows if i[4]>0]),sorted(rows,key=lambda a:-a[4])[:12])
with (r/'reference_planes.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f,delimiter=';');w.writerow(['net','vias','trace_mm','over_gap_mm','outside_own_via_discs_mm','max_one_segment_mm']);w.writerows(rows)

