"""Route a fresh R3 placement onto a new copy. KiCad 10 Python."""
from pathlib import Path
import math,csv,sys
import pcbnew as k
source=Path(sys.argv[1]).resolve()
dest=Path(sys.argv[2]).resolve()
assert source!=dest and not dest.exists()
b=k.LoadBoard(str(source))
assert len(list(b.GetTracks()))==0 and len(list(b.Zones()))==0
rows=[]
def p(x,y):return k.VECTOR2I(k.FromMM(x),k.FromMM(y))
def signal(name):return b.FindNet(name)
def wire(n,w,*pts,back=False):
 for a,c in zip(pts,pts[1:]):
  dx,dy=abs(a[0]-c[0]),abs(a[1]-c[1])
  assert dx+dy>0 and (min(dx,dy)<1e-6 or abs(dx-dy)<1e-6),(n,a,c)
  t=k.PCB_TRACK(b)
  t.SetLayer(k.B_Cu if back else k.F_Cu);t.SetStart(p(*a));t.SetEnd(p(*c));t.SetWidth(k.FromMM(w));t.SetNet(signal(n));t.SetLocked(True);b.Add(t)
  rows.append([n,'B.Cu' if back else 'F.Cu',w,*a,*c])
def gnd(w,*pts):
 wire('GND',w,*pts)
 v=k.PCB_VIA(b);v.SetPosition(p(*pts[-1]));v.SetLayerPair(k.F_Cu,k.B_Cu)
 v.SetWidth(k.FromMM(.60));v.SetDrill(k.FromMM(.30));v.SetNet(signal('GND'));v.SetLocked(True);b.Add(v)
# J1. Connect the two power terminals on the shell side of CC1, CC2.
wire('VBUS',.50,(6.48,19.52),(6.48,20.72),(6.98,21.22),(9.02,21.22),(9.52,20.72),(9.52,19.52))
wire('VBUS',.45,(9.52,19.52),(9.52,18.86),(10.16,18.22),(11.55,18.22),(12.68,17.09))
wire('VBUS',.25,(6.48,19.52),(6.48,18.86),(5.82,18.20),(3.375,18.20),(2.3,17.125))
for idx,s in [(1,-1),(2,1)]:
 name='CC'+str(idx)
 wire(name,.25,(8+s*.50,19.52),(8+s*.50,17.95),(8+s*.95,17.50),(8+s*.95,17.20))
 wire(name,.25,(8+s*.95,17.20),(8+s*1.15,17.0),(8+s*1.50,17.0),(8+s*1.625,17.125),(8+s*2.95,17.125))
 wire('GND',.50,(8+s*2.75,19.52),(8+s*3.35,19.52),(8+s*3.43,19.60),(8+s*4.32,19.60))
 gnd(.35,(8+s*.95,15.60),(8+s*.95,14.60))
 gnd(.35,(8+s*2.95,15.475),(8+s*2.23,15.475),(8+s*1.98,15.225))
