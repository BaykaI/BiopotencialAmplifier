begin(4,'Digital','Интерфейсы и радио','BT40, синхронизация, IMU, входы АЦП и SWD')
titlebar('Модуль связи, синхронизация и измерение движения','Процессор nRF5340. До готовности питания удерживать PWDN_N и RESET_N в нуле. Выставить обе CS в единицу до снятия PWDN_N.')
names={p['pin']:p['name'].split('/')[0] for p in Bt['pins']}
left='9 F4 10 A0 B0 C0 D0 H0 H1 H2 H3 14 15 16 5 6 A6 13 E6 Z4'.split()
right='A3 11 Z6 12 B6 C6 D6 Z5 1 2'.split()
free=[p for p in names if p not in left+right]
for p in free:assert not net('U9',p),(p,net('U9',p))
left+=free[:13];right+=free[13:]
assert len(left)==len(right)==33
kinds={p:'power_in' if net('U9',p)in ['DVDD','GND']else 'bidirectional' for p in names}
for p in '5 6 A6 13 E6 Z4 14 15'.split():kinds[p]='input'
for p in 'A3 11 Z6 12 B6 C6 D6 Z5'.split():kinds[p]='output'
names['14']='RESET'
chip('U9','BT40','МК',51,38,61,206,lists(left,6,6),lists(right,6,6),names,kinds,inv=['14'],offset=17,legend='nRF5340')
section('Согласование SPI',151,31)
bank(['R601','R602','R604','R605'],177,44)
section('Начальные уровни',151,97)
bank(['R609','R610','R613','R614','R615','R616','R617','R618'],177,109)
section('Питание модуля',151,214)
bank(['C602','C603'],177,226)
section('Общая тактовая частота',219,31)
chip('Y1','SiT8008','G',248,44,37,25,lists([1,4],10,7),lists([3,2],10,7),namearray('OE GND OUT VDD'),{'1':'input','3':'output','2':'power_in','4':'power_in'},offset=10)
bank(['R185','R182','R625'],244,86)
bank(['R183','R186','C601'],307,86)
section('Датчик движения',218,134)
chip('U8','LSM6DSO','IMU',246,150,55,52,lists([5,8,12,1,2,3,6],6,7),lists([4,13,14,9,10,11,7],6,7),namearray('SA0 SDx SCx INT1 VDDIO GND GND VDD INT2 OCS_AUX SDO_AUX CS SCL SDA'),{'4':'output','5':'power_in','8':'power_in','6':'power_in','7':'power_in','13':'input','14':'bidirectional'},inv=['12'],offset=15)
bank(['R619','R620'],242,225)
bank(['C604','C605'],306,225)
section('Контроль напряжений',347,31)
bank(['R508','R509','C514'],391,45)
bank(['R510','R511','C515'],391,95)
section('Отладка и программирование',347,151)
chip('J5','SWD','Х',395,168,32,47,lists([1,2,3,4,5],9,6),[],namearray('VTref SWCLK SWDIO RESET GND'),inv=['4'],offset=14)
tp('TP301',363,233);tp('TP303',409,233)
for x in [142,211,337]:line(x,29,x,245)
line(24,254,450,254)
section('Рабочие режимы',24,263)
section('Входы контроля',192,263)
section('Программирование',342,263)
for a,t in enumerate(['Питание VDD и VDDH от общего стабилизатора 2,8 В.','Для I²C адрес датчика движения равен 0x6A.','Перед первым тактом SPI фиксировать оба спада DRDY.','CLK1 и CLK2 поступают на листы 2 и 3.','Y1 — вариант с выводом OE на 2,8 В. R625 задаёт низкий уровень при сбросе.']):text(t,24,273+8*a)
for a,t in enumerate(['P0.04 контролирует BAT_SAFE через R510 и R511.','P0.05 контролирует AVDD через R508 и R509.','Измерять после установления напряжений делителей.','Оба делителя 120 и 4,7 кОм. Множитель 26,532.']):text(t,192,273+8*a)
for a,t in enumerate(['J5.1 — опора уровней SWD.','Питание через J5 не подавать.','Применять на стенде с имитатором сигналов.','USB модуля BT40 не используется.']):text(t,342,273+8*a)

