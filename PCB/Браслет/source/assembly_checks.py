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
from collections import defaultdict
mask=layer(one(g,'gts'))

def dims(p):
 x,y,u,v=p.bounds
 return sorted([round(u-x,6),round(v-y,6)])
def near(v,ref,tol=.00001):return abs(v-ref)<tol
def inspect_apertures():
 table=[]
 ap=defaultdict(list)
 for item in silk:
  a=item['geom'];k=[j for j in geo.query(a) if pads[j]['geom'].intersection(a).area>.002]
  assert len(k)==1,k
  ap[k[0]].append(a)
 grouped=Counter()
 for i,pad in enumerate(pads):
  ref,pin=pad['pad'][:2];area=pad['geom'].area
  pp=ap[i];ratio=sum(z.area for z in pp)/area
  if ref.startswith(('J','TP')):
   assert not pp
   k='manual'
  elif ref=='U8':
   assert len(pp)==1 and dims(pp[0])==[.315,.5175] and near(ratio,.81)
   assert dims(pad['geom'])==[.35,.575]
   k='U8_ST_TN0018'
  elif ref=='D105':
   assert len(pp)==1 and dims(pp[0])==[.3,.6]
   k='D105_SOD882'
  elif (ref,pin)==('U6','11'):
   assert len(pp)==4 and near(ratio,.623,.001)
   k='U6_EXPOSED_PAD'
  else:
   assert len(pp)==1 and near(ratio,1.),(ref,pin,ratio)
   k='full'
  grouped[k]+=1
  table.append([ref,pin,len(pp),round(area,7),round(sum(z.area for z in pp),7),round(100*ratio,4),k])
 with (ROOT/'review/apertures.csv').open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f,delimiter=';');w.writerow(['ref','pin','apertures','copper_mm2','paste_mm2','paste_percent','rule']);w.writerows(sorted(table))
 assert len(table)==728 and len(silk)==681 and grouped['U8_ST_TN0018']==14
 return dict(grouped)
by_paste=inspect_apertures()
mask_tree=STRtree([p['geom'] for p in mask])
def near_mask(o):
 return mask[mask_tree.nearest(o['geom'])]['geom']
via_mask_clear=min(v['geom'].distance(near_mask(v)) for v in vias)
center_mask_clear=min(Point(*v['center']).distance(near_mask(v))for v in vias)
web=min(o['geom'].distance(mask[j]['geom']) for i,o in enumerate(mask) for j in mask_tree.query(o['geom'],predicate='dwithin',distance=.5) if j>i)
assert web>=.1-1e-6 and center_mask_clear>=.30-1e-6
assert max(v['geom'].intersection(near_mask(v)).area for v in vias)<1e-9
pads2=[o for o in cu if o.get('pad')]
assert len(mask)==len(pads2)==731
pad_tree=STRtree([p['geom']for p in pads2])
cu_tree=STRtree([p['geom']for p in cu])
foreign=[]
for opening in mask:
 obj=opening['geom']
 pad=pads2[pad_tree.nearest(obj.centroid)]
 assert obj.covers(pad['geom'])
 label=pad['pad'][0]
 for j in cu_tree.query(obj,predicate='dwithin',distance=.3):
  target=cu[j]
  if target['net']==pad['net']:continue
  foreign.append((round(obj.distance(target['geom']),6),label))
mask_all=min(foreign)
mask_active=min(q for q in foreign if not q[1].startswith('FID'))
assert mask_all[0]>=.1-1e-6 and mask_active[0]>=.125-1e-6,(mask_all,mask_active)
print('via_mask_center',center_mask_clear,'mask_min_all',mask_all,'mask_min_active',mask_active)
u8_mask=[next(mask[k]['geom'] for k in mask_tree.query(o['geom']) if mask[k]['geom'].covers(o['geom'].centroid))for o in pads if o['pad'][0]=='U8']
assert len(u8_mask)==14 and all(dims(o)==[.4,.625] for o in u8_mask)
# The central gap of the 14-pad package must remain free of tracks and copper fill.
central=box(43.425001,-6.374999,45.174999,-5.125001)
inside=sum(o['geom'].intersection(central).area for o in cu if o['geom'].intersects(central))
assert inside<1e-9,inside
print('Paste',by_paste,'web',web,'via land to mask opening',via_mask_clear,'MEMS core copper',inside)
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
write(ROOT/'review/assembly_checks.json',{'paste_apertures':len(silk),'pads_on_paste':len(selected),'no_paste':dict(missing),'min_via_center_to_paste_mm':round(d,4),'paste_by_rule':by_paste,'min_mask_web_mm':round(web,6),'min_mask_to_foreign_copper_mm':mask_all,'min_active_mask_to_foreign_copper_mm':mask_active,'min_via_center_to_mask_opening_mm':round(center_mask_clear,6),'min_via_land_to_mask_opening_mm':round(via_mask_clear,6),'u8_mask_mm':[.4,.625],'u8_paste_mm':[.315,.5175],'u8_core_copper_mm2':round(inside,6),'supply_pad_to_nearest_cap_and_gnd_via_edge_mm':pairs})

