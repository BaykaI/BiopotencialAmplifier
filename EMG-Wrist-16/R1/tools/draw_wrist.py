"""Эскизная КД электродов, сборок и соединений Wrist EMG-16 R1. Миллиметры."""
from pathlib import Path
import math,csv,json,sys,os,re
from collections import Counter
os.environ.setdefault('ESKD_FONT','C:/Windows/Fonts/GOST_BU.ttf')
os.environ.setdefault('MPLBACKEND','Agg')
sys.path.insert(0,str(Path.home()/'.codex/skills/gost-drafting/scripts'))
import eskd as E, normcheck as N, textdocs as T, ugo as U
import matplotlib
import pymupdf as fitz
matplotlib.rcParams['pdf.fonttype']=42
matplotlib.rcParams['pdf.compression']=9
assert E.FONT_IS_GOST
root=Path(__file__).resolve().parents[1]
out=root/'KD'
out.mkdir(exist_ok=True)
S=E.S35;L=E.S50;A=E.S25
def name(c,n):return f'МГТУ.{c}.{n}'
pcb1=name(758751,363);seg=name(685179,364)
pcb2=name(758752,365);ad=name(468353,366)
band=name(685624,367);pin=name(757471,368);ring=name(757473,369);seal=name(754152,370)
def table(src):
 with (root/'electronics'/src/'02_Assembly'/'pins.csv').open(encoding='utf-8-sig')as f:return list(csv.DictReader(f,delimiter=';'))
sp=table('segment');ap=table('adapter')
def verify():
 assert [(i['Ref'],i['Net'])for i in sp if i['Ref'].startswith('E')]==[('E1','P'),('E2','BIAS'),('E3','N')]
 assert all(float(i['Y_mm'])==[5,11,17][int(i['Ref'][1])-1] for i in sp)
 assert {i['Net']for i in sp if i['Ref'].startswith('X')}=={'P','N','BIAS'}
 a={(p['Ref'],p['Pin']):p['Net'] for p in ap}
 for i in range(16):
  for k,key in enumerate('PN'):
   assert a[f'X{i+1}',str(k+1)]==a[f'J{i//8+1}',str(2*(i%8)+1+k)]==f'CH{i+1:02d}{key}'
 assert a['X17','1']==a['J1','18']=='BIAS'
 for j in ['1','2']:
  assert a['J'+j,'17']=='N/C'
  assert a['J'+j,'19']==a['J'+j,'20']==a['X'+str(17+int(j)),'1']=='SH'+j
 assert a['J2','18']=='N/C'
verify()
def create(code,title,scale='',mat='',fmt='A3',mass=''):
 assert not N.check_code(code),(code,N.check_code(code))
 sh=E.Sheet(fmt,title,code,material=mat,scale=scale,mass=mass,form='1')
 sh.designation=code
 return sh
def done(sh):
 code=sh.designation
 problems=sh.check()
 print(code,len(problems),problems[:5])
 p=out/(code+'.pdf')
 sh.save(pdf=p,png=p.with_suffix('.png'),dpi=135)
 with fitz.open(p)as pdf:
  text=''.join(pdf[0].get_text().split())
  assert text.count(code)>=2,(code,text[:60])
  if not all('GOST' in f[3]for f in pdf[0].get_fonts()): print('Проверить шрифт',[(i['font'],i['text']) for b in pdf[0].get_text('dict')['blocks']if 'lines'in b for l in b['lines'] for i in l['spans'] if 'GOST' not in i['font']][:12])
def notes(sh,lines,x=232,y=67,width=177):
 sh.tnotes(lines,x=x,y=y,width=width,size=S,step=7)
def outline(sh,x,y,w,h,r=0):
 if r==0:sh.rect(x,y,w,h);return
 for a,b in [((x+r,y),(x+w-r,y)),((x+r,y+h),(x+w-r,y+h)),((x,y+r),(x,y+h-r)),((x+w,y+r),(x+w,y+h-r))]:sh.line(a,b)
 for xx,yy,th in [(x+r,y+r,180),(x+w-r,y+r,270),(x+w-r,y+h-r,0),(x+r,y+h-r,90)]:sh.arc((xx,yy),r,th,th+90)
def mid(sh,x,y,r):
 sh.center((x-r-3,y),(x+r+3,y));sh.center((x,y-r-3),(x,y+r+3))
