from pathlib import Path
import math,json,sys,uuid,collections,re,shutil,os,runpy,xml.etree.ElementTree as ET
main=Path(__file__).resolve().parents[1]
D=json.loads((main/'source/circuit.json').read_text('utf8'))
Bt=json.loads((main/'BT40.json').read_text('utf8'))
schname="Wrist_EMG16_R3"
dest=Path(sys.argv[1]).resolve();dest.mkdir(exist_ok=True,parents=True)
assert dest!=main, 'Use separate destination'
code='МГТУ.468731.373Э3'
title='Усилитель биопотенциалов наручный'
ids=collections.Counter()
def uid(key=''):
 ids[key]+=1
 return str(uuid.uuid5(uuid.NAMESPACE_URL,'https://wrist.local/R3/'+key+'/'+str(ids[key])))
rootid=uid('root')
q=lambda s:json.dumps(str(s),ensure_ascii=False)
mm=lambda u:str(round(u*1.27,5))
def xy(x,y):return mm(x)+' '+mm(y)
def eff(sz=1.8,j='',hidden=False,bold=False):
 return f'(effects(font(size {sz} {sz})(thickness {round(sz*.14,3)})'+('(bold yes)'if bold else '')+')'+(f'(justify {j})' if j else '')+('(hide yes)' if hidden else '')+')'
def prop(label,v,x,y,hidden=True,j='',sz=1.8,bold=False):
 return f'(property {q(label)} {q(v)}(at {xy(x,y)} 0)'+eff(sz,j,hidden,bold)+')'
def stroke(w=.32):return f'(stroke(width {w})(type default))'
def libline(*pts,w=.32):
 return '(polyline(pts'+''.join('(xy '+xy(x,-y)+')'for x,y in pts)+')'+stroke(w)+'(fill(type none)))'
def librect(x,y,x1,y1):
 return f'(rectangle(start {xy(x,-y)})(end {xy(x1,-y1)})'+stroke()+'(fill(type background)))'
def libcircle(x,y,r):
 return f'(circle(center {xy(x,-y)})(radius {mm(r)})'+stroke()+'(fill(type none)))'
def libtext(v,x,y,z=2.2):
 return f'(text {q(v)} (at {xy(x,-y)} 0)'+eff(z)+')'
def pin(n,nam,x,y,angle,length,kind='passive',shape='line'):
 return f'(pin {kind} {shape}(at {xy(x,-y)} {angle})(length {mm(length)})(name {q(nam)}'+eff(1.63)+f')(number {q(n)}'+eff(1.52)+'))'
alllib={};placed={};sheets=[]
def begin(index,slug,label,caption,paper='A2'):
 global N,items,lib,path
 if index==1:
  u=rootid;path='/'+rootid;filename=schname+'.kicad_sch'
 else:
  u=uid('sheet'+str(index));path='/'+rootid+'/'+u;filename=slug+'/'+code+'_'+slug+'.kicad_sch'
 items=[];lib={}
 N=dict(ii=index,slug=slug,label=label,caption=caption,paper=paper,id=u,path=path,filename=filename,items=items,lib=lib)
 sheets.append(N)
def text(s,x,y,z=2,j='left',bold=False):
 items.append(f'(text {q(s)}(exclude_from_sim no)(at {xy(x,y)} 0)'+eff(z,j,False,bold)+f'(uuid "{uid()}"))')
def section(s,x,y):text(s,x,y,2.4,'left',True)
def titlebar(s,sub=''):
 text(s,83,12,3.8,'left',True)
 if sub:text(sub,83,19,1.98)
def line(x,y,x1,y1,width=.28):
 items.append(f'(polyline(pts(xy {xy(x,y)})(xy {xy(x1,y1)}))'+stroke(width)+f'(fill(type none))(uuid "{uid()}"))')
def dot(x,y):
 items.append(f'(junction(at {xy(x,y)})(diameter 1.05)(color 0 0 0 0)(uuid "{uid()}"))')
