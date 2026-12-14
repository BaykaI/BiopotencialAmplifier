"""Спецификации печатных узлов R3, Е1 и таблицы позиций.

Запуск из исходников: python spec_wrist.py
Нужны gost-drafting, шрифт ЕСКД, matplotlib и PyMuPDF.
Аргументы --project и --out задают корень проекта и папку документов.
Для выпуска из сохранённых данных без проекта применяют --snapshot.
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
os.environ.setdefault("MPLBACKEND", "Agg")
if Path("C:/Windows/Fonts/GOST_BU.ttf").is_file():
    os.environ.setdefault("ESKD_FONT", "C:/Windows/Fonts/GOST_BU.ttf")
sys.path.insert(0, os.environ.get("ESKD_SCRIPTS", str(Path.home()/".codex/skills/gost-drafting/scripts")))
import eskd as E
import normcheck as N
import textdocs as T
import matplotlib
import matplotlib.pyplot as plt
import pymupdf as fitz
from archive_eskd import ArchiveSpec

matplotlib.rcParams.update({"pdf.fonttype": 42, "pdf.compression": 9})

UNITS = {
    "main": ("Браслет", "Усилитель биопотенциалов\nнаручный", "МГТУ.468731.373", "МГТУ.758753.372", "А1"),
    "charger": ("Зарядка", "Устройство зарядное", "МГТУ.436431.375", "МГТУ.758752.374", "А2")
}


def check(condition, *why):
    if not condition:
        raise ValueError(" ".join(map(str, why)))


def parts_for(unit):
    data = json.loads((HERE / f"spec_{unit}.json").read_text("utf8"))
    flat = [(ref, e3) for group in data for ref, e3 in group["refs"]]
    n, m = ((35, 198) if unit == "main" else (30, 47))
    check(len(data) == n == len({group["mpn"] for group in data}), "Группы и типы", unit)
    check(len(flat) == len(set(r for r, _ in flat)) == len(set(e for _, e in flat)) == m, "Позиции", unit)
    return data


def verify(unit, data, pcb, bom):
    # Все позиционные обозначения и все устанавливаемые корпуса перед выпуском.
    raw = {}
    chunks = re.split(r'(?m)^\s*\(footprint "', pcb.read_text("utf8"))[1:]
    for chunk in chunks:
        package = chunk.partition('"')[0].split(":")[-1]
        props = dict(re.findall(r'\(property "(Reference|Value)" "([^"]*)"', chunk))
        flags = set(re.search(r"\(attr ([^)]*)\)", chunk)[1].split())
        if "exclude_from_bom" in flags or "dnp" in flags:
            continue
        r = props["Reference"]
        check(r not in raw, "Дублирование", r)
        raw[r] = (package, props["Value"], "THT" if "through_hole" in flags else "SMD")
    parts = {r:g for g in data for r, _ in g["refs"]}
    check(set(parts) == set(raw), "Расхождение с проектом платы", set(parts)^set(raw))
    seen = set()
    with bom.open(encoding="utf-8-sig", newline="") as stream:
        for row in list(csv.reader(stream, delimiter=";"))[1:]:
            refs = re.findall(r"[A-Z]+\d+", row[0])
            check(len(refs) == int(row[1]), "Количество", refs)
            for ref in refs:
                check(ref not in seen, "Повтор в BOM", ref)
                seen.add(ref)
                g = parts[ref]
                check(raw[ref] == (g["fp"], row[2], g["mount"]), "Корпус, монтаж или номинал", ref, raw[ref])
                part = row[3 if unit == "main" else 4]
                if ref == "Y1":
                    part = part.split()[0]
                if ref == "J3":
                    check(part == "Два гибких провода 28 AWG", ref)
                    part = "2 × 28 AWG"
                check(g["mpn"] == part, "Тип", ref, part)
    check(set(parts) == seen, "Расхождения BOM и спецификации")


def positions(board, data, dest):
    with dest.open("w", encoding="utf-8-sig", newline="") as out:
        wr = csv.writer(out, delimiter=";", lineterminator="\n")
        wr.writerow("position ref e3 quantity part stage mount footprint".split())
        wr.writerow([1, "", "", 1, board, 1, "", ""])
        for n, g in enumerate(data, 2):
            for ref, e3 in g["refs"]:
                wr.writerow([n, ref, e3, 1, g["mpn"], 1, g["mount"], g["fp"]])


def description(g):
    mpn, mark, name = g["mpn"], g["mark"], g["label"]
    if mpn == "2 × 28 AWG":
        return "Жгут питания", "Два провода 28 AWG", "К X4"
    if mpn == "3814":
        return "Кабель с вилкой JST-PH, шаг 2 мм", "Adafruit 3814", "К батарее"
    if mpn == "Fanstel BT40":
        return "Модуль радиосвязи", mpn, "nRF5340"
    if mpn.startswith("SiT"):
        return "Генератор 2,048 МГц, проверить OE", mpn, "SiTime"
    name = " ".join(name.replace(mpn, "").split())
    status = mark.split("  ")
    if name.startswith("Конденсатор"):
        name, material = name.rsplit(" ", 1)
        status[1] += ", "+material
    if mpn == "BLM21PG221SN1D":
        name = "Фильтр, 220 Ом при 100 МГц"
    if mpn == "USB4125-GF-A-0190":
        name = "Розетка USB-C, лапки 1,90 мм"
        status = ["GCT"]
    return name, f"{mpn}, {status[0]}", status[1] if len(status)>1 else ""


def reference(g, pages):
    refs = [e3 for ref, e3 in g["refs"]]
    if len(refs) <= 2:
        return ", ".join(refs)
    stem, number = re.fullmatch(r"([A-Z]+)(\d+)", refs[0]).groups()
    if [stem+str(int(number)+i) for i in range(len(refs))] == refs:
        return refs[0]+"–"+refs[-1]
    matches = [i for i, t in enumerate(pages, 1) if g["mpn"] in t]
    check(matches and matches == list(range(matches[0], matches[-1] + 1)), "Сверить листы ПЭ3", g["mpn"])
    return "ПЭ3, л. " + str(matches[0]) + (f"–{matches[-1]}" if len(matches) > 1 else "")


def docs_for(sb):
    return [
        (sb, "СБ", "Сборочный чертёж"),
        ("А3", "Э1", "Схема электрическая\nструктурная"),
        ("А3", "Э2", "Схема электрическая\nфункциональная"),
        ("А2", "Э3", "Схема электрическая\nпринципиальная"),
        ("А2", "Е1", "Схема деления изделия\nна составные части"),
        ("А4", "ПЭ3", "Перечень элементов"),
    ]


def setup(unit):
    _, title, code, board, sb = UNITS[unit]
    check(E.FONT_IS_GOST, "Укажите чертёжный шрифт в ESKD_FONT")
    for designation in [code, board] + [code + d[1] for d in docs_for(sb)]:
        check(not N.check_code(designation), "Проверить обозначение", designation)

    class WristSpec(ArchiveSpec):
        def item(self, *, note="", name="", **kwargs):
            # Сохраняем заданные разрывы строк. Ширину каждой надписи проверяет _cell.
            super().item(**kwargs)
            first, *rest = name.split("\n")
            self.rows[-1]["cells"][4] = first
            self.rows[-1]["cells"][6] = note
            for line in rest:
                self.rows.append(dict(kind="cont", cells=["", "", "", "", line, "", ""]))

        def _cell(self, sh, xx, w, yc, s, align, size=None):
            if s in (None, ""):
                return
            s = str(s)
            sz = E.S35 if E.tw(s, E.S35) <= w - 2.2 and w not in (6, 22) else E.S25
            check(E.tw(s, sz) <= w - (1.65 if w == 6 else 1.9), "Выход за границу графы", s, w, E.tw(s, sz))
            x = xx + w / 2 if align == "c" else xx + 1.1
            sh.text(x, yc, s, ha="center" if align == "c" else "left", size=sz, track=False)

        def _draw_page(self, sh, chunk, first):
            # На последующих листах остаток в 1 мм относится к последней строке.
            top, x = T.TOP - T.HEAD, self.X0
            sh.line((x, top), (205, top), E.LW_MAIN, track=False)
            widths = [item[0] for item in self.cols]
            for w, head, vertical in self.cols:
                lines = head.split("\n")
                for i, label in enumerate(lines):
                    sz = E.S25 if vertical or len(lines) > 1 else E.S35
                    sh.text(x + w / 2, top + T.HEAD / 2 + 2 * (len(lines) - 1) - 4 * i,
                            label, size=sz, rot=90 if vertical else 0, track=False)
                x += w
                if x < 205:
                    sh.line((x, T.TOP), (x, sh.stamp_top), E.LW_MAIN, track=False)
            for i in range(1, T._sheet_rows(first)):
                y = top - T.ROW * i
                sh.line((20, y), (205, y), E.LW_THIN, track=False)
            for i, row in enumerate(chunk):
                self._draw_row(sh, row, top - (i + .5) * T.ROW - .2, widths)

    return WristSpec(title, code, reserve=2, ver="R3")


def build_spec(unit, data, kd):
    _, title, code, board, sb = UNITS[unit]
    with fitz.open(kd / f"{code}ПЭ3.pdf") as pdf:
        pages = [p.get_text() for p in pdf]
    spec = setup(unit)
    spec.section("Документация")
    for fmt, doc, name in docs_for(sb):
        spec.item(fmt=fmt, des=code + doc, name=name)
    spec.section("Сборочные единицы" if unit=="main" else "Детали")
    spec.item(fmt="А4" if unit=="main" else "А3", des=board, name="Плата печатная", qty=1)
    spec.section("Прочие изделия")
    for n, g in enumerate(data, 2):
        name, order, package = description(g)
        ref = reference(g, pages)
        check((g["mpn"] if g["mpn"] != "2 × 28 AWG" else "28 AWG") in "\n".join(pages),
              "Сверить тип по ПЭ3", g["mpn"])
        spec.rows.append(dict(kind="item", cells=["", "", n, "", name, len(g["refs"]), ref]))
        spec.rows.append(dict(kind="cont", cells=["", "", "", "", order, "", package]))
    if unit == "charger":
        spec.section("Материалы")
        # По ведомости жгутов, с припуском. Расход ленты не установлен.
        spec.item(pos="", name="Провод гибкий 30 AWG\nс изоляцией", qty="80", note="мм, 2 × 40")
        spec.item(pos="", name="Трубка термоусаживаемая\nтонкостенная", qty="16", note="мм, 2 × 8")
        spec.item(pos="", name="Прокладка теплопроводная\nэлектроизолирующая", qty="1", note="Для RK1")
        spec.item(pos="", name="Лента полиимидная\nэлектроизоляционная", note="По месту")
    return spec


def preview(file):
    import pymupdf as fitz
    with fitz.open(file) as pdf:
        pages = len(pdf)
    if shutil.which("pdftoppm"):
        subprocess.run(["pdftoppm", "-r", "144", "-png", *(["-singlefile"] if pages == 1 else []),
                        str(file), str(file.with_suffix(""))], check=True)
    else:
        with fitz.open(file) as pdf:
            for i, p in enumerate(pdf, 1):
                suffix = ".png" if pages == 1 else f"-{i}.png"
                p.get_pixmap(dpi=144).save(file.with_name(file.stem + suffix))


def render(spec, out):
    """Проверка всех полей в итоговом PDF по фактическим координатам глифов."""
    import pymupdf as fitz
    file = out / (spec.code + ".pdf")
    problems = spec.render(file)
    check(not problems, *problems)
    pages = spec._pages()
    with fitz.open(file) as pdf:
        pdf.set_metadata(dict(title=f"{spec.code}   {spec.title}. Спецификация", subject="R3"))
        toc = []
        for i, rows in enumerate(pages, 1):
            ids = [r["cells"][2] for r in rows if r["kind"] == "item" and r["cells"][2]]
            toc.append([1, f"Позиции {ids[0]}–{ids[-1]}" if ids else "Материалы", i])
        pdf.set_toc(toc)
        pdf.xref_set_key(pdf.pdf_catalog(), "OpenAction", f"[{pdf[0].xref} 0 R /Fit]")
        buf = pdf.tobytes(garbage=4, deflate=True)
    file.write_bytes(buf)
    mm = 72 / 25.4
    with fitz.open(file) as pdf:
        check(len(pdf) == len(pages), "Количество листов", file)
        for i, (p, rows) in enumerate(zip(pdf, pages), 1):
            check(abs(p.rect.width / mm - 210) < .02 and abs(p.rect.height / mm - 297) < .02, "Формат", i)
            cells = []
            for run in p.get_texttrace():
                x, y, xx, yy = [v / mm for v in run["bbox"]]
                s = "".join(chr(c[0]) for c in run["chars"]).replace(" ", "")
                if s:
                    cells.append((x, (y + yy) / 2, xx, s))

            def field(x, y, xx, yy):
                return "".join(s for a, cy, b, s in cells if x < (a+b)/2 < xx and y < cy < yy)

            check(spec.code in field(85, 252 if i == 1 else 277, 195, 292), "Основная надпись", i)
            check("R3" in field(185, 252 if i == 1 else 277, 205, 292), "Версия", i)
            if i == 1:
                check(str(len(pdf)) == field(185, 272, 205, 277), "Листов")
            if len(pdf) > 1:
                num = field(170, 272, 185, 277) if i == 1 else field(195, 282, 205, 292)
                check(num == str(i), "Лист", i)
            for k, row in enumerate(rows):
                y = 20 + 8*k
                if row["kind"] == "section":
                    check(row["name"].replace(" ", "") == field(110, y, 173, y+8), "Раздел", i, row)
                if "cells" not in row:
                    continue
                x = 20
                for expected, (width, _, _) in zip(row["cells"], spec.cols):
                    actual = field(x, y, x + width, y+8)
                    check(str(expected).replace(" ", "") == actual, "Несовпадение в PDF", i, row, actual)
                    for a, cy, b, s in cells:
                        if y < cy < y+8 and x < (a+b)/2 < x+width:
                            check(a > x+.45 and b < x+width-.45, "Граница графы", i, s, a, b)
                    x += width
    preview(file)
    print(file, len(pages), "листов")


def division(unit, data, destination):
    _, title, code, board, sb = UNITS[unit]
    filename = destination / (code+"Е1.pdf")
    fullname = "Схема деления изделия\nна составные части"
    sh = E.Sheet("A2", title=title+"\n"+fullname, code=code+"Е1", scale="", form="1", sheets="1", ver="R3")
    rows = [[1, board, "Плата печатная", 1]]
    for n, g in enumerate(data, 2):
        name, _, package = description(g)
        if g["label"].startswith(("Резистор", "Конденсатор")):
            name += ", "+package
        rows.append([n,g["mpn"],name,len(g["refs"])])
    with sh.group("ugo"):
        sh.rect(232,373,146,31,.5)
        sh.box(232,373,378,404,"изделие")
        for y in (394,383):
            sh.line((232,y),(378,y),E.LW_THIN)
        sh.text(305,399,code)
        sh.text(305,388.5,title.replace("\n", " "))
        sh.text(305,378,"Печатный узел")
    sh.line((305,357),(305,373),E.LW_THIN)
    sh.arrow((305,373),(0,1),L=4,Wd=1.5)
    for i, row in enumerate(rows):
        cx=39+i*532/(len(rows)-1)
        with sh.group("ugo"):
            sh.rect(cx-6,328,12,15,.4)
            sh.box(cx-6,328,cx+6,343,f"СЧ {i+1}")
            if i:
                sh.rect(cx-4.5,329.5,9,12,.35)
            sh.text(cx,335.5,str(i+1))
        sh.line((cx,343),(cx,357),E.LW_THIN)
        sh.arrow((cx,357),(0,1),L=3.25,Wd=1.25)
    sh.line((39,357),(571,357),E.LW_THIN)
    h = (len(rows)+1)//2
    step = 225/h
    cells=[15,91,137,26]
    for j in (0,1):
        headers=["№","Обозначение или тип","Наименование","Кол., шт."]
        chunk=rows[h*j:h*(j+1)]
        for row in [headers]+chunk:
            for width,item in zip(cells,row):
                check(E.tw(str(item),E.S35)<width-2,"Выход за границу",item,width)
        sh.table(31+278*j,313,headers,chunk,cells,h=step,hh=12,size=E.S35)
    notes=["1. Номера составных частей соответствуют позициям спецификации. Количество указано на один узел."]
    if unit=="main":
        notes.extend(["2. Позиция 1 — многослойная плата. Состав слоёв указан в спецификации "+board+".",
                      "3. Площадки электродов, питания, отладки и контроля выполнены на плате.",
                      "4. Питание поступает от зарядного устройства МГТУ.436431.375 через жгут X3–X4."])
    else:
        notes.extend(["2. Позиция 1 — двусторонняя плата. Контактные площадки J2, J3 и TH1 показаны на сборочном чертеже.",
                      "3. Позиции 5, 6 и 29 устанавливают вручную. Терморезистор закрепляют на аккумуляторе.",
                      "4. Состав вспомогательных материалов указан в спецификации "+code+"."])
    for i,line in enumerate(notes):
        sh.text(32,55-i*12,line,size=E.S35,ha="left")
    check(not sh.check(),"Замечания графики",sh.check())
    print("Технические обозначения", N.lint_sheet(sh)[:8])
    sh.fig.savefig(filename, metadata={"Subject": "Ревизия R3", "Title": code+"Е1. "+fullname.replace("\n"," ")})
    plt.close(sh.fig)
    with fitz.open(filename) as doc:
        page=doc[0]
        mm=72/25.4
        text=page.get_text()
        check(text.count(code+"Е1")==2 and "R3" in text, "Основная надпись Е1")
        glyphs=[]
        for run in page.get_texttrace():
            x,y,xx,yy=run["bbox"]
            glyphs.append(((x+xx)/2/mm,420-(y+yy)/2/mm,"".join(chr(c[0]) for c in run["chars"]).replace(" ","")))
        for i,row in enumerate(rows):
            j,k=divmod(i,h)
            xp,yp=31+278*j,301-step*k
            for value,width in zip(row,cells):
                actual="".join(s for x,y,s in glyphs if xp<x<xp+width and yp-step<y<yp)
                check(actual==str(value).replace(" ",""),"Неверная ячейка Е1",row,value,actual)
                xp+=width
        buf=doc.tobytes(garbage=4,deflate=True)
    filename.write_bytes(buf)
    preview(filename)
    print(filename, len(rows), "позиций")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--snapshot",action="store_true",help="Построить из сохранённых данных без сверки с KiCad")
    args = parser.parse_args()
    for unit,(name,title,code,board,sb) in UNITS.items():
        data=parts_for(unit)
        dest=(args.out if args.out else args.project/"Документация")/name
        dest.mkdir(parents=True,exist_ok=True)
        if not args.snapshot:
            pcb,=(args.project/"PCB"/name).glob("*.kicad_pcb")
            bom=args.project/"К изготовлению"/name/"Монтаж/BOM.csv"
            verify(unit,data,pcb,bom)
        positions(board,data,dest/"spec_positions.csv")
        render(build_spec(unit,data,dest),dest)
        division(unit,data,dest)


if __name__=="__main__":
    main()
