import collections, json, os, re
from pathlib import Path
w=Path(__file__).resolve().parent
items=json.loads((w/'components.json').read_text('utf8'))
values={r:p['value'] for r,p in items.items() if p['value'] is not None}
pins={r:{int(k):v for k,v in p['pins'].items()} for r,p in items.items()}
assert len(values)==354 and len(pins)==395
def pname(r):
 p,n=re.fullmatch(r'([A-Z]+)(\d+)',r).groups()
 if p=='J': return ('XS' if n in ('5','6') else 'XP')+n
 if p=='D':return ('HL' if n in ('2','4','5') else 'VD')+n
 if p=='U':return ('DD' if n=='8' else 'DA')+n
 return {'TP':'X','FB':'L','Y':'G'}.get(p,p)+(('4' if p=='FB' else n))
def number(r): return int(re.search(r'\d+',r)[0])
syms=Path(os.environ.get('KICAD10_SYMBOL_DIR','C:/Program Files/KiCad/10.0/share/kicad/symbols'))
def pinlib(lib,name):
 txt=(syms/(lib+'.kicad_sym')).read_text(encoding='utf8')
 def visit(n):
  t=txt.split('\n\t(symbol "'+n+'"',1)[1].split('\n\t(symbol "',1)[0]
  pairs=re.findall(r'\(pin\s+\w+\s+\w+\s.*?\(name "([^"]*)".*?\(number "(\d+)"',t,flags=re.S)
  if pairs:return {int(a):b.replace('~{','').replace('}','') for b,a in pairs}
  return visit(re.search(r'\(extends "([^"]+)',t)[1])
 return visit(name)
ad=pinlib('Analog_ADC','ADS1299')
names={'U'+str(i):ad for i in range(1,5)}
for r,lib,n in [('U5','Regulator_Switching','TPS61040DBV'),('U6','Regulator_Linear','LT3042xMSE'),('U7','Regulator_Linear','TPS7A20xxxDBV')]:names[r]=pinlib(lib,n)
names['U8']=dict(enumerate('SDO/SA0 SDx SCx INT1 VDDIO GND GND VDD INT2 OCS SDO_AUX CS SCL SDA'.split(),1))
names['Y1']=dict(enumerate('EN GND OUT VDD'.split(),1))
if __name__=='__main__':print(names['U1']);print(names['U5'],names['U6'],names['U7']);print([(r,values.get(r)) for r in pins if r not in values][:70])
