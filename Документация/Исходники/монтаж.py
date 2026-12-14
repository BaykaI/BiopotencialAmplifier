"""Варианты установки для трёх СБ. Запуск: python монтаж.py <выходной каталог>.
Шрифт задаёт ESKD_FONT. Библиотека gost-drafting берётся из CODEX_HOME/skills.
Эскизы показывают способ монтажа. Форма припоя и мелкие детали корпусов условны.
Номера вариантов независимы от позиций спецификации. Один вариант на посадочное
место. Проверки связывают каждое обозначение с платой, спецификацией и установкой.
"""
from pathlib import Path
from collections import Counter, defaultdict
from itertools import groupby
import argparse, csv, hashlib, json, math, os, re, sys, struct

if not __debug__:
    raise SystemExit("Для нормоконтроля включите проверки Python, запуск без -O.")

os.environ.setdefault('SOURCE_DATE_EPOCH','1797206400')
import pymupdf
import matplotlib
matplotlib.use('Agg')
matplotlib.rcParams['pdf.fonttype']=42
HOME=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))
sys.path.insert(0,str(HOME/'skills/gost-drafting/scripts'))
os.environ.setdefault('ESKD_FONT','C:/Windows/Fonts/GOST_BU.ttf')
import eskd as E
import normcheck as N

DOC=Path(__file__).resolve().parents[1]
ROOT=DOC.parent
PROJECTS={
    'main':('Браслет','МГТУ.468731.373СБ','R3','A1',3,198,3,13),
    'charger':('Зарядка','МГТУ.436431.375СБ','R3','A2',3,47,2,12),
    'debug':('Отладочная','МГТУ.468731.362СБ','R8','A1',4,356,3,13),
}
# Ключи соответствуют имени посадочного места KiCad без префикса библиотеки.
# Общий размер корпуса по горизонтали взят с F.Fab. Высоты читаются из сборок GLB.
TYPES={
 'R04':('R_0402_1005Metric','Резистор 0402','res',40),
 'R06':('R_0603_1608Metric','Резистор 0603','res',20),
 'R08':('R_0805_2012Metric','Резистор 0805','res',20),
 'C04':('C_0402_1005Metric','Конденсатор 0402','cap',40),
 'C06':('C_0603_1608Metric','Конденсатор 0603','cap',20),
 'C08':('C_0805_2012Metric','Конденсатор 0805','cap',20),
 'C12':('C_1206_3216Metric','Конденсатор 1206','cap',20),
 'FB':('L_0805_2012Metric','Ферритовый фильтр 0805','cap',20),
 'L12':('L_1210_3225Metric','Дроссель 1210','cap',10),
 'TDK':('L_TDK_VLS3015ET','Дроссель VLS3015ET','coil',20),
 'S3':('SOT-23','Транзистор SOT-23','gull',20),
 'S5':('SOT-23-5','Микросхема SOT-23-5','gull',20),
 'S6':('SOT-23-6','Микросхема SOT-23-6','gull',20),
 'S8':('SOT-23-8','Микросхема SOT-23-8','gull',20),
 'AD':('TQFP-64_10x10mm_P0.5mm','Микросхема TQFP-64','gull',5),
 'LT':('MSOP-10-1EP_3x3mm_P0.5mm_EP1.68x1.88mm','Микросхема MSOP-10 с теплоотводом','gull_ep',10),
 'BQ':('TI_DSG0008A_WSON_2x2_P0.5','Микросхема WSON-8 с теплоотводом','ep',20),
 'US':('USON-10_2.5x1.0mm_P0.5mm','Защитная сборка USON-10','flat',40),
 'IM':('LSM6DSO_14','Датчик LGA-14','flat',20),
 'I8':('LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y','Датчик LGA-14','flat',20),
 'Y3':('Oscillator_SMD_SiT_PQFN-4Pin_2.5x2.0mm','Генератор 2,5 × 2,0','osc',20),
 'Y8':('Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm','Генератор 3,2 × 2,5','osc',20),
 'BLE':('Fanstel_BT40_16x14mm','Радиомодуль BT40','ble',5),
 'LD6':('LED_0603_1608Metric','Светодиод 0603','led',20),
 'LD8':('LED_0805_2012Metric','Светодиод 0805','led',20),
 'D123':('D_SOD-123','Диод SOD-123','gull',20),
 'D123F':('D_SOD-123F','Ограничитель SOD-123F','shoe',10),
 'D882':('D_SOD-882','Диод SOD-882','flat',40),
 'D523':('D_SOD-523','Диод SOD-523','gull',20),
 'F':('Fuse_0603_1608Metric','Предохранитель 0603','cap',20),
 'J1':('USB_C_Receptacle_GCT_USB4125-xx-x-0190_6P_TopMnt_Horizontal','Розетка USB-C','usb',5),
 'J2':('Wirepair_P2.00','Кабель аккумулятора','wire',10),
 'J3':('Wirepair_P2.50','Жгут питания','wire',10),
 'NTC':('Thermistor_Radial_2mm','Выводы терморезистора','wire',10),
 'IDC':('IDC-Header_2x10_P2.54mm_Vertical_PTH1_15','Вилка 2 × 10','header',5),
 'J5':('PinSocket_1x22_P2.54mm_Vertical','Розетка 1 × 22','socket',5),
 'J6':('ESP32S3_Right_1x22_Alt_25_40_22_86','Розетка 1 × 22, два ряда отверстий','socket',5),
 'J8':('PinHeader_1x02_P2.54mm_Vertical_PTH1_15','Вилка 1 × 2','pin',5),
}
GRIDS={
 'main':('R04 R06 C04 C06','C08 C12 FB TDK','D123 D882 US S3','S5 LT AD','Y3 IM BLE'),
 'charger':('R04 R06 C04 C06','C08 F LD8 D523','D123F S3 S6','S8 BQ J1','J2 J3 NTC'),
 'debug':('R04 R06 R08 C06','C08 C12 FB L12','TDK D123 LD6 US','S5 LT AD I8 Y8','IDC J5 J6 J8'),
}
def table(path, sep=';'):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f,delimiter=sep))

