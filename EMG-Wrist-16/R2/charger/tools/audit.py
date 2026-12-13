"""Read the actual KiCad 10 X2/Excellon subset emitted for WE16 R2 charger. mm, X right Y up."""
from pathlib import Path
import math,csv,sys,re,collections,json,hashlib
import shapely as sh
from shapely.geometry import Point,box,LineString
from shapely.ops import unary_union
from itertools import combinations
def load_layer(path):
 s=Path(path).read_text('utf8')
 assert '%MOMM*%' in s and '%FSLAX46Y46*%' in s and '%LPC' not in s and 'G03*' not in s
 region=None;aps={};net='';pad=None;fn='?';out=[]
 for line in s.splitlines():
  if line.startswith('%TA.AperFunction,'):fn=line[17:-2].split(',')[0]
  elif line.startswith('%ADD'):
   j,shape,vals=re.fullmatch(r'%ADD(\d+)(C|R|O|RoundRect),(.+)\*%',line).groups()
   aps[int(j)]=(shape,list(map(float,vals.split('X'))),fn)
  elif line.startswith('%TD*'):fn='?';net='';pad=None
  elif line.startswith('%TO.N,'):net=line[6:-2]
  elif line.startswith('%TO.P,'):pad=tuple(line[6:-2].split(','))
  elif line=='G36*':region=[]
  elif line=='G37*':
   geom=sh.Polygon(region).buffer(0)
   out.append(dict(geom=geom,net=net,pad=None,fn='Region',kind='Region',line=None,w=None,dark=True,center=(0,0)))
   region=None
  elif line.startswith('D'):cur=aps[int(line[1:-1])]
  elif line.startswith('X'):
   if 'I'in line:
    x,y,a,b=re.fullmatch(r'X(-?\d+)Y(-?\d+)I(-?\d+)J(-?\d+)D01\*',line).groups()
    assert Path(path).suffix=='.gto' and int(b)==0
    q=(int(x)*1e-6,int(y)*1e-6)
    assert abs(q[0]-start[0]-2*int(a)*1e-6)<1e-6 and abs(q[1]-start[1])<1e-6
    w=cur[1][0]
    disk=Point((start[0]+q[0])/2,q[1]).buffer(abs(int(a))*1e-6+w/2,64)
    out.append(dict(geom=disk,net='',pad=None,fn='?',kind='Arc',line=(start,q),w=w,dark=True,center=q))
    start=q
    continue
   x,y,t=re.fullmatch(r'X(-?\d+)Y(-?\d+)D0([123])\*',line).groups();q=(int(x)*1e-6,int(y)*1e-6)
   if region is not None:region.append(q);continue
   shape,sz,typ=cur;geom=None;seg=None
   if t=='1':
    assert shape=='C'
    geom=LineString([start,q]).buffer(sz[0]/2,32);seg=(start,q)
   elif t=='3':
    if shape=='C':geom=Point(q).buffer(sz[0]/2,64)
    elif shape=='R':geom=box(q[0]-sz[0]/2,q[1]-sz[1]/2,q[0]+sz[0]/2,q[1]+sz[1]/2)
    elif shape=='O':
     assert sz[1]>sz[0]
     r=(sz[1]-sz[0])/2
     geom=LineString([(q[0],q[1]-r),(q[0],q[1]+r)]).buffer(sz[0]/2,64)
    else:
     rx=max(sz[1:9:2]);ry=max(sz[2:9:2])
     geom=box(q[0]-rx,q[1]-ry,q[0]+rx,q[1]+ry).buffer(sz[0],32)
   if geom is not None:
    out.append(dict(geom=geom,net=net,pad=pad,fn=typ,kind='Line'if seg else 'Flash',line=seg,w=sz[0] if seg else None,dark=True,center=q))
   start=q
 return out
