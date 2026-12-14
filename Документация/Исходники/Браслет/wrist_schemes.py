"""Э1 и Э2 печатных узлов R3 по таблицам выводов Э3.
Запуск python wrist_schemes.py. Для вывода в другую папку задать --out.
"""
import argparse
import csv
from pathlib import Path
from spec_wrist import E, N, UNITS, PROJECT, check, preview, plt, fitz

def loadpins(path):
    pins={}
    with path.open(encoding="utf-8-sig",newline="") as stream:
        for row in list(csv.reader(stream,delimiter=";"))[1:]:
            key=row[1]+"."+row[2]
            check(key not in pins or pins[key]==row[3],"Несовпадение выводов",key)
            pins[key]=row[3]
    return pins

def verify(paths):
    main,charger=map(loadpins,paths)
    def validate(pins,links):
        for net,refs in links.items():
            for ref in refs.split():
                check(pins.get(ref)==net,ref,net,pins.get(ref))
    for n in (1,2):
        for channel in range(1,9):
            for suffix in ("P","N"):
                index=18-2*channel-(suffix=="N")
                r=100*n+4*(channel-1)+(1 if suffix=="P" else 2)
                check(main[f"X{n}.{index}"]==main[f"R{r}.1"]==f"A{n}_J{channel}{suffix}","Вход",r)
                check(main[f"DA{n}.{index}"]==main[f"R{r}.2"]==main[f"C{r}.1"]==
                      main[f"C{n*100+4*(channel-1)+3}.{1 if suffix=='P' else 2}"]==
                      f"A{n}_IN{channel}{suffix}","Тракт",r)
        validate(main,{f"CLK{n}":f"DA{n}.37 R{185 if n==1 else 182}.2 X30{5+n}.1",
                       f"DRDY{n}":f"DA{n}.47 R{n}81.1 X30{3+n}.1",
                       f"CS{n}":f"DA{n}.39 R60{3+n}.2 R{608+n}.1"})
    validate(main,{
        "MISO":"DA1.43 DA2.43 A1.E6","MOSI":"DA1.34 DA2.34 R602.2","MOSI_M":"A1.11 R602.1",
        "SCK":"DA1.40 DA2.40 R601.2","SCK_M":"A1.A3 R601.1","CS1_M":"A1.Z6 R604.1","CS2_M":"A1.12 R605.1",
        "DRDY1_M":"R181.2 A1.A6","DRDY2_M":"R281.2 A1.13","START":"A1.D6 DA1.38 DA2.38",
        "RESET_N":"A1.B6 DA1.36 DA2.36","PWDN_N":"A1.C6 DA1.35 DA2.35 R609.2 R610.2",
        "OSC":"G1.3 R185.1 R182.1","CLK_EN":"A1.Z5 G1.1","SDA":"A1.1 DD8.14","SCL":"A1.2 DD8.13",
        "IMU_INT":"DD8.4 A1.Z4","SWDIO":"A1.16 X5.3","SWCLK":"A1.15 X5.2","MCU_RESET_N":"A1.14 X5.4",
        "A1_BIASOUT":"DA1.63 R163.1 C180.1 R180.1","BIASINV":"DA1.61 C180.2 R180.2",
        "BIAS_PAD":"X3.1 R163.2 VD105.1","VBAT":"X4.1 VT1.3","BAT_SAFE":"VT1.2 R510.1 DA7.1 L2.1",
        "BAT_BST":"L2.2 L1.1 DA5.5","SW_BST":"DA5.1 L1.2 VD1.2","BOOST":"VD1.1 R503.1 X309.1",
        "VIN_A":"R503.2 DA6.1","AVDD":"DA6.10 R508.1 DA1.19 DA2.19 X302.1",
        "DVDD":"DA7.5 DA1.48 DA2.48 G1.4 DD8.5 A1.9 X5.1 X301.1",
        "VBAT_ADC":"R510.2 R511.1 A1.5","AVDD_MON":"R508.2 R509.1 A1.6","GND":"X4.2 X5.5"})
    validate(charger,{
        "VBUS":"XS1.A9 XS1.B9 FU1.1 R7.1","CC1":"XS1.A5 R1.1 VD1.1","CC2":"XS1.B5 R2.1 VD2.1",
        "VIN":"FU1.2 VD3.1 C1.1 DA1.1 R21.1","ISET":"DA1.2 R3.2 C3.2","VSET":"DA1.7 R4.1",
        "BAT+":"DA1.8 XP2.1 DA2.6 R12.1 R8.2 VT1.2 R5.2 R6.2","PG":"DA1.6 HL1.1",
        "STAT":"DA1.5 HL2.1","LED_PG":"R5.1 HL1.2","LED_CHG":"R6.1 HL2.2",
        "VTHERM":"R21.2 DA3.8 R15.1 R16.1 R19.1 C5.1","NTC":"RK1.1 R15.2 DA3.2 DA3.5",
        "COLD":"R16.2 R17.1 DA3.3","HOT":"R17.2 R18.1 DA3.6","T_OK":"DA3.1 DA3.7 R19.2 C6.1 VT6.1",
        "TS_R":"VT6.3 R20.2","TS":"R20.1 DA1.3","SENSE":"R12.2 R13.1 R14.1 DA2.3",
        "REF":"DA2.4 DA2.5","UV_OK":"DA2.1 R14.2 R11.1","USB_OFF":"R7.2 VD4.1 VT5.1 R10.1",
        "ENABLE":"VT5.3 VT4.1 R11.2","GATE":"VT1.1 VT2.1 VT3.1 VT4.3 R8.1",
        "MID":"VT1.3 VT2.3","OUT":"VT2.2 X3.1 R9.1","BLEED":"R9.2 VT3.3",
        "GND":"XS1.A12 XS1.B12 DA1.4 DA1.9 RK1.2 VT3.2 VT4.2 VT5.2 VT6.2 XP2.2 X3.2"})
    print("Контакты Э3", len(main),len(charger))

