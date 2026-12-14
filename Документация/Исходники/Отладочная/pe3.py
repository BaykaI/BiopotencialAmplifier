"""Перечень элементов усилителя биопотенциалов, ревизия R8."""
import os
import re
import sys
import subprocess
from collections import Counter
from pathlib import Path

from designations import ASSEMBLY, OUTPUT, REVISION
from parts import pins, pname, values, items

os.environ["MPLBACKEND"] = "Agg"
os.environ.setdefault("ESKD_FONT", "C:/Windows/Fonts/GOST_BU.ttf")
sys.path.insert(0, str(Path.home() / ".codex/skills/gost-drafting/scripts"))
import eskd as E
import normcheck as N
import textdocs as T
import matplotlib
import pymupdf as fitz

matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["pdf.compression"] = 9
CODE = ASSEMBLY + "ПЭ3"
FILE = OUTPUT / (CODE + ".pdf")
SCHEMA = OUTPUT / (ASSEMBLY + "Э3.pdf")
SOURCES = {}
assert E.FONT_IS_GOST and not N.check_code(CODE)


def expand(s):
    return N.expand_refs((s or "").replace("–", "-").replace("—", "-"))


def read_items():
    for ref, row in items.items():
        name,note=row["spec"]
        assert pname(ref) not in SOURCES
        SOURCES[pname(ref)]=(tuple(name) if isinstance(name,list) else name,note)
    assert len(SOURCES)==len(pins)==411
    with fitz.open(SCHEMA) as doc:
        # Обычный get_text сливает X105 с соседней надписью DRDY_N на схеме.
        raw = "\n".join("".join(chr(c[0]) for c in obj["chars"]) for obj in doc[0].get_texttrace())
        assert ASSEMBLY+"Э3" in doc[0].get_text()
        # Номер версии в графе 35 похож на позицию резистора.
        # Проверяем содержимое графы отдельно, позиции ищем в поле схемы.
        page = doc[0]
        mm = 72 / 25.4
        w, h = page.rect.width, page.rect.height
        version = fitz.Rect(w-15*mm, h-55*mm, w-5*mm, h-45*mm)
        assert REVISION in page.get_text(clip=version)
        body = page.get_text(clip=fitz.Rect(0,0,w,h-60*mm))
        body += "\n" + page.get_text(clip=fitz.Rect(0,h-62*mm,w-190*mm,h))
        schrefs = set(re.findall(r"(?<![\w])(?:DA|DD|G|HL|L|C|R|VD|XP|XS|X)\d+(?!\w)",body))
        schrefs.update(x for x in raw.splitlines() if re.fullmatch(r"X\d{3}",x))
        errors = N.check_refs(schrefs,SOURCES)
        assert not errors,errors
    print(f"Сверены Э3 и перечень {REVISION}.", Counter(T.refkey(k)[0] for k in SOURCES))


HEADS = {"C":"Конденсаторы керамические", "R":"Резисторы постоянные Yageo"}
BREAKS = {"C141","C241","C341","C441","C180","C601","DA1","HL2",
          "R161","R201","R261","R361","R401","R461","R601","VD1","X101","XP1"}
BLANK = {"kind":"blank"}


class AmplifierPE(T.PE):
    def _emit(self, run):
        refs = [it["ref"] for it in run]
        first, last = refs[0], refs[-1]
        pos = first if len(refs)==1 else first+(", " if len(refs)==2 else "—")+last
        assert expand(pos)==refs
        self.rows.append(dict(kind="item",refs=refs,pos=pos,name=run[0]["name"],note=run[0]["note"]))

    def _pages(self):
        pages = []
        for row in self.rows:
            ref = row["refs"][0]
            pre = T.refkey(ref)[0]
            heading = pre in HEADS and (not pages or last!=pre)
            extra = int(heading or ref in BREAKS)
            if not pages or len(pages[-1])+1+extra>T._sheet_rows(len(pages)==1):
                pages.append([])
                heading=pre in HEADS
            if heading:
                pages[-1].append(dict(kind="group",name=HEADS[pre]))
            elif pages[-1] and ref in BREAKS:
                pages[-1].append(BLANK)
            pages[-1].append(row)
            last=pre
        for i,page in enumerate(pages):
            assert len(page)<=T._sheet_rows(i==0),(i+1,len(page))
        return pages

    def _draw_page(self, sh, chunk, first):
        # Избыток 1 мм на форме 2а отдаём последней пустой строке.
        top=T.TOP-T.HEAD
        sh.line((20,top),(205,top),E.LW_MAIN,track=False)
        x=20
        for width,label,_ in self.cols:
            lines=label.split("\n")
            for j,line in enumerate(lines):
                sz=E.S35 if E.tw(line)<width-2 and len(lines)==1 else E.S25
                sh.text(x+width/2,top+T.HEAD/2+2*(len(lines)-1)-4*j,line,size=sz,track=False)
            x+=width
            if x<205:
                sh.line((x,T.TOP),(x,sh.stamp_top),E.LW_MAIN,track=False)
        for j in range(1,T._sheet_rows(first)):
            y=top-j*T.ROW
            sh.line((20,y),(205,y),E.LW_THIN,track=False)
        for j,row in enumerate(chunk):
            self._draw_row(sh,row,top-(j+.5)*T.ROW-.2,None)

    def _draw_row(self, sh, row, yc, widths):
        def put(left,right,s,align="left",size=E.S35,pad=1.6,y=yc):
            if not s:
                return
            if E.tw(s,size) > right-left-2*pad:
                size=E.S25
            assert E.tw(s,size) <= right-left-2*pad+.05,(s,E.tw(s,size),right-left-2*pad)
            x = {"center":(left+right)/2,"left":left+pad,"right":right-pad}[align]
            sh.text(x,y,s,ha=align,size=size,track=False)
        if row["kind"]=="blank":
            return
        if row["kind"]=="group":
            put(40,150,row["name"],"center")
            return
        pos, name, note = row["pos"],row["name"],row["note"]
        if E.tw(pos,E.S25) > 18:
            # В 20-миллиметровой графе диапазон вида VD101—VD105 занимает две строки.
            first,last=pos.split("—")
            put(20,40,first+"—","center",E.S25,1,y=yc+1.8)
            put(20,40,last,"center",E.S25,1,y=yc-1.8)
        else:
            put(20,40,pos,"center",E.S25,1)
        if isinstance(name,tuple):
            part,nominal,tolerance,voltage=name
            put(40,86,part)
            put(86,110,nominal,"right")
            put(110,131,tolerance,"center")
            put(131,150,voltage,"right",pad=2.5)
        else:
            put(40,150,name)
        put(150,160,str(len(row["refs"])),"center",pad=1)
        put(160,205,note,size=E.S25 if not isinstance(name,tuple) else E.S35,pad=1.25)


