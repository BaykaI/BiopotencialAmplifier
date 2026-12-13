"""Create the charger engineering schematic. KiCad 10, project drawing sheet."""
from pathlib import Path
import re,csv,uuid
d=Path(__file__).resolve().parents[1]
pcb=d/'МГТУ.758752.374.kicad_pcb'
proj=pcb.stem
def uid(s):
 return str(uuid.uuid5(uuid.NAMESPACE_URL,'WE16/R3/charge/'+s))
def read(name):
 with (d/'02_Assembly'/name).open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f,delimiter=';'))
parts={r['Ref']:r for r in read('positions.csv')if not r['Ref'].startswith('FID')}
lib,items={},[]
def obj(kind,s):
 items.append(f'({kind} {s} (uuid "{uid(str(len(items)))}"))')
def fx(size=1.27,align=''):
 just='(justify '+align+')' if align else ''
 return f'(effects (font(size {size} {size})) {just})'
def text(s,x,y,t=1.45):
 obj('text',f'"{s}" (exclude_from_sim no)(at {x} {y} 0) {fx(t,"left bottom")}')
def wire(ax,ay,bx,by):
 obj('wire',f'(pts(xy {ax} {ay})(xy {bx} {by}))(stroke(width 0)(type default))')
def g(n,x,y,side=0):
 obj('global_label',f'"{n}" (shape bidirectional)(at {x} {y} {side}) {fx(1.13,"left" if side==0 else "right")}')
def dot(x,y):
 obj('junction',f'(at {x} {y})(diameter 0.75)(color 0 0 0 0)')
def prop(n,v,x,y,hide=False,align=''):
 return f'(property "{n}" "{v}" (at {x} {y} 0) {"(hide yes)" if hide else ""}{fx(1.27,align)})'
def line(x,y,a,b,w=.254):
 return f'(polyline(pts(xy {x} {y})(xy {a} {b}))(stroke(width {w})(type default))(fill(type none)))'
def rect(x,y,a,b):
 return f'(rectangle(start {x} {y})(end {a} {b})(stroke(width .254)(type default))(fill(type background)))'
def add(r,name,x,y,pins,graph,dx=3.81,dy=-1.27,show=False,align='left'):
 p=parts[r]
 val,fp=p['Value'],'WE16_CHG:'+p['Footprint']
 h=re.sub('[0-9]+','',r)
 refs=prop('Reference',h,dx,-dy)+prop('Value',name,dx,-dy-2.54)+prop('Footprint','',0,0,True)+prop('Datasheet','',0,0,True)
 fields='' if show else '(pin_names(hide yes))(pin_numbers(hide yes))'
 if show:fields='(pin_names(offset 1.27))'
 body=''
 for a,b,px,py,deg,length,e in pins:
  body+=f'(pin {e} line (at {px} {py} {deg})(length {length})(name "{b}" {fx()})(number "{a}" {fx()}))\n'
 spec=f'{fields} (exclude_from_sim no)(in_bom yes)(on_board yes){refs}(symbol "{name}_0_1" {graph})(symbol "{name}_1_1" {body})'
 assert lib.setdefault(name,spec)==spec
 refs=prop('Reference',r,x+dx,y+dy,False,align)+prop('Value',val,x+dx,y+dy+2.54,False,align)+prop('Footprint',fp,x,y,True)+prop('Datasheet','',x,y,True)
 ids=''.join(f'(pin "{q[0]}"(uuid "{uid(r+str(q[0]))}"))'for q in pins)
 items.append(f'(symbol(lib_id "WE16_CHG:{name}")(at {x} {y} 0)(unit 1)(exclude_from_sim no)(in_bom yes)(on_board yes)(dnp no)(uuid "{uid(r)}"){refs}{ids}(instances(project "{proj}"(path "/{uid("sheet")}" (reference "{r}")(unit 1)))))')