class Diagram:
    def __init__(self,unit,kind):
        desc="структурная" if kind=="Э1" else "функциональная"
        folder,title,code,*_=UNITS[unit]
        self.code=code+kind
        self.title=title+"\nСхема электрическая\n"+desc
        check(not N.check_code(self.code),self.code)
        self.s=E.Sheet("A3",title=self.title,code=self.code,scale="",form="1",
                       doc="drawing",sheet="1",sheets="1",ver="R3")
        self.labels=[]
        self.edges=[]
        self.blocks=[]
    def box(self,x,y,r,t,label):
        with self.s.group("ugo"):
            self.s.rect(x,y,r-x,t-y,.5)
            self.s.box(x,y,r,t,label[:12])
            self.blocks.append((x,y,r,t))
            lines=label.split("\n")
            dy=min(6.6,(t-y-6)/max(1,len(lines)-1))
            for i,line in enumerate(lines):
                size=E.S35 if E.tw(line,E.S35)<r-x-3 else E.S25
                check(E.tw(line,size)<r-x-2 and dy>=4.8,line,E.tw(line,size),r-x)
                self.s.text((x+r)/2,(y+t)/2+dy*((len(lines)-1)/2-i),line,size=size,track=False)
    def txt(self,x,y,s,size=3.5,ha="center"):
        self.s.text(x,y,s,size=size/3.5,ha=ha)
        self.labels.append((x,y,s))
    def dot(self,*p):self.s.dot(p,.73)
    def link(self,*pts,arrow=True,both=False):
        for a,b in zip(pts,pts[1:]):
            check(a!=b and (a[0]==b[0] or a[1]==b[1]),a,b)
            self.s.line(a,b,.4)
            self.edges.append((a,b))
        if arrow:
            for a,b in ([(pts[-2],pts[-1]),(pts[1],pts[0])] if both else [(pts[-2],pts[-1])]):
                self.s.arrow(b,(b[0]-a[0],b[1]-a[1]),L=3.2,Wd=1.35)
    def notes(self,*lines):
        for i,s in enumerate(lines):
            check(E.tw(s,E.S35)<193,s)
            self.txt(29,48-9*i,s,3.5,"left")
    def save(self,dest):
        for a,b in self.edges:
            for l,y,r,t in self.blocks:
                check(not(max(a[0],b[0])>l and min(a[0],b[0])<r and
                          max(a[1],b[1])>y and min(a[1],b[1])<t),"Вход в блок",a,b,l,y,r,t)
        errs=self.s.check()
        print(self.code, "проверка графики",errs,"терминология",N.lint_sheet(self.s)[:4])
        target=dest/(self.code+".pdf")
        self.s.fig.savefig(target,metadata={"Title":self.code+" "+self.title.replace("\n"," "),"Subject":"R3"})
        plt.close(self.s.fig)
        with fitz.open(target) as doc:
            p=doc[0]
            text=p.get_text()
            check(len(doc)==1 and self.code in text and "R3" in text,"Штамп")
            check(abs(p.rect.width*25.4/72-420)<.01 and abs(p.rect.height*25.4/72-297)<.01,"А3")
            check(text.count(self.code)==2,"Графа 26")
            doc.set_toc([[1,self.code+" "+self.title.replace("\n"," "),1]])
            data=doc.tobytes(garbage=4,deflate=True)
        target.write_bytes(data)
        preview(target)
        return errs

