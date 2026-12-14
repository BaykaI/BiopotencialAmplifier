"""Wrist-EMG-16 R3. Regenerate into a NEW destination using KiCad 10 Python."""
from pathlib import Path
import os,sys,math,json,csv
import pcbnew as k
root=Path(sys.argv[1]).resolve()
if root.exists():raise SystemExit("Use a new empty destination")
skill=Path.home()/'.codex/skills/pcb-routing-split'
stock=Path(os.getenv('KICAD10_FOOTPRINT_DIR', r'C:\Program Files\KiCad\10.0\share\kicad\footprints'))
mm=k.FromMM
def p(x,y):return k.VECTOR2I(mm(round(x,6)),mm(round(y,6)))
def pair(q):return [round(q.x/1e6,5),round(q.y/1e6,5)]
def write(path,s):path.write_text(s.strip()+'\n','utf-8')
def matrix(name,rows):
 with (d/'02_Assembly'/name).open('w',encoding='utf-8-sig',newline='') as f:
  csv.writer(f,delimiter=';',lineterminator='\n').writerows(rows)
def make(kind,pn,w,h,t):
 global b,d,lib,board,nets,refs,phase,lines
 d=root;d.mkdir(parents=True)
 for q in ['01_Gerber','02_Assembly','03_Reference','04_Verification']:(d/q).mkdir()
 lib=d/'WE16_CHG.pretty';lib.mkdir()
 board=d/(pn+'.kicad_pcb')
 nets={};refs={};phase={};lines=[]
 templates=(skill/'templates/rezonit_base_35um.kicad_dru').read_text('utf8')
 write(board.with_suffix('.kicad_dru'),templates)
 write(d/'fp-lib-table','(fp_lib_table (version 7) (lib (name "WE16_CHG") (type "KiCad") (uri "\u0024{KIPRJMOD}/WE16_CHG.pretty") (options "") (descr "Wrist-EMG-16")))') 
 settings={'board':{'design_settings':{'rules':{'min_clearance':.2,'min_track_width':.20,'min_via_diameter':.6,'min_through_hole_diameter':.3,'min_via_annular_width':.15,'min_copper_edge_clearance':.4,'min_hole_clearance':.25,'min_hole_to_hole':.25,'min_silk_clearance':.15,'min_text_height':1.0,'min_text_thickness':.15,'solder_mask_clearance':.025,'solder_mask_min_width':.1},'drc_exclusions':[],'rule_severities':{'missing_courtyard':'warning','track_not_centered_on_via':'warning','tuning_profile_track_geometries':'warning','footprint_filters_mismatch':'warning','footprint_type_mismatch':'warning','solder_mask_bridge':'error','unconnected_items':'error','clearance':'error','copper_edge_clearance':'error','lib_footprint_issues':'warning','lib_footprint_mismatch':'warning'}}},'meta':{'filename':pn+'.kicad_pro','version':1},'net_settings':{'classes':[{'name':'Default','clearance':.2,'track_width':.25,'via_diameter':.6,'via_drill':.3}],'meta':{'version':4}}}
 write(board.with_suffix('.kicad_pro'),json.dumps(settings,indent=2,ensure_ascii=False))
 body=f'''(kicad_pcb (version 20260206)(generator "pcbnew")(generator_version "10.0")
 (general (thickness {t}))(paper "A4")(title_block (title "Wrist EMG 16 / {kind} / {pn}") (date "2026-12-13") (rev "R3"))
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen")
 (13 "F.Paste" user) (9 "B.Paste" user) (17 "Dwgs.User" user "User.Drawings") (1 "F.Mask" user) (3 "B.Mask" user) (25 "Edge.Cuts" user) (31 "F.CrtYd" user "F.Courtyard") (29 "B.CrtYd" user "B.Courtyard") (35 "F.Fab" user) (33 "B.Fab" user))
 (setup (stackup
 (layer "F.SilkS" (type "Top Silk Screen")(color "White"))
 (layer "F.Paste" (type "Top Solder Paste"))
 (layer "F.Mask" (type "Top Solder Mask")(color "Green")(thickness 0.015))
 (layer "F.Cu" (type "copper")(thickness 0.035))
 (layer "dielectric 1" (type "core")(thickness {t-.1})(material "FR4 TG150")(epsilon_r 4.3)(loss_tangent 0.02))
 (layer "B.Cu" (type "copper")(thickness 0.035))
 (layer "B.Mask" (type "Bottom Solder Mask")(color "Green")(thickness 0.015))
 (layer "B.Paste" (type "Bottom Solder Paste"))
 (layer "B.SilkS" (type "Bottom Silk Screen")(color "White"))
 (copper_finish "ENIG") (dielectric_constraints no)) (pad_to_mask_clearance 0.025)(allow_soldermask_bridges_in_footprints no))
 '''
 for x,y,a,c in [(1,0,w-1,0),(w,1,w,h-1),(w-1,h,1,h),(0,h-1,0,1)]:
  body+=f'(gr_line(start {x} {y})(end {a} {c})(stroke(width .05)(type default))(layer "Edge.Cuts"))\n'
 for x,y,a in [(1,1,180),(w-1,1,270),(w-1,h-1,0),(1,h-1,90)]:
  def pt(angle):return f'{x+math.cos(math.radians(angle)):.6f} {y+math.sin(math.radians(angle)):.6f}'
  body+=f'(gr_arc(start {pt(a)})(mid {pt(a+45)})(end {pt(a+90)})(stroke(width .05)(type default))(layer "Edge.Cuts"))\n'
 write(board,body+')')
 b=k.LoadBoard(str(board))
