"""Выпуск КД на многослойную и двустороннюю платы браслета R3."""
from pathlib import Path
import collections, hashlib, json, os, sys, re, math
from zipfile import ZipFile
from collections import Counter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as Curve
from matplotlib.patches import PathPatch
from matplotlib.transforms import Affine2D
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
sys.path.insert(0,os.environ.get("ESKD_SCRIPTS",str(Path.home()/".codex/skills/gost-drafting/scripts")))
if Path("C:/Windows/Fonts/GOST_BU.ttf").is_file():os.environ.setdefault("ESKD_FONT","C:/Windows/Fonts/GOST_BU.ttf")
import eskd as E, normcheck as N, kicad_pcb as P, pcb_asm as A
import pymupdf as fitz
matplotlib.rcParams.update({"pdf.fonttype":42,"pdf.compression":9})
root=Path(os.environ["RELEASE_DIR"]) if "RELEASE_DIR" in os.environ else Path(__file__).resolve().parents[3]
assert E.FONT_IS_GOST
def check(cond,*args):
    if not cond: raise ValueError(args)
def preview(f):
    folder=f.parent/"preview";folder.mkdir(exist_ok=True)
    with fitz.open(f) as book:
        for i,p in enumerate(book,1):
            p.get_pixmap(dpi=144).save(folder/(f.stem+(f"-{i}" if len(book)>1 else "")+".png"))

def sheet(i):
    return E.Sheet("A3","Плата печатная" if small else "Плата печатная\nСборочный чертёж",code,
             "Стеклотекстолит FR-4 TG150" if small else "", "5:1" if small else "4:1","",
             form="1" if i==1 else "2a",sheet=str(i),sheets="1" if small else "8",ver="R3",doc="drawing")
def save(s,i,pdf):
    print(code,i,s.check(),N.lint_sheet(s)[:3])
    s.save(pdf);plt.close(s.fig)

def outline(s,x,y,k):
    v=E.V(s,x,y,k)
    s.poly([v.p(*q) for q in d["outline"][:-1]],E.LW_MAIN)
    return v
def drillmap(pdf):
    s=sheet(1)
    if not small: s.text(151,274,"Вид со стороны установки элементов",size=E.S50)
    k=5 if small else 4
    x,y=(43,109) if small else (43,105)
    v=outline(s,x,y,k)
    with s.group("holes"):
        for a,b,diam,pad in d["vias"]:
            assert (diam,pad)==(.3,.6)
            E.hole_sign(s,v.p(a,b),"dot",1.3)
        for a,b,diam,pa,pb in d["pth"]["holes"]:
            if diam==.6:
                assert a in (3.68,12.32) or min(abs(a-3.68),abs(a-12.32))<1e-6
                cx,cy=v.p(a,b)
                s.line((cx-1.5,cy-2.25),(cx-1.5,cy+2.25),E.LW_MAIN,track=False)
                s.line((cx+1.5,cy-2.25),(cx+1.5,cy+2.25),E.LW_MAIN,track=False)
                s.arc((cx,cy+2.25),1.5,0,180,E.LW_MAIN,track=False)
                s.arc((cx,cy-2.25),1.5,180,360,E.LW_MAIN,track=False)
            else:E.hole_sign(s,v.p(a,b),"plus" if diam==.75 else "x",3.3)
    v.dim((0,0),(W,0),-16,E.num(W))
    v.dim((0,0),(0,H),-12,E.num(H),"v",tpos=.68)
    rad=1 if small else 1.5
    s.leader(v.p(W-rad+rad*.7071,H-rad+rad*.7071),(x+k*W+8,y+k*H+11),"R"+E.num(rad),under="4 угла")
    tx=254 if small else 283
    ty=249 if small else 231
    rows=[["","0,30","0,60","Да",str(len(d["vias"]))]]
    if small:
        rows.extend([["","0,75","1,50","Да","2"],["","0,90","1,65","Да","4"],["Паз","0,60 × 1,50","1,10 × 2,00","Да","4"]])
        assert Counter(tuple(i[2:])for i in d["pth"]["holes"])=={(.6,1.1,2.0):4,(.75,1.5,1.5):2,(.9,1.65,1.65):4}
    else:
        E.cutmark(s,(x-10,158),(1,0),"А",(0,-1))
        E.cutmark(s,(x+k*W+11,158),(-1,0),"А",(0,-1))
    widths=[16,35,35,31,20] if small else [14,25,25,26,18]
    s.table(tx,ty,["Знак","Размер\nотверстия","Размер\nплощадки","Металли-\nзация","Кол."],rows,widths,h=9,hh=14,title="Таблица отверстий")
    with s.group("holes_tab"):
        for i,(tag,sz) in enumerate([("dot",1.3),("plus",3.3),("x",3.3)][:3 if small else 1]):
            E.hole_sign(s,(tx+widths[0]/2,ty-14-9*i-4.5),tag,sz)
    if small:
        s.table(tx,180,["Паз","X, мм","Y, мм","Длина, мм"],[[str(i+1),E.num(a),E.num(b),"1,50"] for i,(a,b) in enumerate([(3.68,19.60),(3.68,23.40),(12.32,19.60),(12.32,23.40)])],[22,36,36,43],h=8,hh=9,title="Центры пазов разъёма J1")
        s.text(133,260,"Вид со стороны установки элементов",size=E.S50)
    notes=[
        "Плату изготовить по данным "+DATA+". Размеры указаны после металлизации.",
        "Толщина платы 1,50 мм. "+("Медь на обеих сторонах 35 мкм." if small else "Структура дана на листе 2, рисунок меди на листах 3–8."),
        "Маска зелёная с двух сторон. Переходные отверстия закрыть маской с обеих сторон. Маркировка белая. Покрытие площадок — иммерсионное золото по никелю.",
        "Контур фрезеровать. Допуски размеров и положения отверстий согласовать с изготовителем."]
    if small:notes.insert(1,"Координаты центров пазов даны от левого верхнего угла. Ось X направлена вправо, ось Y вниз. Длинная ось паза параллельна оси Y.")
    else:notes.append("В зоне антенны шириной 5 мм сохранить вырезы в меди на всех слоях согласно данным проектирования.")
    s.tnotes(notes,x=236 if small else 267,y=69,width=168 if small else 135,size=E.S25,step=5.1)
    save(s,1,pdf)

