"""KiCad 10 Python: save.py <placed board> <route list> <new board>. Run kicad-cli pcb drc --refill-zones --save-board afterwards."""
from pathlib import Path
import sys,json,pcbnew as k
src=Path(__file__).parent
b=k.LoadBoard(sys.argv[1])
assert len(b.GetTracks())==0
F={f.GetReference():f for f in b.GetFootprints()}
for ref,row in json.loads((src/'nc.json').read_text('utf8')).items():
 for pin,n in row.items():
  if not b.FindNet(n):b.Add(k.NETINFO_ITEM(b,n))
  F[ref].FindPadByNumber(str(pin)).SetNet(b.FindNet(n))
def mm(x):return round(float(x)*1e6)
def pt(x,y):return k.VECTOR2I(mm(x),mm(y))
for row in Path(sys.argv[2]).read_text('utf8').splitlines():
 a=row.split()
 if not a:continue
 net=b.FindNet(a[1]);assert net,a
 if a[0]=='V':
  obj=k.PCB_VIA(b);obj.SetPosition(pt(*a[2:]));obj.SetWidth(mm(.6));obj.SetDrill(mm(.3));obj.SetLayerPair(k.F_Cu,k.B_Cu)
 else:
  obj=k.PCB_TRACK(b);obj.SetLayer([k.F_Cu,k.In2_Cu,k.In3_Cu,k.B_Cu][int(a[2])]);obj.SetWidth(mm(a[3]))
  obj.SetStart(pt(*a[4:6]));obj.SetEnd(pt(*a[6:]))
 obj.SetNet(net);obj.SetLocked(True);b.Add(obj)
for l in [k.In1_Cu,k.In4_Cu,k.F_Cu,k.B_Cu]:
 z=k.ZONE(b);z.SetLayer(l);z.SetNet(b.FindNet("GND"));z.SetLocalClearance(mm(.2));z.SetMinThickness(mm(.15));z.SetPadConnection(k.ZONE_CONNECTION_FULL)
 z.Outline().NewOutline()
 for x,y in [(.41,1.5),(1.5,.41),(48.96,.41),(48.96,37.59),(1.5,37.59),(.41,36.5)]:z.Outline().Append(mm(x),mm(y))
 b.Add(z)
for l,name,X1,X2 in [(k.In2_Cu,'AVDD',13.05,31.25),(k.In3_Cu,'DVDD',22.35,48.85)]:
 z=k.ZONE(b);z.SetLayer(l);z.SetNet(b.FindNet(name));z.SetLocalClearance(mm(.22));z.SetMinThickness(mm(.23));z.SetPadConnection(k.ZONE_CONNECTION_FULL)
 z.Outline().NewOutline()
 for x,y in [(X1,1),(X2,1),(X2,25.9),(min(26,X2),25.9),(min(26,X2),34.9),(min(34,X2),34.9),(min(34,X2),37),(X1,37)] if name=='AVDD' else [(X1,1),(X2,1),(X2,37),(34,37),(34,26.5),(X1,26.5)]:
  z.Outline().Append(mm(x),mm(y))
 b.Add(z)
print('KiCad',k.GetBuildVersion(),len(b.GetTracks()),'objects')
k.SaveBoard(sys.argv[3],b)