def wrist_structure(d):
    b,f,t=d.box,d.link,d.txt
    b(29,220,85,261,"Электродные входы\nX1, X2\n16 пар контактов")
    b(110,220,167,261,"Защита входов\nи фильтрация\n16 каналов")
    b(191,220,255,261,"Усиление и аналого-\nцифровое преобразование\nDA1, DA2\n2 × ADS1299")
    b(326,193,403,261,"Управление, сбор данных\nи радиосвязь\nA1\nBT40 на nRF5340\nBluetooth LE")
    f((85,240),(110,240));f((167,240),(191,240))
    f((255,251),(326,251));t(290.5,256,"Данные и готовность")
    f((326,229),(255,229));t(290.5,234,"Управление АЦП")
    b(29,169,85,198,"Электрод смещения\nX3")
    f((202,220),(202,184),(85,184));t(143,189,"Смещение от DA1")
    b(110,123,167,153,"Генератор G1\n2,048 МГц")
    f((167,138),(223,138),(223,220));t(195,143,"Общий такт")
    f((344,193),(344,167),(137,167),(137,153));t(279,172,"Разрешение генерации")
    b(264,116,317,147,"Датчик движения\nDD8\nLSM6DSO")
    f((317,139),(354,139),(354,193),both=True);t(335,144,"I²C")
    f((317,123),(369,123),(369,193));t(342,128,"Прерывание")
    b(29,72,85,103,"Вход питания X4\nот зарядного узла")
    b(110,72,167,103,"Защита от переполюсовки\nVT1")
    f((85,87),(110,87))
    b(193,72,251,103,"Преобразователь DA5\nСтабилизатор DA6")
    f((167,87),(193,87));d.dot(180,87)
    f((251,87),(282,87));t(287,90,"AVDD 4,99 В",ha="left");t(287,82,"DA1, DA2",ha="left")
    b(29,124,85,153,"Стабилизатор DA7\n2,80 В")
    f((180,87),(180,112),(57,112),(57,124))
    f((57,153),(57,160),(91,160));t(96,160,"DVDD",ha="left")
    b(336,73,403,102,"Интерфейс отладки\nX5")
    f((387,193),(387,102),both=True);t(392,149,"SWD",ha="left")
    d.notes("1. К X1 относятся каналы 1–8, к X2 — каналы 9–16.",
            "2. DA1 и DA2 работают от общего тактового генератора.",
            "3. Шина DVDD питает DA1, DA2, G1, DD8 и A1.",
            "4. Напряжения указаны для номинальных параметров элементов.")

