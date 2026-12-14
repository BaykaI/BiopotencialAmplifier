"""Первые листы СБ печатных узлов браслета R3. Python 3.11+, reportlab, pymupdf, GOST_BU.ttf.
Для полного выпуска используйте ../сборки.py. Для проверки первого листа передайте --out.
Размеры корпусов берутся из площадок и графики F.Fab проекта. Высоты отражают
габаритную модель R3. Координаты выносок относятся к утверждённой расстановке.
"""
import argparse
import csv
import json
import math
import os
import re
from pathlib import Path
import sys
sys.path.insert(0,str(Path(os.getenv("CODEX_HOME",Path.home()/".codex"))/"skills/gost-drafting/scripts"))
from normcheck import lint_tt, check_code
import pymupdf
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm

HERE=Path(__file__).resolve().parent
FONT="ESKD"
L=.25
S=.55
SCALE=10

def pair(src,key):
    return [float(v) for v in re.search(r"\("+key+r" ([^)]*)\)",src)[1].split()]


def read_pcb(path):
    source=path.read_text("utf8")
    edges=[g for g in re.findall(r"(?ms)^\t\(gr_(?:line|arc)\b.*?^\t\)$",source) if '"Edge.Cuts"' in g]
    pts={tuple(pair(b,k)) for b in edges for k in ("start","end")}
    w,h,rad=W/10,H/10,R/10
    assert pts=={(x,y) for x in (rad,w-rad) for y in (0,h)}|{(x,y) for x in (0,w) for y in (rad,h-rad)}
    assert len(edges)==8 and pair(source,"thickness")==[1.5]
    parts={}
    for b in re.findall(r'(?ms)^\t\(footprint .*?^\t\)$',source):
        ref=re.search(r'\(property "Reference" "([^"]+)"',b)[1]
        assert '(layer "F.Cu")' in b.split('(property')[0]
        x,y,a=(pair(b,"at")+[0])[:3]
        assert a%90==0
        body,pads=[],[]
        for obj in re.findall(r"(?ms)^\t\t\((?:fp_\w+|pad)\b.*?^\t\t\)$",b):
            if obj.startswith("\t\t(pad "):
                n=re.search(r'\(pad "([^"]*)"',obj)[1]
                if not n:
                    continue
                u,v=pair(obj,"at")[:2]
                pw,ph=pair(obj,"size")
                pads.append((n,u,v,pw,ph))
            elif '(layer "F.Fab")' in obj:
                body.extend(tuple(map(float,q.split())) for q in re.findall(r'\((?:start|end|xy) ([^)]*)\)',obj))
        assert ref not in parts
        parts[ref]=Part(ref,x,y,a,body,pads)
    return parts


def at(u,v):
    return X+SCALE*u,Y-SCALE*v


