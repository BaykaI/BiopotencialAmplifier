"""Wrist-EMG-16 R1. Regenerate into a NEW destination using KiCad 10 Python."""
from pathlib import Path
import os,sys,math,json,csv
import pcbnew as k
root=Path(sys.argv[1]).resolve()
if root.exists():raise SystemExit("Use a new empty destination")
skill=Path.home()/'.codex/skills/pcb-routing-split'
stock=Path(os.environ['KICAD10_FOOTPRINT_DIR'])
mm=k.FromMM
def p(x,y):return k.VECTOR2I(mm(round(x,6)),mm(round(y,6)))
def pair(q):return [round(q.x/1e6,5),round(q.y/1e6,5)]
def write(path,s):path.write_text(s.strip()+'\n','utf-8')
def matrix(name,rows):
 with (d/'02_Assembly'/name).open('w',encoding='utf-8-sig',newline='') as f:
  csv.writer(f,delimiter=';',lineterminator='\n').writerows(rows)
def make(kind,pn,w,h,t):
 global b,d,lib,board,nets,refs,phase,lines
 d=root/kind;d.mkdir(parents=True)
 for q in ['01_Gerber','02_Assembly','03_Reference','04_Verification']:(d/q).mkdir()
 lib=d/'WE16.pretty';lib.mkdir()
 board=d/(pn+'.kicad_pcb')
 nets={};refs={};phase={};lines=[]
 templates=(skill/'templates/rezonit_base_35um.kicad_dru').read_text('utf8')
 write(board.with_suffix('.kicad_dru'),templates)
 write(d/'fp-lib-table','(fp_lib_table (version 7) (lib (name "WE16") (type "KiCad") (uri "\u0024{KIPRJMOD}/WE16.pretty") (options "") (descr "Wrist-EMG-16")))') 
 settings={'board':{'design_settings':{'rules':{'min_clearance':.2,'min_track_width':.20,'min_via_diameter':.6,'min_through_hole_diameter':.3,'min_via_annular_width':.15,'min_copper_edge_clearance':.4,'min_hole_clearance':.25,'min_hole_to_hole':.25,'min_silk_clearance':.15,'min_text_height':1.0,'min_text_thickness':.15,'solder_mask_clearance':.025,'solder_mask_min_width':.1},'drc_exclusions':[],'rule_severities':{'missing_courtyard':'warning','track_not_centered_on_via':'warning','tuning_profile_track_geometries':'warning','footprint_filters_mismatch':'warning','footprint_type_mismatch':'warning','solder_mask_bridge':'error','unconnected_items':'error','clearance':'error','copper_edge_clearance':'error','lib_footprint_issues':'warning','lib_footprint_mismatch':'warning'}}},'meta':{'filename':pn+'.kicad_pro','version':1},'net_settings':{'classes':[{'name':'Default','clearance':.2,'track_width':.25,'via_diameter':.6,'via_drill':.3}],'meta':{'version':4}}}
 write(board.with_suffix('.kicad_pro'),json.dumps(settings,indent=2,ensure_ascii=False))
 body=f'''(kicad_pcb (version 20260206)(generator "pcbnew")(generator_version "10.0")
 (general (thickness {t}))(paper "A4")(title_block (title "Wrist EMG 16 / {kind} / {pn}") (date "2026-12-13") (rev "R1"))
 (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (5 "F.SilkS" user "F.Silkscreen") (7 "B.SilkS" user "B.Silkscreen")
 (1 "F.Mask" user) (3 "B.Mask" user) (25 "Edge.Cuts" user) (31 "F.CrtYd" user "F.Courtyard") (29 "B.CrtYd" user "B.Courtyard") (35 "F.Fab" user) (33 "B.Fab" user))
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
 f.SetFPID(k.LIB_ID('WE16',name));f.SetReference(ref);f.SetValue(val)
 f.SetPosition(p(x,y));f.SetOrientationDegrees(angle);b.Add(f)
 if back:f.Flip(p(x,y),k.FLIP_DIRECTION_LEFT_RIGHT)
 f.Reference().SetVisible(False);f.Value().SetVisible(False)
 for a in f.Pads():
  if a.GetNumber():
   n=ns[int(a.GetNumber())-1]
   if n:a.SetNet(net(n))
 f.SetLocked(True);refs[ref]=f;phase[ref]=stage
def wire(n,points,w=.25,back=False):
 for a,c in zip(points,points[1:]):
  t=k.PCB_TRACK(b);t.SetLayer(k.B_Cu if back else k.F_Cu);t.SetStart(p(*a));t.SetEnd(p(*c));t.SetWidth(mm(w));t.SetNet(net(n));t.SetLocked(True);b.Add(t)
  lines.append([n,t.GetLayerName(),w,*a,*c])
def mark(label,x,y,back=False,size=1.0,width=.90,rot=0):
 t=k.PCB_TEXT(b);t.SetText(label);t.SetTextSize(p(width,size));t.SetTextThickness(mm(.16));t.SetLayer(k.B_SilkS if back else k.F_SilkS);t.SetMirrored(back)
 t.SetPosition(p(x,y));t.SetTextAngle(k.EDA_ANGLE(rot,k.DEGREES_T));b.Add(t)
def finish():
 k.SaveBoard(str(board),b)
 ar=[['Ref','Value','Footprint','X_mm','Y_mm','Side','Degrees','Installed']]
 pins=[['Ref','Pin','Net','X_mm','Y_mm','Drill_mm','Pad_width_mm','Pad_height_mm']]
 for r,f in refs.items():
  ar.append([r,f.GetValue(),str(f.GetFPID().GetLibItemName()),*pair(f.GetPosition()),f.GetLayerName(),f.GetOrientationDegrees(),phase[r]])
  for t in f.Pads():
   pins.append([r,t.GetNumber(),t.GetNetname() or 'N/C',*pair(t.GetPosition()),t.GetDrillSize().x/1e6,*pair(t.GetSize())])
 matrix('positions.csv',ar);matrix('pins.csv',pins)
 matrix('copper.csv',[['Net','Layer','Width_mm','X1','Y1','X2','Y2']]+lines)
 print(board.name,len(refs),'footprints',len(nets),'nets',len(lines),'tracks')
def segment():
 make('segment','МГТУ.758751.363',9,22,1.)
 for dia in [4,6]:
  module(f'Button_D{dia}','through_hole',circle(dia/2,'F.Fab')+circle(dia/2+.1,'F.CrtYd')+circle(1.75,'B.Fab')+circle(2.0,'B.CrtYd')+pad(1,0,0,3.8,1.9))
 module('Wire_1.35x2.40','smd exclude_from_pos_files exclude_from_bom',rect(-.775,-1.30,.775,1.30)+'(pad "1" smd roundrect(at 0 0)(size 1.35 2.4)(layers "F.Cu" "F.Mask")(roundrect_rratio 0.185185))')
 for j,(n,y) in enumerate([('P',5),('BIAS',11),('N',17)],1):
  variant='-01' if j==2 else 'all'
  dia=4 if j==2 else 6
  place(f'Button_D{dia}','E'+str(j),f'316L D{dia}',4.5,y,[n],stage=variant)
  place('Wire_1.35x2.40','X'+str(j),n,1.35,y,[n],back=True,stage=variant)
  wire(n,[(4.5,y),(1.35,y)],.4,True)
  mark(n[0],7.65,y,True,1.35,1.15)
  mark(n[0],1.35,y-2.23,True)
 mark('WE16',4.5,1.35,True)
 mark('R1',4.5,20.65,True)
 finish()
def adapter():
 make('adapter','МГТУ.758752.365',82,30,1.5)
 module('Pair_2xD0.70','through_hole exclude_from_pos_files exclude_from_bom',circle(.85,'F.CrtYd')+'(fp_circle(center -1.27 3.05)(end -0.42 3.05)(stroke(width .05)(type default))(fill none)(layer "F.CrtYd"))'+pad(1,0,0,1.5,.7)+pad(2,-1.27,3.05,1.5,.7))
 module('Lead_D0.70','through_hole exclude_from_pos_files exclude_from_bom',circle(.85,'F.CrtYd')+pad(1,0,0,1.5,.7))
 module('Tie_D2.40','exclude_from_pos_files exclude_from_bom',circle(1.40,'F.CrtYd')+'(pad "" np_thru_hole circle(at 0 0)(size 2.4 2.4)(drill 2.4)(layers "*.Cu" "*.Mask"))')
 idc='IDC-Header_2x10_P2.54mm_Vertical'
 s=(stock/'Connector_IDC.pretty'/(idc+'.kicad_mod')).read_text('utf8')
 assert s.count('(drill 1)')==20
 s=s.replace('(drill 1)','(drill 1.15)')
 write(lib/(idc+'.kicad_mod'),s.replace('(width 0.12)','(width 0.16)'))
 for i,x in enumerate((4,36,45,77),1):place('Tie_D2.40','MH'+str(i),'Tie',x,6,[],stage='PCB')
 for group,x0 in enumerate([31.50,72.50]):
  ns=[];z=group+1
  for i in range(8):
   ch=8*group+i+1
   x=round(x0-i*2.54,2);u=round(x-1.27,2)
   a,c=f'CH{ch:02}P',f'CH{ch:02}N';ns.extend([a,c])
   place('Pair_2xD0.70',f'X{ch}',f'IN{ch}',x,5.50,[a,c],stage='PCB')
   mark(f'{ch:02}',x,3.45,width=.73)
   mark(f'{ch:02}',u,10.45,width=.73)
   wire(a,[(x,5.50),(x,19.5)])
   wire(c,[(u,8.55),(u,20.77),(x,22.04)])
  e='SH'+str(z);ns.extend(['','BIAS' if not group else '',e,e])
  place(idc,'J'+str(z),'BH-20',x0,19.50,ns,angle=-90)
  f=refs['J'+str(z)]
  assert pair(f.FindPadByNumber('2').GetPosition())==[x0,22.04]
  assert pair(f.FindPadByNumber('19').GetPosition())==[round(x0-22.86,2),19.5]
  xs=round(x0-22.86,2);xg=round(xs+1.27,2)
  place('Lead_D0.70','X'+str(18+group),e,xs,5.50,[e],stage='PCB')
  mark(e,xs,3.45,width=.78)
  wire(e,[(xs,5.50),(xs,19.50),(xs,22.04)],.4)
  if not group:
   place('Lead_D0.70','X17','BIAS',xg,8.55,['BIAS'],stage='PCB')
   mark('B',xg,10.45,width=.8)
   wire('BIAS',[(xg,8.55),(xg,20.77),(round(xg+1.27,2),22.04)])
  mark('P',x0+2.25,4.35,size=1.2)
  mark('N',x0+2.05,9.3,size=1.2)
  mark('P',xs-2.35,4.35,size=1.2)
  mark('N',xs-2.65,9.30,size=1.2)
  mark(f'J{z}    CH {1+8*group:02}-{8+8*group:02}',x0-11.43,27.75,size=1.25,width=1.08)
  mark('1',x0+1.8,19.5,True)
  mark('19',xs-2.45,19.5,True,width=.8)
  mark(f'J{z}',x0-11.43,25.15,True)
  mark('1',x0+1.65,14.95)
  mark('P',x0+2.85,5.5,True)
  mark('N',x0+2.85,8.55,True)
 mark('WE16  R1',41,20.75,rot=90)
 mark('WRIST EMG 16   R1',41,27.65,True)
 mark('B = BIAS    SH = SHIELD',20.5,13.2,width=.9)
 mark('P / N   TWISTED PAIRS',61.5,13.2,width=.9)
 finish()
segment();adapter()