def drills(files):
 out=[]
 for path,plated in files:
  tools={}
  for l in Path(path).read_text('utf8').splitlines():
   if l.startswith('T'):
    cells=l.split('C')
    if len(cells)==2:tools[cells[0]]=float(cells[1])
    else:d=tools[l]
   if l.startswith('X') and 'G85'in l:
    p1,p2=(tuple(map(float,u[1:].split('Y'))) for u in l.split('G85'))
    out.append(dict(x=(p1[0]+p2[0])/2,y=(p1[1]+p2[1])/2,d=d,plated=plated,slot=(p1,p2)))
   elif l.startswith('X'):
    x,y=map(float,l[1:].split('Y'))
    out.append(dict(x=x,y=y,d=d,plated=plated,slot=None))
 return out
def outline(path):
 s=Path(path).read_text('utf8')
 raw=re.findall(r'X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([12])\*',s)
 edges=[];corners=[]
 for ax,ay,di,dj,op in raw:
  pt=(int(ax)/1e6,int(ay)/1e6)
  if op=='1':
   if di:
    cx,cy=prev[0]+int(di)/1e6,prev[1]+int(dj)/1e6
    assert math.hypot(int(di),int(dj))==1e6
    corners.append((cx,cy))
   else:edges.append(frozenset((pt,prev)))
  prev=pt
 h=-min(int(a[1])/1e6 for a in raw);w=max(int(a[0])/1e6 for a in raw)
 assert set(corners)=={(1,-1),(w-1,-1),(1,1-h),(w-1,1-h)}
 assert set(edges)=={frozenset(z) for z in [((0,-1),(0,1-h)),((w,-1),(w,1-h)),((1,0),(w-1,0)),((1,-h),(w-1,-h))]}
 assert s.count('G02*')==4
 b=box(1,1-h,w-1,-1).buffer(1,64)
 return b,b.boundary
