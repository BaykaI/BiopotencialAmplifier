"""Wrist EMG16 R3 — генератор исходной расстановки, KiCad 10. Углы в градусах, шаг в мм."""
from pathlib import Path
import csv,math,json,re,os,sys,collections
import pcbnew as k
source=Path(__file__).resolve().parent
root=source.parent
boarddir=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root
boarddir.mkdir(exist_ok=True,parents=True)
lib=Path(os.environ.get("KICAD10_FOOTPRINT_DIR","C:/Program Files/KiCad/10.0/share/kicad/footprints"))
custom=root/'Wrist.pretty'
out=boarddir/'Wrist_EMG16_R3.kicad_pcb'
if out.exists() and '(segment\n' in out.read_text('utf8'):raise ValueError('Refuse to replace a routed PCB')
def read(p):return json.loads(p.read_text('utf8'))
r7=read(source/'donor.json')
body=(source/'stack.kicad_template').read_text('utf8')
W,H,r=54,38,1.5
for x,y,a,c in [(r,0,W-r,0),(W,r,W,H-r),(W-r,H,r,H),(0,H-r,0,r)]:
 body+=f'(gr_line(start {x} {y})(end {a} {c})(stroke(width .05)(type default))(layer "Edge.Cuts"))\n'
for x,y,aa in [(r,r,180),(W-r,r,270),(W-r,H-r,0),(r,H-r,90)]:
 def pt(q):return f'{x+r*math.cos(math.radians(q)):.6f} {y+r*math.sin(math.radians(q)):.6f}'
 body+=f'(gr_arc(start {pt(aa)})(mid {pt(aa+45)})(end {pt(aa+90)})(stroke(width .05)(type default))(layer "Edge.Cuts"))\n'
body+='''(zone(net "")(layers "F&B.Cu" "In1.Cu" "In2.Cu" "In3.Cu" "In4.Cu")(name "BT40_RF_CLEAR")
(hatch edge 0.4)(connect_pads(clearance 0.2))(min_thickness 0.15)
(keepout(tracks not_allowed)(vias not_allowed)(pads not_allowed)(copperpour not_allowed)(footprints allowed))
(fill(thermal_gap .5)(thermal_bridge_width .5))(polygon(pts(xy 48.88 0)(xy 54 0)(xy 54 38)(xy 48.88 38))))
(zone(net "")(layer "F.Cu")(name "U8_ST_TN0018")
(hatch edge 0.4)(connect_pads(clearance 0.2))(min_thickness 0.15)
(keepout(tracks allowed)(vias not_allowed)(pads allowed)(copperpour not_allowed)(footprints allowed))
(fill(thermal_gap .5)(thermal_bridge_width .5))(polygon(pts(xy 42.77 4.48)(xy 45.83 4.48)(xy 45.83 7.02)(xy 42.77 7.02))))'''
out.write_text(body+'\n)\n','utf8')
b=k.LoadBoard(str(out));assert b.GetCopperLayerCount()==6
F={};data={};cache={}
mm=lambda x:round(1e6*x)
vec=lambda x,y:k.VECTOR2I(mm(x),mm(y))
G='GND';A='AVDD';V='DVDD';B='VBAT';T='BAT_SAFE';O='BOOST';I='VIN_A'
def net(n):
 if b.FindNet(n) is None:b.Add(k.NETINFO_ITEM(b,n))
 return b.FindNet(n)
def padlib(name,coords,sx,sy):
 t=f'(footprint "{name}" (version 20240108) (generator "pcbnew") (layer "F.Cu")(attr smd exclude_from_pos_files exclude_from_bom)\n'
 for label,txt,y,l in [('Reference','REF**',-2.6,'F.SilkS'),('Value',name,2.6,'F.Fab')]:
  t+=f'(property "{label}" "{txt}" (at 0 {y} 0)(layer "{l}")(effects(font(size 1 1)(thickness 0.15))))\n'
 for idx,(x,y) in enumerate(coords):
  t+=f'(pad "{idx+1}" smd roundrect (at {x:.5f} {y:.5f})(size {sx} {sy})(roundrect_rratio 0.16)(layers "F.Cu" "F.Mask"))\n'
  t+=f'(fp_rect(start {x-sx/2-.08:.5f} {y-sy/2-.08:.5f})(end {x+sx/2+.08:.5f} {y+sy/2+.08:.5f})(stroke(width 0.05)(type default))(fill none)(layer "F.CrtYd"))\n'
 (custom/(name+'.kicad_mod')).write_text(t+')\n','utf8')
 return 'Wrist:'+name