class Part:
    def __init__(self,r,u,v,a,body,pads):
        self.r,self.u,self.v,self.a=r,u,v,a
        self.x,self.y=at(u,v)
        self.pads=pads
        self.ca=round(math.cos(math.radians(a)))
        self.sa=round(math.sin(math.radians(a)))
        if body:
            self.w=max(i for i,j in body)-min(i for i,j in body)
            self.h=max(j for i,j in body)-min(j for i,j in body)
            self.wx,self.hy=(self.h,self.w) if self.sa else (self.w,self.h)
            self.wx*=SCALE
            self.hy*=SCALE
        else:
            assert r.startswith(("J","FID","TP","TH"))
            self.wx=self.hy=0

    def point(self,u,v):
        return at(self.u+u*self.ca+v*self.sa,self.v+v*self.ca-u*self.sa)

    def draw(self):
        r,x,y=self.r,self.x,self.y
        if r.startswith("FID"):
            dot(x,y,5,False,.3)
            dot(x,y,1.3)
            block(r,x,y,10,10)
            return
        if r.startswith("TP"):
            dot(x,y,5,False,.38)
            label(r,x,y,r[2:],2.5)
            block(r,x,y,10,10)
            return
        if not self.wx:
            for n,u,v,pw,ph in self.pads:
                px,py=self.point(u,v)
                if main:
                    rect(px-5*pw,py-5*ph,10*pw,10*ph,.36)
                    label(r,px,py,(r if r=="J3" else r+"."+n),2.5,mw=pw*10-1.6)
                else:
                    if n=="1":
                        rect(px-5*pw,py-5*ph,10*pw,10*ph,.4)
                    else:
                        dot(px,py,pw*5,False,.4)
                    dot(px,py,3.75 if r=="TH1" else 4.5,False,.33)
                    dot(px,py,1.9)
                block(r,px,py,pw*10,ph*10)
            if not main:
                label(r,x+(12.5 if r=="J3" else 1 if r=='TH1' else 10),y+(13 if r!='J2' else 12),r,3.5)
            return
        w,h=self.w/2,self.h/2
        chip=r.startswith(("U","Q","Y")) or (main and r.startswith("D") and len(r)>3 and r!="D105")
        diode=(r.startswith(("D","HL")) and not chip)
        wirelegs=r.startswith(("Q","U")) and not (r in ("U8","U9") or (not main and r=="U1"))
        if wirelegs:
            for n,u,v,pw,ph in self.pads:
                if n=="11" and r=="U6":
                    continue
                dist=.11 if w>3 else .135
                if abs(u)>w:
                    coords=[(math.copysign(w,u),v-dist),(u,v-dist),(u,v+dist),(math.copysign(w,u),v+dist)]
                elif abs(v)>h:
                    coords=[(u-dist,math.copysign(h,v)),(u-dist,v),(u+dist,v),(u+dist,math.copysign(h,v))]
                else:
                    continue
                poly([self.point(*q) for q in coords],.27)
        if not main and r=="J1":
            for n,u,v,pw,ph in self.pads:
                if n=="SH":
                    continue
                px,py=self.point(u,v)
                rect(px-pw*4,py+.32*10,pw*8,ph*4,.3)
        corners=[(-w,-h),(w,-h),(w,h),(-w,h),(-w,-h)]
        poly([self.point(*q) for q in corners],.4)
        block(r,x,y,self.wx,self.hy)
        if main and r=="U9":
            rect(x-77,y-67,105,134,.42)
            line((x+30,y-70),(x+30,y+70),.26,(6,1,.6,1))
            for n,u,v,pw,ph in self.pads:
                if abs(u)>7 or abs(v)>6.95:
                    px,py=self.point(u,v)
                    if abs(v)>6.95:
                        rect(px-3.5,py if v<0 else py-7.5,7,7.5,.34)
                    elif abs(u)>7:
                        rect(px-7.5 if u<0 else px,py-3.5,7.5,7,.34)
            label(r,x-24.5,y,r,7)
            label(r,x+55,y,"Антенна",3.5,90)
            dot(x+8,y+62,1.65)
            return
        if chip:
            n,u,v,pw,ph=next(a for a in self.pads if a[0]=="1")
            d=.18 if w<.6 else .27 if w<1 else .36 if w<=2 else .8
            px,py=self.point(math.copysign(w-d,u),math.copysign(h-d,v))
            dot(px,py,min(d*4.3,2.4))
            protected.append((r,px,py,d*8.6,d*8.6))
        if diode:
            cathode=next(u for n,u,v,pw,ph in self.pads if n=="1")
            u=math.copysign(w-min(.25,w*.22),cathode)
            line(self.point(u,-h),self.point(u,h),min(1.35,w*1.6))
        if r=="J1" and not main:
            label(r,x,y,r,5)
            return
        angle=90 if self.hy>self.wx*1.10 else 0
        if chip and not r.startswith("D"):
            angle=0
        maxw=(self.hy if angle else self.wx)-2.5
        size=7 if main and r in ("U1","U2") else 5 if min(self.wx,self.hy)>=19 else 3.5 if min(self.wx,self.hy)>=7.4 else 2.5
        if r=="D105":
            size=2.5
        if diode:
            x,y=self.point(-math.copysign(min(.13,w*.14),cathode),0)
            maxw-=min(3,w*3.5)
        if r.startswith('D') and chip:
            maxw-=3
        if size==2.5 and r in markers:
            mx,my=markers[r]
            if angle:
                y+=math.copysign(.64,y-my)
            else:
                x+=math.copysign(.64,x-mx)
            maxw=min(maxw,6.45)
        label(r,x,y,r,size,angle,maxw)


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
        text(offset-2.8,(a+b)/2,label,3.5,angle=90)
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


def block(r,x,y,w,h):
    bodies.append((r,x,y,w,h))