def height_map(path,refs):
    with path.open('rb') as f:
        assert f.read(4)==b'glTF'
        f.seek(12)
        length,kind=struct.unpack('<II',f.read(8))
        data=json.loads(f.read(length))
    nodes=data['nodes']
    def bbox(i):
        n=nodes[i]
        q=n.get('rotation',[0,0,0,1])
        assert abs(q[0])+abs(q[2])<1e-6 and 'matrix' not in n
        assert n.get('scale',[1,1,1])==[1,1,1]
        z=n.get('translation',[0,0,0])[1]*1000
        spans=[bbox(j) for j in n.get('children',[])]
        if 'mesh' in n:
            for pr in data['meshes'][n['mesh']]['primitives']:
                ac=data['accessors'][pr['attributes']['POSITION']]
                spans.append((1000*ac['min'][1],1000*ac['max'][1]))
        return min(a for a,b in spans)+z,max(b for a,b in spans)+z
    heights={}
    for i,node in enumerate(nodes):
        ref=node.get('name')
        if ref in refs:
            y=node.get('translation',[0,0,0])[1]*1000
            assert ref not in heights
            heights[ref]=tuple(round(v-y,3) for v in bbox(i))
    assert heights.keys()==refs
    return heights

def pcb_data(path):
    txt=path.read_text(encoding='utf-8')
    assert float(re.search(r'\(thickness ([\d.]+)\)',txt)[1])==1.5
    parts={}
    for b in re.findall(r'(?ms)^\t\(footprint .*?^\t\)$',txt):
        ref=re.search(r'\(property "Reference" "([^"]+)"',b)[1]
        fp=re.match(r'\s*\(footprint "([^"]+)"',b)[1].split(':')[-1]
        xy=tuple(map(float,re.search(r'\(at ([^)]*)\)',b)[1].split()[:2]))
        assert '(layer "F.Cu")' in b.split('(property')[0]
        body=[];drills=[]
        for item in re.findall(r'(?ms)^\t\t\((?:fp_\w+|pad)\b.*?^\t\t\)$',b):
            if '(layer "F.Fab")' in item:
                body.extend(tuple(map(float,q.split())) for q in re.findall(r'\((?:start|end|xy) ([^)]*)\)',item))
            if '(drill ' in item:
                drills.append(re.search(r'\(drill ([^)]*)\)',item)[1])
        extent=[round(max(q)-min(q),5) for q in zip(*body)]
        assert ref not in parts
        parts[ref]=(fp,xy,extent,drills)
    return parts