def add(ref,fp,val,x,y,ang,pins,mpn='',size=(1.,.5,.5),group=''):
 libname,nm=fp.split(':')
 if fp not in cache:cache[fp]=k.FootprintLoad(str(custom if libname=='Wrist'else lib/(libname+'.pretty')),nm)
 f=k.FOOTPRINT(cache[fp]) if cache[fp] else None
 if not f:raise RuntimeError(fp)
 b.Add(f);f.SetReference(ref);f.SetValue(val);f.SetFPID(k.LIB_ID(libname,nm));f.SetOrientationDegrees(ang);f.SetPosition(vec(x,y))
 f.Value().SetVisible(False);f.Reference().SetVisible(False)
 if type(pins)==list:pins={str(j+1):u for j,u in enumerate(pins)}
 q={}
 for p in f.Pads():
  sn=p.GetNumber()
  if not sn:continue
  n=pins.get(sn,'')
  if n:p.SetNet(net(n))
  if not ref.startswith('FID'):q[sn]=n
 assert not set(pins)-set(q),(ref,set(pins)-set(q))
 F[ref]=f
 if ang%180:size=(size[1],size[0],size[2])
 data[ref]=dict(pins=q,value=val,footprint=fp,x=x,y=y,angle=ang,mpn=mpn,box=list(size),group=group)
def R(n,x,y,a,u,v,val,s=4,mpn=''):
 nm={4:'0402_1005',6:'0603_1608',8:'0805_2012'}[s]
 size={4:(1,.5,.4),6:(1.6,.8,.55),8:(2,1.25,.65)}[s]
 rc={'4.99k':'4K99','4.7k':'4K7','49.9k':'49K9','24k':'24K','10k':'10K','33R':'33R','100k':'100K','120k':'120K','47R':'47R','392k':'392K','1R':'1R','1M':'1M','0R':'0R','220k':'220K','1k':'1K'}
 mpn=mpn or 'RC'+nm[:4]+('JR-'if val=='0R' else 'FR-')+'07'+rc[val]+'L'
 add('R'+str(n),'Resistor_SMD:R_'+nm+'Metric',val,x,y,a,[u,v],mpn,size,'R')
caps={('220p',4):'C0402C221F5GACTU',('1n',4):'C0402C102J5GACTU',('2.2n',4):'GRM1555C1H222JA01D',('100n',4):'CL05B104KO5NNNC',('1u',4):'CL05A105KP5NNNC',('1u',6):'CL10B105KO8NNNC',('4.7u',6):'CL10A475KO8NNNC',('10u',6):'CL10A106KP8NNNC',('10u',8):'CL21A106KAYNNNE',('22u',6):'CL10A226MQ8NRNC',('22u',8):'CL21A226MAYNNNE',('22u',12):'CL31A226KAHNNNE',('100u',12):'CL31A107MQHNNNE',('470p',4):'GRM1555C1H471JA01D',('10n',6):'GRM1885C1H103JA01D'}
def C(n,x,y,a,u,val='100n',s=4,v=G):
 nm={4:'0402_1005',6:'0603_1608',8:'0805_2012',12:'1206_3216'}[s]
 size={4:(1,.5,.55),6:(1.6,.8,.95),8:(2,1.25,1.45),12:(3.2,1.6,1.9)}[s]
 add('C'+str(n),'Capacitor_SMD:C_'+nm+'Metric',val,x,y,a,[u,v],caps[val,s],size,'C')
def ic(ref,lib,x,y,ang,pins=None,val='',sz=(3,3,1.2),mpn=None):
 d=r7[ref];val=val or d['value']
 add(ref,lib+':'+d['footprint'],val,x,y,ang,pins or d['pins'],mpn or val,sz,'IC')
def tp(n,x,y,u):
 add('TP'+str(n),'TestPoint:TestPoint_Pad_D1.0mm',u,x,y,0,[u],'',(0,0,0),'Probe')
def fb(n,x,y,a,u,v):
 add('FB'+str(n),'Inductor_SMD:L_0805_2012Metric','220R@100MHz',x,y,a,[u,v],'BLM21PG221SN1D',(2,1.25,1.1),'Ferrite')