def wrist_function(d):
    b,f,t=d.box,d.link,d.txt
    b(29,220,90,262,"X1 Каналы 1–8\nЗащита VD101–VD104\nФильтры входов\n4,99 кОм, 220 пФ, 2,2 нФ")
    b(29,153,90,195,"X2 Каналы 9–16\nЗащита VD201–VD204\nФильтры входов\n4,99 кОм, 220 пФ, 2,2 нФ")
    b(122,220,180,262,"DA1 ADS1299\n8 каналов\nУсиление и оцифровка\nВыход смещения 63")
    b(122,153,180,195,"DA2 ADS1299\n8 каналов\nУсиление и оцифровка\nВыход 63 свободен")
    f((90,242),(122,242));t(106,247,"8 пар")
    f((90,175),(122,175));t(102,180,"8 пар")
    f((147,262),(147,272),(38,272));t(117,277,"R163 100 кОм");t(32,272,"X3")
    b(223,149,280,263,"Интерфейс АЦП\nи цепи управления\n\nДанные MISO\nВыводы 43\n\nГотовность DRDY\nВыводы 47\n\nВыбор CS1, CS2\nВыводы 39\n\nОбщие линии\nуправления")
    for y,i in [(251,1),(184,2)]:
        f((180,y),(223,y));t(201.5,y+5,f"MISO, DRDY{i}")
        f((223,y-22),(180,y-22));t(201.5,y-17,f"CS{i}, команды")
    b(328,146,404,264,"A1 BT40\nnRF5340\n\nЧтение АЦП по SPI\n\nУправление тактом\nи запуском\n\nОпрос датчика движения\n\nКонтроль питания\n\nПередача данных\nBluetooth LE")
    for y,label,mode in [(254,"MISO",1),(237,"DRDY1, DRDY2",1),(217,"SCK, MOSI",-1),(199,"CS1, CS2",-1),(181,"START",-1),(162,"RESET_N, PWDN_N",-1)]:
        x,z=(280,328) if mode==1 else (328,280)
        f((x,y),(z,y));t(304,y+5,label)
    b(221,101,280,131,"Генератор G1\n2,048 МГц\nВыход 3")
    f((333,146),(333,129),(280,129));t(306,134,"CLK_EN")
    f((221,109),(113,109),(113,210),(153,210),(153,220));t(133,215,"R185 CLK1",2.5)
    f((221,121),(153,121),(153,153));t(183,126,"R182 CLK2")
    b(355,84,404,115,"DD8 LSM6DSO\nДатчик движения")
    f((364,146),(364,115),both=True);t(358,131,"I²C")
    f((396,115),(396,146));t(388,131,"INT")
    b(291,93,348,116,"Отладка X5\nSWCLK, SWDIO\nСброс контроллера")
    f((343,116),(343,146),both=True)
    b(29,104,96,134,"Контроль BAT_SAFE\nR510, R511, C515\nВход 5 модуля A1")
    f((103,75),(103,96),(61,96),(61,104))
    b(29,61,83,89,"Вход питания X4\nVT1 Защита")
    b(124,61,184,89,"Преобразователь DA5\nL2, L1, VD1")
    b(223,68,278,95,"Фильтр R503, C507\nСтабилизатор DA6")
    f((83,75),(124,75));t(114,80,"BAT_SAFE",2.5);d.dot(103,75)
    f((184,75),(223,75));t(203,80,"6,37 В")
    f((278,75),(305,75));t(309,75,"AVDD 4,99 В",ha="left")
    b(29,16,83,42,"Стабилизатор DA7\nTPS7A2028")
    f((103,75),(103,52),(56,52),(56,42))
    f((83,29),(106,29));t(110,29,"DVDD 2,80 В",ha="left")
    b(149,24,216,54,"Контроль AVDD\nR508, R509, C514\nВход 6 модуля A1")
    d.dot(290,75);f((290,75),(290,64),(202,64),(202,54))
    t(166,14,"Выбор DA1 и DA2 поочерёдный")

def charger_structure(d):
    b,f,t=d.box,d.link,d.txt
    b(29,222,86,262,"Вход питания XS1\nUSB-C 5 В")
    b(121,222,183,262,"Входная защита\nFU1, VD1–VD3")
    b(219,222,279,262,"Управление зарядом\nDA1\nBQ25170")
    b(332,222,402,262,"Кабель аккумулятора\nXP2\nОдна ячейка")
    f((86,242),(121,242));t(103,247,"VBUS")
    f((183,242),(219,242));t(201,247,"VIN")
    f((279,242),(332,242));t(305,247,"Ток заряда")
    b(218,161,279,190,"Индикация питания\nи заряда HL1, HL2")
    f((248,222),(248,190));t(254,205,"PG, STAT",ha="left")
    b(121,161,183,190,"Контроль температуры\nDA3, VT6")
    b(29,161,86,190,"Датчик на ячейке\nRK1")
    f((86,175),(121,175));t(103,180,"NTC")
    f((183,175),(199,175),(199,207),(230,207),(230,222));t(214,211,"Допуск заряда",2.5)
    b(29,99,86,129,"Контроль USB\nVT5")
    f((54,222),(54,210),(24,210),(24,114),(29,114))
    t(82,215,"Наличие VBUS")
    b(119,99,184,129,"Управление\nнагрузкой VT4")
    b(218,99,279,129,"Контроль разряда\nDA2")
    f((86,114),(119,114));t(102,119,"Запрет")
    f((218,114),(184,114));t(201,119,"Допуск")
    b(332,99,402,140,"Силовые ключи\nVT1, VT2\nРазряд выхода VT3")
    f((368,222),(368,140));d.dot(368,151);t(373,187,"BAT+",ha="left")
    f((368,151),(249,151),(249,129));t(307,156,"Напряжение ячейки")
    f((151,99),(151,77),(305,77),(305,118),(332,118));t(226,82,"Управление затворами")
    f((368,99),(368,78));t(368,71,"X3 Питание усилителя")
    d.notes("1. Устройство питает усилитель МГТУ.468731.373 через выход X3.",
            "2. Напряжение VBUS запрещает подачу питания на выход X3.",
            "3. Силовые ключи разрывают положительный провод питания.",
            "4. Общий провод аккумулятора, усилителя и USB соединён.")