def sources(project):
    folder,code,rev,fmt,page,count,tn,n=PROJECTS[project]
    man=ROOT/'К изготовлению'/folder/'Монтаж'
    spec=DOC/folder/'spec_positions.csv'
    pcb,=(ROOT/'PCB'/folder).glob('*.kicad_pcb')
    glb=DOC/folder/'3D'/('ADS1299_R8.glb' if project=='debug' else 'assembly.glb')
    parts=pcb_data(pcb)
    specrows=table(spec)
    rows={r['ref']:r for r in specrows if r['ref']}
    refs=set(rows)
    assert count==len(refs)==len(specrows)-1
    assert len({r['e3'] for r in rows.values()})==count
    cpl=man/{'main':'mount_only.csv','charger':'top-pos.csv','debug':'pos_all_smd.csv'}[project]
    smd=table(cpl,',')
    extra={'charger':{'J2','J3','TH1'},'main':set(),'debug':{'J1','J2','J3','J4','J5','J6','J8'}}[project]
    assert {r['Ref'] for r in smd}==refs-extra=={r for r in rows if rows[r]['mount']=='SMD'}
    assert len(smd)==count-len(extra)
    for r in smd:
        fp,xy,_,_=parts[r['Ref']]
        assert r['Package']==fp and r['Side']=='top'
        assert abs(float(r['PosX'])-xy[0])+abs(float(r['PosY'])+xy[1])<.001
    bom=man/('BOM_R8.csv' if project=='debug' else 'BOM.csv')
    data=table(bom)
    deps=[spec,pcb,glb,cpl,bom]
    if project=='main':
        assert parts['J4'][0]=='Wire_BAT_2x3' and not parts['J4'][3]
    if project=='charger':
        deps.append(man/'harness.csv')
    if project=='debug':
        manual=man/'manual_tht.csv'
        assert {t['Ref'] for t in table(manual,',')}==extra
        deps.append(manual)
        assert Counter(t['stage'] for t in rows.values())=={'1':216,'2':140}
        expected={t['Позиция KiCad'] for t in data if t['Установить, шт.']=='1'}
        assert {t['Позиция KiCad'] for t in data if t['Установить, шт.']=='0'}=={
            'R263','R265','R363','R365','R463','R465','R507','J9'}
    else:
        expected=set()
        for row in data:
            group=row['Позиции' if project=='main' else 'Ref']
            names=re.split(r'[,\s]+',group.strip())
            assert len(names)==int(row['Количество' if project=='main' else 'Qty']) and not expected.intersection(names)
            expected.update(names)
    assert expected==refs
    heights=height_map(glb,refs)
    groups=defaultdict(list)
    for ref,info in rows.items():
        fp=info['footprint']
        assert fp==parts[ref][0],ref
        groups[fp].append(ref)
    keys=' '.join(GRIDS[project]).split()
    assert len(keys)==len(groups) and set(groups)=={TYPES[k][0] for k in keys}
    recordings={}
    for key in keys:
        names=groups[TYPES[key][0]]
        values={(heights[r],tuple(parts[r][2]),tuple(parts[r][3])) for r in names}
        assert len(values)==1,(key,values)
        (lo,hi),size,drills=values.pop()
        recordings[key]=(size,lo,hi,drills)
    return rows,groups,recordings,{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in deps}


def solder_note(sh,tip,elbow,number):
    """Знак пайки по ГОСТ 2.313. Для скрытого контакта знак выведен за кромку платы."""
    dx=elbow[0]-tip[0]
    dy=elbow[1]-tip[1]
    angle=math.degrees(math.atan2(dy,dx))
    ratio=.72 if dy<0 and tip[1]-elbow[1]>14 else .48
    mid=tip[0]+ratio*dx,tip[1]+ratio*dy
    with sh.kind('leader'):
        sh.line(tip,elbow,.25)
        sh.arrow(tip,(-dx,-dy),L=2.5,Wd=.8)
    with sh.kind('mark'):
        sh.arc(mid,2.0,angle-90,angle+90,.5)
    s=1 if dx>0 else -1
    with sh.kind('shelf'):
        sh.line(elbow,(elbow[0]+s*12,elbow[1]),.25)
    sh.text(elbow[0]+s*6,elbow[1]+3.7,'п. '+str(number),size=E.S35)

