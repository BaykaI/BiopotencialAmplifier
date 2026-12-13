"""Wrist EMG-16 R3. Fit prototype in mm, build123d 0.13. For bench verification.
Global Z along the limb (+Z is P). In each pod X is tangential and Y is outward.
The crown is CH01. CH02 follows counter-clockwise looking down from +Z.
"""
from pathlib import Path
import csv, hashlib, functools
import base64, json, math, sys, time
from itertools import combinations
import numpy as np
from build123d import (Align, Axis, Box, Circle, Cylinder, Color, Compound, Ellipse, Pos,
                       Rot, Plane, Bezier, Polyline, Rectangle, RectangleRounded, Solid, Wire, export_step, export_stl,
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
# PCB frame, (u,v) from top left of F.Cu -> (u-27,F,v-19)
CASE_WIDTH, CASE_LENGTH=60.50,48.60
BASE=B+BACK+.50
FLOOR=BASE+1.50
BED=40.0
CHG_BED=33.45
CHG_F=CHG_BED+1.50
USB_Y=CHG_F+1.58
USB_Z=-10.00
SPLIT=BED+1.50
TOP=SPLIT+5.20
LUG_X=5.35
BOSS_X, BOSS_Z=6.0,21.55
LEFT=-CASE_WIDTH/2
PACK_X,PACK_Z=10.30,3.75
SEAT=FLOOR+.10
PLUG_Z=-14.5
PLUG_Y=35.70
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
        x=-2.56 if j==0 else -1.78
        entry=slab(.55,7.6,B+4.5,31.75,.18,x0=sign*3.1)
        entry+=slab(abs(x-sign*3.1)+.55,7.6,31.20,31.75,.18,x0=(x+sign*3.1)/2)
        entry+=slab(.55,7.6,31.20,BED-.80,.18,x0=x)
        s+=entry
        d('bundle_'+str(j),s,'#ac8057' if j==0 else '#b69366')
        place('bundle_'+str(j),group='harness')

    # A thin fanout above the charging board. Keep clear of the board edge and stops.
    ribbon=slab(26.8,7.60,BED-.80,BED-.25,.35,x0=-14.60)
    ribbon+=slab(6.50,35.9,BED-.80,BED-.25,.45,x0=-24.40)
    ribbon+=slab(.65,35.9,BED-.8,SPLIT+.64,.20,x0=-27.85)
    ribbon+=slab(3.55,35.9,SPLIT+.14,SPLIT+.64,.20,x0=-26.4)
    d('fanout',ribbon,'#bd935c')
    place('fanout',layer=3,group='harness')
    # Output pair, retained along the rear wall, clear of the battery pocket.
    supply=slab(1.25,4.0,CHG_F,36.98,.25,x0=-8.5,z0=14.25)
    supply+=slab(2.40,6.6,35.8,37.05,.40,x0=-8.5,z0=16.10)
    supply+=slab(21.3,1.3,35.30,37.20,.42,x0=1.55,z0=18.94)
    supply+=slab(4.10,2.4,35.30,37.20,.32,x0=11.4,z0=19.25)
    supply+=slab(4.10,1.25,35.30,SPLIT+1.00,.38,x0=11.40,z0=19.95)
    supply+=slab(4.10,3.8,SPLIT+.14,SPLIT+1.00,.50,x0=11.40,z0=18.6)
    d('power_pair',supply,'#bf5644')
    place('power_pair',layer=3,group='harness')
    # The protected pack plugs into a free-hanging compatible header.
    ph=slab(1.8,3.2,CHG_F,38.56,.40,x0=-22.5,z0=10.)
    ph+=slab(10.,2.55,37.42,38.62,.35,x0=-18.50,z0=10.)
    ph+=slab(2.55,26.8,37.42,38.62,.35,x0=-14.3,z0=-2.40)
    ph+=slab(10.8,2.55,37.42,38.62,.35,x0=-9.85,z0=PLUG_Z)
    ph+=slab(2.,2.55,35.20,38.62,.38,x0=-5.0,z0=PLUG_Z)
    ph+=slab(3.2,2.55,35.25,36.50,0,x0=-3.90,z0=PLUG_Z)
    d('PH_wires',ph,'#aa493f')
    place('PH_wires',layer=2,group='charging')
    # Insulated two-wire NTC extension to the edge of the pouch.
    therm=slab(1.5,3.10,CHG_F,37.18,.25,x0=-24.5,z0=-1.0)
    therm+=slab(9.4,1.7,36.42,37.18,.45,x0=-20.55,z0=-1.0)
    therm+=slab(1.7,6.6,36.42,37.18,.45,x0=-16.6,z0=-3.8)
    therm+=slab(16.0,1.7,36.42,37.18,.40,x0=-9.2,z0=-6.35)
    therm+=slab(1.2,1.7,36.30,37.18,.30,x0=-1.65,z0=-6.35)
    d('NTC_wires',therm,'#bd9461')
    place('NTC_wires',layer=2,group='charging')
def xplate(x1,x2,y,z,h,w,r):
    solid=box(x2-x1,h,w,((x1+x2)/2,y,z))
    return fillet(solid.edges().filter_by(Axis.X),r) if r else solid

def enclosure():
    body=slab(CASE_WIDTH,CASE_LENGTH,BASE,SPLIT,2.80)
    body=fillet(body.edges().filter_by_position(Axis.Y,BASE-.001,BASE+.001),.65)
    body-=slab(56.6,38.6,FLOOR,SPLIT+.20,1.25,x0=-1.0)
    # Access to USB-C, plus the two light pipes. USB plug body swept from -X.
    body-=xplate(LEFT-.5,-27.9,USB_Y,USB_Z,7.50,14.80,1.25)
    # Recess for USB anchor solder with 1.0 mm projection under FR-4.
    body-=slab(7.5,12.,FLOOR-.40,FLOOR+.15,.5,x0=-24.55,z0=USB_Z)
    for z in (5.5,11.):
        body-=cx(1.15,LEFT-.3,-28.3,37.34,z)
        lens=cx(.97,LEFT+.05,-26.55,37.34,z)
        lens+=cy(.97,36.16,37.34,-26.55,z)
        key='light_PWR' if z<10 else 'light_CHG'
        d(key,lens,'#78ca9a' if z<10 else '#efb566',True)
        place(key,layer=2,group='charging')
    # Floor bridge under the battery above the two signal ribbons.
    body-=slab(8.35,9.8,BASE-.2,31.97,.80)
    body-=slab(2.32,9.8,BASE-.2,FLOOR+.20,.40,x0=-2.25)
    body-=slab(4.9,3.35,FLOOR+.90,SPLIT+.15,.52,x0=11.40,z0=19.30)
    # Bonding rails around the buried board, no hard point on its solder joints.
    for z in (-17.32,17.32):
        body+=slab(21.,1.05,FLOOR-.25,CHG_BED-.15,.32,x0=-16.,z0=z)
        place('charger_tape',(-16.,CHG_BED-.15,z),layer=2,group='charging',label='bond'+str(z))
    d('charger_tape',slab(21.,1.05,0,.15,.32),'#8faeaa')
    for x in (-27.,-5.0):
        for sign in (-1,1):
            body+=slab(2.5,1.22,FLOOR-.25,CHG_F-.2,.28,x0=x,z0=sign*18.84)
    # Two positive stops along the inner edge of the USB board, 0.15 mm nominal gap.
    for z in (-9.90,10.05):
        body+=slab(1.05,1.90,FLOOR-.2,CHG_F-.20,.23,x0=-2.325,z0=z)
    # Two insulating ledges keep the cable bundle clear of the antenna.
    body+=slab(.9,18.,FLOOR-.20,35.1,.2,x0=21.55,z0=PACK_Z)
    for z in (-2.,9.):
        body+=slab(.9,3.8,34.9,39.10,.23,x0=21.55,z0=z)
        body+=slab(1.60,3.8,37.40,39.10,.26,x0=21.05,z0=z)
    body+=slab(.85,8.5,FLOOR-.2,35.1,.22,x0=-.90,z0=9.5)
    body+=slab(4.8,.85,FLOOR-.2,35.1,.25,x0=18.,z0=-11.2)
    # Low stops for the connector envelope.
    for z in (-18.58,-10.73):
        body+=slab(12.,.55,FLOOR-.2,34.80,.24,x0=5.5,z0=z)
    body-=slab(24.6,2.,35.15,37.35,.32,x0=2.1,z0=18.90)
    lid=slab(CASE_WIDTH,CASE_LENGTH,SPLIT,TOP,2.80)
    lid=fillet(lid.edges().filter_by_position(Axis.Y,TOP-.001,TOP+.001),.45)
    lid-=slab(CASE_WIDTH-3.1,38.60,SPLIT-.25,TOP-1.40,1.5)
    lid-=slab(4.9,3.35,SPLIT-.15,TOP-1.4,.52,x0=11.40,z0=19.30)
    for sign in (-1,1):
        for other in (-1,1):
            # Lower seats and upper ledges within the 1 mm component-free edge.
            xx= -21.50 if sign<0 else 16.50
            zz=other*18.90
            body+=slab(3.,1.55,BED-.95,BED,.18,x0=xx,z0=zz)
            lid+=slab(3.,1.55,SPLIT,TOP-1.25,.18,x0=xx,z0=zz)
            x,z=sign*BOSS_X,other*BOSS_Z
            body-=cy(.825,SPLIT-6.,SPLIT+.25,x,z)
            lid-=cy(1.15,SPLIT-.25,TOP+.25,x,z)
            lid-=cy(2.0,TOP-1.90,TOP+.25,x,z)
            place('screw',(x,0,z),layer=5,label='M2_'+str(sign)+'_'+str(other),group='case')
            # Same crown and elastic cord interfaces as the passive R1.
            x,z=sign*LUG_X,other*CORD_Z
            lug=slab(1.9,3.15,B+2.35,BASE+.4,.36,x0=x,z0=z)
            lug-=cx(1.00,x-1.,x+1.,B+4.50,z)
            body+=lug
        # Lateral stops outside the wire strip, free 0.30 mm on each PCB edge.
        body+=slab(1.5,1.35,BED-.95,SPLIT,.15,x0=-28.05,z0=sign*18.9)
        body+=slab(1.5,1.35,BED-.95,SPLIT,.15,x0=28.05,z0=sign*18.9)
        x,z=sign*18.5,-21.6
        body+=slab(4.,1.25,SPLIT-.35,SPLIT+.75,.35,x0=x,z0=z)
        lid-=slab(4.4,1.65,SPLIT-.1,SPLIT+.95,.42,x0=x,z0=z)
    d('cradle',body,'#496773',True)
    d('lid',lid,'#243b46',True)
    screw=cy(1.85,TOP-1.90,TOP-.38)
    screw=fillet(screw.edges().filter_by_position(Axis.Y,TOP-.381,TOP-.379),.30)
    screw-=box(2.55,.65,.46,(0,TOP-.58,0))
    screw-=box(.46,.65,2.55,(0,TOP-.58,0))
    screw+=cy(.98,SPLIT,TOP-1.9)
    screw+=cy(.80,TOP-9.90,SPLIT)
    d('screw',screw,'#8e9ba1')
    place('cradle',layer=1,group='case')
    place('lid',layer=4,group='case')

def battery():
    # All measurements here are gross volumes. No cell internals are modelled.
    pack=slab(19.75,26.02,SEAT,SEAT+3.8,1.05,x0=PACK_X,z0=PACK_Z)
    pack=fillet(pack.edges().filter_by(Axis.Y,reverse=True),.55)
    d('LP402025',pack,'#c7c9c8')
    place('LP402025',layer=2,group='charging')
    d('pcm_wrap',slab(18.9,3.8,SEAT+3.8,SEAT+3.92,.55,x0=PACK_X,z0=PACK_Z+10.5),'#d7a043')
    place('pcm_wrap',layer=2,group='charging')
    d('PHR_2',xplate(5.4,13.3,PLUG_Y,PLUG_Z,5.70,6.75,.45),'#eeeee2')
    place('PHR_2',layer=2,group='charging')
    d('PH_mate',xplate(-2.3,5.4,PLUG_Y,PLUG_Z,5.7,6.75,.45),'#dedcd0')
    place('PH_mate',layer=2,group='charging')
    # Battery retention via the shell pocket and thin dielectric pad.
    d('battery_pad',slab(18.,23.,FLOOR,SEAT,1.00,x0=PACK_X,z0=PACK_Z),'#bbbbbc')
    place('battery_pad',layer=2,group='charging')
    # 103AT-2 maximum outline, resilient electrically insulating thermal interface.
    d('NTC_103AT2',xplate(-2.75,-.35,34.45,-6.35,3.70,4.50,.50),'#356f96')
    d('NTC_interface',xplate(-.35,PACK_X-9.875,34.45,-6.35,3.6,4.35,.48),'#afc6c6')
    for key in ('NTC_103AT2','NTC_interface'):place(key,layer=2,group='charging')
    # Dealer lead of 127.5 mm. An insulated 3.0 x 1.5 mm envelope in one level.
    pp=[(14.98,PLUG_Z),(18.45,PLUG_Z),(18.45,17.30),(.55,17.30),(.55,-8.80),
        (14.85,-8.80),(14.85,13.70),(4.55,13.70),(4.55,4.)]
    curve=Bezier((13.3,37.60,PLUG_Z),(13.95,37.60,PLUG_Z),(14.35,38.10,PLUG_Z),(14.98,38.10,PLUG_Z))
    turn=3.45
    path=fillet(Polyline(pp).vertices()[1:-1],turn)
    pp[-1]=(pp[-1][0],pp[-1][1]+path.length+curve.length-127.50)
    path=fillet(Polyline(pp).vertices()[1:-1],turn)
    profile=Plane(origin=path@0,z_dir=path%0,x_dir=(0,1,0))*Rectangle(3.0,1.50)
    lead=Pos(0,SEAT+5.50,0)*Rot(90,0,0)*sweep(profile,path=path)
    lead+=sweep(Plane(origin=curve@0,z_dir=curve%0,x_dir=(0,0,1))*Rectangle(3.,1.5),path=curve)
    d('tail',lead,'#bd5345')
    place('tail',layer=2,group='charging')
    info['tail_route_mm']={'flat_centerline':path.length,'outlet':curve.length,'modeled_centerline':path.length+curve.length,
                           'turn_radius':turn,'lead_length':127.5,'width':3.,'thickness':1.50,'taped_exit':pp[-1]}
    info['tail_route_mm']['centerline_vertices_xz']=pp
    assert abs(path.length+curve.length-127.5)<.01

def charger():
    # Charger F.Cu frame (u,v) to (-3-v,34.95,u-18)
    pcb=slab(26.,36.,CHG_BED,CHG_F,1.,x0=-16.)
    d('charger_PCB',pcb,'#255655')
    place('charger_PCB',layer=2,group='charging')
    shell=xplate(-29.,-22.2,USB_Y,USB_Z,3.16,8.94,1.45)
    shell-=xplate(-29.15,-22.35,USB_Y,USB_Z,2.56,8.46,1.245)
    d('USB4125',shell,'#bbc7ce')
    d('USB_tongue',xplate(-28.35,-22.35,USB_Y,USB_Z,.68,6.6,.25),'#26383f')
    for key in ('USB4125','USB_tongue'):place(key,layer=2,group='charging')
    sheet=OUT.parent/'charger'/'02_Assembly'/'positions.csv'
    rows=list(csv.DictReader(sheet.read_text('utf-8-sig').splitlines(),delimiter=';'))
    info['charger']={'positions_sha256':hashlib.sha256(sheet.read_bytes()).hexdigest(),'board_mm':[36,26,1.5],
                     'bodies_mm':{}}
    for p in rows:
        k=p['Ref']
        if k.startswith('FID') or k=='J1':continue
        u,v=float(p['X_mm']),float(p['Y_mm'])
        if k.startswith('HL'):
            assert (u,v)==((23.5 if k=='HL1' else 29.),23.55)
            a,b,h=2.,1.25,.75
            rgb='#79d995' if k=='HL1' else '#fab657'
        elif k in ('TH1','J2','J3','J4'):continue
        else:
            rgb=('#c7a77b' if k.startswith('C')else '#272d31')
            a,b,h=(1.60,.8,.60)
            if k in ('C1','C2'):a,b,h=2.,1.25,1.3
            if '0402' in p['Footprint']:a,b,h=1.,.50,.60
            if k in ('D1','D2','D4'):a,b,h=1.2,.8,.75
            if k=='D3':a,b,h=3.10,2.,1.15
            if k.startswith('Q'):a,b,h=1.6,3.0,1.3
            if k=='U1':a,b,h=2.,2.,.9
            if k in ('U2','U3'):a,b,h=1.75,3.05,1.45
            if float(p['Degrees'])%180==0:a,b=b,a
        info['charger']['bodies_mm'][k]=dict(x=a,z=b,h=h)
        key='CHG_'+k
        d(key,slab(a,b,CHG_F,CHG_F+h,.08,x0=-3-v,z0=u-18),rgb)
        place(key,layer=2,group='charging')
    d('USB_anchor',slab(1.7,1.10,CHG_BED-1.0,CHG_BED,.20),'#c4c6ca')
    for u in (3.68,12.32):
        for v in (19.6,23.4):
            place('USB_anchor',(-3-v,0,u-18),layer=2,group='charging',label='anchor_'+str(u)+'_'+str(v))
    d('terminal',cy(.6,CHG_BED-.70,CHG_BED),'#c4c6ca')
    for i,(u,v)in enumerate([(27,19.5),(29,19.5),(31,5.5),(33.5,5.5),(16,21.5),(18,21.5)]):
        place('terminal',(-3-v,0,u-18),layer=2,group='charging',label='solder_tail_'+str(i))

def electronics():
    pcb=slab(54.,38.,BED,SPLIT,1.50)
    d('main_PCB',pcb,'#195c53')
    place('main_PCB',layer=3,group='board')
    # Component envelopes from the same KiCad generator as the board.
    src=OUT.parent/'main'
    fn=src/'source'/'circuit.json'
    fp=src/'pins.csv'
    ecad=json.loads(fn.read_text('utf8'))
    pins=list(csv.DictReader(fp.read_text('utf-8-sig').splitlines(),delimiter=';'))
    colors=dict(C='#c5aa82',R='#393e40',IC='#212831',ESD='#343b3e',Power='#515c5c',
                Diode='#263136',XO='#b2bdbe',BLE='#317e70',Ferrite='#596064')
    ghosts=[]
    def ec(label,x,z,w,l,h,typ,y=0):
        nm=typ+'_'+'_'.join(str(round(t,4)).replace('.','p')for t in(w,l,h))
        if nm not in models:
            r=.08 if min(w,l)>.5 and max(w,l)>2 else 0
            d(nm,slab(w,l,0,h,r),colors[typ])
        place(nm,(x-27,SPLIT+y,z-19),layer=3,group='board',label=label)
    maxh=max(v['box'][2]for v in ecad.values())
    assert ecad['J4']['x']==36.9 and ecad['J4']['y']==36.2
    assert ecad['U9']['x']==46.0 and ecad['U9']['y']==19
    for name,p in ecad.items():
        w,l,h=p['box']
        if not h:continue
        x,z=p['x'],p['y']
        typ=p['group']
        if name=='U9':
            ec('U9_BT40',x,z,w,l,.78,typ)
            colors['shield']='#aeb5b6'
            ec('U9_shield',43.55,z,10.5,13.4,1.42,'shield',.78)
            continue
        if x+w/2>49:ghosts.append(name)
        ec(name,x,z,w,l,h,typ)
    colors['contact']='#deb568'
    colors['QFP_lead']='#bac4c8'
    for p in pins:
        ref=p['Ref']
        if ref not in ('J1','J2','J3','J4','J5','U1','U2') and not ref.startswith('TP'):continue
        x,z,w,l=map(float,(p['X_mm'],p['Y_mm'],p['Pad_W_mm'],p['Pad_H_mm']))
        if ref.startswith('U'):
            # QFP peripheral metal fingers. The center 10 mm body already exists.
            if w>l:w,l=1.325,.22
            else:w,l=.22,1.325
            typ='QFP_lead';h=.18
        else:typ='contact';h=.035
        ec(ref+'_p'+p['Pin'],x,z,w,l,h,typ)
    info['ecad']=dict(component_count=sum(bool(v['box'][2])for v in ecad.values()),
                      max_body_height_mm=max(maxh,2.2),board_mm=[54,38,1.5],available_mm=TOP-SPLIT-1.4,
                      rf_intrusions=ghosts,sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in (fn,fp)})
    assert not ghosts and maxh<=3.0
