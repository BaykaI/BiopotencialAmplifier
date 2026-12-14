"""Общий PDF для просмотра и печати. Размеры листов не менять."""
from pathlib import Path
import pymupdf as pdf
from designations import ASSEMBLY as A, BOARD as B, REVISION

kd=Path(__file__).resolve().parents[1]/"KD"
book=pdf.open()
toc=[]
def item(code,title,count,labels=()):
    with pdf.open(kd/(code+".pdf")) as doc:
        assert len(doc)==count
        toc.append([1,title+"   ·   "+code,len(book)+1])
        for i,p in enumerate(doc):
            text=p.get_text().replace(" ","")
            assert code in text and REVISION in text,(code,i+1)
            if code in (A+"СБ",B+"СБ",A+"Э1",A+"Э2",A+"Э3",A+"Е1"):
                assert text.count(code)>=2,(code,i)
            if count>1:
                sub=labels[i] if labels else "Лист "+str(i+1)
                toc.append([2,sub,len(book)+i+1])
        book.insert_pdf(doc)
item(A+"СБ","Усилитель биопотенциалов. Сборочный чертёж",4,["Монтаж и габариты","Выносные элементы А–Г","Обратная сторона и изометрия","Варианты установки и пайки"])
item(A,"Спецификация усилителя",4)
item(A+"Е1","Схема деления изделия",1)
item(A+"Э1","Схема электрическая структурная",1)
item(A+"Э2","Схема электрическая функциональная",1)
item(A+"Э3","Схема электрическая принципиальная",1)
item(A+"ПЭ3","Перечень элементов",9)
item(B+"СБ","Плата печатная. Сборочный чертёж",6,["Отверстия и габариты","Структура платы","Слой 1. Верхний","Слой 2. Внутренний","Слой 3. Внутренний","Слой 4. Нижний"])
item(B,"Спецификация платы",1)
item(B+"Д33-УЛ","Удостоверяющий лист к данным для изготовления",1)
book.set_toc(toc,collapse=1)
book.set_metadata({"title":f"Усилитель биопотенциалов {A} · {REVISION}. Комплект КД","subject":"Сборочные чертежи, спецификации, схемы и перечень элементов"})
assert len(book)==29
target=kd/(A+" Комплект КД.pdf")
target.write_bytes(book.tobytes(garbage=4,deflate=True))
with pdf.open(target) as check:
    assert check.get_toc()==toc
    print(len(check),"листов,",len(toc),"закладок")
