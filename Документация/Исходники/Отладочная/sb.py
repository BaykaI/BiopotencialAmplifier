"""Листы 1 и 2 сборочного чертежа МГТУ.468731.362СБ.

  python -m pip install reportlab pymupdf
  python sb.py --out каталог_промежуточных_листов --font /path/to/GOST_BU.ttf

Можно задать ESKD_FONT или использовать установленный GOST_BU.ttf.
Плата KiCad 10, модель ADS1299_R8.glb, BOM_R8.csv, NETS_R8.csv и spec_positions.csv читаются
из репозитория или из каталога первичных генераторов R8. Пустые посадочные места
и ряд J6 определены для R8. Полный СБ включает ещё два листа с оборотной стороной,
изометрией и вариантами установки. В целях сохранности отдельные первые листы
выгружаются во вспомогательный каталог.
"""
import argparse
import csv
import math
import os
import re
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(os.getenv("CODEX_HOME",Path.home()/".codex"))/"skills/gost-drafting/scripts"))
from normcheck import lint_tt, check_code

import pymupdf
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm

HERE = Path(__file__).resolve().parent
PRIMARY = (HERE.parent / "ADS1299_R8.kicad_pcb").is_file()
ROOT = HERE.parent if PRIMARY else HERE.parents[2]
DOC = ROOT if PRIMARY else ROOT/"Документация"/"Отладочная"
BOARD_DIR = ROOT if PRIMARY else ROOT/"PCB"/"Отладочная"
BOM_DIR = ROOT if PRIMARY else ROOT/"К изготовлению"/"Отладочная"/"Монтаж"
MODEL_DIR = ROOT if PRIMARY else DOC/"3D"
CODE = "МГТУ.468731.362СБ"
BOARD = "МГТУ.758755.361"
FONT = "ESKD"
L = .25
S = .55

# Прямоугольники задаются в координатах KiCad, миллиметры от верхнего левого
# угла. Обозначение участка на л. 1 и увеличенное изображение на л. 2
# используют одно окно и одинаковую ориентацию осей.
DETAILS = {
    "А": ((60.91,59.45,95.8,97.1), 2,108,89, "Преобразователь и стабилизаторы питания"),
    "Б": ((16.4,57.8,39.1,67.3), 1,44,59.3, "Датчик движения и светодиоды"),
    "В": ((74.0,50.02,87.6,57.55), 2,92.9,57.4, "Генератор тактовой частоты"),
    "Г": ((29.9,18.75,44.85,38.05), 1,46.6,16.9, "Цепи первого АЦП"),
}


def table(name):
    directory = BOM_DIR if name == "BOM_R8.csv" else DOC
    with (directory / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream, delimiter=";"))[1:]


def pair(source, key):
    return [float(v) for v in re.search(r"\(" + key + r" ([^)]*)\)", source)[1].split()]


def read_pcb(path):
    """KiCad's board writer puts footprint objects at tab depth 1."""
    source = path.read_text(encoding="utf-8")
    blocks = re.findall(r"(?ms)^\t\(gr_line\b.*?^\t\)$", source)
    edges = [(*pair(b, "start"), *pair(b, "end")) for b in blocks if '"Edge.Cuts"' in b]
    assert len(edges) == 4 and len(re.findall(r'^\t\t\(layer "Edge.Cuts"\)', source, re.M)) == 4
    corners = {e[i:i+2] for e in edges for i in [0, 2]}
    assert corners == {(0, 0), (0, 110.11), (157.3, 0), (157.3, 110.11)}
    parts = {}
    for block in re.findall(r"(?ms)^\t\(footprint .*?^\t\)$", source):
        ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
        assert '(layer "F.Cu")' in block.split("(property")[0]
        x, y, angle = (pair(block, "at") + [0])[:3]
        assert angle % 90 == 0
        body, pins = [], []
        for obj in re.findall(r"(?ms)^\t\t\((?:fp_\w+|pad)\b.*?^\t\t\)$", block):
            if obj.startswith("\t\t(pad "):
                number = re.search(r'\(pad "([^"]*)"', obj)[1]
                ax, ay = pair(obj, "at")[:2]
                size = pair(obj, "size")
                if (pair(obj, "at") + [0])[2] % 180:
                    size.reverse()
                drill = pair(obj, "drill")[0] if "(drill " in obj else 0
                pins.append((number, ax, ay, *size, drill))
            elif '(layer "F.Fab")' in obj:
                if "(fp_line" in obj:
                    body.append((pair(obj, "start"), pair(obj, "end")))
                elif "(fp_rect" in obj:
                    a, b = pair(obj, "start")
                    c, d = pair(obj, "end")
                    body.append([(a,b),(c,b),(c,d),(a,d),(a,b)])
                elif "(fp_poly" in obj:
                    pp = [tuple(map(float, s.split())) for s in re.findall(r"\(xy ([^)]*)\)", obj)]
                    if pp:
                        body.append(pp + [pp[0]])
        assert ref not in parts
        parts[ref] = Part(ref, x, y, angle, body, pins)
    return parts


