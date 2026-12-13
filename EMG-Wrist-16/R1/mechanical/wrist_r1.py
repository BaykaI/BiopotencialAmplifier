"""Wrist EMG-16 R1. Fit prototype in mm, build123d 0.13. Components are not sterile.
Global Z along the limb (+Z is P). In each pod X is tangential and Y is outward.
The crown is CH01. CH02 follows counter-clockwise looking down from +Z.
"""
from pathlib import Path
import base64, json, math, sys, time
from itertools import combinations
import numpy as np
from build123d import (Align, Axis, Box, Circle, Cylinder, Color, Compound, Ellipse, Pos,
                       Rot, Plane, RectangleRounded, Solid, Wire, export_step, export_stl,
                       extrude, fillet, sweep, import_step)
OUT=Path(__file__).resolve().parent
A,B=33.0,24.0
NC=16
W,L,T=9.,22.,1.
PITCH=12.
HEAD_H, STEM, GASKET=1.,1.60,.20
POCKET=0.15
POD_WIDTH, POD_LENGTH, BACK=10.90,29.50,6.50
CORD_R, CORD_AT, CORD_Z=.60,4.80,13.15
CASE_WIDTH, CASE_LENGTH=44.,34.
BASE=B+BACK+.50
SPLIT=BASE+9.
TOP=SPLIT+4.6
LUG_X=5.35
EXIT=5.8
CABLE=5.2
BOSS_X, BOSS_Z=18.1,13.1
models={}
parts=[]
groups={}
info={}
def d(key,s,rgb,printable=False):
    if not s.is_valid or len(s.solids())!=1 or s.volume<.001:
        raise ValueError(f'not one valid solid: {key}, {len(s.solids())}')
    models[key]=(s,rgb,printable)
def place(key,xyz=(0.,0.,0.),angle=0.,layer=0,label=None,group='pod'):
    rec=(key,[float(n) for n in xyz],float(angle),layer,label or key)
    groups[rec[-1]]=group
    parts.append(rec)
def box(x,y,z,at=(0,0,0)):
    return Pos(*at)*Box(x,y,z)
def slab(x,z,y0,y1,r=0,x0=0,z0=0):
    # Rounded rectangle in XZ, extruded along +Y.
    s=Box(x,y1-y0,z)
    if r:s=fillet(s.edges().filter_by(Axis.Y),r)
    return Pos(x0,(y0+y1)/2,z0)*s
def cy(r,y0,y1,x=0,z=0):
    return Pos(x,(y0+y1)/2,z)*Rot(90,0,0)*Cylinder(r,y1-y0)
def cx(r,x0,x1,y=0,z=0):
    return Pos((x0+x1)/2,y,z)*Rot(0,90,0)*Cylinder(r,x1-x0)
def cz(r,z0,z1,x=0,y=0):
    return Pos(x,y,(z0+z1)/2)*Cylinder(r,z1-z0)
def contacts():
    seat=HEAD_H+GASKET
    pcb=slab(W,L,seat,seat+T,1.)
    for z in [-6.,0.,6.]:
        pcb-=cy(.95,.5,2.5,z=z)
    d('pcb',pcb,'#14746e')
    for key,diameter in [('electrode',6.),('bias',4.)]:
        button=cy(diameter/2,0,HEAD_H)
        button=fillet(button.edges().sort_by(Axis.Y)[0:1],.35)
        button+=cy(STEM/2,HEAD_H,HEAD_H+1.90)
        d(key,button,'#c7cfd3' if key=='electrode' else '#d3c3a9')
        seal=cy(diameter/2,HEAD_H,seat)-cy(STEM/2,.9,1.3)
        d(key+'_seal',seal,'#b3d3cc')
    tab=cy(1.75,2.2,2.4)-cy(.825,2.,2.5)
    d('washer',tab,'#acb8bb')
    for crown in (False,True):
        # The laminated insulated face closes the unused BIAS site.
        film=slab(8.95,21.95,1.,1.2,1.0)
        for z in [-6,6]:
            film-=cy(3.12,.8,1.45,z=z)
        if crown:film-=cy(2.12,.8,1.45)
        d('face_B' if crown else 'face',film,'#425761')