def label(r,x,y,s,h,angle=0,mw=999):
    width=min(mw,font.stringWidth(s,h*1000/font.face.capHeight))
    w,t=(h,width) if angle else (width,h)
    protected.append((r,x,y,w,t))
    text(x,y,s,h,angle=angle,maxw=mw)


def frame():
    c.setPageSize((page_w*mm,page_h*mm))
    c.scale(mm,mm)
    c.setLineJoin(1)
    c.setLineCap(1)
    w,h=page_w,page_h
    rect(20,5,w-25,h-10,.7)
    rect(20,h-19,70,14,.7)
    text(55,h-12,CODE,5,angle=180,maxw=66)
    y=5
    for height,label_ in [(25,"Инв. № подл."),(35,"Подп. и дата"),(25,"Взам. инв. №"),
                         (25,"Инв. № дубл."),(35,"Подп. и дата")]:
        rect(8,y,12,height,S)
        line((13,y),(13,y+height),S)
        text(10.5,y+height/2,label_,2.5,angle=90,maxw=height-1)
        y+=height
    c.saveState()
    c.translate(w-190,5)
    rect(0,0,185,55,S)
    for x in [7,17,40,55,65]:
        line((x,30 if x==7 else 0),(x,55),S)
    for a in range(5,55,5):
        line((0,a),(65,a),S if a in (30,35) else L)
    for x,t in [(3.5,"Изм."),(12,"Лист"),(28.5,"№ докум."),(47.5,"Подп."),(60,"Дата")]:
        text(x,32.5,t,2.5)
    for i,desc in enumerate(["Разраб.","Пров.","Т. контр.","","Н. контр.","Утв."]):
        text(8.5,27.5-i*5,desc,2.5,maxw=15)
    for a,b,y in [(65,185,40),(65,185,15),(135,185,20),(135,185,35)]:
        line((a,y),(b,y),S)
    for x,a,b in [(135,0,40),(150,20,40),(167,20,40),(140,20,35),(145,20,35),(155,15,20),(175,40,55)]:
        line((x,a),(x,b),S if x not in (140,145,155) else L)
    line((175,50),(185,50))
    text(120,47.5,CODE,7,maxw=105)
    text(180,52.5,"Вер.",2.5)
    text(180,45,"R3",3.5)
    if main:
        text(100,35,"Усилитель биопотенциалов",5,maxw=66)
        text(100,27.5,"наручный",5,maxw=66)
    else:
        text(100,33,"Устройство зарядное",5,maxw=66)
    text(100,20,"Сборочный чертёж",5,maxw=66)
    for x,t in [(142.5,"Лит."),(158.5,"Масса"),(176,"Масштаб")]:
        text(x,37.5,t,2.5)
    text(176,27.5,"10:1",3.5)
    text(145,17.5,"Лист 1",2.5)
    text(170,17.5,"Листов 3",2.5)
    text(100,-2.5,"Копировал",2.5)
    text(160,-2.5,"Формат А1" if main else "Формат А2",2.5)
    c.restoreState()


def front():
    base=66 if main else 36
    edge=base-15
    def body(a,b,h):
        c.saveState()
        c.setFillColorRGB(1,1,1)
        c.setLineWidth(.36)
        c.rect(a,base,b-a,h,stroke=1,fill=1)
        c.restoreState()
    if not main:
        for ref in ("TH1","J2","J3"):
            p=parts[ref]
            for n,u,v,pw,ph in p.pads:
                px,_=p.point(u,v)
                rect(px-1.6,edge-7,3.2,7,.35)
        for u in (-4.32,4.32):
            a=parts["J1"].x+10*u
            rect(a-1.6,edge-4,3.2,4,.35)
    rect(X,edge,W,15,S)
    for ref,pt in sorted(parts.items(),key=lambda z:z[1].v):
        if ref not in positions or not pt.wx:
            continue
        if main and ref=="U9":
            body(pt.x-77,pt.x+28,22)
            body(pt.x-80,pt.x+80,7.8)
        elif not main and ref=="J1":
            c.saveState()
            c.setFillColorRGB(1,1,1)
            c.setLineWidth(S)
            c.roundRect(pt.x-44.7,base,89.4,32.6,14,stroke=1,fill=1)
            c.setLineWidth(.35)
            c.roundRect(pt.x-42.3,base+3,84.6,26.6,12,stroke=1)
            rect(pt.x-33,base+13.8,66,5,.34)
            c.restoreState()
        else:
            body(pt.x-pt.wx/2,pt.x+pt.wx/2,10*heights[ref])
    if main:
        dim(edge,base,X,X-18,"1,50*",True)
        dim(edge,base+22,X+W,X+W+18,"3,70*",True)
        line((parts["U9"].x+28,base+22),(X+W,base+22))
    else:
        dim(edge,base,X,X-10,"1,50*",True)
        dim(edge-7,base+32.6,X,X-17,"5,46*",True)
        line((X,edge-7),(parts["TH1"].x-2,edge-7))
        line((X,base+32.6),(parts["J1"].x-26,base+32.6))
    # Взгляд со стороны пайки. На листе 2 направление X отражено.
    u=330 if main else 259
    tip=edge-2
    tail=tip-(21 if main else 12)
    line((u,tail),(u,tip),.55)
    path=c.beginPath()
    path.moveTo(u,tip)
    path.lineTo(u-1.0,tip-6)
    path.lineTo(u+1.0,tip-6)
    path.close()
    c.drawPath(path,stroke=0,fill=1)
    text(u+6,(tip+tail)/2,"К (2)",5,align="left")