def charger_function(d):
    b,f,t=d.box,d.link,d.txt
    b(29,230,83,265,"XS1 USB-C\nA9, B9 VBUS\nA5, B5 CC1, CC2")
    b(120,230,171,265,"Предохранитель FU1\n250 мА\nVD3, C1")
    b(209,224,274,271,"Контроллер DA1\nBQ25170\nR3, C3 Задание тока\nR4 Задание напряжения\n30 мА 4,10 В")
    b(335,231,403,264,"XP2 Аккумулятор\n1 BAT+\n2 Общий провод")
    f((83,248),(120,248));d.dot(99,248);t(101,253,"VBUS")
    f((171,248),(209,248));d.dot(188,248);t(190,253,"VIN")
    f((274,248),(335,248));t(304,253,"Выход 8 BAT+")
    b(29,171,84,202,"Датчик RK1\nR15, RK1\n10 кОм при 25 °С")
    b(129,164,186,206,"Компараторы DA3\nПороги R16–R18\nHOT < NTC < COLD\nВыходы 1 и 7")
    f((84,185),(129,185));t(106,190,"NTC")
    f((188,248),(188,215),(157,215),(157,206))
    d.dot(157,215);f((157,215),(55,215),(55,202));t(128,220,"Питание через R21")
    b(229,165,280,201,"Разрешение заряда\nVT6, R20\n10 кОм")
    f((186,185),(229,185));t(207,190,"T_OK")
    f((251,201),(251,224));t(256,211,"TS, вывод 3",2.5,"left")
    b(306,166,360,202,"HL1 Питание\nHL2 Заряд\nR5, R6")
    f((274,232),(295,232),(295,184),(306,184));t(308,217,"PG, STAT",2.5)
    b(29,95,84,133,"Запрет от USB\nR7, R10, VD4\nVT5")
    f((99,248),(99,224),(24,224),(24,113),(29,113));t(43,216,"VBUS",2.5)
    b(132,95,188,133,"Управление ключами\nVT4, R8\nВход ENABLE")
    b(237,95,293,133,"Контроль разряда DA2\nR12–R14\nГистерезис")
    f((84,102),(132,102));t(108,107,"Запрет")
    f((237,114),(188,114));t(213,119,"UV_OK, R11")
    b(336,94,403,133,"Ключи VT1, VT2\nОбщие стоки\nРазряд выхода VT3, R9")
    f((383,231),(383,133));d.dot(383,148);t(389,181,"BAT+",2.5,"left")
    f((383,148),(263,148),(263,133));t(318,153,"BAT+")
    f((159,95),(159,74),(315,74),(315,114),(336,114));t(238,79,"GATE Управление затворами")
    f((369,94),(369,77));t(369,70,"X3.1 OUT")
    d.notes("1. VBUS контролируется до FU1. Цепи CC1, CC2 нагружены R1, R2.",
            "2. При наличии VBUS транзистор VT5 снимает разрешение ENABLE.",
            "3. При выходе за температурные пороги VT6 размыкает цепь TS.",
            "4. Значения тока и напряжения заряда номинальные.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=PROJECT/"Документация")
    parser.add_argument("--pins",type=Path,nargs=2,help="Пути к индексам выводов усилителя и зарядного устройства")
    args=parser.parse_args()
    verify(args.pins or [args.out/UNITS[u][0]/(u+"_pins.csv") for u in UNITS])
    for unit,struct,func in [("main",wrist_structure,wrist_function),("charger",charger_structure,charger_function)]:
        path=args.out/UNITS[unit][0]
        path.mkdir(parents=True,exist_ok=True)
        for kind,builder in (("Э1",struct),("Э2",func)):
            d=Diagram(unit,kind)
            builder(d)
            errors=d.save(path)
            check(not errors,unit,kind,errors)

if __name__=="__main__":
    main()
