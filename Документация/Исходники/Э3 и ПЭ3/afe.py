"""Две группы по восемь пар. Связи сверяются по каждому выводу."""
from graphics import *

ADS=numbered(' '.join(f'IN{8-j//2}'+('P' if j%2 else'N') for j in range(16))+
    ' SRB1 SRB2 AVDD AVSS AVDD AVDD AVSS VREFP VREFN VCAP4 NC VCAP1 NC VCAP2 RESV1 AVSS DGND DIN PWDN RESET CLK START CS SCLK DAISY_IN GPIO1 DOUT GPIO2 GPIO3 GPIO4 DRDY DVDD DGND DVDD DGND CLKSEL AVSS1 AVDD1 VCAP3 AVDD AVSS AVSS AVDD BIASREF BIASINV BIASIN BIASOUT RESV')
def detail(q):
    # Рис. 6-2 TI TPD4E05U06. Шина ограничения отделена от общей цепи.
    q.head(397,102,'Устройство защиты входов')
    q.text(580,102,'TPD4E05U06',b,'right')
    q.line((423,89),(563,89))
    q.line((423,49),(563,49))
    for j,p in enumerate([1,2,4,5]):
        x=423+j*32
        U.diode(q.sh,(x,49),90,lead=(20-5*math.sqrt(3)/2)/2)
        U.diode(q.sh,(x,69),90,lead=(20-5*math.sqrt(3)/2)/2)
        for t in (49,69,89):
            if t==69 or j:q.sh.dot((x,t),.64)
        q.line((x-13,69),(x,69));q.text(x-14,69,p,b,'right')
    U.diode(q.sh,(563,49),90,lead=(40-5*math.sqrt(3)/2)/2,kind='zener')
    q.line((548,49),(548,42));q.sh.dot((548,49),.64)
    q.tag(548,42,'GND',1)
    q.text(545,42,'3, 8',s,'right')
    q.text(397,30,'Справочно. Выводы 6, 7, 9 и 10 изолированы от кристалла.',b,'left')