def profile(sh,key,geo,x,base,n,inner=False):
    """Местный вид. Для вывода, проходящего сквозь плату, показано сечение платы."""
    fp,caption,kind,k=TYPES[key]
    size,lo,hi,drills=geo
    a=k*(size[0] if size else 0)/2
    h=hi*k
    t=1.5*k if drills else min(1.5*k,7.5)
    b=.5
    def at(u,v):
        return x+u,base+v
    def L(u,v,p,q,w=b):
        sh.line(at(u,v),at(p,q),w)
    def P(*pts,w=b,black=False):
        points=[at(*p) for p in pts]
        sh.poly(points,w=w,fill='k' if black else None)
        if black:
            sh.solid(points)
    def R(u,v,p,q,w=b,black=False):
        assert p>u and q>v,(key,u,v,p,q)
        P((u,v),(p,v),(p,q),(u,q),w=w,black=black)
    def joint(u,y,s,d,w,v):
        # Галтель на внешней кромке вывода. Перегиб задан тремя хордами.
        P((u,y),(u+s*w,y),(u+.52*s*w,y+.23*d*v),(u+.23*s*w,y+.52*d*v),
          (u,y+d*v),w=.25,black=True)
    links=[]
    def note(u,v,p,q,m,s=1):
        if key=='BLE' and m==n+3:
            with sh.kind('leader'):
                L(u,v,p,q,.25)
                sh.arrow(at(u,v),(u-p,v-q),L=2.5,Wd=.8)
            L(p,q,p+s*12,q,.25)
            sh.text(*at(p+s*6,q+3.7),'п. '+str(m),size=E.S35)
        else:
            solder_note(sh,at(u,v),at(p,q),m)
        links.append(m)

    # Поперечные сечения разъёмов и оконцеваний. Пазы экрана USB видны попарно.
    holes=[] # центр, ширина отверстия, ширина установленного вывода
    if kind=='wire':
        c=k*(1.25 if key=='J3' else 1)
        holes=[(s*c,float(drills[0])*k,3.2 if key!='NTC' else 4) for s in (-1,1)]
        a=c+5
        end=a+13
    elif kind=='socket':
        c=6.35 if key=='J6' else 0
        if key=='J6':
            holes.append((-c,5,0))
        holes.append((c,5,3))
        if inner:
            c=-c
            holes=[(-u,w,v) for u,w,v in reversed(holes)]
        end=a+14
    elif kind in ('pin','header'):
        if kind=='pin':
            a=k*size[1]/2
        holes=[(s*6.35,5.75,3.2) for s in (-1,1)]
        end=a+12
    elif kind=='usb':
        assert drills==('oval 0.6 1.5',)*4
        a=k*size[1]/2
        holes=[(-4,7.5,5),(15,7.5,4)]
        end=a+12
    else:
        toe={'S3':30,'S5':30,'S6':30,'S8':30,'AD':30,'LT':24.5,
             'D123':37,'D523':17,'D123F':18.5}.get(key,a)
        end=toe+10
    # В обрыве платы не соединять кромки через отверстия.
    left=-a if kind=='usb' else -end
    for u,width,pin in holes:
        v=u-width/2
        for y in (0,-t):
            L(left,y,v,y)
        L(v,0,v,-t)
        L(v+width,0,v+width,-t)
        if pin:
            e=u+pin/2
            f=u-pin/2
            bottom=k*lo
            for z,g,sgn in ((v,f,-1),(v+width,e,1)):
                R(min(z,g),-t,max(z,g),0,.25,True)
                joint(g,-t,sgn,-1,3.9,min(4.5,-bottom-t-.3))
            P((f,0),(f,bottom+.7),(f+.7,bottom),(e-.7,bottom),(e,bottom+.7),(e,0))
        left=v+width
    for y in (0,-t):
        L(left,y,a if kind=='ble' else end,y)
    for s in (-1,1):
        if (s==-1 and kind=='usb') or (s==1 and kind=='ble'):
            L(s*a,-t,s*a,0)
        else:
            sh.wave(at(s*end,-t),at(s*end,0),amp=.8,period=7.5)
    # На каждом сечении видна металлизация контактной площадки.
    for u,w,pin in holes:
        for s in (-1,1):
            v=u+s*w/2
            z=v+s*(1.3 if kind=='usb' else 2)
            for y in (-t,0):
                R(min(v,z),y-.85 if y==0 else y,max(v,z),y if y==0 else y+.85,.25)
    if kind in ('cap','res','led'):
        for s in (-1,1):
            start=s*(a-min(.2*a,6))
            stop=s*(a+5)
            R(min(start,stop),-1,max(start,stop),0,.25)
        z=min(.20*a,6)
        gap=min(1.6,h*.10)
        rim=gap if kind!='led' else .45*h
        R(-a,0,-a+z,h-rim if kind=='led' else h)
        R(a-z,0,a,h-rim if kind=='led' else h)
        L(-a+z,gap,a-z,gap)
        if kind=='led':
            P((-a+z,h-rim),(-a+z+1,h),(a-z-1,h),(a-z,h-rim))
            L(-a+z,.28*h,a-z,.28*h,.25)
        else:
            L(-a+z,h-rim,a-z,h-rim)
            if kind=='res':
                L(-a+z,h-rim*2.7,a-z,h-rim*2.7,.25)
        for s in (-1,1):
            joint(s*a,0,s,1,5,min(9,.41*h))
        note(a+1.1,1.35,a+10,13,n+1)
    elif kind in ('flat','ep','osc','coil','ble'):
        gap=1.35
        pad={'osc':.32,'flat':.43,'ep':.31,'coil':.35,'ble':.11}[kind]*a
        if kind=='ble':
            # Вид вдоль антенного участка. Контакты только в монтажной зоне.
            R(-a,gap,a,5.5)
            P((-a+2,5.5),(-a+2,h-1),(-a+3,h),(a-26,h),(a-25,h-1),(a-25,5.5))
            for i in range(8):
                u=(-6.9+1.1*i)*k
                R(u-1.75,0,u+1.75,gap,.25,True)
                R(u-1.75,-1,u+1.75,0,.25)
            note(-35,.6,-a-10,-t-8,n+2,-1)
            note(a-8,5.5,a+3,14,n+3)
        else:
            R(-a,gap,a,h)
            if kind=='osc':
                R(-a,h-3,a,h)
                L(-a,gap+2,a,gap+2,.25)
            if kind=='coil':
                L(-a,h*.25,a,h*.25,.25)
                for s in (-1,1):
                    L(s*(a-pad),h*.25,s*(a-pad),gap)
            for s in (-1,1):
                u=s*a
                v=u-s*pad
                R(min(u,v),0,max(u,v),gap,.25,True)
                R(min(u+4*s,v),-1,max(u+4*s,v),0,.25)
                if kind=='coil':
                    joint(u,0,s,1,4,4)
            if kind=='ep':
                R(-9,0,9,gap,.25,True)
                R(-9,-1,9,0,.25)
            if kind=='coil':
                note(a+.8,.8,a+10,12,n+1)
            else:
                if kind=='ep':
                    note(-1,.5,-a*.5,-t-8,n+2,-1)
                    note(a-.6,.9,a+10,10,n+1)
                else:
                    note(a-.6,.9,a+10,10,n+2)
    elif kind in ('gull','gull_ep','shoe'):
        z=min(2.4,.19*h)
        e=.53*h
        g=1.5 if kind!='shoe' else 2
        P((-a,g),(-a,e),(-a+z,h),(a-z,h),(a,e),(a,g))
        L(-a,e,a,e,.25)
        for s in (-1,1):
            def leg(*points):
                P(*[(u*s,v) for u,v in points])
            d=min(2,.17*h)
            if kind=='shoe':
                leg((a,g+1),(a+1,1.2),(toe,1.2),(toe,0),(a-4,0),(a-4,g),(a,g))
            else:
                r=(toe-a)*.30
                leg((a,e+d/2),(a+r,e+d/2),(a+2*r,d),(toe,d),
                    (toe,0),(a+2*r-.8,0),(a+r-.8,e-d/2),(a,e-d/2))
            joint(s*toe,0,s,1,4,d)
            start=s*(toe-(toe-a)*.53)
            stop=s*(toe+4)
            R(min(start,stop),-1,max(start,stop),0,.25)
        if kind=='gull_ep':
            R(-8.4,0,8.4,g,.25,True)
            R(-8.4,-1,8.4,0,.25)
            note(-1,.5,-a*.5,-t-8,n+2,-1)
        note(toe+.6,.5,toe+9,11,n+1)
    elif kind=='usb':
        R(-a,1,a,h)
        R(-a+3,h*.39,-a+10,h*.62,.25)
        R(a-10,h*.39,a-3,h*.62,.25)
        for u,w,pin in holes:
            R(u-pin/2,0,u+pin/2,1)
        P((a,3),(a+1,3),(a+1.9,1),(a+2.5,1),(a+2.5,0),(a+1,0),(a,1))
        joint(a+2.5,0,1,1,1.5,1)
        note(a+2.75,.25,a+12,9,n+1)
        note(-7,-t-.5,-a-5,-t-8,n+3,-1)
    elif kind in ('wire','socket','pin','header'):
        if kind=='socket':
            P((c-6.35,0),(c-6.35,h),(c-3.5,h),(c-2,h-2),(c+2,h-2),
              (c+3.5,h),(c+6.35,h),(c+6.35,0))
            for s in (-1,1):
                sh.line(at(c+s*2,h-2),at(c+s*2,h*.45),.25,ls=(0,(5,3)))
            sh.line(at(c-2,h*.45),at(c+2,h*.45),.25,ls=(0,(5,3)))
        elif kind=='wire':
            for u,_,pin in holes:
                for s in (-1,1):
                    L(u+s*pin/2,0,u+s*pin/2,4)
                    L(u+s*4,4,u+s*4,h)
                L(u-4,4,u+4,4)
                sh.wave(at(u-4,h),at(u+4,h),amp=.7,period=8)
        else:
            if kind=='pin':
                R(-a,0,a,12.7)
                L(0,0,0,12.7,.25)
                top=h
            else:
                P((-a,0),(-a,h),(-a+6,h),(-a+6,12.7),(a-6,12.7),(a-6,h),(a,h),(a,0))
                top=h-3
            for u,_,pin in holes:
                P((u-pin/2,12.7),(u-pin/2,top-1),(u-.6,top),
                  (u+.6,top),(u+pin/2,top-1),(u+pin/2,12.7))
        u,_,p=holes[0 if inner else -1]
        s=-1 if inner else 1
        note(u+s*(p/2+.6),-t-.8,u+s*12,-t-10,n+3,s)
    else:
        raise KeyError(key)
    return links