class Part:
    def __init__(self, ref, x, y, a, body, pads):
        self.ref, self.x, self.y, self.angle = ref, x, y, a
        self.body, self.pads = body, pads
        self.cos = round(math.cos(math.radians(a)))
        self.sin = round(math.sin(math.radians(a)))

    def real(self, u, v):
        return self.x + u * self.cos + v * self.sin, self.y + v * self.cos - u * self.sin

    def draw(self, view):
        r, s = self.ref, view.scale
        x, y = view.at(self.x, self.y)
        def local(p):
            return view.at(*self.real(*p))
        if r.startswith("MH"):
            rad = self.pads[0][-1] * s / 2
            dot(x, y, rad, False, S)
            for u, v in [(rad + 4, 0), (0, rad + 4)]:
                line((x-u, y-v), (x+u, y+v), .2, (6, 1, .5, 1))
            return
        if r.startswith(("TP", "FID")):
            rad = self.pads[0][3]*s/2
            dot(x, y, rad, False)
            if r.startswith("FID"):
                dot(x, y, rad*.45)
            elif s >= 10:
                # Префикс TP оговорён отдельно на втором листе.
                text(x,y,r[2:],2.5,maxw=2*rad-2.2)
            return
        angle = 90 if self.sin else 0
        if r.startswith("J"):
            for n, u, v, w, h, hole in self.pads:
                px, py = local((u, v))
                if r == "J9" or (r == "J6" and u < -1):
                    if r == "J9":
                        if n=="1":
                            rect(px-w*s/2,py-h*s/2,w*s,h*s,.23)
                        else:
                            dot(px,py,w*s/2,False,.23)
                    dot(px, py, s*hole/2, False)
                    continue
                side = s*(.65 if r in {"J1","J2","J3","J4","J8"} else 1.0)
                rect(px-side/2, py-side/2, side, side, .32)
                if n == "1":
                    text(px, py+s*(1.85 if r in ("J5","J6") else -.98), "1", 2.5)
            if r == "J6":
                rect(x-1.27*s, y-1.27*s, 55.88*s, 2.54*s, S)
            elif r != "J9":
                for path in self.body:
                    poly([local(p) for p in path], S)
            if r in ("J5", "J6"):
                text(x+(38 if r=="J6" else 26.67)*s, y+(2.6 if r=="J6" else 2.9)*s, r, 5)
            elif r in ("J8","J9"):
                text(x+(3.0 if r=="J8" else -2.0)*s, y-1.27*s, r, 5 if s>=10 else 3.5)
            else:
                text(x+11.43*s, y+1.27*s, r, 3.5)
            return
        if r in dnp:
            for n, u, v, w, h, _ in self.pads:
                px, py = local((u, v))
                rect(px-w*s/2, py-h*s/2, w*s, h*s, .23)
            text(x, y+1.75*s, r, 2.5 if s==5 else 3.5)
            return
        assert self.body, r
        for path in self.body:
            if r=="D1" and all(abs(u)<1 for u,v in path):
                continue  # F.Fab contains a diode symbol in the reference area.
            poly([local(p) for p in path], .38 if s==5 else .5)
        if r.startswith("U") and r != "U8":
            # Видимые части выводов до контура корпуса.
            a, b = ((5,5) if r in ("U1","U2","U3","U4") else
                    (1.5,1.5) if r=="U6" else (.8,1.45))
            for n,u,v,w,h,_ in self.pads:
                if n in {"", "11"} and r=="U6":
                    continue
                side = .23 if a == 5 else .26
                if abs(u)>a:
                    corners = [(math.copysign(a,u),v-side/2),(u,v-side/2),
                               (u,v+side/2),(math.copysign(a,u),v+side/2)]
                else:
                    corners = [(u-side/2,math.copysign(b,v)),(u-side/2,v),
                               (u+side/2,v),(u+side/2,math.copysign(b,v))]
                poly([local(pt) for pt in corners], .21)
        chip = r.startswith(("U","Y")) or (r.startswith("D") and len(r)>3)
        if chip:
            n,u,v,*_ = next(p for p in self.pads if p[0]=="1")
            if r in ("U1","U2","U3","U4"):
                u,v = -3.95,-3.95
            elif r=="U8":
                u,v = -.97,-.78
            elif r=="U6":
                u,v = -1.06,-1.03
            elif r.startswith("U"):
                u,v = -.39,-.97
            elif r.startswith("D"):
                u,v = -.18,-.9
            px,py = local((u,v))
            dot(px,py, (.36 if r in ("U1","U2","U3","U4") else .115)*s)
        if r in ("D1","D2","D4","D5"):
            w, h = (1.4,.84) if r == "D1" else (.8,.4)
            poly([local((-w+.32,-h)),local((-w+.32,h))], .16*s)
        if r.startswith("R") and int(r[1:])%100 in (66,67,68,69) and int(r[1:])<500 and s==5:
            return
        sz = 2.5 if s==5 else 3.5
        if r in ("U1","U2","U3","U4"):
            sz = 7
        elif r in ("U5","U6","U7","U8","L1","L2","L3","Y1","D1"):
            sz = 3.5 if s==5 else 5
        if r.startswith("D") and len(r)>3:
            angle=0
        if r.startswith(("U","Y")):
            angle=0
        if r in ("D2","D4","D5"):
            x, y = local((.13,0))
        maxw=999
        if s==5 and r in ("C181","C153","C602","R615","R612","R606"):
            maxw=5.25
            if r in ("C181","C153"):
                x+=.82
            else:
                y+=-.82 if r=="C602" else .82
        text(x, y, r, sz, angle=angle,maxw=maxw)