def make_pod(crown):
    # Flexible end lips pass over the bonded face after loading the PCB from inside.
    pod=slab(POD_WIDTH,POD_LENGTH,.55,BACK,1.10)
    pod=fillet(pod.edges().filter_by(Axis.Y, reverse=True),.25)
    pod-=slab(W+2*POCKET,L+2*POCKET,1.,5.65,1.10)
    pod-=slab(W+2*POCKET,20.60,-.1,1.2,.65)
    for sign in (-1,1):
        # End stop on the back of the PCB. The center of the pod remains free.
        pod+=slab(7.,1.5,2.2,3.0,.38,z0=sign*10.86)
        pod-=cx(1.08,-6,6,4.40,sign*CORD_Z)
        if crown:
            for sd in (-1,1):pod-=box(3.0,9.,4.,(sd*5.65,4.,sign*13.40))
    pod-=box(13,2.55,10.4,(0,4.375,0))
    if crown:pod-=slab(8.35,9.80,5.40,7.,.80)
    name='pod_B' if crown else 'pod'
    d(name,pod,'#344e5a' if not crown else '#536f78',True)
def make_band():
    contacts()
    make_pod(False)
    make_pod(True)
    theta=np.linspace(math.pi/2,5*math.pi/2,32769)
    arc=np.r_[0,np.cumsum(np.hypot(np.diff(A*np.cos(theta)),np.diff(B*np.sin(theta))))]
    info['perimeter_mm']=float(arc[-1])
    info['arc_pitch_mm']=float(arc[-1]/NC)
    for i in range(NC):
        t=np.interp(i*arc[-1]/NC,arc,theta)
        xy=np.array([A*math.cos(t),B*math.sin(t)])
        norm=np.array([math.cos(t)/A,math.sin(t)/B])
        norm/=np.linalg.norm(norm)
        angle=math.degrees(math.atan2(norm[1],norm[0]))-90
        def add(key,z,tag,layer=0):
            place(key,(*xy,z),angle,layer,'CH%02d_%s'%(i+1,tag),f'CH{i+1:02d}')
        add('pod_B' if not i else 'pod',0.,'carrier')
        add('pcb',0.,'PCB')
        add('face_B' if not i else 'face',0.,'insulation')
        for side,z in [('P',PITCH/2),('N',-PITCH/2)]+([('BIAS',0.)] if i==0 else []):
            typ='bias' if side=='BIAS' else 'electrode'
            add(typ,z,side)
            add(typ+'_seal',z,'gasket_'+side)
            add('washer',z,'lug_'+side)
    curve=Ellipse(A+CORD_AT,B+CORD_AT).wire()
    cord=sweep(Pos(A+CORD_AT,0,0)*(Plane.XZ*Circle(CORD_R)),path=curve)
    d('cord',cord,'#9babb0')
    info['cord_loop_mm']=curve.length
    for sign in [-1,1]:
        place('cord',(0,0,sign*CORD_Z),label='Cord_'+str(sign),group='harness')
def harness():
    # Simplified route envelopes. No simulated crimps or invisible solder bridges.
    def oval(off,h):
        return Pos(0,0,-h/2)*extrude(Ellipse(A+off,B+off),amount=h)
    race=oval(4.98,7.6)-oval(4.46,10.)
    race-=box(6.,8.,12.,(0,B+4.7,0))
    race-=box(5.,8.,12.,(0,-B-4.7,0))
    for j,s in enumerate(sorted(race.solids(),key=lambda m:m.center().X)):
        sign=2*j-1
        # Flat envelope of each half-harness turning up into the crown.
        entry=slab(.55,7.6,B+4.5,BASE+3.1,.18,x0=sign*3.1)
        s+=entry
        d('bundle_'+str(j),s,'#ac8057' if j==0 else '#b69366')
        place('bundle_'+str(j),group='harness')
    d('cable',cz(CABLE/2,9.,56.,0,SPLIT),'#1c3038')
    place('cable',layer=2,label='33_core_cable_envelope',group='cable')
    d('ferrule',cz(3.60,13.30,15.30,0,SPLIT)-cz(CABLE/2,13.,15.60,0,SPLIT),'#af8663')
    place('ferrule',layer=2,label='Cable_shoulder',group='cable')