def cable_detail(sh,x,y,n):
    """Провод жгута J3 на площадке J4. Состав жгута относится к устройству зарядки."""
    sh.text(x,y+47,'Присоединение жгута J3 к плате (20:1)',size=E.S50)
    sh.text(x,y+37,'Площадки J4.1 и J4.2')
    def L(a,b,c,d,w=.5):
        sh.line((x+a,y+b),(x+c,y+d),w)
    def P(*points):
        p=[(x+a,y+b) for a,b in points]
        sh.poly(p,w=.25,fill='k')
        sh.solid(p)
    # Сечение вдоль площадки 2,05 мм. От её края до края платы 0,775 мм.
    for depth in (0,-7.5):
        L(-55,depth,28.5,depth)
    L(28.5,0,28.5,-7.5)
    sh.wave((x-55,y),(x-55,y-7.5),amp=.8,period=7.5)
    sh.rect(x-28,y,41,1.3)
    L(17,2,31,8)
    L(17,18,31,24)
    L(17,2,17,18)
    for d in (2,8.4):
        L(-21,d,10,d)
        L(10,d,17,d+4)
    L(-21,2,-21,8.4)
    for d in (8,24):
        L(31,d,50,d)
    sh.wave((x+50,y+8),(x+50,y+24),amp=.9,period=8)
    P((-28,1.3),(-24,2.4),(-22,4),(-21,7),(-21,2),(10,2),(12,3),(13,1.3))
    solder_note(sh,(x-22,y+2.8),(x-38,y+18),n)
    sh.text(x,y-18,'Соединение выполнить при стыковке плат.')

