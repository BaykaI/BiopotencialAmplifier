"""Структура, функциональные процессы и состав усилителя на ADS1299."""
from io import BytesIO
from pathlib import Path
import math
import os
import sys

from designations import ASSEMBLY, BOARD, OUTPUT
import json
from parts import pins, values, items

os.environ["MPLBACKEND"] = "Agg"
os.environ.setdefault("ESKD_FONT", "C:/Windows/Fonts/GOST_BU.ttf")
sys.path.insert(0, str(Path.home() / ".codex/skills/gost-drafting/scripts"))
import eskd as E
import ugo as U
import normcheck as N
import matplotlib
import matplotlib.pyplot as plt
import pymupdf as fitz

matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["pdf.compression"] = 9
titles = {
    "Э1": "Схема электрическая\nструктурная",
    "Э2": "Схема электрическая\nфункциональная",
    "Э3": "Схема электрическая\nпринципиальная",
    "Е1": "Схема деления изделия\nна составные части",
}


def create(kind, fmt):
    code = ASSEMBLY + kind
    assert not N.check_code(code)
    return E.Sheet(fmt, title="Усилитель биопотенциалов\n"+titles[kind],
                   code=code, scale="", form="1", sheets="1")


def finish(sh, kind):
    errors = sh.check()
    print(kind, "Проверка графики", len(errors), *errors[:25], sep="\n")
    print("Терминология:", N.lint_sheet(sh)[:8])
    name = ASSEMBLY + kind
    path = OUTPUT / (name + ".pdf")
    sh.fig.savefig(path, metadata={"Title": name + ". " + titles[kind].replace("\n", " ")})
    plt.close(sh.fig)


def block(sh, x0, y0, x1, y1, name, size=3.5):
    U.block(sh, x0, y0, x1-x0, y1-y0, name, size=size/3.5)


def text(sh, x, y, label, size=3.5, ha="center"):
    sh.text(x, y, label, ha=ha, size=size/3.5)


def path(sh, *points):
    for p,q in zip(points,points[1:]):
        if p!=q:
            assert p[0]==q[0] or p[1]==q[1]
            sh.line(p,q,U.LW)


def flow(sh, *points):
    path(sh, *points)
    prev, tip = points[-2:]
    sh.arrow(tip, (tip[0]-prev[0],tip[1]-prev[1]), L=3.5, Wd=1.35)


def junction(sh, x, y):
    sh.dot((x,y),.7)


def structural():
    sh = create("Э1","A3")
    block(sh,33,208,88,254,"Входы электродов\nXP1–XP4\n4 группы по 8 каналов")
    block(sh,116,208,172,254,"Защита входов\nи фильтрация\n32 пары цепей")
    block(sh,200,208,265,254,"Усиление и аналого-\nцифровое преобразование\nDA1–DA4\n4 × ADS1299")
    block(sh,328,208,402,254,"Связь с модулем\nуправления ESP32-S3\nXS5")
    flow(sh,(88,231),(116,231))
    flow(sh,(172,231),(200,231))
    flow(sh,(265,241),(328,241))
    text(sh,296.5,246,"Данные, готовность")
    flow(sh,(328,220),(265,220))
    text(sh,296.5,225,"Управление")
    flow(sh,(60,254),(60,269),(232.5,269),(232.5,254))
    text(sh,148,274,"Общий опорный вход SRB1")
    flow(sh,(215,208),(215,191),(48,191),(48,208))
    text(sh,132,196,"Смещение электродов от DA1")
    block(sh,115,128,175,161,"Тактовый генератор\nG1\n2,048 МГц")
    flow(sh,(175,147),(244,147),(244,208))
    text(sh,203,152,"Синхронизация")
    flow(sh,(345,208),(345,177),(145,177),(145,161))
    text(sh,296,182,"Разрешение генерации")
    block(sh,328,73,402,140,"Связь с модулем\nуправления ESP32-S3\nXS6")
    block(sh,210,110,282,135,"Датчик движения\nDD8")
    block(sh,210,73,282,98,"Индикация состояния\nHL4, HL5")
    flow(sh,(328,128),(282,128))
    flow(sh,(282,116),(328,116))
    text(sh,305,132.5,"Опрос")
    text(sh,305,120.5,"Данные")
    flow(sh,(328,85),(282,85))
    text(sh,305,90,"Индикация")
    flow(sh,(380,208),(380,159),(274,159),(274,135))
    text(sh,327,164,"Питание датчика от XS5, 3,3 В")
    block(sh,33,120,88,155,"Ввод питания 5 В\nXS5 или XP8 с R507")
    block(sh,33,65,88,95,"Фильтрация питания\nL4")
    flow(sh,(60,120),(60,95))
    block(sh,33,21,88,45,"Индикация питания\nHL2")
    flow(sh,(60,65),(60,45))
    block(sh,115,70,181,99,"Преобразователь и\nстабилизатор DA5, DA6")
    block(sh,115,21,181,50,"Стабилизатор DA7\n3,3 В")
    path(sh,(88,85),(101,85))
    junction(sh,101,85)
    flow(sh,(101,85),(115,85))
    flow(sh,(101,85),(101,35),(115,35))
    flow(sh,(181,85),(198,85),(198,64))
    text(sh,198,58,"AVDD")
    text(sh,198,52,"DA1–DA4",2.5)
    flow(sh,(181,35),(202,35))
    text(sh,206,35,"DVDD",3.5,"left")
    text(sh,203,28,"DA1–DA4, G1",2.5)
    finish(sh,"Э1")