def poly(pts, width=L):
    c.setLineWidth(width)
    p=c.beginPath()
    p.moveTo(*pts[0])
    for pt in pts[1:]:
        p.lineTo(*pt)
    c.drawPath(p)


def line(a,b,width=L,dash=None):
    if dash:
        c.setDash(dash)
    poly([a,b],width)
    if dash:
        c.setDash([])


def rect(x,y,w,h,width=L):
    c.setLineWidth(width)
    c.rect(x,y,w,h)


def dot(x,y,r,fill=True,width=L):
    c.setLineWidth(width)
    c.circle(x,y,r,stroke=int(not fill),fill=int(fill))


def text(x,y,label,h=3.5,*,angle=0,align="center",maxw=999):
    label=str(label)
    fs=h*1000/font.face.capHeight
    w=font.stringWidth(label,fs)
    c.saveState()
    c.translate(x,y)
    c.rotate(angle)
    c.scale(min(1,maxw/max(.01,w)),1)
    c.setFont(FONT,fs)
    c.drawString(-w/2 if align=="center" else 0 if align=="left" else -w,-h*.5,label)
    c.restoreState()


def frame(sheet):
    w,h=(1189,841) if sheet==1 else (841,594)
    c.setPageSize((w*mm,h*mm))
    c.scale(mm,mm)
    c.setLineJoin(1)
    c.setLineCap(1)
    rect(20,5,w-25,h-10,.7)
    rect(20,h-19,70,14,.7)
    text(55,h-12,CODE,5,angle=180,maxw=66)
    y=5
    for height,label in [(25,"Инв. № подл."),(35,"Подп. и дата"),(25,"Взам. инв. №"),
                         (25,"Инв. № дубл."),(35,"Подп. и дата")]:
        rect(8,y,12,height,S)
        line((13,y),(13,y+height),S)
        text(10.5,y+height/2,label,2.5,angle=90,maxw=height-1)
        y+=height
    c.saveState()
    c.translate(w-190,5)
    top=55 if sheet==1 else 15
    rect(0,0,185,top,S)
    for x in [7,17,40,55,65]:
        line((x,30 if x==7 and sheet==1 else 0),(x,top),S)
    for a in range(5,top,5):
        line((0,a),(65,a),S if a in ([30,35] if sheet==1 else [5]) else L)
    for x,t in [(3.5,"Изм."),(12,"Лист"),(28.5,"№ докум."),(47.5,"Подп."),(60,"Дата")]:
        text(x,32.5 if sheet==1 else 2.5,t,2.5)
    if sheet==1:
        for i,label in enumerate(["Разраб.","Пров.","Т. контр.","","Н. контр.","Утв."]):
            text(8.5,27.5-i*5,label,2.5,maxw=15)
        for a,b,y in [(65,185,40),(65,185,15),(135,185,20),(135,185,35)]:
            line((a,y),(b,y),S)
        for x,a,b in [(135,0,40),(150,20,40),(167,20,40),(140,20,35),(145,20,35),(155,15,20),(175,40,55)]:
            line((x,a),(x,b),S if x not in (140,145,155) else L)
        line((175,50),(185,50))
        text(120,47.5,CODE,7,maxw=105)
        text(180,52.5,"Вер.",2.5)
        text(180,45,"R8",3.5)
        for y,t in [(35,"Усилитель"),(27.5,"биопотенциалов"),(20,"Сборочный чертёж")]:
            text(100,y,t,5,maxw=66)
        for x,t in [(142.5,"Лит."),(158.5,"Масса"),(176,"Масштаб")]:
            text(x,37.5,t,2.5)
        text(176,27.5,"5:1",3.5)
        text(145,17.5,"Лист 1",2.5)
        text(170,17.5,"Листов 4",2.5)
    else:
        for x in (165,175):
            line((x,0),(x,15),S)
        line((165,10),(185,10))
        text(115,7.5,CODE,7,maxw=94)
        text(170,12.5,"Вер.",2.5)
        text(170,5,"R8")
        text(180,12.5,"Лист",2.5)
        text(180,5,"2")
    text(100,-2.5,"Копировал",2.5)
    text(160,-2.5,"Формат А"+str(sheet-1),2.5)
    c.restoreState()