def shunt(r,x,y,typ,reverse=False):
 a,b=(2,1) if reverse else (1,2)
 l=2.54
 if typ=='C':
  l=.762
  pic=line(-2.54,l,2.54,l,.4)+line(-2.54,-l,2.54,-l,.4)
 if typ in ['R','NTC']:
  pic=rect(-1.016,l,1.016,-l)
  if typ=='NTC':pic+=line(-2.54,-2.54,-1.7,-2.54)+line(-1.7,-2.54,1.7,2.54)
 if typ=='TVS':
  pic=line(-1.905,1.27,1.905,1.27,.4)+line(-1.905,1.27,-1.905,.51)+line(1.905,1.27,1.905,2.03)
  pic+=line(0,2.54,0,1.27)+line(0,-2.54,0,-1.27)+line(-1.905,-1.27,1.905,-1.27)+line(-1.905,-1.27,0,1.27)+line(1.905,-1.27,0,1.27)
 add(r,typ+('_rev' if reverse else ''),x,y,[(a,'~',0,7.62,270,7.62-l,'passive'),(b,'~',0,-7.62,90,7.62-l,'passive')],pic)
def series(r,x,y,typ,reverse=False):
 a,b=(2,1) if reverse else (1,2)
 if typ=='LED':
  pic=line(-1.27,1.905,-1.27,-1.905,.4)+line(1.27,1.905,1.27,-1.905)+line(1.27,1.905,-1.27,0)+line(1.27,-1.905,-1.27,0)
  for off in [0,1.6]:
   pic+=line(-.6+off,1.9,1.4+off,3.9)+line(1.4+off,3.9,.45+off,3.9)+line(1.4+off,3.9,1.4+off,2.95)
  pic+=line(-2.54,0,-1.27,0)+line(2.54,0,1.27,0)
 else:
  pic=rect(-2.54,1.016,2.54,-1.016)
  if typ=='Fuse':pic+=line(-2.54,0,2.54,0)
 add(r,typ+'_h',x,y,[(a,'~',-7.62,0,0,5.08,'passive'),(b,'~',7.62,0,180,5.08,'passive')],pic,0,-8.89 if typ=='LED' else -6.35,False,'')
text('ЗАРЯДНОЕ УСТРОЙСТВО     /     WRIST EMG 16     R3',16,16,2.15)
text('Рабочая схема   •   1S LiPo с защитой   •   питание USB-C 5 В',161,16,1.65)
add('J1','USB4125',25.4,45.72,[(j,n,15.24,15.24-i*5.08,180,5.08,'power_out' if j in ['B12','A9'] else 'passive')for i,(j,n) in enumerate([('A9','VBUS'),('B9','VBUS'),('A5','CC1'),('B5','CC2'),('A12','GND'),('B12','GND'),('SH','Shield')])],rect(-10.16,17.78,10.16,-17.78),0,-22.86,True,'')
wire(40.64,30.48,45.72,30.48);wire(40.64,35.56,45.72,35.56);wire(45.72,35.56,45.72,30.48);dot(45.72,30.48)
wire(45.72,30.48,55.88,30.48);wire(55.88,30.48,66.04,30.48);wire(55.88,30.48,55.88,25.4);g('VBUS',55.88,25.4);dot(55.88,30.48)
for n,y in [('CC1',40.64),('CC2',45.72)]:wire(40.64,y,50.8,y);g(n,50.8,y)
for y in [50.8,55.88,60.96]:wire(40.64,y,45.72,y)
for y in [50.8,55.88]:wire(45.72,y,45.72,y+5.08)
dot(45.72,55.88);dot(45.72,60.96);wire(45.72,60.96,50.8,60.96);g('GND',50.8,60.96)
series('F1',73.66,30.48,'Fuse')
wire(81.28,30.48,91.44,30.48)
for r,x,typ in [('D3',91.44,'TVS'),('C1',116.84,'C'),('C2',205.74,'C')]:
 dot(x,30.48);wire(x,30.48,x,43.18);shunt(r,x,50.8,typ);wire(x,58.42,x,68.58);g('GND',x,68.58)
