"""Спецификация МПП и удостоверяющий лист Д33-УЛ.
Запуск: python spec_board.py. Зависимости и настройка шрифта — см. spec.py.
"""
from collections import Counter
import hashlib
import json
import re
from zipfile import ZipFile

from spec import BOARD, R8, check, preview, render, setup

TITLE = "Плата печатная"
DATA = BOARD + "Д33"
UL = DATA + "-УЛ"
ARCHIVE = R8 / (DATA + ".zip")
KD = R8 / "KD"
PROJECT = "ADS1299_R8"
FILES = [
    ("F_Cu.gtl", "Медь, слой 1"),
    ("In1_Cu.g1", "Медь, слой 2"),
    ("In2_Cu.g2", "Медь, слой 3"),
    ("B_Cu.gbl", "Медь, слой 4"),
    ("F_Mask.gts", "Паяльная маска, верх"),
    ("B_Mask.gbs", "Паяльная маска, низ"),
    ("F_Silkscreen.gto", "Маркировка, верх"),
    ("B_Silkscreen.gbo", "Маркировка, низ"),
    ("Edge_Cuts.gm1", "Контур платы"),
    ("PTH.drl", "Металлизированные отверстия"),
    ("NPTH.drl", "Неметаллизированные отверстия"),
    ("job.gbrjob", "Задание Gerber"),
]


def stackup():
    src = (R8 / (PROJECT + ".kicad_pcb")).read_text("utf8")
    stack = src.split("(stackup", 1)[1].split("(copper_finish", 1)[0]
    actual = []
    for layer in stack.split('(layer "')[1:]:
        def key(field):
            match = re.search(r"\(" + field + r" ([^)]*)\)", layer)
            return match[1].strip('"') if match else ""
        if key("thickness"):
            actual.append((layer.partition('"')[0], key("type"), float(key("thickness")), key("material")))
    check([x[0] for x in actual] == ["F.Mask", "F.Cu", "dielectric 1", "In1.Cu", "dielectric 2",
                                     "In2.Cu", "dielectric 3", "B.Cu", "B.Mask"], "Слои МПП")
    check(Counter(a[1:] for a in actual[1:-1]) ==
          {("copper", .018, ""): 4, ("prepreg", .115, "FR4 2116 TG150"): 2,
           ("core", 1.164, "FR4 TG150"): 1}, "Пересмотреть состав МПП")
    check(abs(sum(a[2] for a in actual) - 1.5) < 1e-8, "Толщина МПП")
    edge = [s for s in src.split("\n\t(gr_line")[1:] if '(layer "Edge.Cuts")' in s[:180]]
    endpoints = [tuple(map(float, xy)) for line in edge
                 for xy in re.findall(r"\((?:start|end) ([-.\d]+) ([-.\d]+)\)", line[:150])]
    corners = {(0, 0), (157.30, 0), (0, 110.11), (157.30, 110.11)}
    check(len(edge) == 4 and Counter(endpoints) == Counter({p: 2 for p in corners}), "Контур МПП")


def archive_info():
    payload = ARCHIVE.read_bytes()
    md5 = hashlib.md5(payload, usedforsecurity=False).hexdigest()
    sha = hashlib.sha256(payload).hexdigest()
    with ZipFile(ARCHIVE) as z:
        names = [(PROJECT + "-" + s, title) for s, title in FILES]
        check(Counter(z.namelist()) == Counter(n for n, _ in names) and z.testzip() is None, "Состав Д33")
        job = json.loads(z.read(PROJECT + "-job.gbrjob"))
        meta = job["Header"]["GenerationSoftware"]
        info = job["GeneralSpecs"]
        check(meta["Vendor"] == "KiCad" and meta["Application"] == "Pcbnew", "Система проектирования")
        check(info["ProjectId"]["Revision"] == "R8" and info["ProjectId"]["Name"] == PROJECT,
              "Ревизия или проект Д33")
        check(set(j["Path"] for j in job["FilesAttributes"]) == {n for n, _ in names[:9]}, "Файлы Gerber")
        for name, _ in names[:9]:
            check(b"%TF.FileFunction," in z.read(name)[:1024], "Не найден атрибут X2", name)
        for name, _ in names[9:11]:
            check(z.read(name).startswith(b"M48"), "Не найден заголовок сверловки", name)
        contour = z.read(PROJECT + "-Edge_Cuts.gm1").decode("ascii")
        points = re.findall(r"X(-?\d+)Y(-?\d+)D0[12]\*", contour)
        check("%FSLAX46Y46*%" in contour and "%MOMM*%" in contour and
              set(points) == {("0", "0"), ("157300000", "0"), ("0", "-110110000"),
                              ("157300000", "-110110000")}, "Размеры контура Gerber")
        return len(payload), md5, sha, meta["Version"], [(n, t, z.getinfo(n).file_size) for n, t in names]


def build_spec():
    stackup()
    sp = setup(TITLE, BOARD)
    import normcheck
    # ГОСТ Р 2.051-2023, приложение А, графа 2. Суффикс УЛ ставится после кода ДЭ.
    for des in (BOARD + "СБ", DATA, UL.removesuffix("-УЛ")):
        check(not normcheck.check_code(des), "Проверка обозначения", des)
    check(UL == DATA + "-УЛ", "Обозначение удостоверяющего листа")
    sp.section("Документация")
    sp.item(fmt="А2", des=BOARD + "СБ", name="Сборочный чертёж", note="6 листов")
    sp.item(des=DATA, name="Данные проектирования", note="ZIP")
    sp.item(fmt="А4", des=UL, name="Удостоверяющий лист")
    sp.section("Материалы")
    # Размеры слоёв в изделии, без технологических полей производственной панели.
    sp.item(name="Препрег FR4 2116 TG150\nТолщина 0,115 мм\n157,30 × 110,11 мм", qty=2, note="шт.")
    sp.blank()
    sp.item(name="Стеклотекстолит\nфольгированный FR4 TG150\nДиэлектрик 1,164 мм\nМедь 18 мкм с двух сторон\n157,30 × 110,11 мм", qty=1, note="шт.")
    sp.blank()
    sp.item(name="Фольга медная\nТолщина 18 мкм\n157,30 × 110,11 мм", qty=2, note="шт.")
    return sp