def notes():
    box_x,box_w=(654,174) if main else (444,136)
    if main:
        rows=[["На плате","На схеме Э3"],["U1, U2, U5…U7","DA1, DA2, DA5…DA7"],["U8, U9, Y1","DD8, A1, G1"],["D, Q","VD, VT"],["FB1","L2"],["J1…J5","X1…X5"],["TP301…TP310","X301…X310"],["C, R, L1","C, R, L1"]]
        text(box_x,548,"Таблица 1 — Обозначения элементов",3.5,align="left")
        grid(box_x,541,[78,96],rows,10)
        contacts=[["Площадки","Назначение"],["J1, J2","Входы каналов 1…8 и 9…16"],["J3","Выход смещения"],["J4.1, J4.2","Питание, общий провод"],["J5.1…J5.5","Интерфейс программирования"]]
        text(box_x,431,"Таблица 2 — Подключение",3.5,align="left")
        grid(box_x,424,[58,116],contacts,10)
        items=[
            "* Размеры для справок.",
            "Монтаж выполнять по схеме электрической принципиальной "+CODE[:-2]+"Э3 и спецификации "+CODE[:-2]+".",
            "На плату "+BOARD+" установить 198 изделий со стороны, показанной на главном виде. Участки печатного монтажа условно не показаны.",
            "Номера на полках выносок соответствуют позициям спецификации. Буквенно-цифровые обозначения на виде соответствуют проекту платы. Обозначения на схеме приведены в таблице 1.",
            "Ориентацию корпусов U1, U2, U5…U9, Y1 и защитных сборок D101…D104, D201…D204 проверить по меткам вывода 1. Полосы на D1 и D105 показывают катод.",
            "Варианты установки и способы пайки приведены на листе 3. Скрытые контакты модуля U9 и теплоотводящую площадку U6 проверить после оплавления.",
            "Площадки J1…J5 входят в состав платы. На каждой площадке указаны обозначение группы и номер контакта. Отдельных соединителей на них не устанавливать.",
            "При соединении плат подключить контакт J3.1 зарядного устройства к J4.1, контакт J3.2 к J4.2. Изоляцию проводов закрепить в корпусе.",
            "На площадках для контроля указана числовая часть обозначения TP. Реперы показаны окружностями с точкой в центре. Оставить эти площадки свободными от припоя.",
            "В зоне антенны U9 не размещать проводов и металлических деталей. Проверить зазор между экраном модуля и крышкой корпуса.",
            "Высота узла дана по габаритной модели с экраном U9 без проводов. Корпуса показаны упрощённо. Вид К и изометрия приведены на листе 2.",
            "Проверить качество паяных соединений, отсутствие перемычек и полярность подключения питания."
        ]
        anchor=355
    else:
        rows=[["На плате","На схеме Э3"],["U, Q, D","DA, VT, VD"],["J1, J2, J3","XS1, XP2, X3"],["F1, TH1","FU1, RK1"],["C, R, HL","C, R, HL"]]
        text(box_x,389,"Таблица 1 — Обозначения элементов",3.5,align="left")
        grid(box_x,382,[68,68],rows,9)
        items=[
            "* Размеры для справок.",
            "Монтаж выполнять по схеме "+CODE[:-2]+"Э3 и спецификации "+CODE[:-2]+".",
            "На плату "+BOARD+" установить 44 компонента поверхностного монтажа. Печатные проводники условно не показаны.",
            "Номера на полках соответствуют позициям спецификации. Обозначения на виде соответствуют проекту платы.",
            "Ориентацию U1…U3 и Q1…Q6 сверить по меткам первого вывода. Полосы на диодах и светодиодах показывают катод.",
            "Варианты установки и способы пайки приведены на листе 3. Припаять опоры J1 и теплоотводящую площадку U1.",
            "Вручную припаять кабель J2, жгут J3 и выводы TH1. Показаны места их подключения. Квадратная площадка обозначает контакт 1.",
            "Положительный провод подключить к контакту 1, общий к контакту 2 кабеля J2 и жгута J3. Проверить полярность. Жгут J3 подключить к J4 платы усилителя.",
            "Головку TH1 установить в тепловом контакте с ячейкой через изолирующую прокладку. Соединения выводов изолировать раздельно.",
            "Габариты даны с обрезанными выводами, без жгутов и головки TH1. Вид К и изометрия приведены на листе 2.",
            "Проверить паяные соединения, посадку J1 в корпусе и совмещение HL1, HL2 со световодами."
        ]
        anchor=321
    issues=lint_tt(items)+check_code(CODE)
    assert not issues,issues
    ym=anchor
    for n,item in enumerate(items,1):
        row=""
        rows=[]
        for word in (str(n)+". "+item).split():
            candidate=(row+" "+word).strip()
            if row and font.stringWidth(candidate,3500/font.face.capHeight)>box_w-5:
                rows.append(row)
                row=word
            else:
                row=candidate
        rows.append(row)
        for i,s in enumerate(rows):
            text(box_x+(4 if i==0 else 0),ym,s,3.5,align="left")
            ym-=6.3
        ym-=1.75
    print(CODE,"Низ требований",ym)
    assert ym>=61