# F1, D3 and the input reservoir.
wire('VIN',.50,(12.68,15.5125),(12.68,11.98),(15.22,11.98),(15.35,11.85))
wire('VIN',.25,(12.68,11.98),(12.68,11.12),(11.51,9.95))
wire('VIN',.30,(15.35,11.85),(15.35,12.25),(16.45,13.35))
wire('VIN',.25,(16.45,13.35),(17.05,13.35))
gnd(.5,(9.78,11.98),(8.62,11.98))
gnd(.5,(15.35,9.95),(15.35,8.75))
gnd(.5,(20.65,9.95),(19.43,9.95))
# Thermal pad, charging parameters and NTC. No hole in a paste opening.
gnd(.50,(18,14.10),(18,12.57))
gnd(.50,(18,14.10),(18,15.63))
wire('GND',.25,(17.05,14.85),(17.65,14.85),(18,14.50))
wire('ISET',.23,(17.05,13.85),(16.075,13.85),(15.725,14.20),(15.725,16.0))
gnd(.30,(14.075,14.2),(14.075,15.125))
wire('GND',.3,(14.075,15.125),(14.075,16.05))
wire('TS',.23,(17.05,14.35),(16.69,14.35),(16.45,14.59),(16.45,16.89),(15.95,17.39))
wire('TS_R',.23,(15.95,18.41),(17.6225,18.41),(17.7625,18.55))
gnd(.25,(19.638,17.60),(19.638,16.60))
wire('VSET',.23,(18.95,13.85),(21.025,13.85))
gnd(.30,(22.675,13.85),(22.675,12.90))
# Keep the charging and load currents on F.Cu. U1 OUT = BAT+ supplies both status LEDs.
wire('BAT+',.25,(18.95,13.35),(19.55,13.35))
wire('BAT+',.30,(19.55,13.35),(20.65,12.25),(20.65,11.85))
wire('BAT+',.36,(20.65,11.85),(21.80,10.70),(21.80,8.6125),(23.0625,7.35))
wire('BAT+',.45,(23.0625,7.35),(24.8,7.35),(25.65,8.20),(25.65,18.15),(27,19.50))
wire('BAT+',.30,(21.,8.525),(21.80,8.525))
wire('BAT+',.30,(25.65,16.70),(26.525,16.70))
wire('BAT+',.30,(25.65,10.6),(26.55,10.6),(27.15,11.2),(30.1375,11.2),(31.5375,12.60),(33.85,12.60))
wire('BAT+',.40,(27,19.5),(27,21.50),(26.775,21.725))
wire('BAT+',.30,(26.775,21.725),(25.5,21.725))
wire('PG',.22,(18.95,14.35),(19.65,14.35),(20.2,14.90),(21.35,14.90),(22.10,15.65),(22.10,23.0875),(23.5,24.4875))
wire('STAT',.22,(18.95,14.85),(19.40,14.85),(20.10,15.55),(20.10,16.05),(21.40,17.35),(21.40,24.53),(22.27,25.40),(28.0875,25.40),(29.0,24.4875))
wire('LED_PG',.25,(23.5,22.6125),(24.2625,23.375),(25.5,23.375))
wire('LED_CHG',.25,(29,22.6125),(28.2375,23.375),(27.12,23.375))
# UVLO comparator and battery switch.
wire('SENSE',.23,(27.15,14.375),(27.275,14.5),(29.2625,14.5))
wire('SENSE',.23,(29.2625,14.5),(29.2625,16.70))
wire('SENSE',.23,(28.175,16.7),(29.825,16.7))
wire('REF',.23,(31.5375,13.55),(31.5375,14.50))
gnd(.25,(29.2625,13.55),(30.30,13.55))
gnd(.25,(33.85,13.58),(34.85,13.58))
gnd(.25,(31.475,16.7),(32.50,16.70))
wire('UV_OK',.25,(27.15,12.725),(27.275,12.60),(29.2625,12.60))
wire('ENABLE',.25,(15.9375,5.0),(16.775,5.0),(17.65,4.125),(17.65,3.8625),(18.4625,3.05))
wire('ENABLE',.25,(16.775,5.0),(16.775,7.5))
gnd(.30,(14.063,5.95),(14.063,6.95))
gnd(.30,(18.463,4.95),(18.463,5.95))
wire('GATE',.25,(20.3375,4.0),(21,4.6625),(21,6.875))
wire('GATE',.25,(21,5.45),(23.0625,5.45),(27.0625,5.45))
wire('GATE',.25,(27.0625,5.45),(28.5125,4.0),(31.40,4.0),(32.25,4.85),(32.25,6.95),(33.00,7.7),(33.,8.675),(33.85,9.525),(33.85,10.0125),(34.3875,10.55))
gnd(.25,(34.39,8.65),(34.39,7.63))
wire('MID',.45,(24.9375,6.4),(28.9375,6.4))
wire('OUT',.45,(27.0625,7.35),(29.575,7.35),(31,5.925),(31,5.50))
wire('OUT',.25,(28.775,7.35),(28.775,9.35))
wire('BLEED',.25,(30.425,9.35),(30.675,9.6),(32.5125,9.6))
# USB presence ahead of F1, with ESD clamp behind R7.
wire('USB_OFF',.25,(2.30,15.475),(2.30,13.83),(1.975,13.83),(1.15,13.005),(1.15,4.50),(2.35,3.30),(2.72,3.30),(3.82,2.20),(9.875,2.2),(11.70,4.025),(14.0625,4.025))
gnd(.30,(2.30,12.43),(3.30,12.43))
gnd(.30,(11.70,2.375),(12.70,2.375))
# Temperature window, input RC and delayed TS enable.
wire('T_OK',.25,(6.2125,6.445),(7.025,6.445),(7.675,7.095),(8.4875,7.095))
wire('T_OK',.25,(6.2125,6.445),(6.2125,4.9325),(5.63,4.35))
wire('T_OK',.25,(5.63,4.35),(6.64,4.35),(7.39,3.6))
gnd(.25,(4.67,4.35),(3.77,4.35))
gnd(.25,(8.92,5.02),(8.0,5.02))
wire('VTHERM',.23,(9.88,5.02),(9.88,5.72),(9.155,6.445),(8.4875,6.445))
wire('VTHERM',.23,(9.88,5.02),(9.88,4.15),(9.33,3.60),(8.41,3.60))
wire('VTHERM',.23,(9.88,5.02),(10.90,6.04),(10.9,6.69))
wire('VTHERM',.23,(10.9,6.69),(11.63,6.69),(12.14,7.2),(12.14,8.30),(10.49,9.95))
wire('VTHERM',.23,(8.41,3.60),(8.41,3.25),(7.96,2.80),(4.30,2.80),(3.11,3.99),(3.11,6.20),(3.65,6.74))
wire('NTC',.23,(6.2125,7.095),(6.95,7.095),(7.35,7.495),(7.35,7.995),(7.75,8.395),(8.4875,8.395))
wire('NTC',.23,(8.4875,8.395),(10.9,8.395),(10.9,7.71))
wire('COLD',.23,(3.65,7.76),(6.2125,7.76))
wire('COLD',.23,(3.65,7.76),(3.65,8.81),(5.39,10.55))
wire('HOT',.23,(6.41,10.55),(7.44,10.55))
wire('HOT',.23,(8.4875,7.745),(9.85,7.745))
gnd(.25,(8.46,10.55),(9.33,10.55))
gnd(.25,(6.213,8.395),(6.213,9.30))
def jump(n,w,*pts,last=True):
 for q in ([pts[0],pts[-1]] if last else [pts[0]]):
  v=k.PCB_VIA(b);v.SetPosition(p(*q));v.SetLayerPair(k.F_Cu,k.B_Cu)
  v.SetWidth(k.FromMM(.60));v.SetDrill(k.FromMM(.30));v.SetNet(signal(n));v.SetLocked(True);b.Add(v)
 wire(n,w,*pts,back=True)