def audit(q):
 base=q/'01_Gerber';d=q/'04_Verification'
 one=lambda e:next(base.glob('*.'+e))
 layers={e:load_layer(one(e))for e in ('gtl','gbl','gts','gbs','gto','gbo')}
 holes=drills([(f,'-PTH' in f.stem)for f in base.glob('*.drl')]);brd,_=outline(one('gm1'))
 assert brd.bounds==(0,-26,36,0)
 rows=list(csv.DictReader((q/'02_Assembly/pins.csv').open(encoding='utf-8-sig'),delimiter=';'))
 ex={(r['Ref'],r['Pin'],float(r['X_mm']),-float(r['Y_mm'])):r['Net']for r in rows if r['Pin']}
 specs=sorted((float(r['X_mm']),-float(r['Y_mm']),float(r['Drill_mm'])) for r in rows if float(r['Drill_mm']))
 assert all(h['plated']for h in holes)
 assert sorted((h['x'],round(h['y'],5),h['d'])for h in holes if h['d']>.3)==specs
 assert sorted((h['x'],round(h['y'],5),h['d'],round(math.dist(*h['slot'])+h['d'],5))for h in holes if h['slot'])==sorted((x,y,.6,1.5)for x in [3.68,12.32]for y in [-19.60,-23.40])
 assert collections.Counter(h['d']for h in holes)=={.3:14,.6:4,.75:2,.9:4}
 minclr=edge=mask=100;tracks=[];sets={};joined=[]
 for e,maskname,legend in [('gtl','gts','gto'),('gbl','gbs','gbo')]:
  cu,ma=layers[e],layers[maskname]
  got={(p['pad'][0],p['pad'][1],*(round(a,5)for a in p['center'])):p['net'] for p in cu if p['pad'] and p['pad'][1]}
  expected={k:v for k,v in ex.items() if e=='gtl' or k[0] in ('TH1','J2','J3')or k[1]=='SH'}
  assert got==expected,(e,set(expected.items())^set(got.items()))
  for i,j in combinations(ma,2):mask=min(mask,i['geom'].distance(j['geom']))
  for i,j in combinations(cu,2):
   if i['net']!=j['net']:
    dist=i['geom'].distance(j['geom'])
    assert dist>.19999,(i['net'],j['net'],dist,i['center'],j['center'])
    minclr=min(minclr,dist)
  for i in cu:
   assert brd.contains(i['geom'])
   edge=min(edge,i['geom'].distance(brd.boundary))
   if i['pad']:assert any(j['geom'].buffer(.00001).covers(i['geom']) for j in ma)
   if i['line']:tracks.append(i)
   if i['net']:sets.setdefault(i['net'],[]).append(i['geom'])
  for item in layers[legend]:
   assert not any(item['geom'].intersects(j['geom'])for j in ma)
  via=[i for i in cu if i['fn']=='ViaPad']
  assert {tuple(round(v,5) for v in i['center'])for i in via}=={(h['x'],h['y'])for h in holes if h['d']==.3}
  assert all(i['net']=='GND'for i in via)
  if e=='gbl':
   gplane=unary_union([i['geom'] for i in cu if i['net']=='GND'])
   assert gplane.geom_type=='Polygon'
   assert all(gplane.covers(Point(*i['center']))for i in via)
  joined.append({k:unary_union([i['geom']for i in cu if i['net']==k])for k in set(i['net'] for i in cu if i['net'])})
 assert edge>.3999 and mask>=.0999 and set(sets)==set(ex.values())
 for net,geom in joined[0].items():
  if net=='GND':
   anchors=[Point(*i['center']) for i in layers['gtl'] if i['fn']=='ViaPad' or (i['pad'] and i['net']=='GND' and (i['pad'][0]in ['J2','J3','TH1']or i['pad'][1]=='SH'))]
   assert all(any(component.covers(a) for a in anchors)for component in sh.get_parts(geom))
  else:assert geom.geom_type=='Polygon',(net,str(geom)[:100])
 paste=load_layer(next((q/'02_Assembly').glob('*.gtp')))
 assert len([p for p in paste if abs(p['center'][0]-18)<.01 and -15<p['center'][1]<-13])==2
 assert all(any(j['geom'].buffer(.00001).covers(i['geom'])for j in layers['gtl'])for i in paste)
 drc=json.loads((d/'DRC.json').read_text('utf8'))
 assert not any(drc.get(x)for x in ('ignored_checks','unconnected_items','violations','schematic_parity'))
 data={'board':drc['source'],'sha256':hashlib.sha256((q/drc['source']).read_bytes()).hexdigest(),'DRC':'clean','outline_mm':[36,26],'radius_mm':1,'numbered_pads':len(ex),'verified_nets':len(sets),'PTH':len(holes),'plated_slots_0.60x1.50':4,'NPTH':0,'tracks':len(tracks),'paste_openings':len(paste),'min_width_mm':min(i['w']for i in tracks),'min_clearance_mm':round(minclr,5),'min_copper_edge_mm':round(edge,5),'min_mask_web_mm':round(mask,5)}
 (d/'X2-check.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
 print(data)
 if len(sys.argv)>1:
  py=Path(sys.argv[1])/'review_gerbers.py'
  ns={'__file__':str(py),'__name__':'review_gerbers'}
  exec(compile(py.read_text('utf8').replace('from gerbonara import ExcellonFile, GerberFile',''),str(py),'exec'),ns)
  ns.update(load_gerber=load_layer,load_holes=drills,load_outline=outline)
  orig=ns['load_set']
  def load_set(folder):
   cu,other,drills_,job,cpl,drc_=orig(folder)
   other.update({'SolderMask,Top':str(one('gts')),'SolderMask,Bot':str(one('gbs'))})
   pcb=next(q.glob('*.kicad_pcb')).read_text('utf8')
   foil=re.findall(r'\(type "copper"\)\s*\(thickness ([\d.]+)\)',pcb)
   assert foil==['0.035','0.035']
   for row in job['MaterialStackup']:
    if row['Type']=='Copper':row['Thickness']=float(foil.pop())
   return cu,other,drills_,job,cpl,drc_
  ns['load_set']=load_set
  args=sys.argv[:];sys.argv=[str(py),'--dir',str(base),'--cpl',str(q/'02_Assembly'/'top-pos.csv'),'--foil','35','--out',str(d/'review.md')];ns['main']();sys.argv=args
if __name__=='__main__':audit(Path(__file__).resolve().parents[1])