def wire(*pts):
 for (x,y),(a,b) in zip(pts,pts[1:]):
  assert x==a or y==b
  if (x,y)==(a,b):continue
  items.append(f'(wire(pts(xy {xy(x,y)})(xy {xy(a,b)}))'+stroke(.3)+f'(uuid "{uid()}"))')
def label(n,x,y,direction,kind='passive'):
 if not n:
  items.append(f'(no_connect(at {xy(x,y)})(uuid "{uid()}"))');return
 a,j=(0,'left')if direction>0 else(180,'right')
 items.append(f'(global_label {q(n)}(shape {kind})(at {xy(x,y)} {a})'+eff(1.66,j)+f'(uuid "{uid()}")'+prop('Intersheetrefs','$'+'{INTERSHEET_REFS}',x,y)+')')
def term(n,x,y,direction,l=3):
 if n:wire((x,y),(x+l*direction,y))
 label(n,x+l*direction if n else x,y,direction)
def net(r,n):return D[r]['pins'][str(n)]
def install(r,key,x,y,geom,pins,loc,show=True,hide_num=False,hide_names=False,j=''):
 assert r not in placed,r
 placed[r]=N['ii']
 p=D[r];a='WristEMG:'+key;ref=re.match('[A-Z]+',r)[0]
 assert set(str(n)for n in pins)==set(p['pins']), (r,pins,p['pins'])
 body=('(pin_numbers(hide yes))' if hide_num else '')+'(pin_names(offset 1.27)'+('(hide yes)' if hide_names else '')+')'
 body+='(exclude_from_sim no)(in_bom yes)(on_board yes)'
 for k,v in [('Reference',ref),('Value',key),('Footprint',''),('Datasheet',''),('Description','')]:body+=prop(k,v,0,0,k not in ['Reference','Value'])
 body+=f'(symbol "{key}_0_1"'+geom+')'
 if pins:body+=f'(symbol "{key}_1_1"'+''.join(pins.values())+')'
 body+='(embedded_fonts no)'
 if key in alllib:assert body==alllib[key],r
 alllib[key]=body;lib[key]=body
 sx,sy,dx,dy=loc
 option='no'if r.startswith(('FID','J','TP'))else 'yes'
 z=f'(symbol(lib_id {q(a)})(at {xy(x,y)} 0)(unit 1)(exclude_from_sim no)(in_bom {option})(on_board yes)(dnp no)(uuid "{uid("symbol"+r)}")'
 z+=prop('Reference',r,sx,sy,False,j,1.8,True)
 z+=prop('Value',p['value'],dx,dy,not show,j,1.75)
 for k,v in [('Footprint',p['footprint']),('Datasheet','')]:z+=prop(k,v,x,y)
 for n in pins:z+=f'(pin {q(n)}(uuid "{uid()}"))'
 z+=f'(instances(project "{schname}" (path "{path}" (reference {q(r)})(unit 1)))))'
 items.append(z)
def chip(r,key,func,x,y,w,h,lp,rp,names,kindmap=None,inv=(),exceptions=(),offset=14,legend='',show=True):
 g=librect(0,0,w,h)
 if lp and rp:
  for xx in [offset,w-offset]:g+=libline((xx,0),(xx,h))
 elif rp:g+=libline((w-offset,0),(w-offset,h))
 if lp and not rp:g+=libline((offset,0),(offset,h))
 xx=w/2 if lp and rp else (w-offset)/2 if rp else (w+offset)/2
 g+=libtext(func,xx,3.5,2.1)
 if legend:g+=libtext(legend,xx,9,1.65)
 pins={};coords={}
 for side,pp in [(-1,lp),(1,rp)]:
  for n,a in pp:
   n=str(n);b=-5 if side==-1 else w+5
   kind=(kindmap or {}).get(n,'passive')
   pins[n]=pin(n,names[n],b,a,0 if side==-1 else 180,5,kind,'inverted'if n in inv else'line')
   coords[n]=(x+b,y+a)
   if n not in exceptions:term(net(r,n),x+b,y+a,side)
 install(r,key,x,y,g,pins,(x+w/2,y-5.5,x+w/2,y-2.5),show)
 return coords