class View:
    def __init__(self,x,y,scale,box):
        self.scale=scale
        self.x=x-scale*box[0]
        self.y=y+scale*box[1]
        self.bounds=box
        self.refs=set()
        x0,y0,x1,y1=box
        for r,p in sorted(parts.items()):
            if x0<=p.x<=x1 and y0<=p.y<=y1:
                self.refs.add(r)
                p.draw(self)

    def at(self,x,y):
        return self.x+x*self.scale,self.y-y*self.scale

    def leader(self,r,px,py,dx=0,dy=0):
        """Shelf centred at px, left or right edge follows pointing direction."""
        if r:
            assert r in self.refs and r in positions and r not in dnp, r
            p=parts[r]
            x,y=self.at(p.x+dx,p.y+dy)
        else:
            x,y=self.at(dx,dy)
        num=positions[r]
        assert num not in used, (num,r)
        used[num]=r
        dest=px+7 if x>px else px-7
        segs.append(((x,y),(dest,py),r))
        line((x,y),(dest,py),.3)
        # На малых чипах оставляем просвет и до линии корпуса, и до номера.
        radius=.50 if self.scale==5 and r.startswith(("R","C")) else .72
        dot(x,y,radius)
        line((px-7,py),(px+7,py),.3)
        text(px,py+4.8,num,7)


def dim(a,b,base,offset,label,vertical=False):
    if vertical:
        c.saveState()
        c.transform(0,1,1,0,0,0)
    for x,d in [(a,1),(b,-1)]:
        sign=1 if offset>base else -1
        line((x,base+sign*.8),(x,offset+sign*2))
        path=c.beginPath()
        path.moveTo(x,offset)
        path.lineTo(x+d*5,offset+.68)
        path.lineTo(x+d*5,offset-.68)
        path.close()
        c.drawPath(path,stroke=0,fill=1)
    line((a,offset),(b,offset))
    if vertical:
        c.restoreState()
        text(offset-4,(a+b)/2,label,5,angle=90)
    else:
        text((a+b)/2,offset+4,label,5)


def grid(x,y,widths,rows,step=9):
    h=len(rows)*step
    rect(x,y-h,sum(widths),h,S)
    for j in range(1,len(widths)):
        X=x+sum(widths[:j])
        line((X,y),(X,y-h))
    for i,items in enumerate(rows):
        if i:
            line((x,y-i*step),(x+sum(widths),y-i*step),S if i==1 else L)
        for j,item in enumerate(items):
            text(x+sum(widths[:j])+widths[j]/2,y-(i+.5)*step,item,3.5,maxw=widths[j]-2)


def num(value):
    return f"{value:.2f}".replace(".",",")


