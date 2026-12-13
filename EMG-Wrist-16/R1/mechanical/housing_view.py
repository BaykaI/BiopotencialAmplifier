"""Видовые проекции корпуса из STEP и нормоконтроль эскиза общего вида."""
from pathlib import Path
import json, os, sys
os.environ['MPLBACKEND']='Agg'
os.environ.setdefault('ESKD_FONT','C:/Windows/Fonts/GOST_BU.ttf')
sys.path.insert(0,str(Path.home()/'.codex/skills/gost-drafting/scripts'))
import eskd as E
import normcheck as N
import matplotlib
import pymupdf as fitz
from PIL import Image
matplotlib.rcParams['pdf.fonttype']=42
OUT=Path(__file__).resolve().parent
code='МГТУ.301172.371ВО'
assert E.FONT_IS_GOST and not N.check_code(code)
s=E.Sheet('A2','Корпус браслета\nЧертёж общего вида',code,'',E.scale_str(5),'',liter='Э')
m=json.loads((OUT/'views.json').read_text('utf8'))
fit=json.loads((OUT/'fit_check.json').read_text('utf8'))
assert fit['step_reimport_valid'] and not fit['collisions']
assert fit['nominal_sizes_mm']['boss_pitch']==[36.2,26.2]
assert fit['nominal_sizes_mm']['lug_pitch']==[10.7,26.3]
def put(key,x,y,k=5):
    v=E.V(s,x,y,k)
    for pts in m[key]:
        if key=='front' and len(pts)==2 and all(abs(t[1]-40)<.0001 and abs(t[0])<2.901 for t in pts):
            continue
        # Repeated fasteners use a single outer circle on three of the four seats.
        if key=='top' and any(all((x-x0)**2+(y-y0)**2<2.30**2 for x,y in pts) for x0,y0 in ((18.1,13.1),(-18.1,-13.1),(18.1,-13.1))):
            continue
        v.poly(pts,closed=False)
    if key=='top':
        for x,z in [(18.1,13.1),(-18.1,-13.1),(18.1,-13.1)]:v.circle(x,z,1.9)
    return v
v=put('front',154,327-31*5)
v.cross(0,40,2.9)
v.dim((-22,31),(-22,44.6),-10,'13,6*','v')
v.dim((-22,44.6),(-6.3,26.35),-17.5,'18,25*','v')
v.leader((-2.05,42.05),(118,379),'⌀5,8*','right')
v.position((20,34.4),(296,340),1)
v.position((20,42),(296,388),2)
E.view_arrow(s,(88,319),(0,1),'Б')
s.line((281,368),(271,368),E.LW_THIN)
s.arrow((271,368),(-1,0),L=3.5,Wd=1.3)
s.text(279,361,'В',size=E.S50)
w=put('top',154,180)
for x in [-18.1,18.1]:
    for z in [-13.1,13.1]:w.cross(x,z,2.25)
w.center((0,-18),(0,18))
E.cutmark(s,(154,270),(0,1),'А',(-1,0))
E.cutmark(s,(154,90),(0,-1),'А',(-1,0))
w.dim((-18.1,-13.1),(18.1,-13.1),-44,'36,2*')
w.dim((-22,-13.2),(22,-13.2),-57,'44*')
w.dim((18.1,-13.1),(18.1,13.1),30,'26,2*','v')
w.dim((18.2,-17),(18.2,17),42,'34*','v')
w.position((17.25,12.16),(202,225),3,ha="right")
v=E.V(s,443,327-31*5,5)
E.view_label(s,443,405,'А-А')
for i,rings in enumerate(m['section']):
    for r in rings:
        v.poly(r)
        v.hatch([r],step=2.5,angle=(45,-45)[i])
v.center((-19,40),(-8.5,40))
v.dim((-4.9,31),(4.9,31),-14,'9,8*')
v.dim((-15.3,36.17),(-15.3,43.83),-24,'⌀7,66*','v')
v.dim((17,40),(17,44.6),14,'4,6*','v')
v.dim((-15.3,36.17),(-13,36.17),-52,'2,3*')
v=put('below',357,213,2.5)
E.view_label(s,357,284,'Б','2,5:1')
v.dim((-4.175,-4.1),(4.175,-4.1),-47,'8,35*')
for x in [-5.35,5.35]:
    for z in [-13.15,13.15]:v.cross(x,z,.85,ext=1.5)
v.dim((-5.35,13.15),(5.35,13.15),21,'10,7*')
v=put('side',503,213-35.475*2.5,2.5)
E.view_label(s,503,267,'В','2,5:1')
for z in [-13.15,13.15]:v.cross(z,28.5,1.0,ext=1.7)
v.dim((-13.15,28.5),(13.15,28.5),-21,'26,3*')
v.leader((13.55,27.58),(543,173),'4 отв. ⌀2*')
s.table(304,142,['Поз.','Наименование','Кол.','Примечание'],[
    ['1','Основание с четырьмя проушинами','1','Полиамид, макет'],
    ['2','Крышка с направляющими пазами','1','Полиамид, макет'],
    ['3','Винт для пластмассы 2 × 8','4','Головка ⌀3,8 мм'],
    ],[14,128,15,111],h=10,size=E.S35,hh=10)
for j,t in enumerate([
    '1. * Размеры для справок. Эскиз компоновочный, для проверки посадки на макете.',
    '2. Ввести жилы через окно в основании. Буртик кабеля установить в кольцевую канавку.',
    '3. Крышку установить по выступам основания. Исключить защемление изоляции жил.',
    '4. Проверить проход двух шнуров ⌀1,2 мм через проушины и прилегание крышки.',
]):
    s.text(305,93-j*8.6,t,ha='left',size=E.S35)
print('geometry',len(s.check()),s.check())
print('lint',N.lint_sheet(s))
p=OUT/(code+'.pdf')
s.save(p,png=OUT/(code+'.png'),dpi=130)
with fitz.open(p)as doc:
    page=doc[0];mm=72/25.4
    for rect in [(404,360,589,415),(20,5,90,19)]:
        area=fitz.Rect(*(v*mm for v in rect))
        txt=''.join(page.get_text(clip=area).split())
        print(txt[:100])
        assert code in txt
    assert abs(page.rect.width/mm-594)<.02
    assert abs(page.rect.height/mm-420)<.02
im=Image.open(OUT/(code+'.png'));im.thumbnail((1500,1060));im.save(OUT/'preview.png')