def certificate():
    """ГОСТ Р 2.051-2023, приложение А, форма 1. Реквизиты подписей оставлены пустыми."""
    import eskd as E
    import pymupdf as fitz

    size, md5, sha, version, files = archive_info()
    filename = KD / (UL + ".pdf")
    title = "Данные проектирования\nУдостоверяющий лист"
    sh = E.Sheet("A4", title, UL, form="2", doc="text", ver="R8")
    expected = []

    def line(x1, y1, x2, y2, width=E.LW_MAIN):
        sh.line((x1, y1), (x2, y2), width, track=False)

    def put(x1, x2, y, label, size=E.S35, align="center"):
        if E.tw(label, size) > x2-x1-2.4:
            size = E.S25
        check(E.tw(label, size) <= x2-x1-2, "Ширина поля", label, x1, x2, E.tw(label, size))
        x = {"center": (x1+x2)/2, "left": x1+1.3, "right": x2-1.3}[align]
        sh.text(x, y, label, ha=align, size=size, track=False)
        expected.append((x1, x2, y, label))

    # Порядковый номер, обозначение, версия, наименование, алгоритм и хэш-код.
    for x in (29, 68, 87, 136):
        line(x, 292, x, 259)
    for y in (277, 259):
        line(20, y, 205, y)
    put(20, 29, 284.5, "№", E.S25)
    put(29, 68, 284.5, "Обозначение ДЭ", E.S25)
    put(68, 87, 284.5, "Версия", E.S25)
    put(87, 136, 284.5, "Наименование ДЭ", E.S25)
    put(136, 205, 288, "Алгоритм хэш-кода MD5", E.S25)
    line(136, 284.5, 205, 284.5, E.LW_THIN)
    put(136, 205, 280.7, "Хэш-код", E.S25)
    put(20, 29, 268, "—")
    put(29, 68, 268, DATA, E.S25)
    put(68, 87, 268, "R8")
    put(87, 136, 271, "Данные")
    put(87, 136, 265, "проектирования")
    put(136, 205, 268, md5, E.S25)

    # Дополнительные графы. Проверка целостности относится к ZIP целиком.
    fields = [
        ("Имя файла", ARCHIVE.name),
        ("Размер файла", f"{size:,}".replace(",", " ") + " байт"),
        ("САПР и версия", "KiCad Pcbnew " + version),
        ("Форматы данных", "Gerber X2, Gerber Job, Excellon"),
        ("SHA-256", sha),
    ]
    for i, (head, value) in enumerate(fields):
        y = 259 - i * 10
        put(20, 63, y-5, head, E.S25, "left")
        put(63, 205, y-5, value, E.S25 if i == 4 else E.S35, "left")
        line(20, y-10, 205, y-10, E.LW_MAIN if i == 4 else E.LW_THIN)
    line(63, 259, 63, 209)

    # Справочные данные о файлах в архиве. Суммы выше рассчитаны по сжатому архиву.
    put(20, 205, 199, "Состав архива", E.S50)
    for y in (191, 181, 73):
        line(25, y, 200, y)
    for x in (25, 100, 172, 200):
        line(x, 191, x, 73)
    put(25, 100, 186, "Имя файла")
    put(100, 172, 186, "Назначение")
    put(172, 200, 186, "Размер, байт", E.S25)
    for i, (name, label, length) in enumerate(files):
        y = 181 - 9*i
        if i:
            line(25, y, 200, y, E.LW_THIN)
        put(25, 100, y-4.5, name, E.S25, "left")
        put(100, 172, y-4.5, label, E.S25, "left")
        put(172, 200, y-4.5, f"{length:,}".replace(",", " "), E.S25, "right")
    put(25, 200, 64.5, "Хэш-коды рассчитаны для архива ZIP целиком.", E.S25, "left")
    put(25, 200, 57, "В таблице приведены размеры файлов после распаковки.", E.S25, "left")
    check(not sh.check(), "Компоновка удостоверяющего листа", sh.check())
    sh.save(filename)
    with fitz.open(filename) as doc:
        doc.set_metadata({"title": UL + "   " + title.replace("\n", ". "), "subject": "R8"})
        mm = 72 / 25.4
        page = doc[0]
        check(UL in page.get_text() and len(doc) == 1, "Основная надпись УЛ")
        runs = []
        for run in page.get_texttrace():
            a, b, c, d = (v/mm for v in run["bbox"])
            text = "".join(chr(ch[0]) for ch in run["chars"]).replace(" ", "")
            runs.append((a, 297-(b+d)/2, c, text))
        for x1, x2, y, label in expected:
            seen = [(a, c, t) for a, cy, c, t in runs if x1 < (a+c)/2 < x2 and abs(cy-y) < 2.5]
            check("".join(t for _, _, t in seen) == label.replace(" ", "") and
                  all(x1+.45 < a < c < x2-.45 for a, c, t in seen if t), "Поле УЛ", label, seen)
        buf = doc.tobytes(deflate=True, garbage=4)
    filename.write_bytes(buf)
    preview(filename)
    print(filename, "MD5", md5)


if __name__ == "__main__":
    render(build_spec(), KD)
    certificate()
