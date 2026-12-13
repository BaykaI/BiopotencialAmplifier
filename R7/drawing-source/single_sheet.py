"""Э3 усилителя биопотенциалов. Координаты в миллиметрах, начало слева внизу."""
import argparse
import collections
import math
from io import BytesIO
import os
import sys
from pathlib import Path

from parts import ad, names, number, pins, pname, values
from designations import ASSEMBLY, OUTPUT

os.environ.setdefault("ESKD_FONT", "C:/Windows/Fonts/GOST_BU.ttf")
os.environ["MPLBACKEND"] = "Agg"
sys.path.insert(0, str(Path.home() / ".codex/skills/gost-drafting/scripts"))
import eskd as E
import ugo as U
import matplotlib
import pymupdf as fitz

matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["pdf.compression"] = 9
sheet = E.Sheet("A0", title="Усилитель биопотенциалов\nСхема электрическая\nпринципиальная",
                code=ASSEMBLY + "Э3", scale="", form="1", zones=True)
placed = {}
traces = []
terminals = collections.defaultdict(list)
ports = collections.defaultdict(list)
bus_taps = collections.defaultdict(list)
bus_order = ["DRDY_N", "CS1_N", "CS2_N", "CS3_N", "CS4_N", "MISO", "MOSI",
             "SCLK", "START", "RESET_N", "PWDN_N", "ADS_CLK", "ADS_CLK_L"]
bus = {net: 230 + i * 7.5 for i, net in enumerate(bus_order)}
origins = [27 + i * 291 for i in range(4)]
rail_srb, rail_bias = 415, 405


def txt(x, y, label, align="left", h=2.5):
    sheet.text(x, y, label.replace("     ", "\u2003").replace("   ", "\u2002"), ha=align, size=h / 3.5)


def rule(a, b):
    sheet.line(a, b, U.LW)


def point(p):
    return tuple(round(float(c), 5) for c in p)


def wire(net, *path):
    for start, end in zip(path, path[1:]):
        a, b = point(start), point(end)
        if a == b:
            continue
        assert net and (a[0] == b[0] or a[1] == b[1]), (net, a, b)
        traces.append((net, a, b))
        U.wire(sheet, (a, b))


def contact(ref, idx, net, p=None):
    assert pins[ref][idx] == net, (ref, idx, net, pins[ref][idx])
    assert (ref, idx) not in placed, (ref, idx)
    assert bool(net) == (p is not None)
    placed[ref, idx] = net
    if net:
        terminals[net].append(point(p))


def no_connect(ref):
    unused = sorted(i for i, net in pins[ref].items() if not net)
    for i in unused:
        contact(ref, i, "")
    return ", ".join(map(str, unused))


def zero(x, y, left=False):
    ports["GND"].append((x, y))
    rule((x - 3, y), (x + 3, y))
    txt(x - 4.5 if left else x + 4.5, y, "0 В", "right" if left else "left")


def supply(x, y, net, left=False):
    ports[net].append((x, y))
    rule((x - 3, y), (x + 3, y))
    label = {"+3V3": "+3,3 В", "+5V": "+5 В"}.get(net, net)
    txt(x - 4.5 if left else x + 4.5, y, label, "right" if left else "left")


def test(ref, x, y, net, rise=5, left=False):
    p = (x, y + rise)
    contact(ref, 1, net, p)
    wire(net, (x, y), p)
    with sheet.group("ugo"):
        sheet.circle((x, p[1] + 1.25), 1.25, U.LW, track=False)
        sheet.box(x-1.25,p[1],x+1.25,p[1]+2.5,pname(ref))
    txt(x - 2.5 if left else x + 2.5, p[1] + 1.25, pname(ref), "right" if left else "left")


def nominal(ref):
    if ref == "FB1":
        return "220 Ом, 100 МГц, 2 А"
    s = values[ref].replace("%", " %")
    if ref.startswith(("D", "Y")):
        return s
    return (s.replace("uH", " мкГн").replace("u", " мкФ").replace("n", " нФ")
            .replace("p", " пФ").replace("k", " кОм").replace("R", " Ом").replace(".", ","))


def element(ref, x, y, net1, net2, angle=0, lead=2.5, *, label=True, dy=5):
    fun = {"R": U.resistor, "C": U.capacitor, "D": U.diode, "L": U.inductor, "F": U.inductor}[ref[0]]
    opts = {}
    if ref.startswith("D"):
        opts["kind"] = "schottky" if ref == "D1" else "led"
    ends = fun(sheet, (x, y), ang=angle, lead=lead, **opts)
    a, b = point(ends["1"]), point(ends["2"])
    i = 2 if ref.startswith("D") else (1 if pins[ref][1] == net1 else 2)
    contact(ref, i, net1, a)
    contact(ref, 3-i, net2, b)
    if label:
        mx, my = (x + b[0]) / 2, (y + b[1]) / 2
        if angle:
            txt(mx + 5.5, my + 2.3, pname(ref))
            txt(mx + 5.5, my - 2.3, nominal(ref))
        elif opts.get("kind") == "led":
            txt(mx - 5, y + 5, pname(ref), "right")
            txt(mx + 6.5, y + 5, nominal(ref))
        else:
            txt(mx, y + dy, pname(ref) + "   " + nominal(ref), "center")
    return b