def instructions(project):
    tn=PROJECTS[project][-2]
    base='Обозначения на плате и на схеме Э3 сопоставить по таблице %d на листе 1.'%(2 if project=='debug' else 1)
    common=['Установить элементы по таблице %d. '%tn+base,
            'Выводы поверхностного монтажа паять оплавлением. Обеспечить смачивание выводов и контактных площадок. Перемычки припоя между соседними контактами не допускаются.']
    if project=='main':
        extra=[
         'При оплавлении припаять теплоотводящую площадку U6 и нижние контакты корпусов, в том числе U8 и U9. Проконтролировать скрытые паяные соединения.',
         'Ориентировать U9 антенной к краю платы. Зону антенны оставить свободной от проводов и металлических деталей.',
         'К площадкам J4.1 и J4.2 припаять соответственно провод питания и общий провод жгута J3 платы зарядного устройства. Закрепить изоляцию проводов в корпусе.']
    elif project=='charger':
        extra=[
         'Теплоотводящую площадку U1 припаять при оплавлении. Проконтролировать скрытые паяные соединения.',
         'Четыре лапки экрана J1 припаять в металлизированных пазах. Выводы J2, J3 и TH1 паять вручную в металлизированных отверстиях. Изоляция не должна попадать в паяное соединение.',
         'Кабель J2 и жгут J3 из двух проводов 28 AWG обрезать по месту. Проверить полярность. Закрепить провода за изоляцию.',
         'Выводы TH1 удлинить проводами 30 AWG. Изолировать каждое соединение термоусаживаемой трубкой. Обеспечить тепловой контакт головки с ячейкой через электроизолирующую прокладку.']
    else:
        extra=[
         'При оплавлении припаять теплоотводящую площадку U6 и нижние контакты корпусов, в том числе U8. Проконтролировать скрытые паяные соединения.',
         'Вилки и розетки установить до опоры на плату. Выводы припаять в металлизированных отверстиях. Не допускать затекания припоя в контактные гнёзда.',
         'Розетку J6 установить в один ряд отверстий. При межрядном расстоянии 25,40 мм между J5 и J6 использовать внешний ряд, при 22,86 мм — внутренний. Второй ряд оставить свободным.',
         'Таблица %d составлена для обоих этапов монтажа. Резисторы R263, R265, R363, R365, R463, R465, R507 и соединитель J9 не устанавливать.'%tn]
    return common+extra+['Эскизы приведены для пояснения способа установки. Толщина платы, форма галтелей припоя и мелкие детали корпусов показаны условно.']