wire(91.44,30.48,116.84,30.48);wire(116.84,30.48,144.78,30.48)
wire(116.84,30.48,116.84,25.4);g('VIN',116.84,25.4)
p=[(j,n,-17.78,y,0,5.08,e)for j,n,y,e in [(1,'IN',22.86,'input'),(2,'ISET',7.62,'input'),(3,'TS',-7.62,'input'),(4,'GND',-22.86,'power_in')]]
p+=[(j,n,17.78,y,180,5.08,e)for j,n,y,e in [(8,'OUT',22.86,'power_out'),(7,'VSET',7.62,'input'),(6,'~{PG}',-7.62,'open_collector'),(5,'STAT',-22.86,'open_collector')]]
p+=[(9,'EP',0,-30.48,90,5.08,'power_in')]
add('U1','BQ25170DSGR',162.56,53.34,p,rect(-12.7,25.4,12.7,-25.4),0,-30.48,True,'')
for n,y in [('ISET',45.72),('TS',60.96),('GND',76.2)]:wire(144.78,y,139.7,y);g(n,139.7,y,180)
for n,y in [('VSET',45.72),('PG',60.96),('STAT',76.2)]:wire(180.34,y,185.42,y);g(n,185.42,y)
wire(162.56,83.82,167.64,83.82);g('GND',167.64,83.82)
add('J2','JST_PH',254,43.18,[(1,'BAT+',-15.24,12.7,0,5.08,'passive'),(2,'GND',-15.24,-12.7,0,5.08,'passive')],rect(-10.16,15.24,10.16,-15.24),0,-20.32,True,'')
wire(180.34,30.48,205.74,30.48);wire(205.74,30.48,238.76,30.48)
wire(205.74,30.48,205.74,25.4);g('BAT+',205.74,25.4)
wire(238.76,55.88,228.6,55.88);g('GND',228.6,55.88,180)
text('1    красный     +',240,67);text('2    чёрный       −',240,72)
text('Проверить полярность до подключения',218,80,1.27)
for head,x in [('ВХОД USB-C',18),('ТОК И НАПРЯЖЕНИЕ',119),('ДОПУСК TS',187),('ИНДИКАЦИЯ',229)]:text(head,x,95,1.75)
for net,x,r,aux,dx in [('CC1',24.13,'R1','D1',17.78),('CC2',72.39,'R2','D2',17.78),('ISET',124.46,'R3','C3',17.78),('VSET',165.10,'R4','',0),('TS',193.04,'R20','',0)]:
 for pos,n in [(x,r)]+([(x+dx,aux)]if aux else []):
  shunt(n,pos,119.38,{'R':'R','C':'C','D':'TVS','T':'NTC'}[n[0]],n=='R3' or n=='C3')
  wire(pos,111.76,pos,106.68);wire(pos,127,pos,132.08)
 for y,label in [(106.68,net),(132.08,'TS_R' if r=='R20' else 'GND')]:
  if aux:wire(x,y,x+dx,y)
  if aux:dot(x,y)
  wire(x,y,x-2.54,y);g(label,x-2.54,y,180)
for i,(y,n) in enumerate([(111.76,'PG'),(137.16,'STAT')]):
 series('HL'+str(i+1),236.22,y,'LED')
 series('R'+str(i+5),259.08,y,'R')
 wire(243.84,y,247.65,y);wire(247.65,y,251.46,y);wire(247.65,y,247.65,y+3.81);dot(247.65,y);g(['LED_PG','LED_CHG'][i],247.65,y+3.81);g(n,228.6,y,180);g('BAT+',266.7,y)
text('R1 и R2 задают роль потребителя. Линии данных отсутствуют.',17,145,1.27)
text('R3 задаёт 30 мА. R4 задаёт 4,10 В. TH1 прижать к корпусу аккумулятора.',116,145,1.27)
text('Только защищённый LP-402025 150 мА·ч. Снять браслет перед подключением USB.',17,154,1.45)
text('PWR — вход в норме. CHG — заряд. Мигание — проверить ошибку.',168,154,1.45)
text('КЛЮЧИ ПИТАНИЯ. ЗАПРЕТ ОТ VBUS И ПРИ РАЗРЯДЕ',17,168,1.75)
series('R7',35.56,185.42,'R')
g('VBUS',27.94,185.42,180)
wire(43.18,185.42,55.88,185.42)
wire(55.88,185.42,63.5,185.42)
dot(55.88,185.42)
g('USB_OFF',63.5,185.42)
wire(55.88,185.42,55.88,191.77)
shunt('R10',55.88,199.39,'R')
g('GND',55.88,207.01)
for i,(x,n1,n2) in enumerate([(93.98,'BAT+','MID'),(144.78,'OUT','MID'),(195.58,'GND','BLEED')],1):
 ref='Q'+str(i)
 pp=[(2,'S',-12.70,0,0,5.08,'passive'),(3,'D',12.70,0,180,5.08,'passive'),(1,'G',0,-12.7,90,5.08,'input')]
 add(ref,'NMOS' if i==3 else 'PMOS',x,190.5,pp,rect(-7.62,7.62,7.62,-7.62),0,-12.7,True,'')
 g(n1,x-12.7,190.5,180);g(n2,x+12.7,190.5);g('GATE',x,203.20)