def bypass(ref, x, y, net, compact=False):
    height = 9 if compact else 13
    drop = 1.5 if compact else 3.5
    wire(net, (x, y), (x, y - drop))
    b = element(ref, x, y - drop, net, "GND", -90, 2, label=not compact)
    if compact:
        txt(x + 6, y - 4, ref + "   " + nominal(ref))
    wire("GND", b, (x, y - height))
    zero(x, y - height)


def ic(ref, x, top, bottom, function, model, section="", width=50, side=17.5):
    with sheet.group("ugo"):
        sheet.rect(x, bottom, width, top - bottom, U.LW)
        sheet.box(x, bottom, x + width, top, pname(ref) + section)
        for xx in (x + side, x + width - side):
            rule((xx, top), (xx, bottom))
        txt(x + width / 2, top - 5, function, "center", 3.5)
        txt(x + width / 2, top + 5, pname(ref) + section + "   " + model, "center", 3.5)


def lead(ref, i, x, y, right=False, label=None, invert=False, arrow=0):
    sign = 1 if right else -1
    net = pins[ref][i]
    # As in ugo.ic, a pin name belongs inside its own symbol.
    sheet.text(x - sign*1.5, y, label or names[ref][i], ha="right" if right else "left",
               size=E.S25, track=False)
    txt(x + sign*5, y + 2.8, str(i), "center")
    end = (x + sign*10, y)
    if invert:
        sheet.circle((x + sign*.8, y), .8, U.LW)
    rule((x + sign*(1.6 if invert else 0), y), end)
    if arrow:
        tip = x + sign*8
        for offset in (-.8, .8):
            rule((tip - arrow*1.5, y + offset), (tip, y))
    contact(ref, i, net, end if net else None)
    if not net:
        txt(end[0] + sign*1.5, y, "своб.", "left" if right else "right")
    return end


def connector(ref, x, rows, width=35, pitch=12.5, title=None):
    """Таблица контактов. Каждая строка задаёт номера, ординату и текст цепи."""
    top = rows[0][1] + pitch / 2
    bottom = rows[-1][1] - pitch / 2
    right = x + width
    sheet.rect(x, bottom, width, top - bottom + 7.5, U.LW)
    rule((right-12, top+7.5), (right-12, bottom))
    txt(x + (width-12)/2, top+3.75, "Цепь", "center")
    txt(right-6, top+3.75, "Конт.", "center")
    txt(x + width/2, top+12, title or pname(ref), "center", 3.5)
    for contacts, y, label in rows:
        rule((x, y+pitch/2), (right, y+pitch/2))
        idx = contacts if isinstance(contacts, tuple) else (contacts,)
        txt(right-6, y, ",".join(map(str, idx)), "center")
        txt(x+2, y, label)
        for i in idx:
            contact(ref, i, pins[ref][idx[0]], (right, y))


def input_y(i):
    block, row = divmod(i-1, 4)
    return 790 - 75*block - 12.5*row


def protection(g, k, x):
    ref = f"D{100*g + k + 1}"
    last = input_y(4*k + 4)
    hi, mid, lo = last - 6, last - 14, last - 22
    clamp = x + 102
    # Внутренние шины TPD4E05U06, DQA. Площадки NC соединены только на плате.
    U.wire(sheet, [(x+46, hi), (clamp, hi)])
    U.wire(sheet, [(x+46, lo), (clamp, lo)])
    for j, (active, nc) in enumerate(((1, 10), (2, 9), (4, 7), (5, 6))):
        branch = x + 40 + j*14
        xx = branch + 6
        y = input_y(4*k + j + 1)
        net = pins[f"J{g}"][4*k + j + 1]
        wire(net, (branch, y), (branch, mid), (xx, mid))
        contact(ref, active, net, (xx, mid))
        contact(ref, nc, net, (xx, mid))
        txt(branch + 1.5, last - 3, str(active))
        for base in (lo, mid):
            U.diode(sheet, (xx, base), ang=90, lead=(8 - 2.5*math.sqrt(3))/2)
        U.junction(sheet, (xx, mid))
        if j:
            U.junction(sheet, (xx, hi))
        U.junction(sheet, (xx, lo))
    U.diode(sheet, (clamp, lo), ang=90, lead=(16 - 2.5*math.sqrt(3))/2, kind="zener")
    U.junction(sheet, (clamp, lo))
    txt(clamp + 6, mid + 3, pname(ref), h=3.5)
    for i, xx, ground in ((3, x+46, x+37.5), (8, clamp, x+115)):
        contact(ref, i, "GND", (xx, lo))
        wire("GND", (xx, lo), (ground, lo), (ground, lo-4))
        txt((xx+ground)/2, lo+2.7, str(i), "center")
        zero(ground, lo-4)


