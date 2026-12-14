"""Перечень элементов и сверка напечатанного поля с перечнем и схемой."""
from design import *

# Диэлектрик, допуск, напряжение постоянного тока, изготовитель.
MLCC={
    'CL05A105KP5NNNC':('X5R',10,'10','Samsung'),
    'CL10A106KP8NNNC':('X5R',10,'10','Samsung'),
    'CL31A107MQHNNNE':('X5R',20,'6,3','Samsung'),
    'CL21A106KAYNNNE':('X5R',10,'25','Samsung'),
    'CL21A226MAYNNNE':('X5R',20,'25','Samsung'),
    'CL05B104KO5NNNC':('X7R',10,'16','Samsung'),
    'CL10A475KO8NNNC':('X5R',10,'16','Samsung'),
    'GRM1555C1H471JA01D':('C0G',5,'50','Murata'),
    'GRM1885C1H103JA01D':('C0G',5,'50','Murata'),
    'GRM1555C1H222JA01D':('C0G',5,'50','Murata'),
    'C0402C221F5GACTU':('C0G',1,'50','KEMET'),
    'C0402C102J5GACTU':('C0G',5,'50','KEMET'),
    'GRM21BR71C475KA73L':('X7R',10,'16','Murata'),
    'GRM1885C1H470JA01D':('C0G',5,'50','Murata'),
}
def specs(d,k):
    n=T.refkey(k)[0]
    if k not in d.bom:
        assert d.board=='main'
        if k.startswith('TP'):return 'Площадка контрольная '+d.net(k,1),'На плате'
        a={'J1':'Площадки электродов каналов 01–08','J2':'Площадки электродов каналов 09–16',
           'J3':'Площадка электрода смещения','J4':'Площадки питания от зарядного узла',
           'J5':'Площадки интерфейса отладки SWD'}
        return a[k],'На плате'
    val,mpn,fp,brand=d.bom[k]
    v=d.val(k)
    if n=='C':
        diel,tol,vol,brand=MLCC[mpn]
        pkg=re.search(r'(0402|0603|0805|1206)',fp)[0]
        return f'{mpn}  {v} ±{tol} %  {vol} В  {diel}',f'{brand}  {pkg}'
    if n=='R':
        tol='0,1' if mpn.startswith('RT0603B') else '1'
        return f'{mpn}  {v} ±{tol} %',f'Yageo  {mpn[2:6]}'
    if n=='Q':
        return 'Транзистор '+mpn,('AOS  SOT-23' if mpn=='AO3401A' else 'Nexperia  SOT-23')
    if n=='HL':
        return 'Светодиод '+mpn+(' зелёный' if k=='HL1' else ' жёлтый'),'Kingbright  0805'
    if n=='D':
        return {
            'TPD4E05U06DQAR':('Сборка защитная '+mpn,'TI  USON-10'),
            'PESD5V0S1UL,315':('Диод защитный '+mpn,'Nexperia  SOD-882'),
            'B5819W-TP':('Диод Шоттки '+mpn,'MCC  SOD-123'),
            'SMF6.0A':('Диод защитный '+mpn,'Littelfuse  SOD-123FL'),
            'ESD5Z5.0T1G':('Диод защитный '+mpn,'onsemi  SOD-523'),
        }[mpn]
    if n=='U':
        typ,mark={
            'ADS1299IPAGR':('АЦП','TI  TQFP-64'),
            'LT3042EMSE#PBF':('Стабилизатор','ADI  MSOP-10 EP'),
            'TPS61041DBVR':('Преобразователь','TI  SOT-23-5'),
            'TPS7A2028PDBVR':('Стабилизатор','TI  SOT-23-5'),
            'LSM6DSOTR':('Датчик инерциальный','ST  LGA-14'),
            'Fanstel BT40':('Модуль радиосвязи','nRF5340'),
            'BQ25170DSGR':('Контроллер заряда','TI  WSON-8'),
            'TLV3012BIDBVR':('Компаратор','TI  SOT-23-6'),
            'TLV7042DDFR':('Компаратор сдвоенный','TI  SOT-23-8')
        }[mpn]
        return typ+' '+mpn,mark
    if n=='Y':
        return 'Генератор '+mpn.split()[0], 'SiTime  Уточнить OE'
    if n=='L':return 'Дроссель '+mpn+'  '+v,'TDK'
    if n=='FB':return 'Фильтр ферритовый '+mpn+'  220 Ом при 100 МГц','Murata  0805'
    if n=='F':return 'Вставка плавкая '+mpn+'  '+v,'Littelfuse  0603'
    if n=='TH':return 'Терморезистор '+mpn+'  10 кОм при 25 °С','SEMITEC  Выносной'
    assert d.board=='charger'
    return {
        'J1':('Розетка USB-C '+mpn,'GCT  Лапки 1,90 мм'),
        'J2':('Кабель с вилкой JST-PH 2,00 мм  Adafruit '+mpn,'К аккумулятору'),
        'J3':('Жгут питания, два провода 28 AWG','К X4 усилителя'),
    }[k]

