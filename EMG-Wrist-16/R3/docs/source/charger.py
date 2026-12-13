"""Зарядный узел. Каналы DA3 с общим открытым стоком объединены на внешней цепи T_OK."""
from graphics import *
def build(q):
    d=q.d
    q.begin('Заряд и коммутация аккумулятора','Вход USB-C, 5 В / Литий-полимерная ячейка 150 мА·ч')
    q.head(29,368,'Питание и защита входа')
    q.connector('J1',31,345,{'A5':'CC1','A9':'VBUS','A12':'GND','B5':'CC2','B9':'VBUS','B12':'GND','SH':'Экран'},name='USB-C',pitch=10)
    q.part('R1',138,335);q.part('D1',138,313)
    q.part('R2',138,288);q.part('D2',138,266)
    q.part('F1',207,335);q.part('D3',207,303);q.part('C1',207,271)
    q.text(31,248,'Контакт SH объединяет четыре лапки корпуса XS1.',b,'left')
    q.line((241,372),(241,246),.25)
    q.head(253,368,'Контроллер заряда')
    chip=q.device('U1',278,341,68,76,'CC/CV','BQ25170DSGR',
        numbered('IN ISET TS GND STAT PG VSET OUT EP'),[1,2,7,3,4,9],[8,6,5],pitch=12,add=15,
        free=['4','9'],sub=['30 мА','4,10 В'])
    q.common('U1',chip,[4,9],-1,5)
    q.part('R3',410,333,rev=True);q.part('C3',410,306,rev=True);q.part('R4',410,279)
    q.text(253,248,'Теплоотводящую площадку DA1 соединить с общим проводом.',b,'left')
    q.line((446,372),(446,246),.25)
    q.head(456,368,'Батарея и индикация')
    q.connector('J2',532,343,numbered('BAT+ GND'),side=-1,name='Батарея')
    q.part('C2',480,326)
    for n,y,color in [(1,292,'зелёный'),(2,265,'жёлтый')]:
        k='R'+str(4+n);led='HL'+str(n)
        r=q.part(k,482,y,rev=True,auto=False)
        z=q.part(led,552,y,auto=False,value=color)
        q.contact(k,2,*r[2],-1)
        q.contact(led,1,*z[1],1)
        signal=q.mark(k,1,*r[1]);q.mark(led,2,*z[2],signal)
        q.wire(r[1],z[2]);q.text(517,y+3,signal,s)
    q.line((28,238),(582,238),.25)
    q.head(29,225,'Контроль разряда')
    q.bank(63,205,['R12','R13','R14','C4'],20)
    uv=q.device('U2',131,200,65,58,'COMP','TLV3012BIDBVR',
        numbered('OUT GND IN+ IN− REF V+'),[6,3,2],[1,4,5],pitch=20,add=16,
        free=['4','5'],sub=['1,242 В'])
    q.common('U2',uv,[4,5],1,6)
    q.line((235,228),(235,133),.25)
    q.head(246,225,'Блокировка по USB')
    q.part('R7',277,205)
    q.part('R10',277,184)
    q.part('D4',277,163)
    q.part('R11',277,142)
    q.mos('Q5',354,191,'n');q.mos('Q4',354,149,'n')
    q.line((391,228),(391,133),.25)
    q.head(402,225,'Отключение и разряд выхода')
    q.mos('Q1',432,193,'p');q.mos('Q2',498,193,'p');q.mos('Q3',558,193,'n')
    q.part('R8',432,149,rev=True);q.part('R9',498,149)
    q.connector('J3',553,163,numbered('OUT GND'),side=-1,name='К X4',w=28)
    q.line((28,125),(582,125),.25)
    q.head(29,113,'Термодатчик')
    q.part('R21',63,92);q.part('C5',63,70)
    q.part('R15',63,48);q.part('TH1',63,24,value='10 кОм')
    q.head(106,113,'Пороги температуры')
    q.bank(136,91,['R16','R17','R18'],24)
    temp=q.device('U3',205,91,69,72,'COMP','TLV7042DDFR',
         numbered('OUTA INA− INA+ VEE INB+ INB− OUTB VCC'),
         [8,3,2,5,6,4],[1,7],pitch=11,add=17,free=['1','7'],sub=['Два канала'])
    q.common('U3',temp,[1,7],1,7)
    q.part('R19',345,90);q.part('C6',345,69)
    q.mos('Q6',345,34,'n')
    q.head(393,113,'Разрешение заряда')
    q.part('R20',427,86)
    q.note(462,95,['RK1 прижать к поверхности аккумулятора.',
                     'При выходе температуры из окна VT6',
                     'размыкает цепь TS контроллера DA1.',
                     'При зарядке снять браслет с руки.'],8.1)
    q.end()