def notes(x,y):
    items=[
        "* Размеры для справок.",
        f"На плате {BOARD} установить 356 изделий по спецификации. Монтаж выполнить со стороны, показанной на главном виде.",
        "Обозначения на видах даны по проекту платы. Обозначения по схеме МГТУ.468731.362Э3 приведены в таблице 2.",
        "На первом этапе установить 216 изделий, на втором — 140. Состав этапов приведён в ведомости монтажа BOM_R8.csv.",
        "R263, R265, R363, R365, R463, R465, R507 и J9 не устанавливать. На этих местах показаны контактные площадки.",
        "Разъём J6 установить в один ряд отверстий. Для межрядного расстояния 25,40 мм использовать внешний ряд, для 22,86 мм — внутренний. До пайки проверить расстояние по ответной части. Показан вариант 25,40 мм.",
        "При установке совместить метки первых выводов с обозначениями на чертеже. Полосой на корпусах D1, D2, D4 и D5 показан катод.",
        "Варианты установки и способы пайки см. на листе 4. Проверить полярность, отсутствие перемычек и непропаев.",
        "Контрольные площадки TP и реперные знаки FID оставить свободными от припоя. Отдельных изделий на них не устанавливать.",
        "Положение отверстий крепления задано от верхней и левой кромок платы. Координаты приведены в таблице 1.",
        "На главном виде контрольные площадки TP показаны окружностями диаметром 1 мм, реперные знаки FID — окружностями с точкой в центре.",
        "На виде Е корпуса показаны упрощённо. Высота указана с выводами, без ответных частей соединителей. Вид К и изометрия приведены на листе 3.",
    ]
    issues=lint_tt(items)+check_code(CODE)
    assert not issues,issues
    for n,item in enumerate(items,1):
        words=(str(n)+". "+item).split()
        lines=[]
        row=""
        for word in words:
            new=(row+" "+word).strip()
            if row and font.stringWidth(new,3500/font.face.capHeight)>181:
                lines.append(row)
                row=word
            else:
                row=new
        lines.append(row)
        for i,row in enumerate(lines):
            text(x+(4 if i==0 else 0),y,row,3.5,align="left")
            y-=6.5
        y-=2
    assert y>61,y


def elevation():
    """Вид от нижней кромки. Высоты взяты из модели сборки в метрах."""
    import struct
    with (MODEL_DIR/"ADS1299_R8.glb").open("rb") as f:
        assert f.read(4)==b"glTF"
        f.seek(12)
        length,kind=struct.unpack("<II",f.read(8))
        doc=json.loads(f.read(length))
    nodes=doc["nodes"]

    def extent(index):
        node=nodes[index]
        # GLB KiCad смотрит по Y вверх, компоненты повернуты вокруг Y.
        q=node.get("rotation",[0,0,0,1])
        assert abs(q[0])+abs(q[2])<1e-8 and "matrix" not in node
        assert node.get("scale",[1,1,1])==[1,1,1]
        dy=node.get("translation",[0,0,0])[1]*1000
        limits=[extent(i) for i in node.get("children",[])]
        if "mesh" in node:
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                acc=doc["accessors"][prim["attributes"]["POSITION"]]
                limits.append((1000*acc["min"][1],1000*acc["max"][1]))
        return min(a for a,b in limits)+dy,max(b for a,b in limits)+dy

    indices={nodes[i]["name"]:i for i in nodes[doc["scenes"][0]["nodes"][0]]["children"]
             if nodes[i].get("name") in positions}
    assert set(indices)==set(positions)-{""}
    heights={}
    for ref,idx in indices.items():
        tx,ty,tz=nodes[idx]["translation"]
        p=parts[ref]
        assert abs(tx*1000-p.x)+abs(tz*1000-p.y)<.01,ref
        heights[ref]=[round(v-ty*1000,3) for v in extent(idx)]
    low=min(a for a,b in heights.values())
    high=max(b for a,b in heights.values())
    assert (low,high)==(-3.1,9.1)

    def body(x,y,w,h,stroke=.38):
        c.saveState()
        c.setFillGray(1)
        c.setLineWidth(stroke)
        c.rect(x,y,w,h,fill=1)
        c.restoreState()

    bx,by,s=95,41,5
    for ref in sorted(indices,key=lambda r:parts[r].y):
        p=parts[ref]
        x=bx+s*p.x
        y=by
        a,b=heights[ref]
        if ref.startswith("J"):
            for n,u,v,*_ in p.pads:
                if ref=="J6" and u< -1:
                    continue
                z=bx+s*p.real(u,v)[0]
                body(z-.32*s,by+a*s,.64*s,(b-a)*s if ref=="J8" else -a*s)
            if ref=="J6":
                body(x-1.27*s,y,55.88*s,b*s)
                continue
        coords=[p.real(*point)[0] for path in p.body for point in path]
        left=bx+min(coords)*s
        w=(max(coords)-min(coords))*s
        body(left,y,w,(2.54 if ref=="J8" else b)*s)
        if ref in ("J1","J2","J3","J4"):
            poly([(x+9.38*s,y+b*s),(x+9.38*s,y+2*s),
                  (x+13.48*s,y+2*s),(x+13.48*s,y+b*s)])
        elif ref in ("J5","J6"):
            line((left,y+1.25*s),(left+w,y+1.25*s))
    body(bx,by-1.5*s,157.3*s,1.5*s,S)
    # Направление взгляда и обозначение вынесенного вида.
    line((662,113),(662,143),.7)
    tip=c.beginPath()
    tip.moveTo(662,143)
    tip.lineTo(660.8,135)
    tip.lineTo(663.2,135)
    tip.close()
    c.drawPath(tip,fill=1,stroke=0)
    text(654,127,"Е",7)
    text(488,98,"Е",7)
    # В зазоре между выводами J3 и J4. Смотрим на оборот с сохранением
    # верхней кромки на виде К вверху, зеркально по X.
    line((675,10),(675,31.5),.7)
    tip=c.beginPath()
    tip.moveTo(675,31.5)
    tip.lineTo(673.8,23.5)
    tip.lineTo(676.2,23.5)
    tip.close()
    c.drawPath(tip,fill=1,stroke=0)
    text(655,17,"К (3)",7)
    hi=by+high*s
    lo=by+low*s
    line((bx+(121.5+27.96)*s+1,hi),(964,hi))
    line((bx+(6+21*2.54+.32)*s+1,lo),(964,lo))
    line((960,lo),(960,hi))
    text(956,(hi+lo)/2,num(high-low)+"*",5,angle=90)
    for yy,dy in [(lo,5),(hi,-5)]:
        path=c.beginPath()
        path.moveTo(960,yy)
        path.lineTo(959.32,yy+dy)
        path.lineTo(960.68,yy+dy)
        path.close()
        c.drawPath(path,stroke=0,fill=1)
    for yy,dy in [(by,5),(by-7.5,-5)]:
        line((882.5,yy),(908,yy))
        path=c.beginPath()
        path.moveTo(904,yy)
        path.lineTo(903.32,yy+dy)
        path.lineTo(904.68,yy+dy)
        path.close()
        c.drawPath(path,stroke=0,fill=1)
    line((904,27),(904,72))
    text(900,60,"1,50*",5,angle=90)