# Short jump beneath the battery arm.
wire('UV_OK',.25,(18.425,7.5),(19.525,8.60))
jump('UV_OK',.25,(19.525,8.60),(22.55,11.625),(25.85,11.625),(26.40,12.175))
wire('UV_OK',.25,(26.40,12.175),(26.95,12.725),(27.15,12.725))
# Temperature pads meet the NTC on opposite sides, hot jumper stays parallel.
jump('HOT',.23,(9.85,7.745),(9.85,8.15),(8.63,9.37),(7.44,9.37))
wire('HOT',.23,(7.44,9.37),(7.44,10.55))
wire('T_OK',.25,(6.2125,5.72),(7.15,5.72))
jump('T_OK',.25,(7.15,5.72),(9.375,5.72),(11.74,8.085),(11.74,14.55),(14.68,17.49))
wire('T_OK',.25,(14.68,17.49),(14.68,18.55),(15.63,19.5),(19.6375,19.5))
wire('NTC',.23,(10.9,8.395),(11.0,8.395))
jump('NTC',.23,(11.0,8.395),(11.0,9.75),(10.90,9.85),(10.90,15.05),(16,20.15),(16,21.5),last=False)


# Ground reliefs on wire and shell pads, direct SMD-and-via connections.
stitches=[(13.6,18.9),(4.2,5.6),(9.9,9.1),(24.65,12.65),
  (1.3,24.7),(27.9,1.3),(26.3,24.5),(34.7,24.7),(18.5,24.7),(21.9,1.3),
  (1.1,18.8),(24.1,19.6),(32.8,3.7),(30.9,21.7),(17.2,1.3),(27.6,8.5),(13.7,23.9),
  (17.9,9.3),(4.2,11.5)]
for pt in stitches:gnd(.25,pt)
for layer in (k.F_Cu,k.B_Cu):
 z=k.ZONE(b);z.SetLayer(layer);z.SetNet(signal('GND'));z.SetZoneName('GND')
 z.SetLocalClearance(k.FromMM(.25));z.SetMinThickness(k.FromMM(.25))
 z.SetPadConnection(k.ZONE_CONNECTION_THT_THERMAL)
 z.SetThermalReliefGap(k.FromMM(.30));z.SetThermalReliefSpokeWidth(k.FromMM(.40))
 ol=z.Outline();ol.NewOutline()
 for x,y in [(0,0),(36,0),(36,26),(0,26)]:ol.Append(k.FromMM(x),k.FromMM(y))
 b.Add(z)
k.ZONE_FILLER(b).Fill(b.Zones())
k.SaveBoard(str(dest),b)
with (dest.parent/'02_Assembly'/'copper.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f,delimiter=';',lineterminator='\n');w.writerows([['Net','Layer','Width_mm','X1','Y1','X2','Y2']]+rows)
print('F/B segments:',len(rows),'all vias:',len(list(b.GetTracks()))-len(rows))
