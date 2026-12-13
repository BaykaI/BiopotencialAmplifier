"""Чертежи печатных плат из комплекта фотошаблонов WE16, размеры в мм."""
import os,sys,json,math,hashlib
from pathlib import Path
os.environ.setdefault('MPLBACKEND','Agg')
os.environ.setdefault('ESKD_FONT','C:/Windows/Fonts/GOST_BU.ttf')
sys.path.insert(0,str(Path.home()/'.codex/skills/gost-drafting/scripts'))
from audit import drills,outline,load_layer
import eskd as E, normcheck as N, pymupdf as fitz, matplotlib
from shapely.ops import unary_union
import matplotlib.pyplot as plt
matplotlib.rcParams['pdf.fonttype']=42
matplotlib.rcParams['pdf.compression']=9
assert E.FONT_IS_GOST
W=Path(__file__).resolve().parents[1]
OUT=W.parent/'KD'
OUT.mkdir(exist_ok=True)
S=E.S35;L=E.S50;A=E.S25
def pcb(name):
 global d,code,k,w,h,body,holes,layer,e,cu,segment
 segment=name=='segment';d=W/name;g=d/'01_Gerber'
 one=lambda ex:next(g.glob('*.'+ex))
 code=next(d.glob('*.kicad_pcb')).stem
 assert code==('МГТУ.758751.363' if segment else 'МГТУ.758752.365') and not N.check_code(code)
 check=json.loads((d/'04_Verification/X2-check.json').read_text('utf8'))
 assert check['sha256']==hashlib.sha256((d/(code+'.kicad_pcb')).read_bytes()).hexdigest()
 body,_=outline(one('gm1'));w=body.bounds[2];h=-body.bounds[1]
 holes=drills([(f,'-PTH' in f.stem)for f in g.glob('*.drl')]);layer=[load_layer(one('gtl')),load_layer(one('gbl'))]
 assert [w,h]==check['outline_mm'] and len(holes)==(3 if segment else 79)
 assert sorted(hole['d'] for hole in holes)==([1.9]*3 if segment else [0.70]*35+[1.15]*40+[2.4]*4)
 k=E.gost_scale(5 if segment else 4)
 label='Плата печатная\nконтактного узла' if segment else 'Плата печатная\nпереходника'
 e=E.Sheet('A3' if segment else 'A2',label,code,material='Стеклотекстолит FR-4\nIPC-4101/21',scale=f'{k:g}:1')
def view(x,y,back=False):
 # Ориентация при наблюдении каждой стороны снаружи, оборот вокруг вертикальной оси.
 def fx(u):return x+k*(w-u if back else u)
 def fy(v):return y+k*(h+v)
 def draw(poly,pen):
  for g in getattr(poly,'geoms',[poly]):
   for ring in [g.exterior,*g.interiors]:
    a,b=ring.xy
    e.ax.plot([fx(t)for t in a],[fy(t)for t in b],color='k',linewidth=pen*72/25.4,solid_joinstyle='round',zorder=1)
 draw(body,.6)
 c=unary_union([i['geom'] for i in layer[int(back)]])
 draw(c,.30)
 for a in holes:
  px,py,r=fx(a['x']),fy(a['y']),k*a['d']/2
  e.circle((px,py),r,.42,track=False)
  if not back:e.cross((px,py),r,1.8 if segment or not a['plated'] else 1.0)
def tables(x,top):
 rows=([['А','1,90±0,10','3,80','Да','Электроды',3]]if segment else [
 ['А','0,70±0,10','1,50','Да','Жилы проводов',35],
 ['Б','1,15±0,10','1,70','Да','Соединители',40],
 ['В','2,40±0,10','—','Нет','Крепление жгута',4]])
 e.table(x,top,['Знак','Ø отв.','Ø пл.','Металлиз.','Назначение','Кол.'],rows,[16,32,23,36,53,16],h=10,hh=10,size=S,title='Отверстия, мм')
 stack=[['1','Сторона электродов' if segment else 'Сторона соединителей','Медь','0,035'],
 ['—','Основание','Стеклотекстолит','0,90'if segment else '1,40'],
 ['2','Обратная сторона','Медь','0,035']]
 e.table(x,top-(40 if segment else 62),['Слой','Расположение','Материал','Толщина, мм'],stack,[19,76,45,36],h=9,hh=10,size=S,title='Структура платы')
 if not segment:
  e.table(x,top-123,['Ряд','Число','От края слева','От края сверху','Шаг'],[
   ['В',4,'4,0 36,0 45,0 77,0','6,00','—'],
   ['А',2,'8,64 49,64','5,50','—'],
   ['А',8,'13,72 54,72','5,50','2,54'],
   ['А',8,'12,45 53,45','8,55','2,54'],
   ['А',1,'9,91','8,55','—'],
   ['Б',10,'8,64 49,64','19,50','2,54'],
   ['Б',10,'8,64 49,64','22,04','2,54']
  ],[17,20,70,43,26],h=9,hh=10,size=S,title='Координаты центров и шаг, мм')
  e.text(x+1,top-205,'Для каждого начального отсчёта по горизонтали число указано',ha='left',size=A)
  e.text(x+1,top-210,'на один ряд. При отсутствии шага число дано на все отверстия строки.',ha='left',size=A)
