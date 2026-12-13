from fabcheck import *
from shapely.ops import nearest_points
S=ROOT/'stencil'
g=ROOT/'fabrication/01_Gerber'
silk=layer(one(S,'gtp'));cu=layer(one(g,'gtl'));vias=[o for o in cu if o['fn']=='ViaPad']
pads=[o for o in cu if o.get('pad') and o['fn'] in ('SMDPad','HeatsinkPad')]
geo=STRtree([o['geom'] for o in pads])
selected=set()
for item in silk:
 a=item['geom'];k=[j for j in geo.query(a) if pads[j]['geom'].intersection(a).area>.002]
 assert len(k)==1,k
 selected.add(k[0])
missing=Counter(pads[i]['pad'][0] for i in range(len(pads))if i not in selected)
paste=sh.union_all([o['geom']for o in silk])
holes=[Point(*o['center'])for o in vias]
d=min(a.distance(paste) for a in holes)
print(len(pads),len(silk),len(selected),missing,d)
assert d>.30
angles=[]
for line in (ROOT/'review/layout.md').read_text('utf-8-sig').splitlines():
 if 'меньше 135'not in line:continue
 net=line.split()[1].strip(':')
 x,y=map(float,line.split(' в (')[-1][:-1].split('; '))
 b=Point(x,-y)
 overlap=[o['pad'] if o.get('pad') else o['fn'] for o in pads+vias if o['net']==net and o['geom'].distance(b)<.01]
 angles.append([line,overlap])
print([a for a,b in angles if not b])
pairs={}
D={'.'.join(o['pad'][:2]):o for o in pads}
for ref in ['U1','U2','U5','U6','U7','U8','U9','Y1']:
 for k,o in D.items():
  if not k.startswith(ref+'.') or o['net']not in ('AVDD','DVDD','BAT_SAFE','BAT_BST','VIN_A'):continue
  dist,cap=min((o['geom'].distance(v['geom']),c)for c,v in D.items()if c.startswith('C') and v['net']==o['net'])
  G=next(v for c,v in D.items() if c.startswith(cap.split('.')[0]+'.') and v['net']=='GND')
  via=min(G['geom'].distance(v['geom']) for v in vias if v['net']=='GND')
  pairs[k]=[o['net'],cap,round(dist,3),round(via,3)]
print(pairs)
write(ROOT/'review/assembly_checks.json',{'paste_apertures':len(silk),'pads_on_paste':len(selected),'no_paste':dict(missing),'min_via_center_to_paste_mm':round(d,4),'angle_checks':angles,'supply_pad_to_nearest_cap_and_gnd_via_edge_mm':pairs})