def inputs(g, x):
    ref, adc, base = f"J{g}", f"U{g}", 100*g
    txt(x + 140, 825, f"Каналы {g*8-7}–{g*8}", "center", 5)
    txt(x + 74, 805, "Защита входов", "center", 3.5)
    txt(x + 135, 805, "Входные фильтры", "center", 3.5)
    txt(x+146,800,"* 10 нФ, C0G.", "center")
    ic(adc, x+180, 800, 430, "ADC", values[adc], ".1")
    for k in range(5):
        rows = [(i, input_y(i), pins[ref][i] if i <= 18 else "Общий") for i in range(4*k+1, 4*k+5)]
        connector(ref, x, rows, width=32)
        protection(g, k, x)
    for i in range(1, 21):
        y = input_y(i)
        net = pins[ref][i]
        if i >= 19:
            wire(net, (x+32, y), (x+125, y))
            continue
        wire(net, (x+32, y), (x+110, y))
        if i <= 16:
            idx = base + 4*((i-1)//2) + (1 if i%2 else 2)
            res = f"R{idx}"
            out = pins[res][2]
            b = element(res, x+110, y, net, out, label=False)
            txt(x+113.5,y+5,pname(res)+"   "+nominal(res),"center")
            pin = 17-i
            wire(out, b, lead(adc, pin, x+180, y))
            bypass(f"C{idx}", x+131, y, out, compact=True)
            txt(x+147, y+3, out)
            if i%2:
                diff = f"C{idx+2}"
                nxt = pins[diff][2]
                wire(out,(x+163,y),(x+163,y-3.5))
                end = element(diff,x+163,y-3.5,out,nxt,-90,2,label=False)
                wire(nxt,end,(x+163,y-12.5))
                txt(x+168.5,y-4.25,diff+"*")
        elif i == 17:
            sr = pins[adc][17]
            b = element(f"R{base+65}", x+110, y, net, sr)
            wire(sr, b, lead(adc, 17, x+180, y))
            wire(sr, (x+155, y), (x+155, rail_srb))
            txt(x+131, y+3, sr)
        else:
            b = element(f"R{base+63}", x+110, y, net, "BIAS_DRV")
            wire("BIAS_DRV", b, (x+140, y), (x+140, rail_bias))
    wire("GND", (x+125, input_y(19)), (x+125, 445))
    zero(x+125, 445)
    sel = pins[adc][52]
    wire(sel, lead(adc, 52, x+180, 470), (x+165, 470), (x+165, 466))
    b = element(f"R{base+61}", x+165, 466, sel, "GND", -90, label=False)
    txt(x+169, 461, f"R{base+61}")
    txt(x+169, 456, nominal(f"R{base+61}"))
    wire("GND", b, (x+165, 445))
    zero(x+165, 445)


def analog(g, x):
    ref, base = f"U{g}", g*100
    for i, y, numbers in [(24,790,[50,51]), (28,765,[52]), (30,740,[53]),
                          (55,715,[54,55]), (26,690,[56])]:
        net = pins[ref][i]
        end = lead(ref, i, x+230, y, True)
        for k, n in enumerate(numbers):
            xx = x+242.5+k*22.5
            bypass(f"C{base+n}", xx, y, net)
        wire(net, end, (xx, y))
        if i == 24:
            test(f"TP{base+4}", x+252.5, y, net)
    ground_pins = [20, 23, 32, 53, 57, 58, 25, 33, 49, 51, 31, 41]
    for j, i in enumerate(ground_pins):
        y = 665 - j*7.5
        end = lead(ref, i, x+230, y, True)
        wire("GND", end, (x+245, y))
    wire("GND", (x+245, 665), (x+245, y), (x+270, y), (x+270, 541.5))
    test(f"TP{base+2}", x+255, y, "GND")
    zero(x+270, 541.5)
    for j,pin in enumerate((42,44,45,46)):
        yy = 573.5 - 9*j
        net = pins[ref][pin]
        wire(net,lead(ref,pin,x+230,yy,True),(x+245,yy))
        end = element(f"R{base+66+j}",x+245,yy,net,"GND",dy=4.5)
        wire("GND",end,(x+270,yy))
    if g == 1:
        out = "A1_BIASOUT"
        wire(out, lead(ref, 63, x+230, 535, True), (x+279,535), (x+279,505))
        wire("BIASINV", lead(ref, 61, x+230, 510, True, arrow=-1), (x+262.5,510))
        for r, xx in [("R180", x+242.5), ("C180", x+262.5)]:
            wire(out, (xx,535), (xx,530))
            b = element(r, xx, 530, out, "BIASINV", -90)
            wire("BIASINV", b, (xx,510))
        b = element("R162", x+279, 505, out, "BIAS_DRV", -90, label=False)
        txt(x+275, 500, "R162", "right")
        txt(x+275, 495, "0 Ом", "right")
        wire("BIAS_DRV", b, (x+279, rail_bias))
    for net, idx, first_y, xx, bus_y in (("AVDD", [19,21,22,54,56,59],495,x+260,382.5),
                                         ("DVDD", [48,50],445,x+245,355)):
        for j, i in enumerate(idx):
            y = first_y - j*7.5
            wire(net, lead(ref, i, x+230, y, True), (xx, y))
        if net == "DVDD":
            wire(net, (xx,first_y), (xx,425), (x+275,425), (x+275,bus_y))
        else:
            wire(net, (xx,first_y), (xx,bus_y))
        txt(xx+2, first_y-10, net)
    free = no_connect(ref)
    txt(1024, 103 - g*7.5, pname(ref) + "     " + free)


def decoupling(g, x):
    for net, first, count, y, start, end, tp in (("AVDD",41,7,382.5,130,260,1), ("DVDD",48,2,355,177.5,275,3)):
        xs = [x+start+21*i for i in range(count)]
        wire(net, (xs[0],y), (x+end,y))
        for xx, idx in zip(xs,range(first,first+count)):
            wire(net,(xx,y),(xx,y-2.5))
            b = element(f"C{100*g+idx}",xx,y-2.5,net,"GND",-90)
            wire("GND",b,(xx,y-13))
        ground = xs[-1]+12.5
        wire("GND",(xs[0],y-13),(ground,y-13),(ground,y-17.5))
        zero(xs[-1]+12.5,y-17.5,left=net=="AVDD")
        test(f"TP{100*g+tp}",x+220,y,net)
        power_x = x + (160 if net=="AVDD" else 250)
        wire(net,(power_x,y),(power_x,y+7.5))
        supply(power_x,y+7.5,net,left=net=="DVDD")


def tap(net, x, y):
    bus_taps[net].append(x)
    wire(net, (x,y), (x,bus[net]))


def interface(g, x):
    ref = f"U{g}"
    ic(ref, x+55, 390, 325, "ADC", values[ref], ".2")
    for j, i in enumerate([39,34,40,38,36,35,37]):
        y, xx = 380-j*7.5, x+7.5+j*5
        net = pins[ref][i]
        wire(net, lead(ref,i,x+55,y,invert=i in (35,36,39)), (xx,y))
        tap(net, xx, y)
    wire("MISO", lead(ref,43,x+105,380,True), (x+117.5,380))
    tap("MISO", x+117.5,380)
    test(f"TP{100*g+7}",x+261,332.5,"GND")
    wire("GND",(x+261,332.5),(x+261,327.5))
    zero(x+261,327.5)
    ready = pins[ref][47]
    p = lead(ref,47,x+105,332.5,True,invert=True)
    wire(ready, p,(x+127.5,332.5))
    if g == 1:
        tap(ready,x+127.5,332.5)
        wire(ready,(x+127.5,332.5),(x+140,332.5))
        test("TP105",x+140,332.5,ready)
        txt(x+150,336,ready)
    else:
        wire(ready,(x+127.5,332.5),(x+175,332.5))
        test(f"TP{100*g+5}",x+140,332.5,ready)
        end = element(f"R{100*g+64}", x+175,332.5,ready,"DVDD")
        wire("DVDD",end,(x+230,332.5),(x+230,340))
        supply(x+230,340,"DVDD")
        txt(x+151,336,ready)


def common_analog():
    start=100
    for g,x in enumerate(origins,1):
        signal=pins[f"U{g}"][17]
        if g<4:
            left=x+202.5
            wire(signal,(start,rail_srb),(left,rail_srb))
            start=element(f"R{g}84",left,rail_srb,signal,pins[f"U{g+1}"][17])[0]
        else:
            wire(signal,(start,rail_srb),(x+155,rail_srb))
    wire("BIAS_DRV", (origins[0]+140,rail_bias),(origins[-1]+140,rail_bias))
    bypass("C181",100,rail_srb,"SRB1",compact=True)
    for g,x in enumerate(origins[1:],2):
        txt(x+2,rail_srb+3.5,pins[f"U{g}"][17],h=3.5)
        txt(x+2,rail_bias+3.5,"BIAS_DRV",h=3.5)


def digital_buses():
    txt(440,323.5,"ADS_CLK_L")
    for net, yy in bus.items():
        taps = sorted(bus_taps[net])
        assert len(taps) >= 2, (net, taps)
        wire(net, (taps[0],yy),(taps[-1],yy))
        for x in origins:
            for t in (x+60, x+238):
                if net!="ADS_CLK_L" and taps[0]+3 < t and t+23 < taps[-1] and all(not t-2 < v < t+22 for v in taps):
                    txt(t, yy+3, net)


def spi():
    order = [7,16,15,20,12,19,17,18,6,5,4]
    rows = [(idx,210-18.5*j,pins["J5"][idx]) for j,idx in enumerate(order)]
    connector("J5", 30, rows, 37.5, 18.5, "XS5")
    for j,(idx,y,source) in enumerate(rows):
        tap_x = 172.5 + j*7.5
        series = next((f"R{i}" for i in range(601,609) if pins[f"R{i}"][1] == source),None)
        net = pins[series][2] if series else source
        start = (67.5,y)
        if series:
            wire(source, start, (80,y))
            start = element(series, 80,y,source,net)
        wire(net,start,(tap_x,y))
        tap(net,tap_x,y)
        txt(147,y+3.3,net)
        pull = next((f"R{i}" for i in range(609,619) if net in pins[f"R{i}"].values()),None)
        if pull:
            up = pins[pull][1] == "DVDD"
            xx = 103 if up else 117.5
            rail = "DVDD" if up else "GND"
            b = element(pull,xx,y,net,rail,90 if up else -90,lead=2,label=False)
            offset = 1 if up else -1
            txt(xx+4.5, y+offset*7, pull+"   "+nominal(pull))
            if up:
                supply(*b,rail)
            else:
                zero(*b)
        for k, tp in enumerate(sorted(r for r in pins if r.startswith("TP") and pins[r][1] == net and (r,1) not in placed)):
            test(tp,135-17.5*k,y,net)


def oscillator():
    connector("J5", 267.5, [(8,200,"CLK_EN")], pitch=12.5)
    ic("Y1", 360, 210, 165, "G", "2,048 МГц")
    wire("CLK_EN", (302.5,200),lead("Y1",1,360,200))
    test("TP609", 335,200,"CLK_EN")
    b = element("R625",312.5,200,"CLK_EN","GND",-90)
    zero(*b)
    wire("DVDD", lead("Y1",4,360,175),(305,175),(305,181))
    supply(305,181,"DVDD",left=True)
    bypass("C182",330,175,"DVDD")
    wire("GND",lead("Y1",2,410,175,True),(427.5,175),(427.5,170))
    zero(427.5,170,left=True)
    wire("OSC_OUT",lead("Y1",3,410,200,True),(435,200))
    b = element("R182",435,200,"OSC_OUT","ADS_CLK")
    wire("ADS_CLK",b,(505,200))
    tap("ADS_CLK",505,200)
    test("TP607",485,200,"ADS_CLK",left=True)
    b = element("R183",465,200,"ADS_CLK","GND",-90)
    zero(*b)
    txt(486,193,"ADS_CLK")
    wire("OSC_OUT",(431,200),(431,174),(435,174))
    b=element("R185",435,174,"OSC_OUT","ADS_CLK_L")
    wire("ADS_CLK_L",b,(515,174))
    tap("ADS_CLK_L",515,174)
    test("TP611",485,174,"ADS_CLK_L",left=True)
    b=element("R186",465,174,"ADS_CLK_L","GND",-90)
    zero(*b)
    txt(486,167,"ADS_CLK_L")


def motion():
    connector("J5",267.5,[((1,2),142.5,"+3,3 В")],pitch=10)
    wire("+3V3",(302.5,142.5),(517.5,142.5),(517.5,120))
    bypass("C601",312.5,142.5,"+3V3")
    bypass("C602",335,142.5,"+3V3")
    test("TP601",415,142.5,"+3V3")
    txt(435,146,"+3,3 В",h=3.5)
    rows = [(4,110,"IMU_SDA"),(5,95,"IMU_SCL"),(6,80,"IMU_INT"),
            (8,65,"LED_LINK"),(9,50,"LED_REC"),(1,35,"Общий"),((21,22),20,"Общий")]
    connector("J6",267.5,rows,pitch=15)
    ic("U8",400,127.5,52.5,"a, ω","LSM6DSO")
    for j, i in enumerate([14,13,4]):
        _, y, n = rows[j]
        wire(n,(302.5,y),lead("U8",i,400,y,arrow=-1 if i==4 else 0))
        if j < 2:
            x = 355 + j*22.5
            wire(n, (x,y),(x,120))
            end = element(f"R{619+j}",x,120,n,"+3V3",90)
            wire("+3V3",end,(x,142.5))
    for j, i in enumerate((5,8,12)):
        y = 120-j*7.5
        wire("+3V3",lead("U8",i,450,y,True,invert=i==12),(465,y))
    wire("+3V3",(465,105),(465,120),(517.5,120))
    for j in range(3):
        bypass(f"C{604+j}",472.5+22.5*j,120,"+3V3")
    for j, i in enumerate((1,2,3,6,7)):
        y = 90-j*7.5
        wire("GND",lead("U8",i,450,y,True),(465,y))
    wire("GND",(465,90),(465,60),(490,60),(490,55))
    zero(490,55)
    txt(425,47,"Свободные выводы DD8", "center")
    txt(425,41,no_connect("U8"),"center")
    for j in (0,1):
        _,y,n = rows[3+j]
        after = pins[f"R{623+j}"][2]
        wire(n,(302.5,y),(320,y))
        b = element(f"R{623+j}",320,y,n,after)
        wire(after,b,(355,y))
        end = element(f"D{4+j}",355,y,after,"GND")
        wire("GND",end,(385,y))
    wire("GND",(385,65),(385,20),(302.5,20))
    wire("GND",(302.5,35),(385,35))
    test("TP610",342.5,20,"GND")
    wire("GND",(385,20),(385,15))
    zero(385,15)


def input_supply():
    connector("J5",540,[(21,195,"+5V_DK"),(22,180,"Общий")],pitch=15)
    connector("J8",540,[(1,140,"+5V_EXT"),(2,125,"Общий")],pitch=15)
    wire("+5V_EXT",(575,140),(580,140))
    b = element("R507",580,140,"+5V_EXT","+5V_DK")
    wire("+5V_DK",b,(601,140),(601,195))
    wire("GND",(575,180),(585,180),(585,175))
    zero(585,175)
    wire("GND",(575,125),(585,125),(585,120))
    zero(585,120)
    wire("+5V_DK",(575,195),(630,195))
    bypass("C603",605,195,"+5V_DK")
    test("TP602",615,195,"+5V_DK",left=True)
    b = element("FB1",630,195,"+5V_DK","+5V",dy=6)
    wire("+5V",b,(710,195))
    txt(665,199,"+5 В")
    bypass("C501",662.5,195,"+5V")
    bypass("C502",685,195,"+5V")
    test("TP501",697.5,195,"+5V",left=True)
    b = element("L3",710,195,"+5V","+5V_L")
    wire("+5V_L",b,(740,195))
    b = element("R506",740,195,"+5V_L","+5V_BST")
    wire("+5V_BST",b,(800,195))
    bypass("C503",765,195,"+5V_BST")
    b = element("L1",800,195,"+5V_BST","SW_BST")
    wire("SW_BST",b,(840,195))
    b = element("D1",840,195,"SW_BST","+6V4",dy=6)
    wire("+6V4",b,(960,195))
    test("TP502",862.5,195,"+6V4")
    txt(892,199,"+6V4",h=3.5)
    bypass("C505",915,195,"+6V4")
    bypass("C506",937.5,195,"+6V4")
    ic("U5",765,165,105,"*STU","TPS61040")
    wire("+5V_BST",(785,195),(785,176),(742.5,176),(742.5,150),lead("U5",5,765,150))
    wire("+5V_BST",(747.5,150),(747.5,140),lead("U5",4,765,140))
    wire("GND",lead("U5",2,765,117.5),(747.5,117.5),(747.5,112.5))
    zero(747.5,112.5)
    wire("SW_BST",lead("U5",1,815,150,True),(830,150),(830,195))
    wire("FB_BST",lead("U5",3,815,120,True,arrow=-1),(895,120))
    for r,x in (("C504",862.5),("R501",895)):
        wire("+6V4",(x,195),(x,162.5))
        b = element(r,x,162.5,"+6V4","FB_BST",-90)
        wire("FB_BST",b,(x,120))
    wire("FB_BST",(895,120),(895,110))
    b = element("R502",895,110,"FB_BST","GND",-90)
    zero(*b)


def regulators():
    b = element("L2",960,195,"+6V4","+6V4_L")
    wire("+6V4_L",b,(990,195))
    b = element("R503",990,195,"+6V4_L","+6V4F")
    ic("U6",1050,215,110,"*STU","LT3042EMSE",width=55)
    wire("+6V4F",b,lead("U6",1,1050,195))
    bypass("C507",1012.5,195,"+6V4F")
    test("TP503",1022.5,195,"+6V4F")
    connector("J9",927,[(1,155,"+6V4F"),(2,140,"Общий")],pitch=15)
    wire("+6V4F",(962,155),(1007,155),(1007,195))
    wire("GND",(962,140),(975,140),(975,130))
    zero(975,130)
    connector("J5",907,[(9,78,"AVDD_MON")],width=38)
    wire("AVDD_MON",(945,78),(993,78))
    wire("AVDD",(954,108),(954,101))
    supply(954,108,"AVDD",left=True)
    b=element("R508",954,101,"AVDD","AVDD_MON",-90)
    wire("AVDD_MON",b,(954,78))
    wire("AVDD_MON",(969,78),(969,74))
    b=element("R509",969,74,"AVDD_MON","GND",-90)
    zero(*b)
    bypass("C514",993,78,"AVDD_MON")
    test("TP508",981,78,"AVDD_MON")
    txt(911,117,"Контроль аналогового питания",h=3.5)

    txt(1009,199,"+6V4F")
    wire("+6V4F",(1037.5,195),(1037.5,185),lead("U6",2,1050,185))
    wire("+6V4F",(1030,195),(1030,165),lead("U6",6,1050,165))
    wire("+6V4F",(1030,175),lead("U6",3,1050,175))
    wire("GND",lead("U6",8,1050,135),(995,135),(995,130))
    wire("GND",lead("U6",5,1050,145),(1030,145),(1030,135))
    wire("GND",lead("U6",11,1050,125,label="EP (GND)"),(1037.5,125),(1037.5,135))
    test("TP506",1010,135,"GND")
    zero(995,130)
    wire("AVDD",lead("U6",10,1105,195,True),(1170,195),(1170,202.5))
    wire("AVDD",lead("U6",9,1105,205,True,arrow=-1),(1122.5,205),(1122.5,195))
    supply(1170,202.5,"AVDD",left=True)
    bypass("C509",1122.5,195,"AVDD")
    bypass("C510",1145,195,"AVDD")
    test("TP504",1135,195,"AVDD")
    wire("SET_A",lead("U6",7,1105,155,True),(1155,155))
    b = element("R504",1122.5,155,"SET_A","GND",-90)
    zero(*b)
    bypass("C508",1155,155,"SET_A")
    lead("U6",4,1105,122.5,True)
    ic("U7",720,90,30,"*STU","TPS7A2033")
    wire("+5V",(705,195),(705,75),lead("U7",1,720,75))
    wire("+5V",(705,75),(705,65),lead("U7",3,720,65))
    wire("+5V",(705,130),(625,130),(625,112.5))
    bypass("C511",675,130,"+5V")
    txt(635,134,"+5 В",h=3.5)
    b = element("R505",625,112.5,"+5V","LED_PWR",-90)
    wire("LED_PWR",b,(625,87.5))
    b = element("D2",625,87.5,"LED_PWR","GND",-90,label=False)
    txt(635,84,"HL2")
    txt(635,78,"зелёный")
    wire("GND",b,(625,70))
    zero(625,70)
    wire("GND",lead("U7",2,720,42.5),(670,42.5),(670,37.5))
    test("TP507",685,42.5,"GND")
    zero(670,37.5)
    lead("U7",4,770,42.5,True)
    wire("DVDD",lead("U7",5,770,75,True),(880,75),(880,82.5))
    bypass("C512",797.5,75,"DVDD")
    bypass("C513",825,75,"DVDD")
    test("TP505",850,75,"DVDD")
    supply(880,82.5,"DVDD",left=True)


def notes():
    txt(385,225,"Тактирование", "center",5)
    txt(400,157.5,"Датчик движения и индикация","center",3.5)
    txt(720,222,"Вход питания и повышающий преобразователь","center",5)
    txt(965,222,"Аналоговое питание","center",5)
    txt(810,98,"Цифровое питание","center",3.5)
    txt(1024,104,"Свободные выводы АЦП",h=3.5)
    txt(535,100,"Свободные контакты",h=3.5)
    txt(535,90,"XS5   " + no_connect("J5"))
    txt(535,82.5,"XS6   " + no_connect("J6"))
    txt(535,60,"XS5 и XS6 — ряды контактов модуля ESP32-S3.")
    txt(535,52.5,"XP8 — резервный ввод питания.")
    txt(535,45,"X с номером — контрольная точка.")
    txt(535,37.5,"0 В — общий провод.")
    txt(535,28,"R507 и XP9 не устанавливать. Источники питания подключать раздельно.")
    txt(535,20,"R263, R363, R463, R265, R365 и R465 не устанавливать.")
    txt(805,44,"Защитные сборки TPD4E05U06",h=3.5)
    txt(805,35,"VD101–VD105, VD201–VD205, VD301–VD305, VD401–VD405.")
    txt(805,27.5,"Площадки 10, 9, 7 и 6 (NC) соединены на плате с выводами 1, 2, 4 и 5 соответственно.")
    txt(805,20,"Выводы 3 и 8 каждой сборки соединены с общим проводом.")


def validate():
    expected = {(r, i): n for r, group in pins.items() for i, n in group.items()}
    assert placed == expected, (expected.keys() - placed.keys(), placed.keys() - expected.keys())
    # Net instances are joined only at endpoints and explicit branches.
    # A crossing of two uninterrupted strokes is not a junction.
    graph = collections.defaultdict(set)
    occupied = {}
    degree = collections.Counter()
    for net, points in terminals.items():
        for p in points + ports[net]:
            assert occupied.setdefault(p, net) == net, (net, p, occupied[p])
            degree[p] += 1
        for p in ports[net]:
            graph[p].add(net)
            graph[net].add(p)
    for net, a, b in traces:
        for p in (a, b):
            assert occupied.setdefault(p, net) == net, (net, p, occupied[p])
    rows = collections.defaultdict(list)
    columns = collections.defaultdict(list)
    for x, y in occupied:
        rows[y].append(x)
        columns[x].append(y)
    for index,(net, a, b) in enumerate(traces):
        axis = 0 if a[1] == b[1] else 1
        low, high = sorted((a[axis], b[axis]))
        for other, c, d in traces[index+1:]:
            if c[1-axis] != d[1-axis]:
                continue
            distance = abs(a[1-axis]-c[1-axis])
            if not 0 < distance < 3.35:
                continue
            start, end = sorted((c[axis],d[axis]))
            if max(low,start) < min(high,end):
                raise ValueError(("parallel spacing", net,a,b,other,c,d))
        x, y = a
        if x == b[0]:
            path = sorted((x, v) for v in columns[x] if min(y, b[1]) <= v <= max(y, b[1]))
        else:
            path = sorted((v, y) for v in rows[y] if min(x, b[0]) <= v <= max(x, b[0]))
        for p, q in zip(path, path[1:]):
            assert occupied[p] == occupied[q] == net, ("short", net, a, b, p, q, occupied[p], occupied[q])
            assert p not in graph[q], ("overlap", net, p, q)
            graph[p].add(q)
            graph[q].add(p)
            degree[p] += 1
            degree[q] += 1
    for p, net in occupied.items():
        assert degree[p] > 1, ("open", p, net)
        if degree[p] >= 3 and len(graph[p]) >= 2 and p not in sheet.junctions:
            U.junction(sheet, p)
    for net, points in terminals.items():
        visited = set()
        queue = [points[0]]
        while queue:
            t = queue.pop()
            if t not in visited:
                visited.add(t)
                queue.extend(graph[t] - visited)
        assert not set(points) - visited, ("disconnected", net, set(points) - visited)
    print("Контакты",len(placed),"Позиции",len(pins),"Цепи",len(terminals),"Узлы",len(sheet.junctions),flush=True)


def export(path):
    """Переходы к участкам чертежа не занимают место на бумаге."""
    raw = BytesIO()
    sheet.fig.savefig(raw,format="pdf",metadata={
        "Title":"Усилитель биопотенциалов. Схема электрическая принципиальная",
        "Subject":"ADS1299. 32 канала. Э3. А0"})
    regions = [("Весь лист А0", 0, 0, 1189, 841)]
    for g,x in enumerate(origins,1):
        regions.append((f"Каналы {g*8-7}–{g*8} · XP{g} и DA{g}",x-5,400,x+285,835))
    regions.extend([
        ("Смещение и общий вход SRB1",20,400,315,565),
        ("Питание АЦП и цифровой интерфейс",20,225,1184,405),
        ("XS5 · Управление и обмен данными",20,5,265,321),
        ("Тактирование, датчик движения и индикация",258,5,538,235),
        ("Ввод питания и DA5",530,88,930,234),
        ("DA6 · Аналоговое питание",895,62,1184,235),
        ("DA7 · Цифровое питание",600,20,900,144),
    ])
    with fitz.open(stream=raw.getvalue(),filetype="pdf") as doc:
        doc.set_toc([[1,title,1] for title,*_ in regions])
        for item,(_,x0,y0,x1,y1) in zip(doc.get_toc(simple=False),regions):
            bounds = " ".join(f"{v*72/25.4:.3f}" for v in (x0,y0,x1,y1))
            action = f"<</S/GoTo /D[{doc[0].xref} 0 R /FitR {bounds}]>>"
            doc.xref_set_key(item[3]["xref"],"A",action)
        doc.xref_set_key(doc.pdf_catalog(),"OpenAction",f"[{doc[0].xref} 0 R /Fit]")
        doc.save(path,garbage=4,deflate=True)
    with fitz.open(path) as saved:
        assert len(saved)==1 and len(saved.get_toc())==len(regions)
        assert all("/FitR" in saved.xref_object(item[3]["xref"]) for item in saved.get_toc(simple=False))
        assert saved[0].get_pixmap(matrix=fitz.Matrix(.5,.5)).samples


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=OUTPUT)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    for g,x in enumerate(origins,1):
        inputs(g,x)
        analog(g,x)
        decoupling(g,x)
        interface(g,x)
    common_analog()
    spi()
    oscillator()
    motion()
    input_supply()
    regulators()
    digital_buses()
    notes()
    validate()
    path = args.out / f"{ASSEMBLY}Э3.pdf"
    export(path)
    print(path,flush=True)
    if args.check:
        import normcheck
        findings = sheet.check()
        print("Проверка графики",len(findings))
        (args.out / "layout-check.txt").write_text("\n".join(findings), encoding="utf-8")
        print(collections.Counter(issue.split(" около")[0].split("«")[0] for issue in findings).most_common(10))
        print("\n".join(findings[-10:]))
        print("Нормоконтроль", normcheck.lint_sheet(sheet)[:15])


if __name__ == "__main__":
    main()