def passive(r,x,y,mode='H',autolabel=True,show=True):
 k=re.match('[A-Z]+',r)[0]
 key=k+'_'+mode
 if k=='D':key=('Schottky' if r=='D1'else 'TVS')+'_'+mode
 if mode=='V':
  assert k=='C'
  g=libline((-2.5,-.65),(2.5,-.65))+libline((-2.5,.65),(2.5,.65))+libline((0,1.0),(0,.65))+libline((0,-1.0),(0,-.65))
  pins={'1':pin(1,'~',0,4,90,3),'2':pin(2,'~',0,-4,270,3)}
  install(r,key,x,y,g,pins,(x+4,y-1.6,x+4,y+1.6),show,hide_num=True,hide_names=True,j='left')
  return (x,y+4),(x,y-4)
 if k in ['R','FB']:
  g=librect(-4,-1.45,4,1.45)
  if k=='FB':g+=libline((-2,1.45),(0,-1.45))+libline((0,1.45),(2,-1.45))
 elif k=='C':
  g=libline((-.65,-2.5),(-.65,2.5))+libline((.65,-2.5),(.65,2.5))+libline((-4,0),(-.65,0))+libline((4,0),(.65,0))
 elif k=='L':
  g=''
  for j in [-3,-1,1,3]:g+=f'(arc(start {xy(j-1,0)})(mid {xy(j,1)})(end {xy(j+1,0)})'+stroke()+'(fill(type none)))'
  g+=libline((-4,-2),(4,-2))
 elif k=='D':
  sign=1 if mode=='Rev' else -1
  g=libline((-2*sign,-2),(-2*sign,2),(2*sign,0),(-2*sign,-2))+libline((2*sign,-2),(2*sign,2))+libline((-4*sign,0),(-2*sign,0))+libline((2*sign,0),(4*sign,0))
  g+=libline((2*sign,-2),(3*sign,-2),(3*sign,-1))+libline((2*sign,2),(1*sign,2),(1*sign,1)) if r=='D1' else libline((2*sign,-2),(3*sign,-2))+libline((2*sign,2),(1*sign,2))
 else:raise ValueError(r)
 p1,p2=(2,1) if mode=='Rev'else(1,2)
 pins={str(p1):pin(p1,'~',-8,0,0,4),str(p2):pin(p2,'~',8,0,180,4)}
 install(r,key,x,y,g,pins,(x,y-3.85,x,y+3.85) if not (k=='C' and x==178) else (x-4.7,y-2.0,x+4.7,y+2.0),show,hide_num=True,hide_names=True)
 if autolabel:
  term(net(r,p1),x-8,y,-1);term(net(r,p2),x+8,y,1)
 return (x-8,y),(x+8,y)
def tp(r,x,y):
 g=libcircle(0,0,1.25)
 install(r,'TP',x,y,g,{'1':pin(1,'~',3,0,180,1.75)},(x-1,y-4,x,y),False,hide_num=True,hide_names=True)
 term(net(r,1),x+3,y,1)
def fid(r,x,y):
 g=libcircle(0,0,1.8)+libline((-3.5,0),(3.5,0))+libline((0,-3.5),(0,3.5))
 install(r,'FID',x,y,g,{},(x,y-6,x,y),False,hide_num=True,hide_names=True)
def bank(refs,x,y,dy=13):
 for j,r in enumerate(refs):passive(r,x,y+dy*j)
def lists(pins,step=5,ystart=5):return [(str(z),ystart+k*step)for k,z in enumerate(pins)]
def namearray(names):return {str(i+1):v for i,v in enumerate(names.split())}