def enclosure():
    body=slab(CASE_WIDTH,CASE_LENGTH,BASE,SPLIT,3.8)
    body=fillet(body.edges().filter_by_position(Axis.Y,BASE-.001,BASE+.001),.65)
    body-=slab(CASE_WIDTH-3.4,CASE_LENGTH-3.4,BASE+1.6,SPLIT+.2,2.50)
    # Room for a shorter removable insert; 33 x 19 x 6 nominal keep-in.
    lid=slab(CASE_WIDTH,CASE_LENGTH,SPLIT,TOP,3.8)
    lid=fillet(lid.edges().filter_by_position(Axis.Y,TOP-.001,TOP+.001),1.2)
    lid-=slab(CASE_WIDTH-3.4,CASE_LENGTH-3.4,SPLIT-.2,TOP-1.6,2.50)
    # Cable tunnel including shoulder stop and four bosses.
    body+=slab(11.,6.2,BASE+1.4,SPLIT,1.,z0=13.)
    lid+=slab(11.,6.2,SPLIT,TOP-1.45,1.,z0=13.)
    for sign in (-1,1):
        for other in (-1,1):
            x,z=sign*BOSS_X,other*BOSS_Z
            body+=cy(3.,BASE+1.4,SPLIT,x,z)
            body-=cy(.825,BASE+1.,SPLIT+.25,x,z)
            lid+=cy(3.,SPLIT,TOP-1.4,x,z)
            lid-=cy(1.15,SPLIT-.25,TOP+.25,x,z)
            lid-=cy(2.25,TOP-1.9,TOP+.25,x,z)
            # M2 x 8 self-tapping screw. Pilot diameter used below parting plane.
            place('screw',(x,0,z),layer=4,label='M2_'+str(sign)+'_'+str(other),group='case')
            # Four thin lugs enter the free spans at CH01 and take the two cords.
            x,z=sign*LUG_X,other*CORD_Z
            lug=slab(1.9,3.15,B+2.35,BASE+.4,.36,x0=x,z0=z)
            lug-=cx(1.00,x-1.,x+1.,B+4.50,z)
            body+=lug
    for cutter in [cz(EXIT/2,9.,17.3,0,SPLIT),cz(3.83,13.,15.30,0,SPLIT)]:
        body-=cutter
        lid-=cutter
    body-=slab(8.35,9.8,BASE-.2,BASE+2.,.80)
    # Two positive registration keys, blind sockets in cover.
    for sign in (-1,1):
        x,z=sign*10.,-15.98
        body+=slab(4.,1.1,SPLIT-.35,SPLIT+.7,.35,x0=x,z0=z)
        lid-=slab(4.4,1.4,SPLIT-.1,SPLIT+.95,.42,x0=x,z0=z)
    d('cradle',body,'#496773',True)
    d('lid',lid,'#243b46',True)
    screw=cy(1.9,TOP-1.90,TOP-.38)
    screw=fillet(screw.edges().filter_by_position(Axis.Y,TOP-.381,TOP-.379),.30)
    screw-=box(2.55,.65,.46,(0,TOP-.58,0))
    screw-=box(.46,.65,2.55,(0,TOP-.58,0))
    screw+=cy(.98,SPLIT,TOP-1.9)
    screw+=cy(.80,TOP-9.90,SPLIT)
    d('screw',screw,'#8e9ba1')
    place('cradle',layer=1,group='case')
    place('lid',layer=3,group='case')
def located():
    shapes=[]
    for key,xyz,angle,layer,label in parts:
        shape,rgb,_=models[key]
        s=(Pos(*xyz)*Rot(0,0,angle))*shape
        s.label=label
        s.color=Color(rgb)
        shapes.append(s)
    return shapes