@functools.cache
def bbox(a):return a.bounding_box()

def common(a,b):
    if any(min(u,v)-max(k,l)<1e-6 for u,v,k,l in zip(
            bbox(a).max,bbox(b).max,bbox(a).min,bbox(b).min)):
        return 0.
    i=a.intersect(b)
    return sum(s.volume for s in i.solids()) if i else 0.

def service(solids):
    # Check worst battery and full travel of an external USB-C plug along +X.
    refs={s.label:s for s in solids}
    largest=slab(21.,28.,SEAT,SEAT+4.50,0,PACK_X,PACK_Z)
    plug=xplate(-60.,-29.,USB_Y,USB_Z,6.8,14.,1.35)
    shell=xplate(-29.,-22.50,USB_Y,USB_Z,2.4,8.25,1.19)
    shell-=xplate(-28.70,-22.3,USB_Y,USB_Z,1.00,6.95,.40)
    actual=plug+shell
    if '--check' not in sys.argv:export_step(actual,OUT/'USB_plug_gauge.step')
    check={}
    for candidate,omit,name in [(largest,('LP402025','pcm_wrap','NTC_interface'),'worst_pack'),
                                 (actual,(),'plug'),
                                 (xplate(-60.,-29.,USB_Y,USB_Z,6.8,14.,1.35),(),'backshell_sweep')]:
        hits={}
        for s in solids:
            if s.label in omit:continue
            val=common(candidate,s)
            if val>1e-5:hits[s.label]=val
        check[name]=hits
    rf=slab(9.,49.0,BASE,TOP,0,x0=26.5)
    check['antenna']={}
    for s in solids:
        if s.label in ('U9_BT40','main_PCB','cradle','lid') or groups[s.label].startswith('CH'):continue
        val=common(rf,s)
        if val>1e-5:check['antenna'][s.label]=val
    result=dict(hits_mm3=check,maximum_cell_mm=[28,21,4.5],socket_center=[-29.,USB_Y,USB_Z],
                USB_plug_body_mm=[14.,6.8],wall_window_mm=[14.8,7.50],
                plug_to_housing_mm=refs['cradle'].distance_to(actual),
                worst_cell_to_lead_mm=largest.distance_to(refs['tail']),
                nominal_cell_to_lead_mm=refs['LP402025'].distance_to(refs['tail']),
                thermistor_pad_at_max_mm=largest.distance_to(refs['NTC_103AT2']),
                charge_to_main_board_mm=refs['charger_PCB'].distance_to(refs['main_PCB']),
                USB_leads_to_base_mm=refs['anchor_3.68_19.6'].distance_to(refs['cradle']),
                lead_to_main_mm=refs['tail'].distance_to(refs['main_PCB']),
                USB_to_signal_bundle_mm=refs['USB4125'].distance_to(refs['fanout']))
    result['lead_to_antenna_projection_X_mm']=22.-bbox(refs['tail']).max.X
    result['max_pack_to_antenna_projection_X_mm']=22.-bbox(largest).max.X
    result['tail_to_plastic_mm']=refs['cradle'].distance_to(refs['tail'])
    result['charger_edge_to_stops_mm']=.15
    assert result['lead_to_antenna_projection_X_mm']>=2.0
    info['charging_fit']=result
    print('charging fit',result)
    assert not any(check.values())
    # Compare using a centered body for R1, including the molded cable saddle.
    old=OUT.parents[1]/'R1'/'mechanical'/'Housing_R1.step'
    if old.exists():
        r1=import_step(old)
        tests=[]
        for x,z,t,r in [(54,38,1.5,1.5),(26.02,19.75,3.8,.85),(28,21,4.5,.9),(30,23,6.5,1)]:
            for offset in (0,-2.5):
                sh=slab(x,z,36.8-t/2,36.8+t/2,r,z0=offset)
                tests.append(dict(size_xzt=[x,z,t],center=[0,36.8,offset],
                                  overlap_mm3=round(common(r1,sh),5),
                                  gap_mm=round(r1.distance_to(sh),5)))
        info['comparison_R1']=tests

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
        vs,fs=shape.tessellate(.06,.25)
        assert len(vs)<65536
        verts=np.rint(np.array([tuple(v)for v in vs])*100).astype('<i2')
        tris=np.array(fs,dtype='<u2')
        geometry[key]=dict(v=enc(verts),f=enc(tris),color=rgb)
    f=OUT/'scene.json'
    f.write_text(json.dumps(dict(meshes=geometry,parts=parts),separators=(',',':')),'utf8')
    print(f,len(parts),len(geometry))
