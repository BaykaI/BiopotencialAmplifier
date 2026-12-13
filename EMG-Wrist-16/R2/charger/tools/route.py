"""Route a fresh R2 placement onto a new copy. KiCad 10 Python."""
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
def wire(n,w,*pts):
 for a,c in zip(pts,pts[1:]):
  dx,dy=abs(a[0]-c[0]),abs(a[1]-c[1])
  assert dx+dy>0 and (min(dx,dy)<1e-6 or abs(dx-dy)<1e-6),(n,a,c)
  t=k.PCB_TRACK(b)
  t.SetLayer(k.F_Cu);t.SetStart(p(*a));t.SetEnd(p(*c));t.SetWidth(k.FromMM(w));t.SetNet(signal(n));t.SetLocked(True);b.Add(t)
  rows.append([n,'F.Cu',w,*a,*c])
def gnd(w,*pts):
 wire('GND',w,*pts)
 v=k.PCB_VIA(b);v.SetPosition(p(*pts[-1]));v.SetLayerPair(k.F_Cu,k.B_Cu)
 v.SetWidth(k.FromMM(.60));v.SetDrill(k.FromMM(.30));v.SetNet(signal('GND'));v.SetLocked(True);b.Add(v)
# J1. Connect the two power terminals on the shell side of CC1, CC2.
wire('VBUS',.50,(6.48,19.52),(6.48,20.72),(6.98,21.22),(9.02,21.22),(9.52,20.72),(9.52,19.52))
wire('VBUS',.45,(9.52,19.52),(9.52,18.86),(10.16,18.22),(11.55,18.22),(12.17,17.60),(12.17,14.8575),(10.95,13.6375))
for idx,s in [(1,-1),(2,1)]:
 name='CC'+str(idx)
 wire(name,.25,(8+s*.50,19.52),(8+s*.50,17.95),(8+s*.95,17.50),(8+s*.95,17.20))
 wire(name,.25,(8+s*.95,17.20),(8+s*1.15,17.0),(8+s*1.50,17.0),(8+s*1.625,17.125),(8+s*2.95,17.125))
 wire('GND',.50,(8+s*2.75,19.52),(8+s*3.35,19.52),(8+s*3.43,19.60),(8+s*4.32,19.60))
 gnd(.35,(8+s*.95,15.60),(8+s*.95,14.60))
 gnd(.35,(8+s*2.95,15.475),(8+s*2.23,15.475),(8+s*1.98,15.225))
# F1, D3 and the input reservoir.
wire('VIN',.50,(9.65,9.30),(9.65,10.70),(10.80,11.85))
wire('VIN',.50,(10.80,11.85),(15.15,11.85))
wire('VIN',.30,(15.15,11.85),(15.35,12.05),(15.35,12.25),(16.45,13.35))
wire('VIN',.25,(16.45,13.35),(17.05,13.35))
gnd(.5,(6.85,9.30),(5.65,9.30))
gnd(.5,(15.35,9.95),(15.35,8.75))
gnd(.5,(20.65,9.95),(20.65,8.75))
# Thermal pad, charging parameters and NTC. No hole in a paste opening.
gnd(.50,(18,14.10),(18,12.57))
gnd(.50,(18,14.10),(18,15.63))
wire('GND',.25,(17.05,14.85),(17.65,14.85),(18,14.50))
wire('ISET',.23,(17.05,13.85),(15.20,13.85),(14.975,14.075))
wire('ISET',.23,(14.975,14.075),(14.975,15.95))
gnd(.30,(13.325,13.85),(13.325,14.90))
gnd(.30,(13.375,15.95),(13.375,17.0))
wire('TS',.23,(17.05,14.35),(16.57,14.35),(16,14.92),(16,21.50))
wire('VSET',.23,(18.95,13.85),(21.025,13.85))
gnd(.30,(22.675,13.85),(22.675,12.90))
# No signal vias or return-plane cuts. OUT supplies the low-current status LEDs.
wire('BAT+',.25,(18.95,13.35),(19.55,13.35))
wire('BAT+',.30,(19.55,13.35),(20.65,12.25),(20.65,11.85))
wire('BAT+',.36,(20.65,11.85),(21.80,10.70),(21.80,8.6125),(23.0625,7.35))
wire('BAT+',.45,(23.0625,7.35),(24.8,7.35),(26,8.55),(26,18.50),(27,19.5))
wire('BAT+',.40,(27,19.5),(27,21.50),(26.775,21.725))
wire('BAT+',.30,(26.775,21.725),(25.5,21.725))
wire('PG',.22,(18.95,14.35),(19.65,14.35),(20.2,14.90),(21.35,14.90),(22.10,15.65),(22.10,23.0875),(23.5,24.4875))
wire('STAT',.22,(18.95,14.85),(19.40,14.85),(20.10,15.55),(20.10,23.20),(22.30,25.40),(28.0875,25.40),(29.0,24.4875))
wire('LED_PG',.25,(23.5,22.6125),(24.2625,23.375),(25.5,23.375))
wire('LED_CHG',.25,(29,22.6125),(28.2375,23.375),(27.12,23.375))
# VBUS sense is before the fuse. Common gate for the pair and switched bleed.
wire('VBUS',.25,(10.95,13.6375),(5.9125,13.6375),(4.925,12.65))
wire('GATE',.25,(3.275,12.65),(2,11.375),(2,6.45),(3,5.45),(17.50,5.45))
wire('GATE',.25,(17.5,5.45),(23.0625,5.45),(27.0625,5.45))
wire('GATE',.25,(27.0625,5.45),(28.9125,3.60),(34.30,3.60),(35,4.30),(35,11.70),(34.25,12.45),(32.7375,12.45))
gnd(.25,(17.50,7.375),(17.5,8.45))
wire('MID',.45,(24.9375,6.4),(28.9375,6.4))
wire('OUT',.45,(27.0625,7.35),(29.575,7.35),(31,5.925),(31,5.50))
wire('OUT',.25,(29.575,7.35),(29.575,8.35))
wire('BLEED',.25,(31.225,8.35),(31.225,10.25),(30.8625,10.6125),(30.8625,11.5))
gnd(.30,(32.7375,10.55),(33.95,10.55))
# Continuous B.Cu, thermal relief for through-hole soldering.
z=k.ZONE(b);z.SetLayer(k.B_Cu);z.SetNet(signal('GND'));z.SetZoneName('GND')
z.SetLocalClearance(k.FromMM(.25));z.SetMinThickness(k.FromMM(.25))
z.SetPadConnection(k.ZONE_CONNECTION_THERMAL)
z.SetThermalReliefGap(k.FromMM(.30));z.SetThermalReliefSpokeWidth(k.FromMM(.40))
ol=z.Outline();ol.NewOutline()
for x,y in [(0,0),(36,0),(36,26),(0,26)]:ol.Append(k.FromMM(x),k.FromMM(y))
b.Add(z)
k.SaveBoard(str(dest),b)
with (dest.parent/'02_Assembly'/'copper.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f,delimiter=';',lineterminator='\n');w.writerows([['Net','Layer','Width_mm','X1','Y1','X2','Y2']]+rows)
print('Signals on F.Cu, segments:',len(rows),'ground vias:',len(list(b.GetTracks()))-len(rows))
