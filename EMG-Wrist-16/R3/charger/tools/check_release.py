"""Cross-check XML from Eeschema against pad CSV and the intended charging circuit."""
import hashlib,csv,json,math,re,xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
d=Path(__file__).resolve().parents[1]
a=d/'02_Assembly'
v=d/'04_Verification'
def csvread(p):
    with (a/p).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f,delimiter=';'))
def j(s):return json.loads((v/s).read_text('utf-8-sig'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
netfile=v/'netlist.xml'
xml=ET.parse(netfile)
# Omit local drive and username from the public manufacturing package.
source=xml.find('design/source').text
if source!=Path(source).name:
    netfile.write_bytes(netfile.read_bytes().replace(source.encode(),Path(source).name.encode()))
nets={n.attrib['name']:{p.attrib['ref']+'.'+p.attrib['pin']for p in n.findall('node')}for n in xml.findall('.//net')}
pads=csvread('pins.csv')
placed={r['Ref']:r for r in csvread('positions.csv')if r['Installed']=='1'}
actual={t['Net']for t in pads if t['Pin']}
assert actual==set(nets)
for net,p in nets.items():
    assert p=={t['Ref']+'.'+t['Pin']for t in pads if t['Net']==net}
exact={
 'VIN':'C1.1 D3.1 F1.2 U1.1 R21.1', 'VBUS':'J1.A9 J1.B9 F1.1 R7.1',
 'CC1':'J1.A5 D1.1 R1.1','CC2':'J1.B5 D2.1 R2.1',
 'BAT+':'J2.1 U1.8 C2.1 R5.2 R6.2 Q1.2 R8.2 C4.1 R12.1 U2.6',
 'GATE':'Q4.3 R8.1 Q1.1 Q2.1 Q3.1', 'MID':'Q1.3 Q2.3', 'OUT':'Q2.2 J3.1 R9.1', 'BLEED':'R9.2 Q3.3',
 'TS':'R20.1 U1.3', 'TS_R':'R20.2 Q6.3', 'ISET':'U1.2 R3.2 C3.2', 'VSET':'U1.7 R4.1',
 'PG':'HL1.1 U1.6','STAT':'HL2.1 U1.5','LED_PG':'HL1.2 R5.1','LED_CHG':'HL2.2 R6.1',
 'GND':'U1.4 U1.9 C1.2 C2.2 C3.1 TH1.2 R1.2 R2.2 R3.1 R4.2 D1.2 D2.2 D3.2 J1.A12 J1.B12 J1.SH J2.2 J3.2 Q3.2 D4.2 R10.2 Q4.2 Q5.2 Q6.2 U2.2 U3.4 C4.2 C5.2 C6.2 R13.2 R18.2',
 'USB_OFF':'R7.2 R10.1 D4.1 Q5.1', 'ENABLE':'Q4.1 Q5.3 R11.2', 'UV_OK':'U2.1 R14.2 R11.1', 'SENSE':'R12.2 R13.1 R14.1 U2.3', 'REF':'U2.4 U2.5', 'VTHERM':'R21.2 U3.8 R15.1 R16.1 R19.1 C5.1', 'T_OK':'U3.1 U3.7 C6.1 R19.2 Q6.1', 'NTC':'R15.2 U3.2 U3.5 TH1.1','COLD':'R16.2 R17.1 U3.3','HOT':'R17.2 R18.1 U3.6'}
assert nets=={k:set(x.split())for k,x in exact.items()}
assert Counter(t['Net']for t in pads if t['Ref']=='J1')=={'CC1':1,'CC2':1,'VBUS':2,'GND':6}
bom={}
for line in csvread('BOM.csv'):
 refs=line['Ref'].split()
 assert int(line['Qty'])==len(refs)
 for r in refs:
  assert r not in bom
  bom[r]=line['Value']
assert len(bom)==47 and bom=={r:p['Value']for r,p in placed.items()}
assert bom=={n.attrib['ref']:n.find('value').text for n in xml.findall('.//comp')}
assert [bom[r]for r in ['R1','R2','R3','R4','TH1','U1']]==['5k10','5k10','10k0','36k0','103AT-2','BQ25170DSGR']
assert not any(s['violations'] for s in j('ERC.json')['sheets'])
drc=j('DRC.json')
assert not drc['violations'] and not drc['schematic_parity'] and not drc['ignored_checks']
assert len(drc['unconnected_items'])==0
pcb=next(d.glob('*.kicad_pcb'))
src=pcb.read_text('utf8')
assert '1S  4.10V' in src and '36k0' in src and '1S  4.20V' not in src
assert src.count('(segment\n')==221 and src.count('(via\n')==50 and src.count('(path "/')==47
# Re-read the protected geometry from the final board. All routes, including
# the four jumpers, were placed manually. KiCad FromMM truncates by up to 1 nm, compare to 10 nm.
def parse(block,key):return re.search(r'\('+key+r' ([^)]*)\)',block).group(1).replace('"','')
def pt(block,key):return tuple(round(float(x),5)for x in parse(block,key).split())
tracks=re.findall(r'\n\t\(segment\n(.*?)\n\t\)',src,re.S)
vias=re.findall(r'\n\t\(via\n(.*?)\n\t\)',src,re.S)
assert all(parse(t,'locked')=='yes' for t in tracks+vias)
actual_segments=Counter((parse(t,'net'),parse(t,'layer'),float(parse(t,'width')),*pt(t,'start'),*pt(t,'end')) for t in tracks)
expected_segments=Counter((r['Net'],r['Layer'],*(round(float(r[k]),5)for k in ('Width_mm','X1','Y1','X2','Y2')))for r in csvread('copper.csv'))
assert actual_segments==expected_segments,(actual_segments-expected_segments,expected_segments-actual_segments)
assert all(parse(t,'layers')=='F.Cu B.Cu' and parse(t,'size')=='0.6' and parse(t,'drill')=='0.3'for t in vias)
gnd=[pt(t,'at')for t in vias if parse(t,'net')=='GND']
jumps=[(parse(t,'net'),pt(t,'at'))for t in vias if parse(t,'net')!='GND']
assert set(jumps)=={('HOT',(9.85,7.745)),('HOT',(7.44,9.37)),('NTC',(11,8.395)),
    ('UV_OK',(19.525,8.6)),('UV_OK',(26.4,12.175)),('T_OK',(7.15,5.72)),('T_OK',(14.68,17.49))}
crit=[dict(net=n,X_mm=x,Y_mm=y,to_GND_mm=round(min(math.dist((x,y),p)for p in gnd),5))for n,(x,y) in sorted(jumps)]
assert len(gnd)==43 and max(t['to_GND_mm']for t in crit)<=2
assert len(j('inspect.json')['footprints'])==50
assert j('X2-check.json')['sha256']==digest(pcb)
assert j('X2-check.json')['verified_nets']==len(nets)
assert j('X2-check.json')['numbered_pads']==sum(bool(t['Pin'])for t in pads)
with (a/'top-pos.csv').open(encoding='utf-8-sig',newline='')as f:
 cpl=list(csv.DictReader(f))
assert {r['Ref']for r in cpl}==set(bom)-{'TH1','J2','J3'}
for line in cpl:
 p=placed[line['Ref']]
 assert abs(float(p['X_mm'])-float(line['PosX']))<.00001
 assert abs(float(p['Y_mm'])+float(line['PosY']))<.00001
 assert abs(float(p['Degrees'])-float(line['Rot']))%360==0
assert all(p['Side']=='top' for p in cpl)
result={'status':'routed prototype, panel required for automated placement','sha256':{p.name:digest(p) for p in (pcb,pcb.with_suffix('.kicad_sch'),a/'BOM.csv')},
'part_count':len(bom),'fiducials':3,'nets_verified':len(nets),'named_pads':sum(bool(t['Pin'])for t in pads),
'erc_violations':0,'drc_violations':0,'netlist_mismatches':0,'unconnected_items':len(drc['unconnected_items']),
'ratsnest_mm_excluding_GND':[j(k)['ratsnest_total_mm']for k in ('inspect-first.json','inspect.json')],
'I_fast_mA_min_typ_max':[round(270e3/10100,3),30.0,round(330e3/9900,3)],
'I_pre_typ_mA':6,'I_term_typ_mA':3,'pack_spec_term_mA':1.5,'pack_spec_cv_V':4.2,'VSET_kOhm':36.0,
'V_CV_at_25C':[4.0795,4.1,4.1205],'V_CV_full_range':[4.0672,4.1,4.1328],
't_CC_ideal_h':5,'protected_tracks':dict(Counter(t[1]for t in actual_segments.elements())),'protected_vias':len(vias),'signal_vias':crit,'Q5_USB_OFF_at_5V':round(5*47/48,4),'cpl_count':len(cpl)}
(v/'release-check.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n','utf8')
print(result)