def resistor(sh, x, y, ref, value):
    U.resistor(sh,(x-8,y),lead=3)
    text(sh,x,y+6,ref+" "+value)


def shunt_cap(sh,x,y,ref,amount):
    junction(sh,x,y)
    path(sh,(x,y),(x,y-3))
    U.capacitor(sh,(x,y-3),ang=-90,lead=3)
    path(sh,(x,y-10.5),(x,y-16))
    zero(sh,x,y-16)
    text(sh,x+6,y-5,ref,3.5,"left")
    text(sh,x+6,y-11,amount,3.5,"left")


def zero(sh,x,y):
    path(sh,(x-3,y),(x+3,y))
    text(sh,x-5,y,"0 В",2.5,"right")


def functional():
    sh = create("Э2","A2")
    text(sh,30,397,"Вход канала 1",5,"left")
    text(sh,200,405,"DA1 ADS1299",5,"left")
    text(sh,475,405,"Восемь каналов с общим тактированием",3.5,"right")
    sh.rect(195,280,285,117.5,.35,track=False,ls=E.LS_CENTER)
    block(sh,30,336,65,390,"XP1\nЭлектроды")
    block(sh,70,294,118,322,"VD101\nЗащита входов")
    path(sh,(94,294),(94,286))
    zero(sh,94,286)
    block(sh,205,336,241,388,"Входной\nкоммутатор")
    for k,y in enumerate((377.5,350)):
        tap=80+25*k
        path(sh,(65,y),(119.5,y))
        path(sh,(tap,y),(tap,322))
        junction(sh,tap,y)
        text(sh,70,y+4.5,str(k+1))
        resistor(sh,127.5,y,"R"+str(101+k),"4,99 кОм")
        flow(sh,(135.5,y),(205,y))
        shunt_cap(sh,147,y,"C"+str(101+k),"220 пФ")
        text(sh,183,y+5,("16 IN1P","15 IN1N")[k])
    junction(sh,174,377.5)
    junction(sh,174,350)
    path(sh,(174,377.5),(174,367.5))
    U.capacitor(sh,(174,367.5),ang=-90,lead=3)
    path(sh,(174,360),(174,350))
    for j,t in enumerate(("C103","10 нФ","C0G")):
        text(sh,179,370-4.6*j,t,2.5,"left")
    block(sh,257,336,302,388,"Усилитель с\nпрограммируемым\nкоэффициентом\nусиления")
    block(sh,318,336,357,388,"Сигма-дельта\nмодулятор")
    block(sh,373,336,411,388,"Цифровой\nфильтр")
    block(sh,427,336,470,388,"Интерфейс\nобмена\nданными")
    for x1,x2 in [(241,257),(302,318),(357,373),(411,427)]:
        flow(sh,(x1,362),(x2,362))
    text(sh,419,368,"24 бит",2.5)
    block(sh,375,290,470,322,"Выбор преобразователя, запуск,\nсброс и тактирование")
    flow(sh,(448,322),(448,336))
    flow(sh,(390,322),(390,329),(339,329),(339,336))
    block(sh,527,248,578,390,"XS5\nОбмен с модулем\nESP32-S3")
    for y, desc, forward in [(377.5,"Данные",True),(360,"Команды",False),(342.5,"Готовность",True),
                             (312.5,"Управление",False),(295,"Выбор АЦП",False)]:
        a,b = (470,y),(527,y)
        flow(sh,a,b) if forward else flow(sh,b,a)
        text(sh,498.5,y+5,desc)
    block(sh,30,215,65,273,"XP1\nОпорный вход\nи смещение")
    path(sh,(65,263),(119.5,263))
    text(sh,70,268,"17")
    resistor(sh,127.5,263,"R165","4,99 кОм")
    flow(sh,(135.5,263),(218,263),(218,336))
    shunt_cap(sh,151,263,"C181","1 нФ")
    text(sh,212,303,"17",2.5)
    text(sh,234,316,"SRB1")
    text(sh,97,253,"По одной цепи на разъём",2.5)
    block(sh,205,207,285,242,"DA1\nУсилитель смещения")
    flow(sh,(278,336),(278,242))
    text(sh,285,298,"Сигналы выбранных",3.5,"left")
    text(sh,285,291,"каналов",3.5,"left")
    text(sh,198,229,"63")
    path(sh,(205,224),(163,224))
    resistor(sh,155,224,"R162","0 Ом")
    path(sh,(147,224),(104,224))
    resistor(sh,96,224,"R163","100 кОм")
    flow(sh,(88,224),(65,224))
    text(sh,70,229,"18")
    text(sh,126,217,"BIAS_DRV")
    junction(sh,184,224)
    path(sh,(184,224),(184,175),(213,175))
    path(sh,(184,193),(213,193))
    junction(sh,184,193)
    resistor(sh,221,193,"R180","392 кОм")
    U.capacitor(sh,(216.25,175),lead=4)
    path(sh,(213,175),(216.25,175))
    text(sh,221,167,"C180 10 нФ")
    path(sh,(225.75,175),(266,175),(266,207))
    path(sh,(229,193),(266,193))
    junction(sh,266,193)
    text(sh,272,201,"61")
    text(sh,286,186,"Обратная связь")
    block(sh,352,214,419,246,"G1\nГенератор 2,048 МГц")
    flow(sh,(390,246),(390,290))
    text(sh,397,263,"Через R185, 33 Ом",3.5,"left")
    flow(sh,(527,260),(495,260),(495,230),(419,230))
    text(sh,455,235,"Разрешение")
    block(sh,352,164,419,197,"DD8 LSM6DSO\nУскорение и угловая\nскорость")
    block(sh,527,149,578,197,"XS6\nОбмен с модулем\nESP32-S3")
    flow(sh,(419,186),(527,186))
    flow(sh,(527,172),(419,172))
    text(sh,473,191,"Данные и прерывание")
    text(sh,473,177,"Управление по I²C")
    block(sh,352,137,419,155,"HL4, HL5 Индикация")
    flow(sh,(527,157),(484,157),(484,146),(419,146))
    text(sh,450,151,"Через R623, R624",2.5)
    text(sh,349,204,"Питание DD8 от XS5, контакты 1, 2 (+3,3 В)",3.5,"left")
    text(sh,30,195,"Общие цепи четырёх АЦП",5,"left")
    for i,desc in enumerate([
        "Связь SRB1 между группами через R184, R284 и R384.",
        "Ввод опоры через R165, выход смещения DA1 через R163.",
        "Используют контакты 17 и 18 соединителя XP1.",
        "Данные считываются по общей линии с раздельным выбором АЦП.",
    ]):
        text(sh,30,184-i*8,desc,3.5,"left")
    power_process(sh)
    finish(sh,"Э2")


