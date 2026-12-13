"""Объединение листов и сверка электронных данных при выпуске Wrist-EMG-16 R1."""
from pathlib import Path
import csv, json, zipfile, hashlib
import pymupdf as fitz
root=Path(__file__).resolve().parents[1]
def rows(p):
    with p.open(encoding='utf-8-sig',newline='')as f:return [i for i in csv.reader(f,delimiter=';') if i]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bom():
    result=[]
    for i in rows(root/'electronics/segment/02_Assembly/BOM.csv')[1:]:
        assert 15*int(i[3])+int(i[4])==int(i[5])
        result.append(['Контактные узлы',i[1],i[2],i[5],'шт.',i[6]])
    result.extend([
      ['Контактные узлы','face.step','Вкладыш лицевой',15,'шт.','Плёнка изоляционная 0,20 мм, материал уточнить'],
      ['Контактные узлы','face_B.step','Вкладыш лицевой с окном BIAS',1,'шт.','Плёнка изоляционная 0,20 мм, материал уточнить'],
      ['Корпус','pod.stl','Держатель',15,'шт.','Пробный TPU'],
      ['Корпус','pod_B.stl','Держатель CH01',1,'шт.','Пробный TPU'],
      ['Корпус','cradle.stl','Основание',1,'шт.','Пробный полиамид'],
      ['Корпус','lid.stl','Крышка',1,'шт.','Пробный полиамид'],
      ['Корпус','2 × 8','Винт для пластмассы',4,'шт.','Головка Ø3,8 мм, высота до 1,9 мм'],
      ['Корпус','Ø1,2','Шнур эластичный',2,'отр.','Длина петли в сборке 210,20 мм. Завязку и натяжение подобрать'],
      ['Жгут','Daburn 2420/36','Провод медный гибкий 36 AWG','14,21','м','33 жилы. Пробный раскрой для кабеля 300 мм, см. wire_lengths.csv'],
      ['Жгут','SH1 / SH2','Экран с выводом',2,'отр.','По длине наружного кабеля. Выводы только со стороны переходника'],
      ['Жгут','Ø5,2 в сборе','Оболочка и упор кабеля',1,'компл.','Материал и способ крепления по результатам макета'],
      ['Жгут','Разгрузка','Стяжка',2,'шт.','По одной на банк, ширина для отверстия Ø2,4 мм'],
      ['Переходник','МГТУ.758752.365','Плата переходника',1,'шт.','ДПП 82 × 30 × 1,5 мм'],
      ['Переходник','BH-20','Вилка с кожухом и ключом',2,'шт.','2 × 10 шаг 2,54 мм, кандидат DS1013-20 SSIB1'],
      ['Интерфейс','IDC-20','Прямой шлейф с двумя розетками',2,'шт.','Один к одному. Для соединения с J1, J2 R7, длина по месту'],
      ['Технология','Расходные материалы','Изоляция и герметизация',1,'компл.','Подобрать после проверки термостойкости, адгезии и изоляции']])
    with (root/'BOM_R1.csv').open('w',encoding='utf-8-sig',newline='')as f:
        out=csv.writer(f,delimiter=';')
        out.writerow(['Узел','Обозначение или ориентир','Состав','Кол.','Ед.','Примечание'])
        out.writerows(result)
    wire=rows(root/'wire_lengths.csv')[1:]
    assert sum(int(i[2])for i in wire)==33 and sum(int(i[5])for i in wire)==14210
def validate():
    res={}
    for brd,n in [('adapter',35),('segment',3)]:
        w=root/'electronics'/brd
        cm=w/'04_Verification'
        pcb=next(w.glob('*.kicad_pcb'))
        drc=json.loads((cm/'DRC.json').read_text('utf8'))
        assert not any(drc[i]for i in ('violations','ignored_checks','unconnected_items'))
        x=json.loads((cm/'X2-check.json').read_text('utf8'))
        assert x['sha256']==digest(pcb)and x['verified_nets']==n
        for line in (cm/'SHA256.txt').read_text('utf-8-sig').splitlines():
            if line.strip():
                h,fn=line.split(maxsplit=1);assert digest(w/fn)==h,fn
        with zipfile.ZipFile(pcb.with_suffix('.zip'))as z:
            assert not z.testzip() and len(z.namelist())==10
            for name in z.namelist():assert z.read(name)==(w/'01_Gerber'/name).read_bytes()
        res[brd]={'board':pcb.name,'sha256':x['sha256'],'nets':n,'drc':0,'unconnected':0}
    wires=rows(root/'wiring.csv')[1:]
    assert len(wires)==35 and len(set(i[5]for i in wires))==35
    assert len(set(i[-1]for i in wires[:32]))==32
    assert wires[32][-1]=='U1.63'
    res['R7_NETS']=digest(root/'validation'/'NETS_R7.csv')
    res['wiring']=digest(root/'wiring.csv')
    res['mechanical']=digest(root/'mechanical'/'Wrist-EMG-16_R1.step')
    geom=json.loads((root/'mechanical'/'fit_check.json').read_text('utf8'))
    assert geom['parts']==159 and not geom['collisions']
    return res
def pdf():
    order=['367ВО','367Э4','371ВО','364СБ','364','364-01СБ','364-01','363','368','368-01','369','370','370-01','366СБ','366','365']
    files=list((root/'KD').glob('*.pdf'))+list((root/'mechanical').glob('*.pdf'))
    assert len(files)==len(order)==16
    pages=[];doc=fitz.open();reg={}
    for i,name in enumerate(order):
        p,=[f for f in files if f.stem.endswith('.'+name)]
        with fitz.open(p)as src:
            assert len(src)==1
            text=''.join(src[0].get_text().split())
            assert text.count(p.stem)>=2,p.stem
            assert not any('GOST' not in f[3]for f in src[0].get_fonts()),p.name
            pages.append([1,p.stem,i+1]);doc.insert_pdf(src);reg[p.stem]=digest(p)
    doc.set_toc(pages)
    doc.set_metadata({'title':'Wrist-EMG-16 R1. Конструкторская документация опытного макета','subject':'Манжета, контакты, платы, переходник и жгут'})
    target=root/'Wrist-EMG-16_R1_KD.pdf'
    doc.save(target,garbage=4,deflate=True);doc.close()
    with fitz.open(target)as check:
        assert len(check)==16 and len(check.get_toc())==16
        for page,(_,code,_)in zip(check,pages):
            assert ''.join(page.get_text().split()).count(code)>=2
    return reg
if __name__=='__main__':
    bom()
    res=validate()
    res['KD']=pdf()
    (root/'validation'/'release.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),'utf8')
    print('Проверены 2 платы, 35 строк подключений и 16 документов.')