def section(pdf):
    s=sheet(2)
    layers=A.stack_layers(d["stackup"])
    assert [l["thickness"] for l in layers]==[.017,.018,.115,.018,.51,.018,.115,.018,.51,.018,.115,.018,.017]
    pos={"dielectric "+str(i):1 if i%2 else 2 for i in range(1,6)}
    pos.update({"F.Cu":3,"B.Cu":3})
    A.stackup_section(s,66,231,76,layers,"А–А",min_t=6,k_diel=74,mat_pos=pos)
    rows=[]
    for l in layers:
        n=l['name'];ty=l['kind']
        fn="Wrist_EMG16_R3-"
        if ty=='cu':
            q=l['n']//2; fn+=n.replace(".","_")+"."+["gtl","g1","g2","g3","g4","gbl"][q-1]
            name="Слой "+str(q)
            mat="Фольга, поз. 3" if q in (1,6) else "Медь основания"
        elif ty=='diel':
            name="Препрег" if pos[n]==1 else "Основание"
            fn="—";mat="FR-4 2116, поз. 1" if pos[n]==1 else "FR-4, поз. 2"
        else:
            name="Маска";mat="Зелёная";fn+="F_Mask.gts" if n=="F.Mask" else "B_Mask.gbs"
        rows.append([str(l["n"]),name,fn,E.num(l['thickness']),mat])
    s.table(184,250,["№","Слой","Файл фотошаблона","Толщина, мм","Материал"],rows,[13,31,75,31,54],h=8.5,hh=10,title="Структура платы")
    s.tnotes(["Толщины на разрезе А–А показаны условно. В таблице приведены номинальные толщины слоёв в миллиметрах.",
              "Слои перечислены от стороны установки элементов. Позиции материалов даны по спецификации "+BOARD+".",
              "Слои 2 и 5 отведены под общий провод, слои 3 и 4 под питание и сигнальные цепи.",
              "До изготовления согласовать с изготовителем итоговую толщину пакета после прессования."],
              x=184,y=62,width=200,size=E.S35,step=6.4)
    save(s,2,pdf)


def setup(title,code):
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
    for designation in [code]:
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

    return AmplifierSpec(title, code, reserve=2, ver="R3")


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


def build_spec():

    sp = setup("Плата печатная", BOARD)
    import normcheck
    # ГОСТ Р 2.051-2023, приложение А, графа 2. Суффикс УЛ ставится после кода ДЭ.
    for des in (BOARD + "СБ", DATA, UL.removesuffix("-УЛ")):
        check(not normcheck.check_code(des), "Проверка обозначения", des)
    check(UL == DATA + "-УЛ", "Обозначение удостоверяющего листа")
    sp.section("Документация")
    sp.item(fmt="А3", des=BOARD + "СБ", name="Сборочный чертёж", note="8 листов")
    sp.item(des=DATA, name="Данные проектирования", note="ZIP")
    sp.item(fmt="А4", des=UL, name="Удостоверяющий лист")
    sp.section("Материалы")
    # Размеры слоёв в изделии, без технологических полей производственной панели.
    sp.item(name="Препрег FR4 2116 TG150\nТолщина 0,115 мм\n54 × 38 мм", qty=3, note="шт.")
    sp.blank()
    sp.item(name="Стеклотекстолит\nфольгированный FR4 TG150\nДиэлектрик 0,510 мм\nМедь 18 мкм с двух сторон\n54 × 38 мм", qty=2, note="шт.")
    sp.blank()
    sp.item(name="Фольга медная\nТолщина 18 мкм\n54 × 38 мм", qty=2, note="шт.")
    return sp


