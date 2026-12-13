"""Сборочный чертёж МПП. Перед запуском выполнить copper.py с тем же путём JSON."""
from pathlib import Path
import collections, hashlib, json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.path import Path as Curve
from matplotlib.patches import PathPatch
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.transforms import Affine2D
import numpy as np
from designations import BOARD as CODE, REVISION
sys.path.insert(0,os.environ.get("ESKD_SCRIPTS",str(Path.home()/".codex/skills/gost-drafting/scripts")))
if Path("C:/Windows/Fonts/GOST_BU.ttf").is_file():
    os.environ.setdefault("ESKD_FONT","C:/Windows/Fonts/GOST_BU.ttf")
import eskd as E
import normcheck as N
import kicad_pcb as P
import pcb_asm as A

root=Path(__file__).resolve().parents[1]
kd=root/"KD"
base=kd/(CODE+"СБ")
d=P.load_board(str(root/"ADS1299_R8.kicad_pcb"))
data=json.loads(Path(sys.argv[1]).read_text("utf8"))
assert E.FONT_IS_GOST
assert data["md5"]==hashlib.md5((root/(CODE+"Д33.zip")).read_bytes()).hexdigest()
W,H=d["size"]
assert (W,H)==(157.3,110.11)
def page(i):
    return E.Sheet("A2","Плата печатная\nСборочный чертёж",CODE+"СБ","","2:1","",
                   form="1" if i==1 else "2a",sheet=str(i),sheets="6",doc="drawing",ver=REVISION)

def save(s,i,pdf):
    print("Лист",i,s.check(),N.lint_sheet(s))
    s.save(pdf,png=str(base)+f"-{i}.png",dpi=145)
    plt.close(s.fig)

def drillmap(pdf):
    s=page(1)
    v=E.V(s,68,101,2)
    s.poly([v.p(*q) for q in d["outline"][:-1]],E.LW_MAIN)
    signs={(0.3,0.6):("dot",1.0),(1.0,1.5):("plus",2.5),(1.0,1.7):("x",2.5),(1.15,1.7):("tri",3.0)}
    cnt=collections.Counter()
    with s.group("holes"):
        for x,y,diam,a,*_ in d["vias"]+d["pth"]["holes"]:
            key=diam,a
            E.hole_sign(s,v.p(x,y),*signs[key])
            cnt[key]+=1
    assert [cnt[k] for k in signs]==[703,44,22,84]
    mh=[(3.2,3.2),(3.2,106.91),(96.06,106.91),(151.30,94.41),(154.10,3.20)]
    assert set(mh)=={(round(x,2),round(H-y,2)) for x,y,r in d["npth"]["holes"] if r==3.2}
    for (x,y),p,i in zip(mh,[(54,341),(53,83),(276,81),(391,111),(397,342)],range(1,6)):
        v.circle(x,H-y,1.6)
        v.cross(x,H-y,1.6,ext=1.6)
        a,b=v.p(x,H-y)
        u,vv=p
        dr=np.array([u-a,vv-b]);dr/=np.linalg.norm(dr)
        s.leader((a+dr[0]*3.2,b+dr[1]*3.2),p,f"MH{i}",ha="right" if i<3 else "left",arrow=True)
    v.dim((0,0),(W,0),-40,"157,30")
    v.dim((0,0),(0,H),-32,"110,11","v",tpos=0.73)
    E.cutmark(s,(56,206),(1,0),"А",(0,-1))
    E.cutmark(s,(394.6,206),(-1,0),"А",(0,-1))
    E.view_label(s,225,357,"Вид со стороны установки элементов")
    tx,ty,step,hh=417,371,10,14
    rows=[["",E.num(a),E.num(b),"Да",str(cnt[(a,b)])] for a,b in signs]
    rows.append(["—","3,2","—","Нет","5"])
    s.table(tx,ty,["Знак","Диаметр\nотверстия","Размер\nплощадки","Металли-\nзация","Кол."],rows,
        [19,35,36,36,26],h=step,hh=hh,title="Таблица 1 — Отверстия",size=E.S35)
    with s.group("holes_tab"):
        for i,k in enumerate(signs):
            E.hole_sign(s,(tx+9.5,ty-hh-step*(i+0.5)),*signs[k])
    s.table(tx,273,["Обозначение","X, мм","Y, мм","Диаметр, мм"],
        [[f"MH{i}",*(f"{q:.2f}".replace(".",",") for q in pair),"3,20"] for i,pair in enumerate(mh,1)],
        [44,36,36,36],h=10,hh=11,title="Таблица 2 — Координаты крепёжных отверстий",size=E.S35)
    s.tnotes([
        "Плату изготовить по данным "+CODE+"Д33. Размеры отверстий с металлизацией указаны после нанесения покрытия.",
        "Начало координат таблицы 2 расположено в левом верхнем углу платы. Ось X направлена вправо, ось Y вниз.",
        "Отверстия MH1–MH5 выполнить без металлизации. Расположение и форму контактных площадок см. на листах 3–6.",
        "Структура платы приведена на листе 2. Покрытие контактных площадок — иммерсионное золото по никелю.",
        "Паяльная маска с обеих сторон зелёная. Переходные отверстия закрыть маской с обеих сторон. Маркировка белая.",
        "Допуски габаритов, положения и диаметров отверстий согласовать с изготовителем до запуска партии."
    ],x=408,y=73,width=169,size=E.S35,step=6.3)
    save(s,1,pdf)