def checkpath(a,b,p,q):
    def orient(u,v,w):
        return (v[1]-u[1])*(w[0]-u[0])-(v[0]-u[0])*(w[1]-u[1])
    return orient(a,b,p)*orient(a,b,q)<0 and orient(p,q,a)*orient(p,q,b)<0


def hit(a,b,box):
    _,x,y,w,h=box
    low,high=0,1
    for start,finish,mid,width in zip(a,b,[x,y],[w,h]):
        if abs(start-finish)<1e-8:
            if abs(mid-start)>width/2+.24:
                return False
            continue
        limits=[(mid-start+s*(width/2+.24))/(finish-start) for s in [-1,1]]
        low=max(low,min(limits))
        high=min(high,max(limits))
    return low<=high


def leaders(mode):
    mapping=json.loads((HERE/"sb_leaders.json").read_text("utf8"))
    placements=mapping[mode]
    ids=[positions[r] for r,*_ in placements]
    assert set(ids)==set(positions.values()) and len(ids)==len(set(ids))
    drawn=[]
    for r,x,y,u,v in placements:
        a=(x,y)
        b=(u+(5.5 if x>u else -5.5),v)
        assert not r or any(name==r and abs(px-x)<w/2 and abs(py-y)<h/2
                            for name,px,py,w,h in bodies),r
        if not main and r in ("J2","J3","TH1"):
            # У круглого контакта углы описанного квадрата лежат за медью.
            ok=False
            for n,du,dv,pw,ph in parts[r].pads:
                px,py=parts[r].point(du,dv)
                dr=math.hypot(x-px,y-py)
                ext=max(abs(x-px),abs(y-py)) if n=="1" else dr
                if dr > (3.75 if r=="TH1" else 4.5)+.56 and ext+.56 < 5*min(pw,ph):
                    ok=True
            assert ok,("Конец выноски вне кольца",r,x,y)
        bends={"Y1":[(331,457),(316,482)],"R605":[(444,248)]} if main else {}
        points=[a,*bends.get(r,[]),b]
        for q,p in zip(points,points[1:]):
            for other,s,t,ox,oy in drawn:
                assert not checkpath(q,p,s,t),('Пересечение выносок',r,other)
                assert abs(u-ox)>=12 or abs(v-oy)>=9,('Пересечение полок',r,other)
            for box in bodies:
                assert box[0]==r or not hit(q,p,box),('Выноска касается детали',r,box[0])
            for box in protected:
                assert not hit(q,p,box),('Выноска касается текста',r,box)
        poly(points,.30)
        line((u-5.5,v),(u+5.5,v),.30)
        dot(x,y,.56)
        text(u,v+3.62,str(positions[r]),5)
        drawn.extend((r,q,p,u,v) for q,p in zip(points,points[1:]))