def spec(base,title,docs,details,other=(),products=()):
 t=T.Spec(title,base,reserve=1)
 t.section('Документация')
 for suff,text,fmt in docs:t.item(base+suff,text,fmt=fmt)
 if products:
  t.section('Сборочные единицы')
  for n,d,txt,qty,comment in products:t.item(d,txt,str(qty),comment,'А4',pos=n)
 if details:
  t.section('Детали')
  for n,d,txt,qty,comment,fmt in details:t.item(d,txt,str(qty),comment,fmt,pos=n)
 if other:
  t.section('Прочие изделия')
  for n,txt,qty,comment in other:t.item('',txt,str(qty),comment,pos=n)
 problems=t.render(out/(base+'.pdf'))
 print('Спец.',base,problems[:3])
 with fitz.open(out/(base+'.pdf')) as pdf:
  for i,s in enumerate(pdf):
   assert base in ''.join(s.get_text().split())
   s.get_pixmap(dpi=144).save(out/(base+(''if len(pdf)==1 else f'-{i+1}')+'.png'))
def stud(bias):
 diameter=4 if bias else 6
 alt='-01' if bias else ''
 code=pin+alt
 sh=create(code,'Контакт смещения' if bias else 'Контакт сигнальный','20:1','Сталь 316L\\nUNS S31603'.replace('\\n','\n'),mass='0,00013' if bias else '0,00026')
 x,y=120,162;r=diameter*10;z=16;rho=7
 sh.line((x-r+rho,y),(x+r-rho,y))
 sh.arc((x-r+rho,y+rho),rho,180,270)
 sh.arc((x+r-rho,y+rho),rho,270,360)
 for sign in (-1,1):
  xx=x+sign*r
  sh.line((xx,y+rho),(xx,y+20));sh.line((xx,y+20),(x+sign*z,y+20));sh.line((x+sign*z,y+20),(x+sign*z,y+58))
 sh.line((x-z,y+58),(x+z,y+58));sh.line((x-z,y+20),(x+z,y+20))
 sh.center((x,y-8),(x,y+65))
 sh.dim((x-r,y+rho),(x+r,y+rho),-27,f'⌀{diameter}±0,05')
 sh.dim((x-z,y+58),(x+z,y+58),14,'⌀1,60',tol=('0','-0,02'))
 sh.dim((x+r-rho,y),(x+r,y+20),14,'1±0,03','v')
 sh.dim((x+r,y+20),(x+z,y+58),14,'1,90±0,05','v')
 sh.leader((x-r+2,y+2),(x-r-16,y-9),'R0,35±0,05','right')
 E.rough(sh,(365,260),'Ra 0,4',k=1.5)
 c=(299,191)
 sh.circle(c,r);sh.circle(c,z);mid(sh,*c,r)
 sh.tnotes(['Заготовка из прутка. Обработать за одно закрепление по оси стержня.',
 'Неуказанные острые кромки притупить в пределах 0,05 мм.',
 'Поверхность головки полировать. Заусенцы и риски на рабочей поверхности не допускаются.',
 'Очистить и пассивировать. Сварку с ламелью проверить на образце до изготовления партии.',
 'Масса расчётная. Допуски проверяют на опытной партии.'],x=38,y=39,width=175,size=S,step=7)
 done(sh)
def annular(idx):
 isring=idx==0
 dia,inner,t,base,m=(3.5,1.65,.2,ring,'Никель 200\nUNS N02200') if isring else (6 if idx==1 else 4,1.5,.2,seal+('' if idx==1 else '-01'),'Силиконовая резина\nлист 0,20 мм')
 sh=create(base,'Ламель контактная'if isring else 'Прокладка изолирующая','20:1',m)
 x,y=128,180;r=dia*10;rr=inner*10
 sh.circle((x,y),r);sh.circle((x,y),rr);mid(sh,x,y,r)
 sh.dim((x-r,y),(x+r,y),-r-16,'⌀'+str(dia).replace('.',',')+('±0,05'if isring else '±0,1'))
 sh.dim((x-rr,y),(x+rr,y),r+16,'⌀1,65' if isring else '⌀1,50±0,05',tol=('+0,03','0')if isring else None)
 xx=300
 sh.rect(xx,y-r,4,2*r);sh.line((xx,y-rr),(xx+4,y-rr),E.LW_THIN,ls='--');sh.line((xx,y+rr),(xx+4,y+rr),E.LW_THIN,ls='--')
 sh.center((xx-6,y),(xx+10,y))
 sh.dim((xx,y+r),(xx+4,y+r),15,'0,20±0,02')
 if isring:E.rough(sh,(370,260),'Ra 1,6',k=1.5)
 notes(sh,['Устранить заусенцы. Плоскостность не более 0,03 мм.',
 'Лудить только наружную зону под пайку. Внутреннюю кромку под сварку не лудить.'] if isring else ['Толщина указана для свободного состояния. Вырубать без надрывов и бахромы.',
 'Применить сплошной электроизоляционный лист. Марку и сжатие утвердить по испытаниям.'])
 done(sh)