def section(pdf):
    s=page(2)
    layers=A.stack_layers(d["stackup"])
    assert abs(sum(q["thickness"] for q in layers)-1.5)<1e-6
    pos={"dielectric 1":1,"dielectric 2":2,"dielectric 3":1,"F.Cu":3,"B.Cu":3}
    A.stackup_section(s,89,325,103,layers,"А–А",min_t=5,k_diel=104,mat_pos=pos)
    names=["Паяльная маска","Наружный 1","Препрег","Внутренний 2","Основание","Внутренний 3","Препрег","Наружный 4","Паяльная маска"]
    mats=["Зелёная","Фольга медная, поз. 3","FR-4 2116, поз. 1","Медь основания","FR-4, поз. 2","Медь основания","FR-4 2116, поз. 1","Фольга медная, поз. 3","Зелёная"]
    files=["F_Mask.gts","F_Cu.gtl","","In1_Cu.g1","","In2_Cu.g2","","B_Cu.gbl","B_Mask.gbs"]
    rows=[[str(q["n"]),n,("ADS1299_R8-"+f) if f else "—",E.num(q["thickness"]),m]
          for q,n,f,m in zip(layers,names,files,mats)]
    s.table(257,340,["№","Слой","Файл фотошаблона","Толщина, мм","Материал"],rows,[20,57,90,42,89],
            h=12,hh=14,title="Таблица 3 — Структура платы",size=E.S35)
    rows=[["Контур","Edge_Cuts.gm1"],["Металлизированные отверстия","PTH.drl"],["Неметаллизированные отверстия","NPTH.drl"],
          ["Маркировка сверху","F_Silkscreen.gto"],["Маркировка снизу","B_Silkscreen.gbo"]]
    s.table(257,181,["Назначение","Файл"],[[n,"ADS1299_R8-"+f] for n,f in rows],[149,149],h=10,hh=12,
            title="Таблица 4 — Контур, сверловка и маркировка",size=E.S35)
    s.tnotes(["Разрез А–А показан условно. Толщины слоёв на разрезе приведены без соблюдения масштаба.",
              "Номинальная толщина платы 1,50 мм. Толщины диэлектриков даны после прессования.",
              "Нумерация слоёв в таблице 3 ведётся от стороны установки элементов. Позиции материалов указаны по спецификации "+CODE+"."],
        x=257,y=56,width=286,step=6.5,size=E.S35)
    save(s,2,pdf)

def composite(rings):
    parts=[np.asarray(r) for r in rings]
    flags=np.full(sum(map(len,parts)),Curve.LINETO,dtype=np.uint8)
    flags[np.cumsum([0]+[len(q) for q in parts[:-1]])]=Curve.MOVETO
    return Curve(np.concatenate(parts),flags)

def artwork(ax,groups,x,y,k,preview=False):
    tr=Affine2D().scale(k).translate(x,y+k*H)+ax.transData
    for kind,color in [("Region","0.81"),("Line","0.20"),("Flash","0.00")]:
        if not groups[kind]:
            continue
        path=composite(r for polygon in groups[kind] for r in polygon)
        ax.add_patch(PathPatch(path,ec="none",fc=color if preview else "black",lw=0,
                               transform=tr,antialiased=True))
    circles=[Curve.circle(center=(p["x"],p["y"]),radius=p["d"]/2) for p in data["holes"]]
    ax.add_patch(PathPatch(Curve.make_compound_path(*circles),ec="none",fc="white",lw=0,transform=tr))

def copper(pdf):
    titles=["Наружный слой со стороны установки элементов","Первый внутренний слой","Второй внутренний слой","Наружный слой с обратной стороны"]
    for i,(ext,t) in enumerate(zip(["gtl","g1","g2","gbl"],titles),1):
        layer=data["layers"][ext]
        s=page(i+2)
        s.text(304,361,"Слой %d. %s"%(i,t),size=2.0)
        s.text(304,346,"Вид со стороны установки элементов",size=E.S35)
        x,y=304-W,108
        artwork(s.ax,layer["groups"],x,y,2)
        s.rect(x,y,2*W,2*H,lw=E.LW_THIN)
        s.table(x,83,["Слой таблицы 3","Файл фотошаблона","Материал","Толщина, мкм"],
                [[str(i*2),layer["name"],"Медь","18"]],[62,123,64,65.6],h=10,hh=10,size=E.S35)
        s.text(304,50,"Проводящий рисунок показан чёрным. Отверстия — по листу 1.",size=E.S35)
        save(s,i+2,pdf)
        if i in (1,4):
            fig=plt.figure(figsize=(W*24/240,H*24/240))
            ax=fig.add_axes([0,0,1,1]);ax.set_xlim(0,W);ax.set_ylim(0,H);ax.set_axis_off()
            artwork(ax,layer["groups"],0,0,1,True)
            fig.savefig(root/("ADS1299_R8_"+("F" if i==1 else "B")+"_Cu.png"),dpi=240)
            plt.close(fig)
if __name__=="__main__":
    with PdfPages(str(base)+".pdf",metadata={"Title":CODE+"СБ. Плата печатная. R8"}) as pdf:
        drillmap(pdf)
        section(pdf)
        copper(pdf)