def render(mode,pcb,out,position_file):
    global markers,main,CODE,BOARD,W,H,R,X,Y,page_w,page_h,parts,c,positions,bodies,protected,heights
    main=mode=="main"
    CODE="МГТУ.468731.373СБ" if main else "МГТУ.436431.375СБ"
    BOARD="МГТУ.758753.372" if main else "МГТУ.758752.374"
    page_w,page_h=(841,594) if main else (594,420)
    W,H,R,X,Y=(540,380,15,72,514) if main else (360,260,10,42,364)
    pcb_path=pcb/("Wrist_EMG16_R3.kicad_pcb" if main else BOARD+".kicad_pcb")
    markers={r:(x,y) for r,x,y,u,v in json.loads((HERE/"sb_leaders.json").read_text("utf8"))[mode]}
    parts=read_pcb(pcb_path)
    rows=list(csv.DictReader(position_file.read_text("utf-8-sig").splitlines(),delimiter=";"))
    positions={row["ref"]:int(row["position"]) for row in rows}
    assert len(positions)==len(rows)==(199 if main else 48)
    assert rows[0]["part"]==BOARD
    contacts={"J1","J2","J3","J4","J5",*(f"TP{i}" for i in range(301,311))} if main else set()
    assert set(parts)==set(positions)-{""}|contacts|{"FID1","FID2","FID3"}
    spec=json.loads((HERE/"sb_geometry.json").read_text("utf8"))[mode]
    for ref,pt in parts.items():
        assert spec[ref][:3]==[pt.u,pt.v,pt.a],ref
    heights={ref:q[3] for ref,q in spec.items()}
    pdf=out/(CODE+".pdf")
    c=Canvas(str(pdf),pageCompression=1,invariant=1)
    c.setTitle(CODE+" · Сборочный чертёж · R3")
    c.setAuthor("")
    frame()
    bodies=[]
    protected=[]
    c.setLineWidth(S)
    c.roundRect(X,Y-H,W,H,R,stroke=1)
    for r,pt in parts.items():
        pt.draw()
    text(X+W/2,577 if main else 406,"Вид со стороны установки элементов",5)
    dim(X,X+W,Y,Y+(43 if main else 29),"54*" if main else "36*")
    dim(Y-H,Y,X if main else X+W,33 if main else 433,"38*" if main else "26*",True)
    front()
    notes()
    leaders(mode)
    c.showPage()
    c.save()
    preview=out/"preview"
    preview.mkdir(exist_ok=True)
    with pymupdf.open(pdf) as doc:
        page=doc[0]
        tx=page.get_text().replace(" ","")
        assert tx.count(CODE)>=2
        refs=set(re.findall(r"^(?:C|R|L|U|D|Q|Y|J|F|FB|HL|TH)\d+$",tx,re.M))
        assert not set(positions)-refs-{""},set(positions)-refs-{""}
        page.get_pixmap(dpi=145,alpha=False).save(preview/(CODE+".png"))
    print(CODE,len(positions)-1,"изделий",len(set(positions.values())),"позиций")


if __name__=="__main__":
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--root",type=Path,default=HERE.parents[2],help="Корень репозитория")
    arg.add_argument("--input-r3",type=Path,help="Исходный каталог R3 при раздельной сборке")
    arg.add_argument("--out",type=Path,required=True,help="Временный каталог для первых листов")
    arg.add_argument("--font",default=os.getenv("ESKD_FONT","C:/Windows/Fonts/GOST_BU.ttf"))
    args=arg.parse_args()
    font=TTFont(FONT,args.font)
    pdfmetrics.registerFont(font)
    for mode,name in [("main","Браслет"),("charger","Зарядка")]:
        pcb=args.input_r3/mode if args.input_r3 else args.root/"PCB"/name
        out=args.out/("board-"+mode)
        out.mkdir(parents=True,exist_ok=True)
        pos=out/"spec_positions.csv" if args.input_r3 else args.root/"Документация"/name/"spec_positions.csv"
        render(mode,pcb,out,pos)