def step_stl(solids):
    for sub in ('STEP','STL'):(OUT/sub).mkdir(exist_ok=True)
    pack=Compound(children=solids,label='Wrist_EMG_16_R3')
    export_step(pack,OUT/'Wrist-EMG-16_R3.step')
    case=[s for s in located() if groups[s.label] =='case']
    export_step(Compound(children=case,label='Housing_R3'),OUT/'Housing_R3.step')
    bottom=[s for s in located() if groups[s.label]=='charging']
    export_step(Compound(children=bottom,label='Charging_layer'),OUT/'Charging_layer.step')
    for key,(shape,_,plastic) in models.items():
        if key.startswith(('bundle_','contact_','QFP_lead_')):continue
        export_step(shape,OUT/'STEP'/(key+'.step'))
        if plastic:export_stl(shape,OUT/'STL'/(key+'.stl'),tolerance=.018,angular_tolerance=.13)
    for name in ('CH01','CH02'):
        items=[s for s in located() if groups[s.label]==name]
        export_step(Compound(children=items,label=name),OUT/'STEP'/(name+'.step'))
    reimport=import_step(OUT/'Wrist-EMG-16_R3.step')
    info['step_reimport_valid']=reimport.is_valid
    info['case_bbox_mm']=[tuple(import_step(OUT/'Housing_R3.step').bounding_box().min),tuple(import_step(OUT/'Housing_R3.step').bounding_box().max)]
    info['stl_units']='mm'
    info['stl_volumes_mm3']={k:round(s.volume,4)for k,(s,c,p)in models.items()if p}
    info['nominal_sizes_mm']={'base_Y':BASE,'split_Y':SPLIT,'top_Y':TOP,'pcb_underside_Y':BED,'cell_seat_Y':SEAT,'charger_F_Cu_Y':CHG_F,'lid_h':TOP-SPLIT,'boss_pitch':[BOSS_X*2,BOSS_Z*2],'lug_pitch':[LUG_X*2,CORD_Z*2]}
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
    battery()
    charger()
    electronics()
    solids=located()
    if '--check' not in sys.argv:scene()
    service(solids)
    ok=verify(solids)
    if not ok:raise ValueError('check collision report')
    if '--check' not in sys.argv:step_stl(solids)
if __name__=='__main__':main()
