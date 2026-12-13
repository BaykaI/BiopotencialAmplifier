"""Two nonconductive fit gauges, millimetres. Requires build123d 0.13."""
from pathlib import Path
import math, json, struct
from collections import Counter
import numpy as np
from build123d import (Pos, Rot, Axis, Box, Polygon, Cylinder, Ellipse, Text, FontStyle, extrude,
                      import_step, export_step, export_stl, fillet)
OUT=Path(__file__).resolve().parent
A,B,H,W=33.,24.,54.,2.4
origin=OUT.parent
report={}
def check(label,s,ref):
    assert s.is_valid and len(s.solids())==1
    step=OUT/(label+'.step')
    stl=OUT/(label+'.stl')
    export_step(s,step)
    export_stl(s,stl,tolerance=.0012,angular_tolerance=.025)
    r=import_step(step)
    assert r.is_valid and len(r.solids())==1
    dims=np.array(tuple(r.bounding_box().size))
    assert np.max(np.abs(dims-ref))<.002,(label,dims)
    buf=stl.read_bytes()
    n=struct.unpack_from('<I',buf,80)[0]
    assert len(buf)==84+50*n
    v=np.asarray([struct.unpack_from('<9f',buf,96+i*50) for i in range(n)]).reshape(n,3,3)
    p=np.round(v,5)
    edges=Counter((tuple(f[j]),tuple(f[(j+1)%3]))for f in p for j in range(3))
    bad=sum(1 for (a,b),m in edges.items() if m!=1 or edges[b,a]!=1 or a==b)
    V=(np.cross(v[:,0],v[:,1])*v[:,2]).sum()/6
    m=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=-1).min()/2
    print(label,n,'facets,',bad,'bad edges, volume',V,'CAD',r.volume,'min area',m)
    assert bad==0 and m>1e-10 and abs(V-r.volume)<.005*r.volume
    report[label]=dict(extents_mm=np.round(dims,4).tolist(),step_valid=bool(r.is_valid),
         closed=True,bad_edges=bad,triangles=n,volume_mm3=round(float(r.volume),4))
def common(a,b):
    c=a.intersect(b)
    return sum(s.volume for s in c.solids())if c else 0
def plate():
    # Source skin surface Y=1.2 becomes Z=0, P faces -Y.
    s=Pos(0,0,-1.2)*Rot(90,0,0)*import_step(origin/'STEP/pcb.step')
    check('PCB_gauge_9x22',s,[9,22,1])
    for y in [-6.,0.,6.]:
        assert common(s,Pos(0,y,.5)*Cylinder(.95,1.3))<1e-6
        assert common(s,Pos(0,y,.5)*Cylinder(.96,1.3))>.01
    report['drills_dia_mm']=1.9
    report['drill_y_mm']=[-6,0,6]
def mandrel():
    outer=Pos(0,0,-H/2)*extrude(Ellipse(A,B),amount=H)
    bore=Pos(0,0,-H/2-1)*extrude(Ellipse(A-W,B-W),amount=H+2)
    s=outer-bore
    # Flat ends allow direct printing upright.
    # Recessed lettering and arrow occupy the end band on the P side.
    for title,x in [('CH01',-3.85),('P',5.40)]:
        lettering=Text(title,font_size=3.45,font='Arial',font_style=FontStyle.BOLD)
        cut=Pos(x,24.5,21.5)*Rot(90,0,0)*extrude(lettering,amount=1.75)
        s-=cut
    arrow=Polygon((-.46,-3.3),(.46,-3.3),(.46,.5),(1.60,.5),(0,3.3),(-1.60,.5),(-.46,.5),align=None)
    s-=Pos(1.95,24.6,21.5)*Rot(90,0,0)*extrude(arrow,amount=1.55)
    # A thin axial center datum separate from the P arrow.
    s-=Pos(0,24.,18.9)*Box(.55,1.45,2.4)
    check('Mandrel_66x48',s,[2*A,2*B,H])
    def sag(x):
        return [B*(1-math.sqrt(1-(x/A)**2)),A*(1-math.sqrt(1-(x/B)**2))]
    report['profile_sag_flat_radius_2p65_mm']=sag(2.65)
    report['profile_sag_total_radius_3_mm']=sag(3.)
    t=np.linspace(0,2*math.pi,32769)
    report['outer_perimeter_mm']=float(np.hypot(np.diff(A*np.cos(t)),np.diff(B*np.sin(t))).sum())
    report['working_span_Z_mm']=[-17,17]
    report['wall_on_axes_mm']=W
    report['lettering_min_z_mm']=17.7
    report['contact_centers_verified']=0
    # All vertex centers must lie on the exact ellipse, one pair at each angular station.
    scene=json.loads((origin/'scene.json').read_text('utf8'))
    offsets=[]
    for key,(x,y,z),angle,_,label in scene['parts']:
        if key not in ('electrode','bias'):continue
        assert abs((x/A)**2+(y/B)**2-1)<1e-10
        assert abs(math.sin(math.radians(angle))*y/B**2+math.cos(math.radians(angle))*x/A**2)<1e-9
        if key=='electrode':assert z==(6. if label.endswith('_P') else -6.)
        offsets.append(label)
    assert len(offsets)==33
    report['contact_centers_verified']=len(offsets)
plate()
mandrel()
(OUT/'validation.json').write_text(json.dumps(report,indent=2),'utf8')

