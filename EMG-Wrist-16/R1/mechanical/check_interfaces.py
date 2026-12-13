"""Cross-check ECAD, housing reserve and wiring envelopes against STEP."""
from pathlib import Path
import math, json, csv
from build123d import import_step,Box,Cylinder,Pos,Rot
ROOT=Path(__file__).resolve().parent
def read(n):return import_step(ROOT/'STEP'/(n+'.step'))
pcb=read('pcb')
pins={p['Ref']:p for p in csv.DictReader((ROOT.parent/'electronics'/'segment'/'02_Assembly'/'pins.csv').open(encoding='utf-8-sig'),delimiter=';')}
assert len(pins)==6
r={}
assert all(abs(a-b)<.00001 for a,b in zip(tuple(pcb.bounding_box().size),(9.,1.,22.)))
def volume(u,v):
    c=u.intersect(v)
    return sum(s.volume for s in c.solids()) if c else 0
for serial in (1,2,3):
    p=pins[f'E{serial}']
    x=float(p['X_mm'])-4.5
    z=11.-float(p['Y_mm'])
    assert abs(x)<1e-6 and abs(z-6*(2-serial))<1e-6
    radius=float(p['Drill_mm'])/2
    assert volume(pcb,Pos(x,1.7,z)*Rot(90,0,0)*Cylinder(radius,1.5))<1e-6
    assert volume(pcb,Pos(x,1.7,z)*Rot(90,0,0)*Cylinder(radius+.01,1.5))>.01
    r[f'E{serial}_hole_passed']=True
    p=pins[f'X{serial}']
    x=float(p['X_mm'])-4.5
    z=11.-float(p['Y_mm'])
    c=Pos(x,2.60,z)*Box(float(p['Pad_width_mm']),.8,float(p['Pad_height_mm']))
    r[f'X{serial}_solder_clearance_mm']=min(c.distance_to(read(k)) for k in ('pod','pod_B'))
    assert r[f'X{serial}_solder_clearance_mm']>.10
reserve=Pos(0.,36.,0.)*Box(33.,6.,19.)
shell=import_step(ROOT/'Housing_R1.step')
assert volume(reserve,shell)<1e-6
r['empty_housing_insert_mm']=[33,6,19]
r['housing_insert_clearance_mm']=reserve.distance_to(shell)
assert r['housing_insert_clearance_mm']>.2
print(r)
(ROOT/'interfaces.json').write_text(json.dumps(r,indent=2),'utf8')