def module(name,attr,items):
 write(lib/(name+'.kicad_mod'),f'''(footprint "{name}" (version 20260206) (generator "pcbnew")(layer "F.Cu")
 (property "Reference" "REF**" (at 0 -2 0)(layer "F.SilkS")(hide yes)(effects(font(size 1 1)(thickness .15))))
 (property "Value" "{name}" (at 0 2 0)(layer "F.Fab")(hide yes)(effects(font(size 1 1)(thickness .15))))
 (attr {attr}) {items})''')
def circle(r,l):return f'(fp_circle(center 0 0)(end {r} 0)(stroke(width .05)(type default))(fill none)(layer "{l}"))'
def rect(x,y,a,c,l='F.CrtYd'):return f'(fp_rect(start {x} {y})(end {a} {c})(stroke(width .05)(type default))(fill none)(layer "{l}"))'
def pad(j,x,y,s,g):return f'(pad "{j}" thru_hole circle (at {x} {y})(size {s} {s})(drill {g})(layers "*.Cu" "*.Mask"))'
def net(n):
 if n not in nets:
  q=k.NETINFO_ITEM(b,n);b.Add(q);nets[n]=q
 return nets[n]
def place(name,ref,val,x,y,ns,back=False,angle=0,stage='1'):
 f=k.FootprintLoad(str(lib),name)
 f.SetFPID(k.LIB_ID('WE16_CHG',name));f.SetReference(ref);f.SetValue(val)
 f.SetPosition(p(x,y));f.SetOrientationDegrees(angle);b.Add(f)
 if back:f.Flip(p(x,y),k.FLIP_DIRECTION_LEFT_RIGHT)
 f.Reference().SetVisible(False);f.Value().SetVisible(False)
 for a in f.Pads():
  if a.GetNumber():
   n=ns[a.GetNumber()] if isinstance(ns,dict) else ns[int(a.GetNumber())-1]
   if n:a.SetNet(net(n))
 f.SetLocked(True);refs[ref]=f;phase[ref]=stage
def mark(label,x,y,back=False,size=1.0,width=.90,rot=0):
 t=k.PCB_TEXT(b);t.SetText(label);t.SetTextSize(p(width,size));t.SetTextThickness(mm(.16));t.SetLayer(k.B_SilkS if back else k.F_SilkS);t.SetMirrored(back)
 t.SetPosition(p(x,y));t.SetTextAngle(k.EDA_ANGLE(rot,k.DEGREES_T));b.Add(t)
def finish():
 k.SaveBoard(str(board),b)
 ar=[['Ref','Value','Footprint','X_mm','Y_mm','Side','Degrees','Installed']]
 pins=[['Ref','Pin','Net','X_mm','Y_mm','Drill_mm','Pad_width_mm','Pad_height_mm']]
 for r,f in refs.items():
  ar.append([r,f.GetValue(),str(f.GetFPID().GetLibItemName()),*pair(f.GetPosition()),f.GetLayerName(),f.GetOrientationDegrees(),'PCB' if r.startswith('FID') else phase[r]])
  for t in f.Pads():
   pins.append([r,t.GetNumber(),t.GetNetname() or 'N/C',*pair(t.GetPosition()),t.GetDrillSize().x/1e6,*pair(t.GetSize())])
 matrix('positions.csv',ar);matrix('pins.csv',pins)
 assert len(list(b.GetTracks()))==0
 print(board.name,len(refs),'footprints',len(nets),'nets',len(lines),'tracks')
