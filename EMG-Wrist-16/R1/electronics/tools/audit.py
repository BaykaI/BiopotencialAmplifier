"""Read the actual KiCad 10 X2/Excellon subset emitted for WE16 R1. mm, X right Y up."""
from pathlib import Path
import math,csv,sys,re,collections,json,hashlib
import shapely as sh
from shapely.geometry import Point,box,LineString
from shapely.ops import unary_union
from itertools import combinations
def load_layer(path):
 s=Path(path).read_text('utf8')
 assert '%MOMM*%' in s and '%FSLAX46Y46*%' in s and '%LPC' not in s and 'G36*' not in s and 'G02*' not in s and 'G03*' not in s
 aps={};net='';pad=None;fn='?';out=[]
 for line in s.splitlines():
  if line.startswith('%TA.AperFunction,'):fn=line[17:-2].split(',')[0]
  elif line.startswith('%ADD'):
   j,shape,vals=re.fullmatch(r'%ADD(\d+)(C|RoundRect),(.+)\*%',line).groups()
   aps[int(j)]=(shape,list(map(float,vals.split('X'))),fn)
  elif line.startswith('%TD*'):fn='?';net='';pad=None
  elif line.startswith('%TO.N,'):net=line[6:-2]
  elif line.startswith('%TO.P,'):pad=tuple(line[6:-2].split(','))
  elif line.startswith('D'):cur=aps[int(line[1:-1])]
  elif line.startswith('X'):
   x,y,t=re.fullmatch(r'X(-?\d+)Y(-?\d+)D0([123])\*',line).groups();q=(int(x)*1e-6,int(y)*1e-6)
   shape,sz,typ=cur;geom=None;seg=None
   if t=='1':
    assert shape=='C'
    geom=LineString([start,q]).buffer(sz[0]/2,32);seg=(start,q)
   elif t=='3':
    if shape=='C':geom=Point(q).buffer(sz[0]/2,64)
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
   if l.startswith('X'):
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
 seg=q.name=='segment';base=q/'01_Gerber';d=q/'04_Verification'
 one=lambda e:next(base.glob('*.'+e))
 layers={e:load_layer(one(e))for e in ('gtl','gbl','gts','gbs','gto','gbo')}
 holes=drills([(f,'-PTH' in f.stem)for f in base.glob('*.drl')]);brd,_=outline(one('gm1'))
 assert brd.bounds==(0,-22,9,0)if seg else brd.bounds==(0,-30,82,0)
 rows=list(csv.DictReader((q/'02_Assembly/pins.csv').open(encoding='utf-8-sig'),delimiter=';'))
 ex={(r['Ref'],r['Pin']):(r['Net'],float(r['X_mm']),-float(r['Y_mm']))for r in rows if r['Pin']}
 specs=sorted((float(r['X_mm']),-float(r['Y_mm']),float(r['Drill_mm']),bool(r['Pin']))for r in rows if float(r['Drill_mm']))
 assert specs==sorted((h['x'],h['y'],h['d'],h['plated'])for h in holes)
 sets={};minclr=1e6;edge=1e6;mask=1e6;tracks=[];cov=[]
 for e,ms in [('gtl','gts'),('gbl','gbs')]:
  cu=layers[e];ma=layers[ms]
  got={i['pad']:(i['net'],round(i['center'][0],5),round(i['center'][1],5))for i in cu if i['pad']}
  expected={k:v for k,v in ex.items()if not(seg and e=='gtl' and k[0][0]=='X')}
  assert got==expected,(e,set(expected.items())^set(got.items()))
  assert all(brd.contains(i['geom']) for i in cu)
  edge=min(edge,*[i['geom'].distance(brd.boundary)for i in cu])
  for i,j in combinations(cu,2):
   if i['net']==j['net'] and i['net']!='N/C': continue
   minclr=min(minclr,i['geom'].distance(j['geom']))
  for i,j in combinations(ma,2):mask=min(mask,i['geom'].distance(j['geom']))
  for i in cu:
   if i['pad']:
    assert any(abs(j['center'][0]-i['center'][0])<1e-5 and abs(j['center'][1]-i['center'][1])<1e-5 and j['geom'].covers(i['geom']) for j in ma)
   if i['line']:tracks.append(i)
   if i['net']!='N/C' and e==('gbl' if seg else 'gtl'):sets.setdefault(i['net'],[]).append(i['geom'])
  tree=sh.STRtree([j['geom'] for j in ma])
  for i in layers['gto' if e=='gtl' else 'gbo']:
   assert i['w']>=.15
   assert len(tree.query(i['geom'],predicate="intersects"))==0
 assert minclr>=.20 and edge>=.40 and mask>=.10
 assert all(unary_union(s).geom_type=='Polygon'for s in sets.values())
 if seg:
  assert {k[0]:v[0]for k,v in ex.items()}==dict(E1='P',X1='P',E2='BIAS',X2='BIAS',E3='N',X3='N')
 else:
  ln=collections.defaultdict(float)
  for t in tracks:ln[t['net']]+=math.dist(*t['line'])
  for i in range(16):
   for j,s in enumerate('PN'):
    net=f'CH{i+1:02}{s}'
    assert ex[('J'+str(i//8+1),str(i%8*2+1+j))][0]==ex[('X'+str(i+1),str(j+1))][0]==net
   assert abs(ln[f'CH{i+1:02}P']-ln[f'CH{i+1:02}N'])<.02
  assert ex['J1','18'][0]==ex['X17','1'][0]=='BIAS'
  assert all(ex[k][0]=='N/C'for k in [('J1','17'),('J2','17'),('J2','18')])
  for j in (1,2):assert ex['J'+str(j),'19'][0]==ex['J'+str(j),'20'][0]==ex['X'+str(17+j),'1'][0]=='SH'+str(j)
 drc=json.loads((d/'DRC.json').read_text('utf8'))
 assert not any(drc.get(x)for x in ('ignored_checks','unconnected_items','violations'))
 data={'board':drc['source'],'sha256':hashlib.sha256((q/drc['source']).read_bytes()).hexdigest(),'DRC':'clean','outline_mm':[brd.bounds[2],-brd.bounds[1]],'radius_mm':1,'numbered_pads':len(ex),'verified_nets':len(sets),'PTH':sum(h['plated']for h in holes),'NPTH':sum(not h['plated']for h in holes),'min_width_mm':min(i['w']for i in tracks),'min_clearance_mm':round(minclr,5),'min_copper_edge_mm':round(edge,5),'min_mask_web_mm':round(mask,5)}
 if not seg:data['pair_lengths_mm']=[round(ln[n],6)for n in ('CH01P','CH01N')]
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
  args=sys.argv[:];sys.argv=[str(py),'--dir',str(base),'--foil','35','--out',str(d/'review.md')];ns['main']();sys.argv=args
if __name__=='__main__':
 for sub in ('segment','adapter'):audit(Path(__file__).resolve().parents[1]/sub)
