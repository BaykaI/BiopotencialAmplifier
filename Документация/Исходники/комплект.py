"""Собирает два альбома браслета и сводный PDF по трём актуальным платам без масштабирования."""
from pathlib import Path
import pymupdf as pdf
import hashlib

kd=Path(__file__).resolve().parents[1]
projects=[
 ("Браслет","МГТУ.468731.373","МГТУ.758753.372","R3",26),
 ("Зарядка","МГТУ.436431.375","МГТУ.758752.374","R3",12),
 ("Отладочная","МГТУ.468731.362","МГТУ.758755.361","R8",27)]
def save(doc,toc,path,title):
    doc.set_metadata({"title":title,"subject":"Конструкторская документация"})
    doc.set_toc(toc,collapse=1)
    doc.xref_set_key(doc.pdf_catalog(),"OpenAction",f"[{doc[0].xref} 0 R /Fit]")
    path.write_bytes(doc.tobytes(garbage=4,deflate=True))
    with pdf.open(path) as check:
        assert len(check)==len(doc) and check.get_toc()==toc
        print(path.name,len(doc),"листов")
def bundle(folder,a,b,rev,n):
    doc=pdf.open();toc=[]
    def add(code,title,graphic=False,labels=None):
        with pdf.open(kd/folder/(code+".pdf")) as src:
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
    add(a+"СБ","Сборочный чертёж узла",True)
    add(a,"Спецификация узла")
    add(a+"Е1","Схема деления изделия",True)
    add(a+"Э1","Схема электрическая структурная",True)
    add(a+"Э2","Схема электрическая функциональная",True)
    add(a+"Э3","Схема электрическая принципиальная",True,["Каналы 1–8","Каналы 9–16","Радиомодуль и синхронизация","Питание"])
    add(a+"ПЭ3","Перечень элементов")
    if folder=="Зарядка":add(b,"Плата печатная",True)
    else:
        add(b+"СБ","Плата печатная. Сборочный чертёж",True,["Габариты и отверстия","Структура платы"]+["Слой "+str(i) for i in range(1,7)])
        add(b,"Спецификация платы")
    add(b+"Д33-УЛ","Удостоверяющий лист к данным для изготовления")
    assert len(doc)==n
    path=kd/folder/(a+" Комплект КД.pdf")
    if rev=="R3":save(doc,toc,path,folder+" · "+a+" · "+rev)
    else:
        with pdf.open(path) as current:
            assert len(current)==len(doc)
            for x,y in zip(current,doc):
                assert x.rect==y.rect and x.get_text()==y.get_text()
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