def segment(bias):
 suffix='-01'if bias else ''
 base=seg+suffix
 title='Узел контактный'+(' с выводом смещения'if bias else '')
 sh=create(base+'СБ',title+'\nСборочный чертёж','5:1')
 x,y=77,124;k=5;w=45;h=110
 outline(sh,x,y,w,h,5)
 sh.text(x+w/2,260,'Со стороны контактов',size=L)
 for j in range(3):
  cy=y+85-30*j
  if j==1 and not bias:sh.circle((x+w/2,cy),4.75,E.LW_THIN);continue
  rr=10 if j==1 else 15
  sh.circle((x+w/2,cy),rr);mid(sh,x+w/2,cy,rr)
 sh.dim((x,y),(x+w,y),-13,'9*')
 sh.dim((x+w,y),(x+w,y+h),26,'22*','v')
 sh.dim((x+w,y+25),(x+w,y+85),13,'12*','v')
 sh.position((x+5,y+5),(46,y+13),1,ha='right')
 sh.position((317,219),(292,230),2,ha='right')
 if bias:sh.position((x+12.5,y+55),(46,y+61),5,ha='right')
 sh.text(233,260,'Вид с тыльной стороны',size=L)
 x=210
 outline(sh,x,y,w,h,5)
 for j in range(3):
  cy=y+85-30*j
  sh.rect(x+7.65*k-3.375,cy-6,6.75,12,E.LW_THIN)
  sh.circle((x+w/2,cy),9.5,E.LW_THIN)
  if j!=1 or bias:
   sh.circle((x+w/2,cy),8.75);sh.circle((x+w/2,cy),4)
  else:sh.circle((x+w/2,cy),4.75)
  sh.text(265,cy,'X'+str(j+1),ha='left')
 sh.position((356,205),(383,222),3)
 if bias:sh.text(341,91,'Под поз. 5 установить поз. 6.',size=S)
 sh.text(347,273,'Установка контакта (20:1)',size=L)
 x=334;cy=180
 for s in (-1,1):
  sh.rect(x,cy+(19 if s>0 else -66),20,47,hatch='///')
  sh.rect(x-4,cy+(16 if s>0 else -60),4,44)
  sh.rect(x+20,cy+(16.5 if s>0 else -35),4,18.5)
 sh.rect(x-24,cy-60,20,120);sh.rect(x-4,cy-16,38,32)
 sh.center((x-28,cy),(x+40,cy))
 sh.position((x-2,cy+59),(326,254),4,ha='right')

 sh.dim((x-24,cy-60),(x,cy-66),-13,'1,2±0,1')
 notes(sh,['* Размеры для справок. Плата МГТУ.758751.363.',
 'Закрепить в кондукторе. Ламель приварить к стержню лазером в двух противоположных точках. Наружную кромку припаять к плате.',
 'Разводка по схеме МГТУ.685624.367Э4.'+(' Установить центральный контакт.' if bias else ' Среднюю площадку оставить свободной.')],x=35,y=42,width=175)
 sh.tnotes(['Использовать в канале 01.' if bias else 'Использовать в каналах 02–16.',
 'Выводы X1 и X3 соответствуют P и N. '+('X2 — смещение.' if bias else 'X2 свободен.'),
 'Закрыть тыльную сторону и открытые площадки диэлектриком. Контактные поверхности не заливать.'],x=233,y=67,width=176,size=A,step=5)
 done(sh)
 ds=[(1,pcb1,'Плата печатная',1,'','А3'),(2,pin,'Контакт сигнальный',2,'','А3'),(3,ring,'Ламель контактная',3 if bias else 2,'','А3'),(4,seal,'Прокладка изолирующая',2,'','А3')]
 if bias:ds.extend([(5,pin+'-01','Контакт смещения',1,'','А3'),(6,seal+'-01','Прокладка изолирующая',1,'','А3')])
 spec(base,title,[('СБ','Сборочный чертёж','А3')],ds)

if __name__=="__main__":
 for bi in (False,True):stud(bi)
 for j in range(3):annular(j)
 for bi in (False,True):segment(bi)