HEADS={'C':'Конденсаторы керамические','R':'Резисторы постоянные'}
def expand(t):
    return N.expand_refs(t.replace('—','-'))
class ListSheet(T.PE):
    def _emit(self,run):
        refs=[i['ref']for i in run]
        st=refs[0] if len(refs)==1 else refs[0]+(', ' if len(refs)==2 else '—')+refs[-1]
        assert expand(st)==refs
        self.rows.append(dict(kind='item',refs=refs,pos=st,name=run[0]['name'],note=run[0]['note']))
    def _pages(self):
        pages=[[]];last=None
        for row in self.rows:
            if row['kind']!='item':continue
            key=T.refkey(row['refs'][0])[0]
            is_header=key in HEADS and key!=last
            gap=last and last!=key
            if len(pages[-1])+1+int(is_header)+int(bool(gap))>T._sheet_rows(len(pages)==1):
                pages.append([])
                is_header=key in HEADS
                gap=False
            if gap:pages[-1].append(dict(kind='blank'))
            if is_header:pages[-1].append(dict(kind='group',name=HEADS[key]))
            pages[-1].append(row)
            last=key
        return pages
    def _draw_page(self,sh,rows,first):
        # Формы 2 и 2а. Последний миллиметр на форме 2а остаётся у границы штампа.
        super()._draw_page(sh,rows,first)
        self.checktext.append(sorted(set(N.lint_sheet(sh))))
    def _draw_row(self,sh,row,yc,widths):
        def put(left,right,t,sz=b,align='left',y=yc,pad=1.2):
            if not t:return
            if E.tw(t,sz)>right-left-2*pad:sz=s
            assert E.tw(t,sz)<=right-left-2*pad+.05,(t,E.tw(t,sz),right-left-2*pad)
            xx=left+pad if align=='left' else (left+right)/2
            sh.text(xx,y,t,ha=align,size=sz,track=False)
            if row.get('pos','')=='A1' and left==40:
                sh.line((xx,y-2.7),(xx+E.tw(t,sz),y-2.7),E.LW_THIN,track=False)
        if row['kind']=='blank':return
        if row['kind']=='group':
            put(40,150,row['name'],align='center')
            return
        pos=row['pos']
        if E.tw(pos,s)>18:
            top,btm=re.split(r'(?:, |—)',pos)
            put(20,40,top+(',' if ', 'in pos else '—'),s,'center',yc+1.9,1)
            put(20,40,btm,s,'center',yc-1.9,1)
        else:put(20,40,pos,s,'center',pad=1)
        put(40,150,row['name'])
        put(150,160,str(len(row['refs'])),align='center',pad=.9)
        put(160,205,row['note'],s)
s=E.S25
b=E.S35

def printlist(d):
    code=d.base+'ПЭ3'
    pe=ListSheet(d.title,code,heads=False,ver='R3')
    pe.checktext=[]
    for k in d.pins:
        name,note=specs(d,k)
        pe.add(d.label(k)," ".join(name.split())," ".join(note.split()))
    pe.build()
    pages=pe._pages()
    file=BASE/(code+'.pdf')
    issues=pe.render(file)
    assert not issues,issues
    toc=[]
    for fields in pages:
        names=[ref for row in fields if row['kind']=='item' for ref in row['refs']]
        toc.append(names[0]+' — '+names[-1])
    seal(file,code,d.title+'   Перечень элементов',toc)
    # Сравнение именно напечатанных граф, а не только данных генератора.
    refs=[]
    with pdf.open(file) as raw:
        for i,page in enumerate(raw):
            text=[]
            for obj in page.get_texttrace():
                st=''.join(chr(c[0]) for c in obj['chars'])
                x,y,X,Y=[v*25.4/72 for v in obj['bbox']]
                text.append((x,(y+Y)/2,X,st))
            for r,row in enumerate(pages[i]):
                if row['kind']!='item':continue
                top=20+r*8
                def col(x1,x2):
                    return ''.join(t for x,y,X,t in text if x1<(x+X)/2<x2 and top<y<top+8).replace(' ','')
                name=col(40,150);note=col(160,205)
                assert name==row['name'].replace(' ','') and note==row['note'].replace(' ',''),(row,name,note)
                pos=col(20,40)
                assert pos==row['pos'].replace(' ',''),(row,pos)
                assert len(expand(pos))==int(col(150,160)),row
                for x,y,X,st in text:
                    if x>19 and top<y<top+8 and st.strip():
                        assert any(lo+.5<x and X<hi-.5 for lo,hi in [(20,40),(40,150),(150,160),(160,205)]),(i,r,x,X,st)
                refs.extend(expand(pos))
    assert len(set(refs))==len(refs)
    err=N.check_refs(d.pname.values(),refs)
    assert not err,err
    print(code,len(refs),'позиций на',len(pages),'листах')
    return refs,pe.checktext