def ref_key(ref):
    p,num=re.fullmatch(r'([A-Z]+)(\d+)',ref).groups()
    return p,int(num)

def grouped(refs):
    result=[]
    for p,same in groupby(sorted(refs,key=ref_key),lambda r:ref_key(r)[0]):
        for d,run in groupby(enumerate(same),lambda val:ref_key(val[1])[1]-val[0]):
            block=[v for i,v in run]
            if len(block)>2:
                result.append(block[0]+'…'+block[-1])
            else:
                result.extend(block)
    # Обратная проверка напечатанной записи диапазонов.
    check=[]
    for token in result:
        first,*last=token.split('…')
        p,i=ref_key(first)
        j=ref_key(last[0])[1] if last else i
        check.extend(p+str(k) for k in range(i,j+1))
    assert Counter(refs)==Counter(check)
    return ', '.join(result)

def wrap(txt,width):
    result=[]
    for word in txt.split():
        if result and E.tw(result[-1]+' '+word)<=width:
            result[-1]+=' '+word
        else:
            assert E.tw(word)<width
            result.append(word)
    return result

def register(sh,project,entries,notes):
    folder,code,rev,fmt,page,count,tn,n=PROJECTS[project]
    small=fmt=='A2'
    x,x1,y=(398,581,386) if small else (576,827,558)
    a=x+26
    b=x1-18
    sh.text(x,y+9,'Таблица %d — Установка элементов'%tn,ha='left',size=E.S50)
    def row(label,middle,total,title=False):
        nonlocal y
        lines=wrap(middle,b-a-7)
        h=(11 if title else 9 if small else 12)+(len(lines)-1)*7
        cy=y-h*.5
        sh.line((x,y),(x1,y),.5 if title else .25)
        sh.line((x,y-h),(x1,y-h),.5 if title else .25)
        for xp in (x,a,b,x1):
            sh.line((xp,y-h),(xp,y),.5 if xp in (x,x1) else .25)
        sh.text((x+a)/2,cy,label)
        sh.text((x1+b)/2,cy,total)
        for i,s in enumerate(lines):
            sh.text((a+b)*.5 if title else a+3,cy+((len(lines)-1)*.5-i)*7,s,ha='center' if title else 'left')
        y-=h
    row('Вариант','Обозначение на плате','Кол.',True)
    for i,refs in entries:
        row(str(i),grouped(refs),str(len(refs)))
    sh.line((x,y),(x1,y),.5)
    y-=11 if small else 19
    x=x1-min(x1-x,185)
    step=6.9 if small else 8
    for i,txt in enumerate(notes,n):
        sh.text(x+7,y,str(i)+'.',ha='right')
        for s in wrap(txt,x1-x-12):
            sh.text(x+10,y,s,ha='left')
            y-=step
        y-=1 if small else 2
    assert y+step>24,(code,y)