def power_process(sh):
    text(sh,30,133,"Распределение питания",5,"left")
    block(sh,30,83,90,116,"Ввод 5 В\nXS5:21 или XP8:1 с R507")
    block(sh,117,83,172,116,"L4, C501, C502\nВходной фильтр")
    flow(sh,(90,100),(117,100))
    path(sh,(172,100),(200,100))
    junction(sh,200,100)
    block(sh,230,83,303,116,"DA5 TPS61040\nПовышающий\nпреобразователь")
    flow(sh,(200,100),(230,100))
    text(sh,215,105,"5 В")
    block(sh,346,83,412,116,"L2, R503, C507\nФильтр питания")
    flow(sh,(303,100),(346,100))
    text(sh,324.5,105,"6,4 В")
    block(sh,448,83,510,116,"DA6 LT3042\nСтабилизатор")
    flow(sh,(412,100),(448,100))
    junction(sh,430,100)
    flow(sh,(430,122),(430,100))
    text(sh,430,128,"XP9, ввод 6,4 В при снятых R503 и R506",3.5)
    flow(sh,(510,100),(574,100))
    text(sh,542,106,"AVDD")
    text(sh,542,93,"К DA1–DA4")
    path(sh,(200,100),(200,40))
    junction(sh,200,70)
    block(sh,230,26,303,54,"DA7 TPS7A2033\nСтабилизатор")
    flow(sh,(200,40),(230,40))
    flow(sh,(303,40),(390,40))
    text(sh,346,46,"DVDD 3,3 В")
    text(sh,346,33,"К DA1–DA4 и G1")
    flow(sh,(200,70),(242,70))
    text(sh,247,70,"R505, HL2 Индикация питания",3.5,"left")
    sh.table(30,68,["Каналы","Вход","АЦП","Выбор на XS5","Готовность"],
             [[f"{8*g-7}–{8*g}",f"XP{g}",f"DA{g}",str(i),ready]
              for g,i,ready in [(1,16,"XS5:7"),(2,15,"X205"),(3,20,"X305"),(4,12,"X405")]],
             [28,23,22,40,37],h=10,hh=11,size=E.S35)
    text(sh,30,145,"Тактирование DA1 и DA2 через R185, DA3 и DA4 через R182. Контроль AVDD через R508, R509 на XS5, контакт 9.",3.5,"left")


