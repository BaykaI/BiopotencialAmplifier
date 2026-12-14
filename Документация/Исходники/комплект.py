"""Собирает три альбома и сводный PDF по актуальным платам без масштабирования."""
from pathlib import Path
import pymupdf as pdf
import hashlib

kd=Path(__file__).resolve().parents[1]
projects=[
 ("Браслет","МГТУ.468731.373","МГТУ.758753.372","R3",28),
 ("Зарядка","МГТУ.436431.375","МГТУ.758752.374","R3",14),
 ("Отладочная","МГТУ.468731.362","МГТУ.758755.361","R8",29)]
def assembly_labels(rev):
    detail=["Выносные элементы А–Г"] if rev=="R8" else []
    return ["Монтаж и габариты"]+detail+["Обратная сторона и изометрия","Варианты установки и пайки"]
def save(doc,toc,path,title):
    doc.set_metadata({"title":title,"subject":"Конструкторская документация"})
    doc.set_toc(toc,collapse=1)
    doc.xref_set_key(doc.pdf_catalog(),"OpenAction",f"[{doc[0].xref} 0 R /Fit]")
    path.write_bytes(doc.tobytes(garbage=4,deflate=True))
    with pdf.open(path) as check:
        assert len(check)==len(doc) and check.get_toc()==toc
        print(path.name,"·",len(doc),"л.")
def bundle(folder,a,b,rev,n):
    doc=pdf.open();toc=[]
    def add(code,title,graphic=False,labels=None):
        with pdf.open(kd/folder/(code+".pdf")) as src:
            if code==a+"СБ":
                assert len(src)==len(labels)
                assert (kd.parent/"К изготовлению"/folder/"Монтаж"/(code+".pdf")).read_bytes()==(kd/folder/(code+".pdf")).read_bytes()
            toc.append([1,title+"   ·   "+code,len(doc)+1])
            for i,page in enumerate(src):
                text=page.get_text().replace(" ","")
                assert text.count(code)>=(2 if graphic else 1) and rev in text,(code,i+1)
                if len(src)>1:
                    label=labels[i] if labels else "Лист "+str(i+1)
                    toc.append([2,label,len(doc)+i+1])
                if code.endswith("Д33-УЛ"):
                    payload=(kd.parent/"К изготовлению"/folder/(b+"Д33.zip")).read_bytes()
                    assert hashlib.md5(payload).hexdigest() in text.lower()
                    assert hashlib.sha256(payload).hexdigest() in text.lower()
            doc.insert_pdf(src)
    add(a+"СБ","Сборочный чертёж узла",True,assembly_labels(rev))
    add(a,"Спецификация узла")
    add(a+"Е1","Схема деления изделия",True)
    add(a+"Э1","Схема электрическая структурная",True)
    add(a+"Э2","Схема электрическая функциональная",True)
    add(a+"Э3","Схема электрическая принципиальная",True,["Каналы 1–8","Каналы 9–16","Радиомодуль и синхронизация","Питание"])
    add(a+"ПЭ3","Перечень элементов")
    if folder=="Зарядка":add(b,"Плата печатная",True)
    else:
        layers=4 if rev=="R8" else 6
        faces=["Верхний"]+["Внутренний"]*(layers-2)+["Нижний"]
        add(b+"СБ","Плата печатная. Сборочный чертёж",True,["Габариты и отверстия","Структура платы"]+[f"Слой {i}. {face}" for i,face in enumerate(faces,1)])
        add(b,"Спецификация платы")
    add(b+"Д33-УЛ","Удостоверяющий лист к данным для изготовления")
    assert len(doc)==n
    path=kd/folder/(a+" Комплект КД.pdf")
    save(doc,toc,path,folder+" · "+a+" · "+rev)
    return path

if __name__=="__main__":
    total=pdf.open();outline=[]
    for args in projects:
        path=bundle(*args)
        with pdf.open(path) as doc:
            start=len(total)
            outline.append([1,args[0]+" · "+args[1]+" · "+args[3],start+1])
            outline.extend([[lvl+1,name,p+start] for lvl,name,p in doc.get_toc()])
            total.insert_pdf(doc)
    save(total,outline,kd/"Комплект КД.pdf","Браслет ЭМГ и отладочная плата. Комплект КД")
