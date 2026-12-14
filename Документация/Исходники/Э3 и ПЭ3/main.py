"""Интерфейсные и силовые узлы."""
from graphics import *
from afe import sheet as front

def div(q,k,x,y):
    # Верхние плечи и конденсаторы отбирают сигнал для двух каналов АЦП контроллера.
    hi,lo,cap=('R508','R509','C514') if k==1 else ('R510','R511','C515')
    a=q.part(hi,x,y,auto=False)
    b1=q.part(lo,x+73,y,auto=False)
    c=q.part(cap,x+73,y-20,auto=False)
    net=q.d.net(hi,2)
    q.contact(hi,1,*a[1],-1)
    q.mark(hi,2,*a[2],net)
    q.wire(a[2],(x+20,y),b1[1])
    q.dot(x+20,y)
    q.wire((x+20,y),(x+20,y-20),c[1])
    q.text(x+41,y+3,net,s)
    for k1,pts in [(lo,b1),(cap,c)]:
        q.mark(k1,1,*pts[1],net);q.mark(k1,2,*pts[2],'GND')
        q.tag(*pts[2],'GND',1)
def digital(q):
    d=q.d
    q.begin('Управление и передача данных','Сигналы АЦП на листах 1 и 2 / Питание на листе 4')
    pins=json.loads((d.root/'BT40.json').read_text(encoding="utf-8-sig"))['pins']
    names={z['pin']:z['name'].split('/')[0] for z in pins}
    names['14']='RESET'
    left='9 F4 10 A0 B0 C0 D0 H0 H1 H2 H3 14 15 16 5 6 A6 13 E6 Z4'.split()
    right='A3 11 Z6 12 B6 C6 D6 Z5 1 2'.split()
    free=[p for p in names if p not in left+right]
    assert all(not d.net('U9',p) for p in free)
    left+=free[:13];right+=free[13:]
    assert len(left)==len(right)==33
    q.device('U9',63,366,77,272,'МК','BT40',names,left,right,pitch=8,add=19,inv=['14'],bi=['1','2','16'],sub=['nRF5340','Bluetooth LE'])
    q.head(33,81,'Питание радиомодуля')
    q.part('C602',65,61)
    q.part('C603',139,61)
    q.tp('TP301',54,38);q.tp('TP303',129,38)
    q.line((183,374),(183,32),.25)
    q.head(193,368,'Сигналы SPI')
    q.bank(228,349,['R601','R602','R604','R605'],19)
    q.head(193,269,'Начальные уровни')
    q.bank(228,251,['R609','R610','R613','R614','R615','R616','R617','R618'],19)
    q.head(192,97,'Программатор')
    q.connector('J5',226,80,numbered('VTref SWCLK SWDIO RESET GND'),side=-1,w=34,name='SWD',pitch=8)
    q.line((271,374),(271,32),.25)
    q.head(284,368,'Тактовый генератор')
    q.device('Y1',322,343,60,37,'G','SiT8008',numbered('OE GND OUT VDD'),[1,4],[3,2],pitch=17,add=13,sub=['2,048 МГц'])
    q.part('C601',315,287);q.part('R625',395,287)
    q.bank(315,266,['R185','R182'],20)
    q.bank(395,266,['R183','R186'],20)
    q.line((283,231),(430,231),.25)
    q.head(284,218,'Датчик движения')
    q.device('U8',320,192,70,69,'IMU','LSM6DSOTR',
             numbered('SA0 SDx SCx INT1 VDDIO GND GND VDD INT2 OCS_AUX SDO_AUX CS SCL SDA'),
             [5,8,12,1,2,3,6],[4,13,14,9,10,11,7],pitch=9,add=18,inv=['12'],bi=['14'])
    q.bank(315,104,['R619','R620'],21)
    q.bank(395,104,['C604','C605'],21)
    q.note(284,58,['Адрес DD8 на шине I²C равен 6Ah.','Выводы 1, 2 и 3 соединены с общим проводом.','На вывод 12 подано напряжение DVDD.'])
    q.line((439,374),(439,32),.25)
    q.head(449,368,'Контроль напряжений')
    div(q,1,479,346)
    div(q,2,479,298)
    q.table(451,252,[32,46,49],[
        ('Вывод A1','Вход','Источник'),('6','AVDD_MON','AVDD'),('5','VBAT_ADC','BAT_SAFE')],10)
    q.note(449,208,[
        'Коэффициент деления равен 26,53.',
        'Напряжение на входах АЦП контроллера',
        'проверить до установки радиомодуля.',
        'При отключении питания проверить спад',
        'DVDD и напряжения на выводах 5 и 6.'])
    q.head(449,154,'Порядок запуска')
    q.note(449,139,[
        'До стабилизации питания удерживать',
        'PWDN_N, RESET_N и CLK_EN в нуле.',
        'Перед снятием блокировки АЦП задать',
        'CS1 и CS2 высокий уровень, SCK низкий.',
        'Оба АЦП используют общую шину MISO.',
        'Состояние готовности считывать раздельно.',
        'Использовать генератор с функцией OE.',
        'Контакт X5.1 служит опорой уровней.',
        'Внешнее питание через X5 не подавать.'],9)
    q.end()