def bom_groups():
    parts=json.loads(Path(__file__).with_name('division.json').read_text('utf8'))
    assert sum(1 for p in items.values() if p['stage']=='1')+1==sum(r[3] for r in parts)
    assert sum(1 for p in items.values() if p['stage']=='2')==sum(r[4] for r in parts)
    assert len(parts)==48 and sum(r[5] for r in parts)==357
    assert sum(r[4] for r in parts)==140 and sum(r[3] for r in parts)==217
    return parts


def division():
    sh = create("Е1","A2")
    records=bom_groups()
    with sh.group("ugo"):
        sh.rect(245,373,120,31,.5)
        sh.box(245,373,365,404,"изделие")
        for y in (394,383):
            sh.line((245,y),(365,y),E.LW_THIN)
        text(sh,305,399,ASSEMBLY)
        text(sh,305,388.5,"Усилитель биопотенциалов")
        text(sh,305,378,"Печатный узел, 32 канала")
    sh.line((305,357),(305,373),E.LW_THIN)
    sh.arrow((305,373),(0,1),L=4,Wd=1.5)
    for i,row in enumerate(records):
        cx=35+i*540/47
        with sh.group("ugo"):
            sh.rect(cx-5,329,10,13,.4)
            sh.box(cx-5,329,cx+5,342,f"СЧ {i+1}")
            if i:
                sh.rect(cx-3.5,330.5,7,10,.35)
            text(sh,cx,335.5,str(i+1))
        sh.line((cx,342),(cx,357),E.LW_THIN)
        sh.arrow((cx,357),(0,1),L=3.25,Wd=1.25)
    sh.line((35,357),(575,357),E.LW_THIN)
    for j in (0,1):
        headers=["№","Обозначение или тип","Наименование","Этап 1","Этап 2","Всего"]
        sh.table(31+278*j,317,headers,records[24*j:24*(j+1)],
                 [14,70,102,28,28,27],h=9.6,hh=12,size=E.S35)
    for i,line in enumerate((
        "1. В графах «Этап 1» и «Этап 2» указано количество составных частей, вводимых на каждом этапе, шт.",
        "2. На первом этапе монтируют каналы 1–16 и общие цепи. На втором этапе добавляют каналы 17–32.",
        "3. Контрольные площадки выполнены на печатной плате. Съёмный модуль ESP32-S3 поставляется отдельно.",
        "4. Количество указано без R263, R363, R463, R265, R365, R465, R507 и XP9.",
    )):
        text(sh,32,55-i*12,line,3.5,"left")
    finish(sh,"Е1")