def verify(solids):
    boxes=[s.bounding_box() for s in solids]
    bs=[tuple(b.min)+tuple(b.max) for b in boxes]
    contacts=[]
    checked,passed,repeat=0,0,0
    local=set()
    for i,j in combinations(range(len(solids)),2):
        a,b=solids[i],solids[j]
        if any(min(bs[i][k+3],bs[j][k+3])-max(bs[i][k],bs[j][k])<1e-5 for k in range(3)):continue
        if groups[a.label]==groups[b.label] and groups[a.label].startswith('CH'):
            # Check all distinct local assemblies, then reuse the result after rigid placement.
            fp=(a.label[5:],b.label[5:],parts[i][0],parts[j][0])
            if fp in local:repeat+=1;continue
            local.add(fp)
        checked+=1
        inter=a.intersect(b)
        vol=sum(s.volume for s in inter.solids()) if inter else 0
        if vol>1e-5:
            print('CLASH',a.label,b.label,round(vol,5))
            contacts.append([a.label,b.label,vol])
        else:passed+=1
    carriers=[s for s in solids if s.label.endswith('_carrier')]
    gaps=[carriers[i].distance_to(carriers[(i+1)%NC]) for i in range(NC)]
    info.update(dict(parts=len(solids),distinct=len(models),boxes_pairs=len(list(combinations(solids,2))),checked=checked,
                     equivalent_repeat=repeat,collisions=contacts,minimum_neighbor_gap_mm=min(gaps),
                     neighboring_gaps_mm=gaps,shape_valid=all(s.is_valid for s in solids)))
    print('checks',checked,repeat,'gap',min(gaps),'clashes',len(contacts))
    (OUT/'fit_check.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),'utf8')
    return not contacts and info['shape_valid']
def scene():
    geometry={}
    enc=lambda a:base64.b64encode(a.tobytes()).decode('ascii')
    for key,(shape,rgb,_) in models.items():
        vs,fs=shape.tessellate(.05,.20)
        assert len(vs)<65536
        verts=np.rint(np.array([tuple(v)for v in vs])*100).astype('<i2')
        tris=np.array(fs,dtype='<u2')
        geometry[key]=dict(v=enc(verts),f=enc(tris),color=rgb)
    f=OUT/'scene.json'
    f.write_text(json.dumps(dict(meshes=geometry,parts=parts),separators=(',',':')),'utf8')
    print(f,len(parts),len(geometry))
def step_stl(solids):
    for sub in ('STEP','STL'):(OUT/sub).mkdir(exist_ok=True)
    pack=Compound(children=solids,label='Wrist_EMG_16_R1')
    export_step(pack,OUT/'Wrist-EMG-16_R1.step')
    case=[s for s in located() if groups[s.label]=='case']
    export_step(Compound(children=case,label='Housing_R1'),OUT/'Housing_R1.step')
    for key,(shape,_,plastic) in models.items():
        if key.startswith('bundle_'):continue
        export_step(shape,OUT/'STEP'/(key+'.step'))
        if plastic:export_stl(shape,OUT/'STL'/(key+'.stl'),tolerance=.018,angular_tolerance=.13)
    for name in ('CH01','CH02'):
        items=[s for s in located() if groups[s.label]==name]
        export_step(Compound(children=items,label=name),OUT/'STEP'/(name+'.step'))
    reimport=import_step(OUT/'Wrist-EMG-16_R1.step')
    info['step_reimport_valid']=reimport.is_valid
    info['case_bbox_mm']=[tuple(import_step(OUT/'Housing_R1.step').bounding_box().min),tuple(import_step(OUT/'Housing_R1.step').bounding_box().max)]
    info['stl_units']='mm'
    info['stl_volumes_mm3']={k:round(s.volume,4)for k,(s,c,p)in models.items()if p}
    info['nominal_sizes_mm']={'base_Y':BASE,'split_Y':SPLIT,'top_Y':TOP,'cable_od':CABLE,'aperture_dia':EXIT,'lid_h':TOP-SPLIT,'boss_pitch':[BOSS_X*2,BOSS_Z*2],'lug_pitch':[LUG_X*2,CORD_Z*2]}
    info['cord_to_pod_clearance_mm']=min(s.distance_to(t) for s in solids if s.label.startswith('Cord_') for t in solids if t.label.endswith('_carrier'))
    info['cord_to_case_clearance_mm']=min(s.distance_to(t) for s in solids if s.label.startswith('Cord_') for t in solids if t.label=='cradle')
    info['case_to_pod_clearance_mm']=min(s.distance_to(t) for s in solids if s.label=='cradle' for t in solids if t.label.endswith('_carrier'))
    info['step_reimport_solids']=len(reimport.solids())
    info['bbox_mm']=[tuple(pack.bounding_box().min),tuple(pack.bounding_box().max)]
    print('STEP:',info['step_reimport_valid'],info['step_reimport_solids'],info['bbox_mm'])
    assert reimport.is_valid and len(reimport.solids())==len(solids)
    (OUT/'fit_check.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),'utf8')
def main():
    make_band()
    print('band')
    harness()
    print('harness')
    enclosure()
    print('case')
    solids=located()
    if '--check' not in sys.argv:scene()
    ok=verify(solids)
    if not ok:raise ValueError('check collision report')
    if '--check' not in sys.argv:step_stl(solids)
if __name__=='__main__':main()