def power(q):
    d=q.d
    q.begin('Питание измерительной платы','От аккумулятора через коммутатор МГТУ.436431.375')
    q.head(30,367,'Ввод питания и фильтр')
    q.connector('J4',33,337,numbered('VBAT GND'),w=36,pitch=11,name='Питание')
    q.mos('Q1',139,325,'p')
    q.part('C501',214,326)
    q.part('FB1',302,326)
    q.part('C503',391,326)
    q.note(446,349,['Подвод питания к X4 от X3 зарядного узла.',
                      'Контакт 1 — плюс, контакт 2 — общий провод.',
                      'VT1 защищает от обратной полярности.',
                      'При 100 МГц сопротивление L2 равно 220 Ом.',
                      'Вход USB к X4 не подключать.'],9)
    q.line((29,291),(582,291),.25)
    q.head(30,278,'Повышающий преобразователь')
    # Блок 1. Вход и разрешение объединены. Конденсатор ускорения включён параллельно R501.
    boost=q.device('U5',71,224,69,67,'DC/DC','TPS61041DBVR',numbered('SW GND FB EN VIN'),
                   [(5,11),(4,26),(2,51)],[(1,11),(3,42)],add=15,
                   free=['1','3','4','5'])
    q.wire(boost['5'],(52,213),(52,198),boost['4'])
    q.dot(52,213);q.tag(52,213,'BAT_BST',-1)
    for pin1 in ['5','4']:q.mark('U5',pin1,*boost[pin1],'BAT_BST')
    l=q.part('L1',124,248,auto=False)
    q.contact('L1',1,*l[1],-1)
    q.mark('L1',2,*l[2],'SW_BST')
    diode=q.part('D1',213,213,auto=False)
    q.mark('D1',2,*diode[2],'SW_BST')
    q.mark('D1',1,*diode[1],'BOOST')
    q.mark('U5',1,*boost['1'],'SW_BST')
    q.wire(l[2],(165,248),(165,213))
    q.wire(boost['1'],(165,213),diode[2])
    q.dot(165,213);q.text(183,216,'SW_BST',s)
    q.mark('U5',3,*boost['3'],'FB_BST')
    r=q.part('R501',213,182,auto=False,rev=True)
    ff=q.part('C504',213,161,auto=False,rev=True)
    shunt=q.part('R502',213,140,auto=False)
    for k,z in [('R501',r),('C504',ff)]:
        q.mark(k,2,*z[2],'FB_BST');q.mark(k,1,*z[1],'BOOST')
    q.mark('R502',1,*shunt[1],'FB_BST');q.contact('R502',2,*shunt[2],1)
    q.wire(boost['3'],(165,182),r[2]);q.dot(165,182)
    q.wire((165,182),(165,161),(165,140),shunt[1])
    q.wire((165,161),ff[2]);q.dot(165,161)
    q.text(183,185,'FB_BST',s)
    q.wire(diode[1],(250,213),(250,182),(250,161),ff[1])
    q.dot(250,213);q.tag(250,213,'BOOST',1)
    q.wire(r[1],(250,182));q.dot(250,182)
    q.part('C505',258,248)
    q.part('C506',100,141)
    q.line((288,281),(288,128),.25)
    q.head(299,278,'Аналоговое питание')
    q.part('R503',336,250)
    q.part('C507',422,250)
    ldo=q.device('U6',334,221,69,84,'LDO','LT3042EMSE',
             numbered('IN IN EN/UV PG ILIM PGFB SET GND OUTS OUT EP'),
             [1,2,3,6,5,8,11],[10,9,7,4],pitch=11,add=17,free='1 2 3 6 9 10'.split())
    q.common('U6',ldo,[1,2,3,6],-1,6)
    q.common('U6',ldo,[10,9],1,6)
    q.bank(479,216,['R504','C508','C509','C510'],22)
    q.note(523,215,['Сигнал OUTS','снимать с плюса','конденсатора','C509. Землю','C508 вывести','к минусу C509.'],10)
    q.line((29,124),(582,124),.25)
    q.head(30,111,'Цифровое питание')
    dv=q.device('U7',71,86,69,46,'LDO','TPS7A2028PDBVR',numbered('IN GND EN NC OUT'),[1,3,2],[5,4],pitch=14,add=16,free=['1','3'])
    q.common('U7',dv,[1,3],-1)
    q.bank(218,86,['C511','C512','C513'],20)
    q.head(290,111,'Контрольные точки')
    for i,k in enumerate(['TP308','TP309','TP302','TP310']):q.tp(k,319,89-i*16)
    q.table(386,108,[44,68,80],[('Цепь','Значение','Назначение'),
             ('BAT_SAFE','По аккумулятору','Вход после VT1'),
             ('BOOST','6,37 В','До фильтра R503, C507'),
             ('AVDD','4,99 В','Аналоговое питание'),
             ('DVDD','2,80 В','Цифровое питание')],12)
    q.text(386,36,'Приведены расчётные номинальные напряжения.',b,'left')
    q.end()
def build(q):
    for g in (1,2):front(q,g)
    digital(q)
    power(q)
