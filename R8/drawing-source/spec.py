"""Спецификация усилителя биопотенциалов R8 и таблица соответствия позиций.
Запуск из любого каталога: python spec.py. Входные файлы по умолчанию в R8.
Для рендеринга нужны gost-drafting (ESKD_SCRIPTS), шрифт ЕСКД (ESKD_FONT),
matplotlib и PyMuPDF. --positions-only требует только Python 3.10+.
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R8 = HERE.parent
CODE = "МГТУ.468731.362"
BOARD = "МГТУ.758755.361"
TITLE = "Усилитель биопотенциалов"
DNP = {"R263", "R265", "R363", "R365", "R463", "R465", "R507", "J9"}
THT = {"J1", "J2", "J3", "J4", "J5", "J6", "J8"}


def check(condition, *why):
    if not condition:
        raise ValueError(" ".join(map(str, why)))


def refkey(ref):
    stem, number = re.fullmatch(r"([A-Z]+)(\d+)", ref).groups()
    return stem, int(number)


def schematic_ref(ref):
    prefix, n = refkey(ref)
    if prefix == "FB":
        return "L4"
    code = {"J": "XS" if n in (5, 6) else "XP", "D": "HL" if n in (2, 4, 5) else "VD",
            "U": "DD" if n == 8 else "DA", "Y": "G"}.get(prefix, prefix)
    return code + str(n)


def board_parts(path):
    # ASCII-синтаксис файла KiCad 10. Читаем поля библиотечных мест, а не тексты шелкографии.
    members = {}
    chunks = re.split(r'(?m)^\s*\(footprint "', path.read_text("utf8"))[1:]
    for chunk in chunks:
        fp = chunk.partition('"')[0].split(":")[-1]
        props = dict(re.findall(r'\(property "(Reference|Value)" "([^"]*)"', chunk))
        ref = props["Reference"]
        attrs = re.search(r"\(attr ([^)]*)\)", chunk)
        flags = set(attrs[1].split()) if attrs else set()
        check(ref not in members, "Повтор маркировки на плате", ref)
        members[ref] = fp, props["Value"], flags
    check(Counter(refkey(r)[0] for r in members if r.startswith(("MH", "FID", "TP"))) ==
          {"MH": 5, "FID": 3, "TP": 47}, "Проверить крепёж, реперы и контрольные площадки")
    return {r: v for r, v in members.items() if not r.startswith(("MH", "FID", "TP"))}


def join_sources(division, bom, pcb, components):
    parts = json.loads(division.read_text("utf8"))
    src = json.loads(components.read_text("utf8"))
    check([x[0] for x in parts] == list(range(1, 49)) and parts[0][1] == BOARD,
          "Проверить состав Е1")
    footprints = board_parts(pcb)
    with bom.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=";"))[1:]
    check(len(rows) == len(footprints) == len({r[0] for r in rows}) == len({r[1] for r in rows}) == 364,
          "Проверить уникальность обозначений")
    check(set(footprints) == {r[0] for r in rows} == {k for k, v in src.items() if v["value"] is not None},
          "Состав BOM, Э3 и платы не совпадает")
    check({r[0] for r in rows if r[6] == "DNP"} == DNP, "Проверить вариант монтажа")
    groups = defaultdict(list)
    for ref, e3, value, name, note, fp, stage, install in rows:
        footprint, marking, flags = footprints[ref]
        comp = src[ref]
        catalog, remark = comp["spec"]
        title = catalog[0] if isinstance(catalog, list) else catalog
        check((e3, value, fp, stage, name, note) ==
              (schematic_ref(ref), comp["value"], comp["footprint"], comp["stage"], title, remark),
              "Расхождение BOM и источника Э3/ПЭ3", ref)
        check((fp, value) == (footprint, marking), "Проверить посадочное место или номинал", ref)
        check(("dnp" in flags) == (install == "0") == (ref in DNP) == ("не уст." in note),
              "Проверить установку", ref)
        if ref in DNP:
            continue
        check(install == "1" and stage in ("1", "2"), "Этап монтажа", ref)
        check(("through_hole" in flags) == (ref in THT), "Проверить ручной монтаж", ref)
        # В записи PBS-22 размер «1 × 22» не является типом «1 × 2».
        found = [n for n, part, *_ in parts[1:] if re.search(
            r"(?<![A-Za-z0-9])" + re.escape(part) + r"(?![A-Za-z0-9])", name)]
        check(len(found) == 1, "Неоднозначный тип Е1", ref, name, found)
        groups[found[0]].append((ref, e3, stage, catalog, remark, fp))
    for n, part, _, a, b, total in parts[1:]:
        g = groups[n]
        check(Counter(record[2] for record in g) == Counter({"1": a, "2": b}) and len(g) == total,
              "Количество на Е1", n, part)
        g.sort(key=lambda t: refkey(t[1]))
    check(sum(len(g) for g in groups.values()) == 356 and len(groups) == 47, "Общий состав")
    return parts, groups


def positions(parts, groups, outfile):
    with outfile.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";", lineterminator="\n")
        writer.writerow(["position", "ref", "e3", "quantity", "part", "stage", "mount", "footprint"])
        writer.writerow([1, "", "", 1, BOARD, 1, "", ""])
        for n, part, *rest in parts[1:]:
            for ref, e3, stage, _, _, fp in groups[n]:
                writer.writerow([n, ref, e3, 1, part, stage, "THT" if ref in THT else "SMD", fp])


# Две строки на тип. В графе «Примечание» отсылка к листам ПЭ3 нужна
# только там, где перечень обозначений не помещается в две строки.
DESCRIPTIONS = {
    "ADS1299IPAGR": ("АЦП восьмиканальный", "ADS1299IPAGR, TI", "TQFP-64"),
    "1 × 2": ("Вилка штыревая прямая", "1 × 2, шаг 2,54 мм", "Ввод 5 В"),
    "BH-20 / DS1013-20S": ("Вилка IDC с ключом, 2 × 10", "BH-20 / DS1013-20S", "Шаг 2,54 мм"),
    "SX3M2.048M20F30TNN": ("Генератор, 2,048 МГц", "SX3M2.048M20F30TNN, SCTF", "3,3 В"),
    "LSM6DSOTR": ("Датчик движения", "LSM6DSOTR, ST", "LGA-14"),
    "B5819W-TP": ("Диод Шоттки", "B5819W-TP, MCC", "SOD-123"),
    "LQH32CN100K53L": ("Дроссель 10 мкГн, 300 мА", "LQH32CN100K53L, Murata", "1210"),
    "VLS3015ET-100M": ("Дроссель экранированный 10 мкГн", "VLS3015ET-100M, TDK", ""),
    "TPS61040DBVR": ("Преобразователь повышающий", "TPS61040DBVR, TI", "SOT-23-5"),
    "PBS-22": ("Розетка прямая 1 × 22", "PBS-22, шаг 2,54 мм", "ESP32-S3"),
    "TPD4E05U06DQAR": ("Сборка защитная, 4 канала", "TPD4E05U06DQAR, TI", "USON-10"),
    "KT-0603Y": ("Светодиод жёлтый", "KT-0603Y, KENTO", "0603"),
    "KT-0603G": ("Светодиод зелёный", "KT-0603G, KENTO", "0603"),
    "KT-0603R": ("Светодиод красный", "KT-0603R, KENTO", "0603"),
    "LT3042EMSE#PBF": ("Стабилизатор напряжения", "LT3042EMSE#PBF, Analog Devices", "MSOP-10-EP"),
    "TPS7A2033PDBVR": ("Стабилизатор 3,3 В", "TPS7A2033PDBVR, TI", "SOT-23-5"),
    "BLM21PG221SN1D": ("Фильтр, 220 Ом при 100 МГц", "BLM21PG221SN1D, Murata", "2 А"),
}


def description(part, g):
    if part in DESCRIPTIONS:
        return DESCRIPTIONS[part]
    catalog, note = g[0][3:5]
    check(all(r[3:5] == (catalog, note) for r in g), "Разные параметры в группе", part)
    mpn, value, tolerance, voltage = catalog
    check(mpn == part, "Проверить код заказа", part)
    cap = part.startswith(("CL", "GRM"))
    vendor = ("Samsung" if part.startswith("CL") else "Murata") if cap else "Yageo"
    title = "Конденсатор" if cap else "Резистор"
    label = " ".join(filter(None, (title, value, tolerance, voltage)))
    return label, f"{part}, {vendor}", note.split(", перемычка")[0]


def reference(refs, part, sheets):
    if len(refs) <= 2:
        return ", ".join(refs)
    stem, start = refkey(refs[0])
    if refs == [stem + str(i) for i in range(start, start + len(refs))]:
        return refs[0] + "–" + refs[-1]
    matches = [i for i, t in enumerate(sheets, 1) if part in t]
    check(matches and matches == list(range(matches[0], matches[-1] + 1)), "Сверить листы ПЭ3", part)
    numbers = str(matches[0]) + (f"–{matches[-1]}" if len(matches) > 1 else "")
    return "ПЭ3, л. " + numbers


DOCS = [
    ("*)", "СБ", "Сборочный чертёж", "*) А1, А0"),
    ("А3", "Э1", "Схема электрическая\nструктурная", ""),
    ("А2", "Э2", "Схема электрическая\nфункциональная", ""),
    ("А0", "Э3", "Схема электрическая\nпринципиальная", ""),
    ("А4", "ПЭ3", "Перечень элементов", ""),
    ("А2", "Е1", "Схема деления изделия\nна составные части", ""),
]


def setup(title=TITLE, code=CODE):
    os.environ.setdefault("MPLBACKEND", "Agg")
    if Path("C:/Windows/Fonts/GOST_BU.ttf").is_file():
        os.environ.setdefault("ESKD_FONT", "C:/Windows/Fonts/GOST_BU.ttf")
    sys.path.insert(0, os.environ.get("ESKD_SCRIPTS", str(Path.home() / ".codex/skills/gost-drafting/scripts")))
    import eskd as E
    import normcheck as N
    import textdocs as T
    import matplotlib
    from archive_eskd import ArchiveSpec
    matplotlib.rcParams.update({"pdf.fonttype": 42, "pdf.compression": 9})
    check(E.FONT_IS_GOST, "Укажите чертёжный шрифт в ESKD_FONT")
    for designation in [CODE, BOARD] + [CODE + d[1] for d in DOCS]:
        check(not N.check_code(designation), "Проверить обозначение", designation)

    class AmplifierSpec(ArchiveSpec):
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

    return AmplifierSpec(title, code, reserve=2, ver="R8")


def build_spec(parts=None, groups=None, kd=R8 / "KD"):
    """Возвращает готовую спецификацию для archive_eskd.check_assembly()."""
    import pymupdf as fitz
    if parts is None:
        parts = json.loads((HERE / "division.json").read_text("utf8"))
        src = json.loads((HERE / "components.json").read_text("utf8"))
        groups = defaultdict(list)
        with (R8 / "spec_positions.csv").open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream, delimiter=";"):
                n = int(row["position"])
                if n != 1:
                    check(row["part"] == parts[n-1][1], "Проверить позицию Е1", n)
                    groups[n].append((row["ref"], row["e3"], row["stage"],
                                      *src[row["ref"]]["spec"], row["footprint"]))
    with fitz.open(kd / f"{CODE}ПЭ3.pdf") as pdf:
        sheets = [p.get_text() for p in pdf]
    spec = setup()
    spec.section("Документация")
    for fmt, doc, name, note in DOCS:
        spec.item(fmt=fmt, des=CODE + doc, name=name, note=note)
    spec.section("Сборочные единицы")
    spec.item(fmt="А4", des=BOARD, name="Плата печатная", qty=1)
    spec.section("Прочие изделия")
    for n, part, _, a, b, total in parts[1:]:
        g = groups[n]
        check(a+b == len(g) == total, "Количество", part)
        name, order, package = description(part, g)
        ref = reference([r[1] for r in g], part, sheets)
        # Не дробить один артикул между листами. Номер и количество только на первой строке.
        spec.rows.append(dict(kind="item", cells=["", "", n, "", name, total, ref]))
        spec.rows.append(dict(kind="cont", cells=["", "", "", "", order, "", package]))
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
        pdf.set_metadata(dict(title=f"{spec.code}   {spec.title}. Спецификация", subject="R8"))
        toc = []
        for i, rows in enumerate(pages, 1):
            ids = [r["cells"][2] for r in rows if r["kind"] == "item" and r["cells"][2]]
            toc.append([1, f"Позиции {ids[0]}–{ids[-1]}", i])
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
            check("R8" in field(185, 252 if i == 1 else 277, 205, 292), "Версия", i)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pcb", type=Path, default=R8 / "ADS1299_R8.kicad_pcb")
    parser.add_argument("--positions-only", action="store_true")
    args = parser.parse_args()
    parts, groups = join_sources(HERE / "division.json", R8 / "BOM_R8.csv", args.pcb, HERE / "components.json")
    refs = {r[0] for group in groups.values() for r in group}
    for path, target in [("manual_tht.csv", THT), ("pos_all_smd.csv", refs-THT), ("pos_all.csv", refs)]:
        with (R8 / path).open(encoding="utf-8-sig", newline="") as stream:
            check(Counter(row["Ref"] for row in csv.DictReader(stream)) == Counter(target), "Состав", path)
    positions(parts, groups, R8 / "spec_positions.csv")
    print("Е1 и СБ", len(parts), "позиций. Установлено", len(refs), "из них THT", len(THT))
    if not args.positions_only:
        render(build_spec(parts, groups), R8 / "KD")


if __name__ == "__main__":
    main()