def first_sheet():
    frame(1)
    x,y=95,700
    w,h=157.3*5,110.11*5
    rect(x,y-h,w,h,.7)
    v=View(x,y,5,(0,0,157.3,110.11))
    assert len(v.refs)==419
    dim(x,x+w,y,771,"157,3*")
    dim(y-h,y,x+w,960,"110,11*",True)
    text(x+w/2,803,"Вид со стороны установки элементов",7)
    for r,dx,dy in [("MH1",14,-11),("MH2",15,10),("MH3",15,10),("MH4",-16,-12),("MH5",-15,-11)]:
        p=parts[r]
        X,Y=v.at(p.x,p.y)
        text(X+dx,Y+dy,r,3.5)
    for r,dest,off in [
        ("C181",564,(-.61,0)),("C145",493,(-.83,0)),("C150",454,(-1.3,0)),
        ("C152",428,(-1.3,.25)),("C153",405,(-.61,0)),("J5",289,(-.83,.77)),
        ("C602",217,(-.21,-.57))]:
        v.leader(r,49,dest,*off)
    for r,X,off in [
        ("C601",122,(-1.2,.53)),("R615",180,(.21,.61)),("R612",235,(-.2,.61)),
        ("R606",398,(.22,.61)),("J8",493,(.88,3.36))]:
        v.leader(r,X,114,*off)
    v.leader("J4",745,738,10.2,-5.1)
    v.leader("D405",925,655,1.0,.2)
    v.leader("U4",925,490,4.4,-2.5)
    v.leader("",925,297,138,84)
    # Области выносных элементов на втором листе.
    for title,(box,corner,u,vv,_) in DETAILS.items():
        a,b=v.at(box[0],box[1])
        d,e=v.at(box[2],box[3])
        c.setLineWidth(.33)
        c.roundRect(a,e,d-a,b-e,3)
        px,py=v.at(u,vv)
        ax,ay=[(a,b),(d,b-3),(d,e+3)][corner]
        line((ax,ay),(px,py))
        line((px,py),(px+19,py))
        text(px+9.5,py+4.4,title+" (2)",5)
    # Четыре одинаковых группы, позиция в спецификации общая.
    for i in range(1,5):
        xp,yp=v.at(parts[f"R{i}66"].x,51.55)
        c.setLineWidth(.23)
        c.roundRect(xp-3.1,yp-4.8,20.6,9.6,1)
        line((xp-3.1,yp),(xp-15,yp-19))
        line((xp-15,yp-19),(xp-27,yp-19))
        text(xp-21,yp-15,"Д"+str(i),3.5)
        tx=1000+95*((i-1)%2)
        ty=785-58*((i-1)//2)
        text(tx+29,ty+29,"Д"+str(i)+" (20:1)",5)
        window=(parts[f"R{i}66"].x-.62,51.55-.96,parts[f"R{i}69"].x+.62,51.55+.96)
        vi=View(tx-12.4,ty+19.2,20,window)
        assert vi.refs == {f"R{i}{j}" for j in range(66,70)}
        break_outline(tx-12.4,ty+19.2,82.4,38.4,.75)
        if i==1:
            vi.leader("R166",tx-24,ty-17,-.12,.39)
    text(999,676,"Таблица 1 — Отверстия крепления",3.5,align="left")
    grid(999,668,[54,44,44,43],[["Обозначение","X*, мм","Y*, мм","⌀*, мм"]]+
         [[r,num(p.x),num(p.y),num(p.pads[0][-1])] for r,p in sorted(parts.items()) if r.startswith("MH")],9)
    text(999,588,"Таблица 2 — Обозначения элементов",3.5,align="left")
    grid(999,580,[87,98],[
        ["На плате","На схеме Э3"],["U1–U7","DA1–DA7"],["U8","DD8"],["Y1","G1"],
        ["J1–J4, J8, J9","XP1–XP4, XP8, XP9"],["J5, J6","XS5, XS6"],
        ["D1","VD1"],["D2, D4, D5","HL2, HL4, HL5"],["FB1","L4"],
        ["D101–D105, D201–D205","VD101–VD105, VD201–VD205"],
        ["D301–D305, D401–D405","VD301–VD305, VD401–VD405"],
        ["TP с номером","X с тем же номером"],["C, L, R с номером","Обозначения совпадают"]],10)
    notes(999,402)
    elevation()
    check_leaders()
    c.showPage()


def break_outline(x,top,w,h,amplitude=1.25):
    """Замкнутая тонкая волнистая линия обрыва платы, размеры в мм листа."""
    points = [(x,top),(x+w,top),(x+w,top-h),(x,top-h),(x,top)]
    path=c.beginPath()
    path.moveTo(x,top)
    for (a,b),(u,v) in zip(points,points[1:]):
        length=math.hypot(u-a,v-b)
        steps=max(4,2*round(length/40))
        dx,dy=(u-a)/steps,(v-b)/steps
        nx,ny=-(v-b)/length,(u-a)/length
        for i in range(steps):
            amp=amplitude*(1 if i%2 else -1)*4/3
            path.curveTo(a+(i+1/3)*dx+amp*nx,b+(i+1/3)*dy+amp*ny,
                         a+(i+2/3)*dx+amp*nx,b+(i+2/3)*dy+amp*ny,
                         a+(i+1)*dx,b+(i+1)*dy)
    path.close()
    c.setLineWidth(.3)
    c.drawPath(path)


def detail(mark,x,y,title_y):
    box,_,_,_,desc=DETAILS[mark]
    x0,y0,x1,y1=box
    wide,high=(x1-x0)*10,(y1-y0)*10
    centre=x+wide/2
    text(centre,title_y,mark+" (1) (10:1)",7)
    text(centre,title_y-13,desc,5)
    break_outline(x,y,wide,high)
    view=View(x,y,10,box)
    for r in view.refs:
        p=parts[r]
        # Выводы J9 показаны без корпуса. Остальные корпуса не должны
        # уходить за границу выносного элемента при изменении платы.
        if r=="J9" or r.startswith("TP"):
            outline = [p.real(a+ox,b+oy) for _,a,b,w,h,d in p.pads
                       for ox in (-w/2,w/2) for oy in (-h/2,h/2)]
        else:
            outline = [p.real(*q) for path in p.body for q in path]
        assert outline and all(x0+.13 < a < x1-.13 and y0+.13 < b < y1-.13
                               for a,b in outline), (mark,r)
    return view


def second_sheet():
    frame(2)
    v=detail("А",65,480,565)
    for ref,px,py,dx,dy in [
        ("U6",103,509,-.38,-1.22),("R503",37,297,-.27,-.63),
        ("C508",37,357,-.77,0),("R504",37,329,-.62,.17),
        ("U7",449,417,.49,-.92),("U5",449,345,.59,-1.05),
        ("L1",449,370,1.2,-.8),("R502",449,292,.56,.25),
        ("C504",449,246,.56,.27),("R506",449,209,.25,.58),
        ("D2",449,151,.55,-.17),("L3",288,48,.94,.85),
        ("R505",350,48,.62,.27),("FB1",191,48,-.66,.35),
        ("D1",250,509,.33,-.57)]:
        v.leader(ref,px,py,dx,dy)
    v=detail("Б",532,519,565)
    for ref,px,py,dx,dy in [
        ("R620",496,488,-.64,-.16),("U8",590,534,.35,-.96),
        ("R623",707,534,.2,-.62),("D4",690,405,-.21,.56),("D5",785,405,.22,.52)]:
        v.leader(ref,px,py,dx,dy)
    v=detail("В",577.5,359,388)
    v.leader("Y1",496,345,-1.14,-.59)
    v.leader("R182",795,355,.58,-.2)
    g=detail("Г",570.75,235,268)
    for ref,px,py,dx,dy in [
        ("R125",524,238,-.15,-.57),("C127",496,197,-.6,0),
        ("C125",496,159,-.15,.59),("R165",795,209,.72,-.3),
        ("R163",795,167,.72,-.3),("R184",795,133,.58,.23),
        ("R162",795,83,.72,.26),("R180",496,38,-.20,.63),
        ("C180",636,23,.23,.60)]:
        g.leader(ref,px,py,dx,dy)
    text(43,27,"Числа внутри окружностей обозначают номера контрольных площадок TP.",3.5,align="left")
    text(43,17,"Границы выносных элементов А, Б, В, Г показаны на листе 1.",3.5,align="left")
    check_leaders()
    c.showPage()


def check_leaders():
    def cross(a,b,d):
        return (b[0]-a[0])*(d[1]-a[1])-(b[1]-a[1])*(d[0]-a[0])
    for idx,(a,b,ref) in enumerate(segs):
        for p,q,other in segs[:idx]:
            if cross(a,b,p)*cross(a,b,q)<0 and cross(p,q,a)*cross(p,q,b)<0:
                raise ValueError(f"Пересечение выносок {ref}, {other}")
    segs.clear()


def generate():
    global c,parts,positions,used,segs,dnp,font
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font",default=os.getenv("ESKD_FONT","C:/Windows/Fonts/GOST_BU.ttf"))
    parser.add_argument("--board",type=Path,default=BOARD_DIR/"ADS1299_R8.kicad_pcb")
    parser.add_argument("--out",type=Path,required=True)
    options=parser.parse_args()
    font=TTFont(FONT,options.font)
    pdfmetrics.registerFont(font)
    parts=read_pcb(options.board)
    bom={row[0]:row for row in table("BOM_R8.csv")}
    nets=table("NETS_R8.csv")
    sp=table("spec_positions.csv")
    positions={row[1]:int(row[0]) for row in sp}
    dnp={r for r,row in bom.items() if row[-1]=="0"}
    assert dnp=={"J9","R507","R263","R265","R363","R365","R463","R465"}
    assert len(bom)==364 and set(positions)-{""}==set(bom)-dnp
    assert {row[1] for row in sp if row[4]==BOARD}=={""} and positions[""]==1
    assert all(not row[1] or bom[row[1]][1]==row[2] for row in sp)
    assert all(r not in bom or bom[r][1]==e for r,e,*_ in nets)
    assert all(sum(row[-2]==stage for row in bom.values())==n for stage,n in [("1",216),("2",140)])
    assert set(bom)<=set(parts)
    assert len([r for r in parts if r.startswith("TP")])==47
    assert {(p.x,p.y) for p in (parts["J5"],parts["J6"])}=={(6,95),(6,69.6)}
    used,segs={},[]
    path=options.out/(CODE+".pdf")
    if path.resolve() in {(doc/(CODE+".pdf")).resolve() for doc in
                          [DOC, ROOT/"KD", BOM_DIR]}:
        raise ValueError("Для листов 1 и 2 выберите вспомогательную папку вне готового комплекта.")
    options.out.mkdir(parents=True,exist_ok=True)
    c=Canvas(str(path),pageCompression=1,invariant=1)
    c.setTitle(CODE+"  Усилитель биопотенциалов. Сборочный чертёж. R8")
    c.setAuthor("")
    first_sheet()
    second_sheet()
    missing=set(positions.values())-set(used)
    assert not missing,missing
    c.save()
    with pymupdf.open(path) as doc:
        assert len(doc)==2 and "Листов 4" in doc[0].get_text()
        for i,page in enumerate(doc,1):
            width,height=((1189,841),(841,594))[i-1]
            assert abs(page.rect.width/mm-width)<.01 and abs(page.rect.height/mm-height)<.01
            assert page.get_text().count(CODE)==2
            for x1,y1,x2,y2 in [(20,5,90,19),(width-125,height-60 if i==1 else height-20,
                                               width-20,height-45 if i==1 else height-5)]:
                # У PyMuPDF начало координат в верхнем левом углу листа.
                zone=pymupdf.Rect((x1-1)*mm,(y1-1)*mm,(x2+1)*mm,(y2+1)*mm)
                assert CODE in page.get_text(clip=zone), (i,zone)
            page.get_pixmap(dpi=96,colorspace=pymupdf.csGRAY).save(str(path.with_name(f"{CODE}-{i}.png")))
    print(path)
    print("Позиции",dict(sorted(used.items())))


if __name__=="__main__":
    generate()