def sheet(project,out):
    folder,code,rev,fmt,page,count,tn,n=PROJECTS[project]
    rows,groups,recordings,inputs=sources(project)
    sh=E.Sheet(fmt=fmt,code=code,scale='',sheet=str(page),sheets=str(page),form='2a',doc='drawing',ver=rev)
    small=fmt=='A2'
    x0,x1,top=(26,389,386) if small else (28,566,558)
    pitch=(top-(17 if small else 21))/5
    sh.text((x0+x1)/2,top+10,'Варианты установки элементов',size=E.S70)
    notes=instructions(project)
    recs=[]
    index=[]
    entries=[]
    for j,line in enumerate(GRIDS[project]):
        keys=line.split()
        w=(x1-x0)/len(keys)
        y=top-j*pitch
        for i,key in enumerate(keys):
            fp,caption,kind,k=TYPES[key]
            names=groups[fp]
            number=len(entries)+1
            entries.append((number,names))
            title='Вариант %d (%s)'%(number,E.scale_str(k))
            x=x0+(i+.5)*w
            sh.text(x,y-5,title,size=E.S50)
            sh.text(x,y-13.5,caption)
            drop=(44 if kind=='wire' else 51) if small else (70 if j==4 and project=='debug' else 69)
            with sh.group('ugo'):
                if key=='J6':
                    points=[]
                    for offset,label in [(-31,'Внешний ряд'),(31,'Внутренний ряд')]:
                        sh.text(x+offset,y-22,label)
                        points+=profile(sh,key,recordings[key],x+offset,y-drop-2,n,offset>0)
                else:
                    points=profile(sh,key,recordings[key],x,y-drop,n)
            assert points and all(n<=m<n+len(notes) for m in points)
            index.append(dict(variant=number,caption=caption,scale=E.scale_str(k),footprint=fp,
                              count=len(names),refs=grouped(names),clauses=points))
            for r in sorted(names,key=ref_key):
                v=rows[r]
                recs.append([project,r,str(number),v['e3'],v['position'],fp,v['stage'],v['mount'],caption,','.join(map(str,sorted(set(points))))])
    assert len(recs)==len(set(r[1] for r in recs))==count
    register(sh,project,entries,notes)
    if project=='main':
        cable_detail(sh,734,80,n+4)
    issues=dict(geometry=sh.check(),sheet=N.lint_sheet(sh),instructions=N.lint_tt(notes),designation=N.check_code(code))
    if any(issues.values()):
        print(project,json.dumps(issues,ensure_ascii=False,default=str))
    pdf=out/(project+'.pdf')
    sh.save(pdf=str(pdf))
    with pymupdf.open(pdf) as doc:
        assert len(doc)==1
        p=doc[0]
        alltext=p.get_text()
        assert alltext.count(code)==2 and rev in alltext,(project,alltext[:340])
        assert alltext.count('Вариант ')==len(index)
        assert not p.get_images()
        fonts={f[3] for f in p.get_fonts()}
        assert fonts and all('GOST' in f.upper() for f in fonts),fonts
        plain=' '.join(alltext.split())
        assert 'Вер. %s Лист %d %s'%(rev,page,code) in plain
        for variant in index:
            assert variant['caption'] in plain and variant['refs'] in plain,variant
            assert 'Вариант %d (%s)'%(variant['variant'],variant['scale']) in plain
        assert all(t in plain for t in notes)
        leader_numbers=list(map(int,re.findall(r'(?<!\w)п\. (\d+)',plain)))
        planned=[m for v in index for m in v['clauses']]
        if project=='main':
            planned.append(n+4)
        assert Counter(leader_numbers)==Counter(planned)
        assert all(n<=number<n+len(notes) for number in leader_numbers)
        dimensions=[round(t*25.4/72) for t in (p.rect.width,p.rect.height)]
        assert dimensions==([594,420] if small else [841,594])
    report={'code':code,'revision':rev,'page':page,'format':fmt,'size_mm':dimensions,
            'fonts':sorted(fonts),'title_block_occurrences':alltext.count(code),
            'sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'input_sha256':inputs,
            'count':count,'variant_count':len(index),'table':tn,'leader_count':len(leader_numbers),
            'verified_pdf_references':len(recs),'status':'review' if any(issues.values()) else 'pass',
            'checks':issues,'instructions':dict(enumerate(notes,n)),'variants':index}
    print(project, count, len(index),'OK' if not any(issues.values()) else 'REVIEW')
    return recs,report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    out=parser.parse_args().out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    records=[]
    audit={}
    for project in PROJECTS:
        entries,audit[project]=sheet(project,out)
        records.extend(entries)
    assert len(records)==601
    with (out/'variants.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(['project','ref','variant','e3','position','footprint','stage','mount','caption','clauses'])
        writer.writerows(records)
    (out/'variants.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
    if any(any(r['checks'].values()) for r in audit.values()):
        raise SystemExit('Обнаружены замечания нормоконтроля, см. variants.json')

if __name__=='__main__':
    main()