def sheet(q,g):
    d=q.d
    base=g*100
    a='U'+str(g)
    j='J'+str(g)
    part=f'{g*8-7:02d}–{g*8:02d}'
    q.begin('Входные каналы '+part+' и преобразование сигналов','Группа '+str(g)+' / Синхронизация на листе 3 / Питание на листе 4')
    yy=[355-(i//2)*38-(i%2)*14 for i in range(16)]
    inp={str(i+1):f'{g*8-i//2:02d}'+('P' if i%2 else 'N') for i in range(16)}
    plugs=q.connector(j,30,368,inp,w=32,free=True,name='Электроды',rows=yy,pitch=14)
    protection={}
    for k in range(4):
        vd='D'+str(base+4-k)
        top=yy[k*4]+8
        ports=[(str(i+1),off)for i,off in enumerate([8,22,34,46,60])]
        protection[vd]=q.device(vd,104,top,40,67,'ESD','TPD4E05U06',
            numbered('D1+ D1− GND D2+ D2− NC* NC* GND NC* NC*'),
            ports,[(str(11-int(i)),off)for i,off in ports],add=11,
            free='1 2 4 5 6 7 9 10'.split())
    left=[(str(i+1),368-y)for i,y in enumerate(yy)]
    right=[17,18,60,61,62,63,24,25,28,30,55,26,19,21,22,56,59,54,48,50,20,23,32,57,58,53,33,49,51,31,27,29,64]
    adc=q.device(a,288,368,66,300,'ADC',d.bom[a][0],ADS,left,right,pitch=8.9,add=17,
            free=list(inp),section='.1',sub=['24 разряда','8 каналов'])
    for i,y in enumerate(yy):
        n=base+4*(7-i//2)
        r='R'+str(n+2-i%2);c='C'+r[1:]
        vd='D'+str(base+4-i//4)
        pin=(1,2,4,5)[i%4]
        p=str(i+1)
        # Вход электрода и площадка для продолжения дорожки у TVS имеют одну сеть.
        raw=d.net(j,p)
        filt=d.net(a,p)
        x,y0=plugs[p];z,y1=protection[vd][str(pin)]
        t,y2=protection[vd][str(11-pin)]
        u,y3=adc[p]
        assert y==y0==y1==y2==y3
        q.mark(j,p,x,y,raw);q.mark(vd,pin,z,y,raw)
        q.mark(vd,11-pin,t,y,raw);q.mark(a,p,u,y,filt)
        q.wire((x,y),(z,y));q.text((x+z)/2-1,y+2.9,raw,s)
        pts=q.part(r,185,y,auto=False,value='')
        q.mark(r,1,*pts[1],raw);q.mark(r,2,*pts[2],filt)
        q.wire((t,y),pts[1]);q.text((t+175)/2+1,y+2.9,raw,s)
        q.wire(pts[2],(205,y),(254,y),(u,y))
        q.dot(205,y);q.dot(254,y)
        q.text(236,y+2.9,filt,s)
        yc=y+(6.8 if i%2==0 else -6.8)
        U.capacitor(q.sh,(210,yc),lead=5.25)
        q.mark(c,1,210,yc,filt);q.mark(c,2,222,yc,'GND')
        q.wire((205,y),(205,yc),(210,yc))
        q.tag(222,yc,'GND',1,12)
        q.text(213,yc+2.9,d.label(c),s,'right')
        if not i%2:
            cd='C'+str(n+3)
            U.capacitor(q.sh,(254,y-12),90,lead=4.25)
            q.wire((254,y),(254,y-2));q.wire((254,y-12),(254,y-14))
            q.mark(cd,1,254,y-12,d.net(a,i+2));q.mark(cd,2,254,y-2,filt)
            q.text(260,y-7,d.label(cd),b,'left')
    q.device(a,445,366,72,78,'ADC',d.bom[a][0],ADS,
             [37,52,38,35,36,39,40,34,41],[43,47,42,44,45,46],
             pitch=8,add=19,inv=['35','36','39','47'],bi=['42','44','45','46'],section='.2',sub=['Интерфейс','SPI'])
    q.head(396,277,'Развязка питания и задание уровней')
    q.bank(423,262,['C'+str(base+i)for i in [41,42,43,44,45,46,47,48,49,57]],16)
    q.bank(488,262,['C'+str(base+i)for i in [50,51,52,53,54,55,56,58]],16)
    q.bank(553,262,['R'+str(base+i)for i in [66,67,68,69,70,81]],16)
    q.tp('TP'+str(303+g),547,163);q.tp('TP'+str(305+g),547,148)
    if g==1:
        q.head(396,105,'Обратная связь и электрод смещения')
        # R180 и C180 включены параллельно между BIASOUT и BIASINV.
        for k,y in [('R180',88),('C180',70)]:
            pts=q.part(k,435,y,auto=False)
            for p,n in [(1,'A1_BIASOUT'),(2,'BIASINV')]:q.mark(k,p,*pts[p],n)
        for x,z,n,side in [(425,419,'A1_BIASOUT',-1),(445,451,'BIASINV',1)]:
            q.wire((x,88),(z,88),(z,79),(z,70),(x,70))
            q.dot(z,79);q.tag(z,79,n,side)
        q.part('R163',510,88)
        q.part('D105',510,70,value='PESD5V0S1UL')
        q.connector('J3',552,90,{'1':'BIAS'},-1,w=27)
    else:detail(q)
    q.note(29,53,[
       'Входной фильтр каждой пары содержит два резистора 4,99 кОм, два конденсатора 220 пФ и один конденсатор 2,2 нФ.',
       'Одинаковые имена цепей на листах обозначают соединение. Крест обозначает вывод без внешнего соединения.',
       'У сборок защиты пары 1–10, 2–9, 4–7, 5–6 соединены на плате. Внутренние связи приведены на листе 2.',
       'Позиционные обозначения приведены по перечню МГТУ.468731.373ПЭ3. Соответствие позициям платы дано в таблице выводов.',
       ('Электрод смещения подключать к X3. Обратная связь действует по каналам первой группы.' if g==1 else
        'Внутренний усилитель смещения DA2 отключить. Обе группы используют общие сигналы START и RESET_N.')],8.6)
    q.end()