def check_sources():
    assert not N.check_code(BOARD)
    assert len(values)==364 and len(pins)==411
    assert all(pins["U"+str(i)][17]==("SRB1" if i==1 else f"A{i}_SRB1") for i in range(1,5))
    assert pins["U1"][63]==pins["R162"][1] and pins["R162"][2]=="BIAS_DRV"
    assert pins["J5"][7]==pins["U1"][47]=="DRDY_N"
    for g,cs in enumerate((16,15,20,12),1):
        assert pins["J5"][cs]==pins[f"R{603+g}"][1]
        assert pins[f"R{603+g}"][2]==pins[f"U{g}"][39]
        for j in range(16):
            n=g*100+4*(j//2)+1+j%2
            assert pins[f"R{n}"][1]==pins[f"J{g}"][j+1]
            assert pins[f"R{n}"][2]==pins[f"U{g}"][16-j]==pins[f"C{n}"][1]
            assert values[f"R{n}"]=="4.99k" and values[f"C{n}"]=="220p"


def build():
    OUTPUT.mkdir(exist_ok=True)
    check_sources()
    structural()
    functional()
    division()


def package():
    """Собрать видовой комплект и проверить оба поля обозначения на каждом листе."""
    import re
    from PIL import Image
    from subprocess import run

    mm = 72/25.4
    combined = fitz.open()
    toc, views = [], {}
    dimensions = {"Э1":(420,297),"Э2":(594,420),"Э3":(1189,841),"Е1":(594,420)}
    for index,(kind,(w,h)) in enumerate(dimensions.items(),1):
        code = ASSEMBLY + kind
        assert not N.check_code(code)
        pdf = OUTPUT / (code+".pdf")
        with fitz.open(pdf) as doc:
            assert len(doc)==1
            page = doc[0]
            assert abs(page.rect.width/mm-w)<.01 and abs(page.rect.height/mm-h)<.01
            for region in [(20,5,90,19),(w-125,h-60,w-5,h-45)]:
                clip=fitz.Rect(*(v*mm for v in region))
                content = page.get_text(clip=clip).strip().replace(" ","")
                assert code in content,(kind,content)
            assert all("GOST" in font[3] for font in page.get_fonts())
            combined.insert_pdf(doc)
            title = kind + "   " + titles[kind].replace("\n"," ")
            toc.append([1,title,index])
            if kind=="Э3":
                for _,label,_,info in doc.get_toc(simple=False)[1:]:
                    obj = doc.xref_object(info["xref"])
                    views[len(toc)] = re.search(r"/FitR\s+([^\]]+)",obj)[1].strip()
                    toc.append([2,label,index])
            print(code,"Проверены графы 2 и 26, формат",w,h)
        run(["pdftoppm","-singlefile","-r","120","-png",str(pdf),str(pdf.with_suffix(""))],check=True)
        with Image.open(pdf.with_suffix(".png")) as png:
            assert abs(png.width-w*120/25.4)<2 and abs(png.height-h*120/25.4)<2
    combined.set_toc(toc)
    for i,(_,_,page,info) in enumerate(combined.get_toc(simple=False)):
        target = "/FitR "+views[i] if i in views else "/Fit"
        combined.xref_set_key(info["xref"],"A",f"<</S/GoTo /D[{combined[page-1].xref} 0 R {target}]>>")
    combined.set_metadata({"title":ASSEMBLY+"   Усилитель биопотенциалов. Комплект схем"})
    combined.xref_set_key(combined.pdf_catalog(),"OpenAction",f"[{combined[0].xref} 0 R /Fit]")
    file = OUTPUT / f"{ASSEMBLY} Комплект схем.pdf"
    combined.save(file,garbage=4,deflate=True)
    combined.close()
    with fitz.open(file) as check:
        assert len(check)==4 and len(check.get_toc())==15
        for index,kind in enumerate(dimensions):
            with fitz.open(OUTPUT/(ASSEMBLY+kind+".pdf")) as single:
                scale=fitz.Matrix(.5,.5)
                assert check[index].get_pixmap(matrix=scale).samples == single[0].get_pixmap(matrix=scale).samples
    print("Содержимое комплекта совпало с оригиналами.")


if __name__=="__main__":
    build()
    package()