def certificate():
    """ГОСТ Р 2.051-2023, приложение А, форма 1. Реквизиты подписей оставлены пустыми."""
    import eskd as E
    import pymupdf as fitz

    size, md5, sha, version, files = archive_info()
    filename = KD / (UL + ".pdf")
    title = "Данные проектирования\nУдостоверяющий лист"
    sh = E.Sheet("A4", title, UL, form="2", doc="text", ver="R3")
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
    put(68, 87, 268, "R3")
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
        dy = 108/len(files)
        y = 181 - dy*i
        if i:
            line(25, y, 200, y, E.LW_THIN)
        put(25, 100, y-dy/2, name, E.S25, "left")
        put(100, 172, y-dy/2, label, E.S25, "left")
        put(172, 200, y-dy/2, f"{length:,}".replace(",", " "), E.S25, "right")
    put(25, 200, 64.5, "Хэш-коды рассчитаны для архива ZIP целиком.", E.S25, "left")
    put(25, 200, 57, "В таблице приведены размеры файлов после распаковки.", E.S25, "left")
    check(not sh.check(), "Компоновка удостоверяющего листа", sh.check())
    sh.save(filename)
    with fitz.open(filename) as doc:
        doc.set_metadata({"title": UL + "   " + title.replace("\n", ". "), "subject": "R3"})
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


def archive_info():
    payload=ARCHIVE.read_bytes()
    with ZipFile(ARCHIVE) as z:
        job=json.loads(z.read(PROJECT+"-job.gbrjob"))
        meta=job["Header"]["GenerationSoftware"]
        assert job["GeneralSpecs"]["LayerNumber"]==(2 if small else 6)
        names=[(PROJECT+"-"+n,title) for n,title in FILES]
        assert set(z.namelist())=={n for n,_ in names} and z.testzip()==None
        sizes=job["GeneralSpecs"]["Size"]
        assert abs(sizes["X"]-W-.05)<.0001 and abs(sizes["Y"]-H-.05)<.0001
        holes=z.read(PROJECT+"-PTH.drl").decode("utf8").splitlines()
        assert sum(q.startswith("X") for q in holes)==(60 if small else 257)
        assert sum("G85" in q for q in holes)==(4 if small else 0)
        return len(payload),hashlib.md5(payload).hexdigest(),hashlib.sha256(payload).hexdigest(),meta["Version"],[(n,l,z.getinfo(n).file_size)for n,l in names]

def copper(pdf):
    titles=["Верхний наружный","Первый внутренний","Второй внутренний","Третий внутренний","Четвёртый внутренний","Нижний наружный"]
    for i,(ext,t) in enumerate(zip(["gtl","g1","g2","g3","g4","gbl"],titles),1):
        layer=data["layers"][ext]
        s=sheet(i+2)
        s.text(217,261,"Слой %d. %s"%(i,t),size=E.S50)
        s.text(217,250,"Вид со стороны установки элементов",size=E.S35)
        x,y=109,83
        artwork(s.ax,layer["groups"],x,y,4)
        outline(s,x,y,4)
        s.table(x,68,["Слой разреза","Файл фотошаблона","Материал","Толщина, мкм"],
                [[str(i*2),layer["name"],"Медь","18"]],[43,86,42,45],h=8,hh=8,size=E.S35)
        s.text(217,42,"Проводящий рисунок показан чёрным. Отверстия — по листу 1.",size=E.S35)
        save(s,i+2,pdf)

if __name__=="__main__":
    for small,name,BOARD in [(False,"Браслет","МГТУ.758753.372"),(True,"Зарядка","МГТУ.758752.374")]:
        DATA=BOARD+"Д33";UL=DATA+"-УЛ"
        KD=root/"Документация"/name;KD.mkdir(exist_ok=True,parents=True)
        pcb=next((root/"PCB"/name).glob("*.kicad_pcb"))
        PROJECT=pcb.stem
        ARCHIVE=root/"К изготовлению"/name/(DATA+".zip")
        copper_files=["F_Cu.gtl"]+([] if small else [f"In{i}_Cu.g{i}"for i in range(1,5)])+["B_Cu.gbl"]
        FILES=[(n,"Медь, слой "+str(i))for i,n in enumerate(copper_files,1)]+[
            ("F_Mask.gts","Паяльная маска, верх"),("B_Mask.gbs","Паяльная маска, низ"),
            ("F_Silkscreen.gto","Маркировка, верх"),("B_Silkscreen.gbo","Маркировка, низ"),
            ("Edge_Cuts.gm1","Контур платы"),("PTH.drl","Металлизированные отверстия")]
        if small:FILES.append(("NPTH.drl","Без металлизации, пустой файл"))
        FILES.append(("job.gbrjob","Задание Gerber"))
        code=BOARD+("" if small else "СБ")
        d=P.load_board(str(pcb));W,H=(round(v,5) for v in d["size"])
        assert (W,H)==((36,26)if small else(54,38))
        if not small:
            data=json.loads(Path(sys.argv[1]).read_text("utf8"))
            assert data["md5"]==hashlib.md5(ARCHIVE.read_bytes()).hexdigest()
        assert not N.check_code(code)
        target=KD/(code+".pdf")
        with PdfPages(target,metadata={"Title":code+" · R3 · Плата печатная"}) as pdf:
            drillmap(pdf)
            if not small:section(pdf);copper(pdf)
        preview(target)
        if not small:render(build_spec(),KD)
        certificate()