def produce():
    read_items()
    pe = AmplifierPE("Усилитель биопотенциалов",CODE,heads=False,ver=REVISION)
    for ref, (name,note) in SOURCES.items():
        pe.add(ref,name,note)
    pe.build()
    pe.rows = [row for row in pe.rows if row["kind"]=="item"]
    pages=pe._pages()
    print("Строки по листам", [len(p) for p in pages])
    allrefs=[ref for row in pe.rows for ref in row["refs"]]
    assert allrefs==sorted(SOURCES,key=T.refkey) and len(allrefs)==411
    print("Группы",Counter(T.refkey(row["refs"][0])[0] for row in pe.rows))
    issues=pe.render(FILE)
    assert not issues,issues
    with fitz.open(FILE) as pdf:
        pdf.set_metadata({"title":f"{CODE}   Усилитель биопотенциалов. Перечень элементов",
                          "subject":f"К схеме электрической принципиальной {ASSEMBLY}Э3. Ревизия {REVISION}"})
        toc = []
        for i,chunk in enumerate(pages,1):
            refs = [ref for row in chunk if row["kind"]=="item" for ref in row["refs"]]
            toc.append([1,f"{refs[0]} — {refs[-1]}",i])
        pdf.set_toc(toc)
        for _,_,i,info in pdf.get_toc(simple=False):
            pdf.xref_set_key(info["xref"],"A",f"<</S/GoTo /D[{pdf[i-1].xref} 0 R /Fit]>>")
        pdf.xref_set_key(pdf.pdf_catalog(),"OpenAction",f"[{pdf[0].xref} 0 R /Fit]")
        out=pdf.tobytes(garbage=4,deflate=True)
    FILE.write_bytes(out)
    verify(pages)
    subprocess.run(["pdftoppm","-r","144","-png",str(FILE),str(FILE.with_suffix(""))],check=True)
    print(FILE)


def verify(pages):
    mm=72/25.4
    refs=[]
    with fitz.open(FILE) as pdf:
        assert len(pdf)==len(pages)==len(pdf.get_toc()) and not pdf.embfile_count()
        for i, (page,chunk) in enumerate(zip(pdf,pages),1):
            assert abs(page.rect.width/mm-210)<0.01 and abs(page.rect.height/mm-297)<0.01
            assert not page.get_links()
            parts=[]
            for obj in page.get_texttrace():
                text="".join(chr(c[0]) for c in obj["chars"])
                x0,y0,x1,y1=[v/mm for v in obj["bbox"]]
                parts.append((x0,(y0+y1)/2,x1,text))
            def field(x,y,xx,yy):
                return "".join(a[3] for a in parts if x<=(a[0]+a[2])/2<=xx and y<a[1]<yy).replace(" ","")
            assert CODE in field(85,252 if i==1 else 277,205,292)
            assert REVISION in page.get_text().split()
            assert str(i)==(field(170,272,185,277) if i==1 else field(195,282,205,292))
            if i==1:
                assert "Переченьэлементов" in field(85,267,155,292)
                assert str(len(pdf))==field(185,272,205,277)
            for k,row in enumerate(chunk):
                y=20+8*k
                if row["kind"]!="item":
                    continue
                pos=field(20,y,40,y+8).replace(",",", ")
                nominal=field(40,y,150,y+8)
                qty=field(150,y,160,y+8)
                note=field(160,y,205,y+8)
                assert pos==row["pos"] and len(expand(pos))==int(qty),(pos,row,qty)
                assert nominal=="".join(row["name"]).replace(" ",""),(nominal,row)
                assert note==row["note"].replace(" ",""),(note,row)
                refs.extend(expand(pos))
                for x0,cy,x1,s in parts:
                    if y<cy<y+8 and x0>19 and s.strip():
                        assert any(x0>a+.55 and x1<b-.55 for a,b in [(20,40),(40,150),(150,160),(160,205)]),(i,s,x0,x1)
            print("Лист",i, "проверен", sorted(set(f[3] for f in page.get_fonts())))
    assert len(refs)==len(set(refs))==411 and not N.check_refs(SOURCES,refs)
    print("Проверены 411 позиций, все графы и количества в готовом PDF.")


if __name__=="__main__":
    produce()