def esd(n,x,y,nets):
 add('D'+str(n),'Package_SON:'+r7['D101']['footprint'],'TPD4E05U06',x,y,0,nets,'TPD4E05U06DQAR',(1,2.5,.55),'ESD')
jp=padlib('Wire_16x1_07',[(0,1.07*(j-7.5))for j in range(16)],1.65,.72)
for g,y in [(1,9.5),(2,28.5)]:
 n=g*100;pr='A'+str(g)+'_';u='U'+str(g)
 p=dict(r7[u]['pins']);p.update({'17':'','18':'','37':'CLK'+str(g),'39':'CS'+str(g),'40':'SCK','47':'DRDY'+str(g)})
 ic(u,'Package_QFP',19.8,y,0,p,sz=(10,10,1.6))
 wires=[]
 for j in range(8):
  ch=8-j;mid=y+2.14*(j-3.5);z=n+4*(ch-1)
  for off,sgn in [(-1,'N'),(1,'P')]:
   k1=z+(1 if off==1 else 2);v=p[str(2*j+1+(off==1))];a=pr+'J'+str(ch)+sgn;wires.append(a)
   R(k1,6.20,mid+off*.535,0,a,v,'4.99k')
   C(k1,8.52,mid+off*.535,0,v,'220p')
  C(z+3,10.58,mid,90,p[str(2*j+2)],'2.2n',v=p[str(2*j+1)])
 add('J'+str(g),jp,'CH01-08'if g==1 else 'CH09-16',1.50,y,0,wires,'',(0,0,0),'Wire')
 for j in range(4):
  s=wires[4*j:4*j+4];h=s[:2]+[G]+s[2:]
  esd(n+4-j,3.98,y+(j-1.5)*4.28,h+h[::-1])
 C(n+41,14.89,y+7.82,-90,A)
 C(n+42,16.06,y+7.82,-90,A,'1u')
 C(n+43,22.12,y-7.82,90,A,'1u')
 C(n+44,18.79,y-7.82,90,A,'1u')
 C(n+45,12.81,y+8.19,180,A,'10u',6)
 C(n+46,16.55,y-7.82,90,A,'1u')
 C(n+47,17.65,y-7.82,90,A)
 C(n+48,26.75,y-7.82,90,V)
 C(n+49,24.32,y-7.82,90,V,'1u')
 C(n+57,25.85,y-5.31,90,V,'1u')
 C(n+58,25.54,y-7.82,90,V,'10u',6)
 C(n+50,19.47,y+8.02,0,pr+'VREFP','22u',8)
 C(n+51,17.19,y+7.82,-90,pr+'VREFP')
 C(n+52,24.61,y+8.07,0,pr+'VCAP1','100u',12)
 C(n+53,28.12,(y+5.25 if g==1 else y+7.82),0,pr+'VCAP2','1u')
 C(n+54,19.92,y-7.82,90,pr+'VCAP3','1u')
 C(n+55,21.10,y-7.82,90,pr+'VCAP3')
 C(n+56,21.76,y+7.82,-90,pr+'VCAP4','1u')
 for j in range(4):R(n+66+j,(27.47+j*1.1 if g==1 else 31.82-j*1.1),7.49 if g==1 else 23.97,90,pr+'GPIO'+str(j+1),G,'10k')
 R(n+70,23.22,y-7.82,90,pr+'CLKSEL',G,'10k')
 R(n+81,(31.82 if g==1 else 27.47),7.49 if g==1 else 23.97,90,p['47'],'DRDY'+str(g)+'_M','33R')
# BIAS: only U1 has a closed bias loop
C(180,14.56,1.77,0,'A1_BIASOUT','10n',6,'BIASINV')
R(180,12.06,.91,0,'A1_BIASOUT','BIASINV','392k')
R(163,6.12,19,180,'A1_BIASOUT','BIAS_PAD','100k')
add('J3',padlib('Wire_BIAS',[(0,0)],1.65,.75),'BIAS',1.50,19.0,0,['BIAS_PAD'],'',(0,0,0),'Wire')
# Logic, external clock, SPI
add('Y1','Oscillator:Oscillator_SMD_SiT_PQFN-4Pin_2.5x2.0mm','2.048MHz',30.95,19,180,['CLK_EN',G,'OSC',V],'SiT8008BI-11-28E-2.048000 OE (подтвердить)',(2.5,2,.85),'XO')
C(601,32.36,21.23,0,V)
R(185,28.16,18.31,180,'OSC','CLK1','33R')
R(182,28.16,19.57,180,'OSC','CLK2','33R')
R(625,33.44,18.23,-90,'CLK_EN',G,'10k')
R(183,28.16,17.08,180,'CLK1',G,'10k')
R(186,28.16,20.80,180,'CLK2',G,'10k')
for no,y,nam in [(601,15.83,'SCK'),(602,24.32,'MOSI'),(604,14.63,'CS1'),(605,25.52,'CS2')]:
 R(no,36.03,y,180,nam+'_M',nam,'33R')