def add(libname,ref,value,x,y,nets,angle=0):
 cat,name=libname.split(':')
 txt=(stock/(cat+'.pretty')/(name+'.kicad_mod')).read_text('utf8')
 if ref=='J1':
  assert txt.count('(drill oval 0.6 1.2)')==4
  txt=txt.replace('(drill oval 0.6 1.2)','(drill oval 0.6 1.5)').replace('(size 1.1 1.7)','(size 1.1 2)')
 if ref=='D3':
  assert txt.count('(size 1.1 1.1)')==2
  txt=txt.replace('(size 1.1 1.1)','(size 1.3 1.4)').replace('(at -1.4 0)','(at -1.45 0)').replace('(at 1.4 0)','(at 1.45 0)').replace('2.21','2.36').replace('2.2 ','2.35 ')
 if ref=='U3':
  assert txt.count('(size 1.325 0.5)')==8
  txt=txt.replace('(size 1.325 0.5)','(size 1.325 0.4)')
 if ref.startswith('FID'):txt=txt.replace('(attr smd exclude_from_bom)','(attr smd board_only exclude_from_pos_files exclude_from_bom)')
 write(lib/(name+'.kicad_mod'),txt.replace('(width 0.12)','(width 0.16)'))
 place(name,ref,value,x,y,nets,angle=angle)
def ic():
 name='TI_DSG0008A_WSON_2x2_P0.5'
 source=rect(-1.5,-1.2,1.5,1.2)+rect(-1,-1,1,1,'F.Fab')
 source+='(fp_circle(center -1.02 -1.35)(end -0.91 -1.35)(stroke(width .16)(type default))(fill solid)(layer "F.SilkS"))'
 for i in range(8):
  x=-.95 if i<4 else .95
  y=(-.75+i*.5)if i<4 else (2.75-i*.5)
  source+=f'(pad "{i+1}" smd roundrect(at {x} {y})(size .50 .25)(layers "F.Cu" "F.Mask" "F.Paste")(roundrect_rratio .2))'
 source+='(pad "9" smd rect(at 0 0)(size .9 1.6)(layers "F.Cu" "F.Mask"))'
 for y in [-.45,.45]:source+=f'(pad "" smd rect(at 0 {y})(size .9 .7)(layers "F.Paste"))'
 source+='(model "${KICAD10_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/VDFN-8-1EP_2x2mm_P0.5mm_EP0.9x1.7mm.step" (offset (xyz 0 0 0))(scale (xyz 1 1 1))(rotate (xyz 0 0 0)))'
 module(name,'smd',source)
 place(name,'U1','BQ25170DSGR',18,14.1,['VIN','ISET','TS','GND','STAT','PG','VSET','BAT+','GND'])