series('R9',193.04,218.44,'R')
g('OUT',185.42,218.44,180);g('BLEED',200.66,218.44)
add('J3','WE16out',254,193.04,[(1,'OUT',-15.24,12.7,0,5.08,'passive'),(2,'GND',-15.24,-12.7,0,5.08,'passive')],rect(-10.16,15.24,10.16,-15.24),0,-20.32,True,'')
g('OUT',238.76,180.34,180);g('GND',238.76,205.74,180)
text('Q1, Q2 — p-канальные. Встроенные диоды от MID к BAT+ и OUT.',17,218,1.4)
text('Q3 — n-канальный. При наличии VBUS разряжает OUT через R9.',17,224,1.4)
text('Для опыта выбрано 4,10 В и завершение около 3 мА. При паспортных 4,20 В и 1,5 мА доступная ёмкость выше.',17,236,1.4)
text('Земля USB общая. При зарядке снять браслет. Не подавать питание на OUT.',17,242,1.4)
def passive(r,x,y,n1,n2):
 typ='TVS' if r.startswith('D') else 'NTC' if r.startswith('TH') else r[0]
 shunt(r,x,y,typ)
 wire(x,y-7.62,x,y-10.16);wire(x,y+7.62,x,y+10.16)
 g(n1,x,y-10.16);g(n2,x,y+10.16)
def cmp(r,x,y,lhs,rhs):
 pins=[]
 for sign,ns in [(-1,lhs),(1,rhs)]:
  for i,(j,b,n,e) in enumerate(ns):
   yy=(len(ns)-1-2*i)*5.08
   pins.append((j,b,sign*19.05,yy,0 if sign<0 else 180,5.08,e))
   wire(x+sign*19.05,y-yy,x+sign*24.13,y-yy)
   g(n,x+sign*24.13,y-yy,180 if sign<0 else 0)
 h=max(len(lhs),len(rhs))*5.08
 add(r,parts[r]['Value'],x,y,pins,rect(-13.97,h,13.97,-h),0,-h-5.08,True,'')
def fet(r,x,y,gate,drain):
 pp=[(2,'S',-12.70,0,0,5.08,'passive'),(3,'D',12.70,0,180,5.08,'passive'),(1,'G',0,-12.7,90,5.08,'input')]
 add(r,'NMOS',x,y,pp,rect(-7.62,7.62,7.62,-7.62),0,-12.7,True,'')
 g('GND',x-12.70,y,180);g(drain,x+12.70,y);g(gate,x,y+12.70)
text('АППАРАТНОЕ ОКНО ТЕМПЕРАТУРЫ',302,16,2.1)
series('R21',323.85,35.56,'R');g('VIN',316.23,35.56,180)
wire(331.47,35.56,350.52,35.56);dot(350.52,35.56);wire(350.52,35.56,358.14,35.56);g('VTHERM',358.14,35.56)
shunt('C5',350.52,50.8,'C');wire(350.52,35.56,350.52,43.18);g('GND',350.52,58.42)
for idx,(r,n,p) in enumerate([('R16','VTHERM','COLD'),('R17','COLD','HOT'),('R18','HOT','GND'),('R15','VTHERM','NTC'),('TH1','NTC','GND')]):
 passive(r,306.07+idx*31.75,90.17,n,p)
cmp('U3',433.07,46.99,[(8,'VCC','VTHERM','input'),(3,'A+','COLD','input'),(2,'A−','NTC','input'),(4,'GND','GND','power_in')],[(1,'OUT A','T_OK','open_collector'),(7,'OUT B','T_OK','open_collector'),(5,'B+','NTC','input'),(6,'B−','HOT','input')])
passive('R19',500.38,44.45,'VTHERM','T_OK')
passive('C6',530.86,44.45,'T_OK','GND')
fet('Q6',500.38,87.63,'T_OK','TS_R')
text('U3 сравнивает напряжение NTC с порогами HOT и COLD.',303,114,1.65)
text('Для разрешения заряда оба выхода U3 должны быть разомкнуты.',303,123,1.65)
text('При обрыве или замыкании TH1 транзистор Q6 закрывается, заряд прекращается.',303,132,1.65)
text('Установить TH1 в тепловом контакте с ячейкой. Не допускать давления на оболочку.',303,141,1.65)
text('ОТСЕЧКА НАГРУЗКИ ПО НАПРЯЖЕНИЮ АККУМУЛЯТОРА',302,168,1.75)
cmp('U2',342.90,201.93,[(6,'V+','BAT+','power_in'),(3,'IN+','SENSE','input'),(4,'IN−','REF','input')],[(1,'OUT','UV_OK','output'),(5,'REF','REF','output'),(2,'GND','GND','power_in')])
for idx,(r,n,m) in enumerate([('C4','BAT+','GND'),('R12','BAT+','SENSE'),('R13','SENSE','GND'),('R14','SENSE','UV_OK')]):
 passive(r,406.4+idx*38.1,203.20,n,m)