for no,y,nam,other in [(609,11.68,'CS1','PWDN_N'),(610,26.76,'CS2','PWDN_N'),(613,14.08,'START',G),(614,15.28,'RESET_N',G),(615,16.48,'PWDN_N',G),(616,17.68,'SCK',G),(617,18.88,'MOSI',G),(618,20.08,'MISO',G)]:
 R(no,31.0 if y<17 else 35.30 if no==610 else 36.03,y,0,nam,other,'4.7k' if no==615 else '10k')
bt=read(root/'BT40.json')
pins={p:(v+'_M' if v in ['CS1','CS2','MOSI','SCK','DRDY1','DRDY2']else v) for p,v in bt['net'].items()}
add('U9',bt['footprint'],'BT40',46,19,0,pins,'Fanstel BT40',(16,14,2),'BLE')
C(602,39.27,27.87,180,V)
C(603,39.27,29.24,180,V,'4.7u',6)
# IMU
add('U8','Wrist:LSM6DSO_14','LSM6DSOTR',44.3,5.75,0,[G,G,G,'IMU_INT',V,G,G,V,'','','',V,'SCL','SDA'],'LSM6DSOTR',(3,2.5,.95),'IC')
C(604,42.80,8.05,180,V)
C(605,46.94,6.42,-90,V)
R(619,46.92,3.8,90,'SDA',V,'4.7k')
R(620,45.46,2.78,90,'SCL',V,'4.7k')
# ADC monitoring
R(508,36.47,6.78,0,A,'AVDD_MON','120k')
R(509,38.68,6.78,0,'AVDD_MON',G,'4.7k')
C(514,38.68,8.06,0,'AVDD_MON','1n')
R(510,40.90,6.78,0,T,'VBAT_ADC','120k')
R(511,40.90,8.04,0,'VBAT_ADC',G,'4.7k')
C(515,40.90,9.22,0,'VBAT_ADC','1n')
# SWD pads, bottom edge
add('J5',padlib('SWD_Pogo_5x1_5',[(1.5*x,0)for x in range(-2,3)],1.05,1.45),'SWD',45.0,36.15,0,[V,'SWCLK','SWDIO','MCU_RESET_N',G],'',(0,0,0),'Wire')
add('J4',padlib('Wire_BAT_2x3',[(0,0),(3,0)],1.70,2.05),'BAT',36.9,36.20,0,[B,G],'',(0,0,0),'Wire')
add('D105','Diode_SMD:D_SOD-882','PESD5V0S1UL',3.65,19.0,0,['BIAS_PAD',G],'PESD5V0S1UL,315',(1,.6,.5),'ESD')
# Analog LDO
ic('U6','Package_SO',31.95,4.12,180,[I,I,I,'',G,I,'SET_A',G,A,A,G],'LT3042EMSE',mpn='LT3042EMSE#PBF')
C(507,36.30,3.83,-90,I,'10u',8)
C(508,30.51,1.45,180,'SET_A','4.7u',6)
R(504,33.66,1.45,180,'SET_A',G,'49.9k',6,'RT0603BRD0749K9L')
C(509,27.58,4.39,90,A,'22u',8)
C(510,28.28,1.58,90,A)
R(503,36.86,1.28,180,O,I,'1R',6)
# Low-voltage regulator fed from protected battery path
ic('U7','Package_TO_SOT_SMD',44.65,31.29,180,[T,G,T,'',V],'TPS7A2028PDBVR',sz=(3,1.8,1.45))
C(511,47.71,31.51,-90,T,'1u')
C(512,41.86,31.65,-90,V,'1u')
C(513,44.1,34,0,V,'10u',6)
add('Q1','Package_TO_SOT_SMD:SOT-23','AO3401A',38.70,32.83,0,[G,T,B],'AO3401A',(2.95,1.7,1.45),'Power')
C(501,33.73,35.89,0,T,'22u',8)
# Boost converter
ic('U5','Package_TO_SOT_SMD',31.10,31.0,0,['SW_BST',G,'FB_BST','BAT_BST','BAT_BST'],'TPS61041DBVR',sz=(3,1.8,1.45))
add('L1','Wrist:L_TDK_VLS3015ET','10uH',31.09,27.23,180,['BAT_BST','SW_BST'],'VLS3015ET-100M',(3,3,1.5),'Power')
add('D1','Diode_SMD:D_SOD-123','B5819W',27.76,29.67,90,[O,'SW_BST'],'B5819W-TP',(3.7,1.8,1.35),'Diode')
C(503,34.31,30.77,-90,'BAT_BST','22u',8)
C(505,27.99,34.11,-90,O,'10u',8)
C(504,30.23,34.15,0,O,'470p',4,'FB_BST')
R(501,30.34,35.33,0,O,'FB_BST','100k')
R(502,30.34,36.51,180,'FB_BST',G,'24k')
fb(1,34.49,33.60,180,T,'BAT_BST')
C(506,38.52,3.96,-90,O,'10u',8)
# Programming/test points
for idx,(x,y,u)in enumerate([(44.4,28.08,V),(35.62,12.26,A),(35.46,9.87,G),(32.97,13.07,'DRDY1'),(33.91,23.96,'DRDY2'),(29.36,12.88,'CLK1'),(30.12,21.66,'CLK2'),(36.19,28.31,T),(40.28,1.4,O),(33.13,15.38,G)]):
 tp(301+idx,x,y,u)