def layout():
 make('charger','МГТУ.758752.374',36,26,1.50)
 add('Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x-0190_6P_TopMnt_Horizontal','J1','USB4125-GF-A-0190',8,22.60,{'A5':'CC1','B5':'CC2','A9':'VBUS','B9':'VBUS','A12':'GND','B12':'GND','SH':'GND'})
 for dist,ref,val,x,y,n in [(2.0,'J2','JST-PH / 3814',27,19.5,'BAT+'),(2.5,'J3','To J4',31,5.50,'OUT')]:
  name='Wirepair_P%.2f'%dist
  module(name,'through_hole',rect(-1.05,-1.05,dist+1.05,1.05)+pad(1,0,0,1.65,.90)+pad(2,dist,0,1.65,.90))
  place(name,ref,val,x,y,[n,'GND'])
 for i,(val,x,y,n1,n2,n3,angle) in enumerate([('AO3401A',24.0,6.40,'GATE','BAT+','MID',0),('AO3401A',28.00,6.40,'GATE','OUT','MID',0),('2N7002',33.45,9.60,'GATE','GND','BLEED',180),
 ('2N7002',19.40,4.0,'ENABLE','GND','GATE',0),('2N7002',15.0,5.0,'USB_OFF','GND','ENABLE',0),
 ('2N7002',18.7,18.55,'T_OK','GND','TS_R',180)],1):
  add('Package_TO_SOT_SMD:SOT-23','Q'+str(i),val,x,y,[n1,n2,n3],angle)
 module('Thermistor_Radial_2mm','through_hole',rect(-1,-1,3,1)+pad(1,0,0,1.5,.75)+pad(2,2,0,1.5,.75))
 place('Thermistor_Radial_2mm','TH1','103AT-2',16,21.5,['NTC','GND'])
 ic()
 for i,(x,y) in enumerate([(2.0,2.0),(34,2),(33.75,22.7)],1):
  add('Fiducial:Fiducial_1mm_Mask2mm','FID'+str(i),'FID',x,y,{})
 for i,(value,x,y,n1,n2,ang) in enumerate([
 ('5k10',5.05,16.3,'CC1','GND',90),('5k10',10.95,16.3,'CC2','GND',90),
 ('10k0',14.90,14.20,'GND','ISET',0),('36k0',21.85,13.85,'VSET','GND',0),
 ('10k0',25.50,22.55,'LED_PG','BAT+',90),('10k0',27.12,22.55,'LED_CHG','BAT+',90),
 ('1k00',2.30,16.3,'VBUS','USB_OFF',90),('47k0',21.0,7.70,'GATE','BAT+',-90),('1k00',29.6,9.35,'OUT','BLEED',0),
 ('47k0',11.70,3.2,'USB_OFF','GND',90),('47k0',17.6,7.50,'UV_OK','ENABLE',180),
 ('330k',27.35,16.7,'BAT+','SENSE',0),('182k',30.65,16.70,'SENSE','GND',0),('2M70',27.15,13.55,'SENSE','UV_OK',90),
 ('10k0',10.90,7.2,'VTHERM','NTC',-90),('10k0',3.65,7.25,'VTHERM','COLD',-90),('8k25',5.90,10.55,'COLD','HOT',0),
 ('11k8',7.95,10.55,'HOT','GND',0),('47k0',7.90,3.6,'VTHERM','T_OK',180),('10k0',15.95,17.90,'TS','TS_R',-90),
 ('1k00',11.0,9.95,'VIN','VTHERM',180)],1):
  add('Resistor_SMD:R_0603_1608Metric' if i<=14 else 'Resistor_SMD:R_0402_1005Metric','R'+str(i),value,x,y,[n1,n2],ang)
 for i,(x,name) in enumerate([(15.35,'VIN'),(20.65,'BAT+')],1):
  add('Capacitor_SMD:C_0805_2012Metric','C'+str(i),'4u7/16V',x,10.9,[name,'GND'],90)
 add('Capacitor_SMD:C_0603_1608Metric','C3','47p/50V',14.90,16.05,['GND','ISET'])
 add('Package_TO_SOT_SMD:SOT-23-6','U2','TLV3012BIDBVR',30.40,13.55,['UV_OK','GND','SENSE','REF','REF','BAT+'])
 add('Package_TO_SOT_SMD:SOT-23-8','U3','TLV7042DDFR',7.35,7.42,['T_OK','NTC','COLD','GND','NTC','HOT','T_OK','VTHERM'])
 for i,(netname,x,y,ang) in enumerate([('BAT+',33.85,13.10,-90),('VTHERM',9.40,5.02,180),('T_OK',5.15,4.35,180)],4):
  add('Capacitor_SMD:C_0402_1005Metric','C'+str(i),'100n',x,y,[netname,'GND'],ang)
 add('Fuse:Fuse_0603_1608Metric','F1','250mA',12.68,16.30,['VBUS','VIN'],90)
 for i,x in enumerate((7.05,8.95),1):add('Diode_SMD:D_SOD-523','D'+str(i),'ESD5Z5.0T1G',x,16.3,['CC'+str(i),'GND'],90)
 add('Diode_SMD:D_SOD-123F','D3','SMF6.0A',11.23,11.98,['VIN','GND'],180)
 add('Diode_SMD:D_SOD-523','D4','ESD5Z5.0T1G',2.3,13.13,['USB_OFF','GND'],90)
 for i,(x,n,a,col) in enumerate([(23.50,'PG','LED_PG','Green'),(29.00,'STAT','LED_CHG','Amber')],1):
  add('LED_SMD:LED_0805_2012Metric','HL'+str(i),col,x,23.55,[n,a],90)
  mark('PWR' if i==1 else 'CHG',20.85 if i==1 else 31.4,23.55,rot=90)
 mark('OUT',30.8,3.55)
 mark('-',35,5.5)
 mark('Q1',23.8,9.45)
 mark('Q2',27.3,9.45)
 mark('Q3',34.7,7.0)
 mark('U2',33.95,15.95)
 mark('U3',2.45,9.7)
 mark('OUT+',30.85,3.4,True)
 mark('-',33.5,3.4,True)
 mark('1S  4.10V',24.3,17.15,size=1.0,width=.90,rot=90)
 mark('+',27,18.05)
 mark('-',29,18.05)
 mark('NTC',17,23.85)
 mark('R3',28,2.25)
 mark('U1',18,10.75)
 mark('D3',6.9,12.55)
 mark('WE16   R3  /  CHARGER',16,4,True,1.35,1.2)
 mark('1S   150mAh   +   NTC',18,8,True,1.2,1.05)
 mark('5V DC      /      30 mA',18,12,True,1.2,1.05)
 mark('BAT +',25.5,17,True)
 mark('GND',30.7,17,True)
 mark('NTC',15.8,19.4,True)
 finish()
layout()