def notes():
 t='1,00±0,10'if segment else '1,50±0,15'
 items=[f'Плату изготовить по комплекту {code}.zip. Рисунок проводников, защитной маски и маркировки — по фотошаблонам. Сверление по файлам комплекта.',
 f'Плата двусторонняя. Толщина готовой платы {t} мм. В таблице приведены номинальные толщины до нанесения покрытий.',
 'Диаметры отверстий указаны для готовой платы. Предельные отклонения координат осей ±0,10 мм.',
 'Контур фрезеровать. Заусенцы удалить. Радиусы скруглений 1±0,2 мм.',
 'Покрытие площадок — иммерсионное золото по никелю. Маска зелёная с двух сторон. Маркировка белая '+('на обратной стороне.'if segment else 'с двух сторон.'),
 'Ширина проводников 0,40 мм.' if segment else 'Ширина проводников и зазор между ними не менее 0,25 мм.',
 'Электрический контроль всех цепей.']
 if not segment:items.insert(3,'Координаты заданы со стороны соединителей. Начало каждого ряда слева. Для первых выводов соединителей размер площадки 1,70×1,70 мм.')
 top=e.tnotes(items,x=e.x0+4,y=69,width=177,size=S,step=6.9)
 print('notes top',round(top,2))
def finish():
 p=OUT/(code+'.pdf')
 issues=e.check();lint=N.lint_sheet(e)
 print(code,'graphics',len(issues),issues[:8],'lint',lint[:8])
 e.save(pdf=p,png=p.with_suffix('.png'),dpi=140)
 with fitz.open(p)as doc:
  page=doc[0];mm=72/25.4
  assert abs(page.rect.width/mm-e.W)<.01 and abs(page.rect.height/mm-e.H)<.01
  def text(x,y,xx,yy):return ''.join(page.get_text(clip=fitz.Rect(x*mm,y*mm,xx*mm,yy*mm)).split())
  assert code in text(20,5,90,19) and code in text(e.W-125,e.H-60,e.W-5,e.H-45)
  fonts=[f[3]for f in page.get_fonts()];print('stamp 2 + 26 OK',fonts)
  report={'code':code,'fields_2_26':True,'format':e.fmtname,'scale':f'{k:g}:1','geometry':issues,'terminology':lint,'fonts':fonts}
  (d/'04_Verification/drawing.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
 plt.close(e.fig)
def segment_sheet():
 pcb('segment')
 assert k==5
 view(56,112);view(151,112,True)
 e.text(78.5,260,'Сторона электродов',size=L)
 e.text(173.5,260,'Обратная сторона',size=L)
 e.dim((56,222),(101,222),15,'9±0,15')
 e.dim((56,112),(56,222),-17,'22±0,15','v')
 e.dim((56,112),(78.5,137),-16,'4,5')
 for ya,yb,mm in [(197,222,'5'),(167,197,'6'),(137,167,'6')]:
  e.dim((78.5,ya),(78.5,yb),38,mm,'v')
 e.leader((78.5+3.36,137-3.36),(114,111),'А',under='3 отв.')
 e.leader((99.54,113.46),(112,91),'R1',under='4 места')
 e.table(31,68,['Площадка','От левого края','От верхнего края','Ширина','Длина'],
 [['Верхняя','1,35','5,00','1,35','2,40'],['Средняя','1,35','11,00','1,35','2,40'],['Нижняя','1,35','17,00','1,35','2,40']],
 [40,46,48,25,25],h=9,hh=10,size=S,title='Центры и размеры площадок под пайку, мм')
 e.text(31,21,'Координаты даны при наблюдении со стороны электродов.',ha='left',size=S)
 tables(233,259)
 notes();finish()
def adapter_sheet():
 pcb('adapter')
 assert k==4
 view(51,233);view(51,41,True)
 e.text(215,390,'Сторона соединителей',size=L)
 e.text(215,181,'Обратная сторона',size=L)
 e.dim((51,353),(379,353),15,'82±0,2')
 e.dim((51,233),(51,353),-16,'30±0,2','v')
 e.leader((67-3.4,329+3.4),(74,345),'В',ha='left',under='4 отв.')
 e.leader((51+4*8.64-1.0,331+1.0),(101,345),'А',under='35 отв.')
 e.leader((51+4*8.64-1.626,353-4*22.04-1.626),(79,247),'Б',ha='right',under='40 отв.')
 e.leader((377.83,234.17),(384,220),'R1',under='4 места')
 e.dim((51+8.64*4,353-22.04*4),(51+31.5*4,353-22.04*4),-48,'9×2,54=22,86')
 e.dim((51+49.64*4,353-22.04*4),(51+72.5*4,353-22.04*4),-48,'9×2,54=22,86')
 tables(407,394)
 notes();finish()
segment_sheet()
adapter_sheet()