for i,(x,y)in enumerate([(13.86,19.71),(47.57,1.60),(47.43,28.70)]):
 add('FID'+str(i+1),'Fiducial:Fiducial_1mm_Mask2mm','FID',x,y,0,{},'',(0,0,0),'Fiducial')
def lab(t,x,y,a=0,back=False):
 z=k.PCB_TEXT(b);z.SetLayer(k.B_SilkS if back else k.F_SilkS);z.SetMirrored(back)
 z.SetText(t);z.SetPosition(vec(x,y));z.SetTextSize(vec(1,1));z.SetTextThickness(mm(.15));z.SetTextAngleDegrees(a);b.Add(z)
for t,x,y in [('WRIST  /  EMG-16   R3',18,3),('-   +',38.4,36.0),('SWD',45,33.9),('ADC 1  /  08N ... 01P',14.5,9.5),('BIAS',4.5,19),('ADC 2  /  16N ... 09P',14.5,28.5),('BAT 1S   3V7',38.0,6.3),('G R D C V',46.50,36.5)]:
 lab(t,x,y,0,True)
lab('RF',51.6,32,90,True)
lab('RF',51.6,6,90)
# Front panel drawing of all visible SMD bodies is generated from circuit.json.
for f in F.values():f.SetLocked(True)
k.SaveBoard(str(out),b)
import uuid,itertools
counter=itertools.count()
out.write_text(re.sub(r'\(uuid "[a-fA-F0-9-]+"\)',lambda m:'(uuid "'+str(uuid.uuid5(uuid.NAMESPACE_URL,'local-wrist-r3/item/'+str(next(counter))))+'")',out.read_text('utf8')),'utf8')
(source/'circuit.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
q=[]
for ref,f in F.items():
 for p in f.Pads():
  if p.GetNumber():
   q.append([ref,p.GetNumber(),p.GetNetname(),p.GetPosition().x/1e6,p.GetPosition().y/1e6,p.GetSize().x/1e6,p.GetSize().y/1e6,int(f.GetOrientationDegrees())])
with (boarddir/'pins.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f,delimiter=';');w.writerow(['Ref','Pin','Net','X_mm','Y_mm','Pad_W_mm','Pad_H_mm','Rotation_deg']);w.writerows(q)
with (boarddir/'BOM.csv').open('w',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f,delimiter=';');w.writerow(['Позиции','Количество','Номинал','Артикул или требование','Корпус'])
 groups=collections.defaultdict(list)
 for ref,d in data.items():
  if d['mpn']:groups[(d['value'],d['mpn'],d['footprint'])].append(ref)
 for (val,mpn,fp),refs in groups.items():w.writerow([', '.join(refs),len(refs),val,mpn,fp])
print(len(F),'footprints',len(q),'pads',len(set(i[2]for i in q)-{''}),'nets')