text('Порог выключения около 3,25 В. Порог повторного включения около 3,65 В.',303,231,1.55)
text('ПРИОРИТЕТ ПИТАНИЯ USB',19,265,1.8)
passive('D4',31.75,299.72,'USB_OFF','GND')
fet('Q5',97.79,299.72,'USB_OFF','ENABLE')
series('R11',162.56,299.72,'R');g('UV_OK',154.94,299.72,180);g('ENABLE',170.18,299.72)
fet('Q4',233.68,299.72,'ENABLE','GATE')
passive('R8',292.1,299.72,'GATE','BAT+')
text('VBUS присутствует  —  Q5 открыт. Q4 закрыт. Положительная шина нагрузки отключена.',331,279,1.5)
text('VBUS отсутствует  —  Q4 открыт только при высоком уровне UV_OK.',331,289,1.5)
text('Цепь зарядки остаётся подключённой к J2 при отключении нагрузки.',331,299,1.5)
text('J3.1 соединить с J4.1 основной платы, J3.2 соединить с J4.2.',331,309,1.5)
text('Зарядный ток порядка 30 мА. Регулирование напряжения на уровне 4,10 В.',19,342,1.55)
text('Стендовый прототип. При испытаниях использовать имитатор ячейки и отключить электроды от человека.',19,351,1.55)
def shift(m):
 return m.group(1)+f'{float(m.group(2))+17.78:.4f} {float(m.group(3))+17.78:.4f}'
items=[re.sub(r'(\((?:at|xy) )(-?[.0-9]+) (-?[.0-9]+)',shift,s)for s in items]
table='(sym_lib_table (version 7)\n (lib (name "WE16_CHG") (type "KiCad") (uri "$'+'{KIPRJMOD}/WE16_CHG.kicad_sym")(options "")(descr "Wrist EMG 16 R3 charger")))\n'
(d/'sym-lib-table').write_text(table,'utf8')
def libtext(prefix=''):
 return '\n'.join(f'(symbol "{prefix}{n}" {s})'for n,s in lib.items())
(d/'WE16_CHG.kicad_sym').write_text('(kicad_symbol_lib(version 20241209)(generator "kicad_symbol_editor")\n'+libtext()+')','utf8')
sch=f'(kicad_sch(version 20250114)(generator "eeschema")(uuid "{uid("sheet")}")(paper "A2")(title_block(title "Устройство зарядное")(date "2026-12-13")(rev "R3")(comment 1 "МГТУ.436431.375Э3")(comment 2 "Схема электрическая принципиальная"))\n(lib_symbols\n'+libtext("WE16_CHG:")+')\n'+'\n'.join(items)+'\n(sheet_instances(path "/" (page "1"))))\n'
assert sch.count('(')==sch.count(')')
pcb.with_suffix('.kicad_sch').write_text(sch,'utf8')
print(len(lib),'symbols',len(parts),'parts')
# Board association IDs are the leaf IDs relative to the project root.
def link(match):
 block=match.group(0)
 r=re.search(r'\(property "Reference" "([^"]+)"',block).group(1)
 if r not in parts or '(path "' in block:return block
 return block.replace('\n\t\t(attr ',f'\n\t\t(path "/{uid(r)}")\n\t\t(sheetname "/")\n\t\t(sheetfile "{proj}.kicad_sch")\n\t\t(attr ',1)
src=pcb.read_text('utf8')
updated=re.sub(r'\n\t\(footprint .*?\n\t\)',link,src,flags=re.S)
if updated!=src:pcb.write_text(updated,'utf8',newline='\n')
