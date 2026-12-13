for g in [1,2]:
 n=g*100
 rng='01–08'if g==1 else'09–16'
 begin(g+1,'AFE'+str(g),'Каналы '+rng,'Защита входов, фильтры и преобразование')
 titlebar('Входные каналы '+rng+' и АЦП '+str(g),'Полярность входов указана у контактов жгута. Номера каналов АЦП отсчитываются внутри каждой группы из восьми.')
 yrows=[40+30*(j//2)+12*(j%2)for j in range(16)]
 pp=[(str(j+1),y-32)for j,y in enumerate(yrows)]
 jack='J'+str(g);adc='U'+str(g)
 chip(jack,'Electrodes'+str(g),'Х',24,32,21,238,[],pp,{str(j+1):f'{(g*8-j//2):02d}'+('P'if j%2 else'N')for j in range(16)},exceptions=[str(j+1)for j in range(16)],offset=11)
 for k in range(4):
  rr='D'+str(n+4-k)
  pairs=[6,18,27,36,48]
  chip(rr,'TPD4E05U06','ESD',85,34+k*60,33,51,[(str(j+1),a) for j,a in enumerate(pairs)],[(str(10-j),a)for j,a in enumerate(pairs)],namearray('D1+ D1- GND D2+ D2- NC* NC* GND NC* NC*'),exceptions='1 2 4 5 6 7 9 10'.split(),offset=10)
 for j,y in enumerate(yrows):
  raw=net(jack,j+1);att=net(adc,j+1)
  z=n+4*(7-j//2)
  r='R'+str(z+2-j%2);c='C'+r[1:]
  d='D'+str(n+4-j//4);pd=[1,2,4,5][j%4]
  assert net(d,pd)==net(d,11-pd)==net(r,1)==raw
  assert att==net(r,2)==net(c,1) and net(c,2)=='GND'
  wire((50,y),(58,y),(80,y));dot(58,y);wire((58,y),(58,y-4));label(raw,58,y-4,1)
  wire((123,y),(126,y),(142,y));dot(126,y);wire((126,y),(126,y-4));label(raw,126,y-4,1)
  passive(r,150,y,autolabel=False)
  wire((158,y),(164,y),(199,y),(204,y));dot(164,y);dot(199,y)
  label(att,204,y,1)
  label(att,235,y,-1);wire((235,y),(239,y))
  v=y+(-6 if j%2==0 else 6)
  wire((164,y),(164,v),(170,v))
  passive(c,178,v,autolabel=False);term('GND',186,v,1,1)
  if j%2==0:
   p='C'+str(z+3)
   assert net(p,1)==net(adc,j+2) and net(p,2)==att
   passive(p,199,y+6,'V',False)
   wire((199,y),(199,y+2));wire((199,y+10),(199,y+12))
 adc_names=namearray(' '.join(f'IN{8-j//2}'+('P' if j%2 else'N')for j in range(16))+' SRB1 SRB2 AVDD AVSS AVDD AVDD AVSS VREFP VREFN VCAP4 NC VCAP1 NC VCAP2 RESV1 AVSS DGND DIN PWDN RESET CLK START CS SCLK DAISY_IN GPIO1 DOUT GPIO2 GPIO3 GPIO4 DRDY DVDD DGND DVDD DGND CLKSEL AVSS1 AVDD1 VCAP3 AVDD AVSS AVSS AVDD BIASREF BIASINV BIASIN BIASOUT RESV')
 right=[37,52,38,35,36,39,40,34,43,47,41,42,44,45,46,17,18,60,61,62,63,24,25,28,30,55,26,19,21,22,56,59,54,48,50,20,23,32,57,58,53,33,49,51,31,27,29,64]
 kinds={str(k):'input'for k in [*range(1,17),31,34,35,36,37,38,39,40,41,52,60,62]}
 for k in [17,18,42,44,45,46,61]:kinds[str(k)]='bidirectional'
 for k in [19,20,21,22,23,32,33,48,49,50,51,53,54,56,57,58,59]:kinds[str(k)]='power_in'
 kinds.update({'43':'tri_state','47':'output','63':'output'})
 chip(adc,'ADS1299','ADC',244,32,53,242,pp,lists(right,5,4),adc_names,kinds,inv=['35','36','39','47'],exceptions=[str(j+1)for j in range(16)],offset=15,legend='24 бит')
 section('Развязка питания',339,30)
 section('Опора и ёмкости',400,30)
 bank(['C'+str(n+k)for k in range(41,50)],362,40,12)
 bank(['C'+str(n+k)for k in range(50,59)],427,40,12)
 section('Состояния при запуске',339,148)
 bank(['R'+str(n+k)for k in range(66,71)],362,159,12)
 section('Готовность данных',400,148)
 passive('R'+str(n+81),427,159)
 tp('TP30'+str(g+3),410,173);tp('TP30'+str(g+5),410,186)
 if g==1:
  section('Обратная связь BIAS и электрод J3',339,222)
  for k,yy in [('R180',236),('C180',252),('R163',268)]:passive(k,365,yy,autolabel=False)
  wire((357,236),(351,236),(351,252),(351,268),(357,268));dot(351,252);wire((351,252),(357,252))
  dot(351,236);term('A1_BIASOUT',351,236,-1,2)
  wire((373,236),(385,236),(385,252),(373,252));dot(385,236);term('BIASINV',385,236,1,2)
  term('BIAS_PAD',373,268,1)
  passive('D105',425,268)
  chip('J3','BiasWire','Х',432,231,20,12,[('1',6)],[],{'1':'BIAS'},offset=10)
 else:
  section('Управление второй группой',339,226)
  for a,t in enumerate(['Установить одинаковую частоту обоих АЦП.','Использовать общий START и раздельные CS.','Отключить усилитель BIAS микросхемы U2.','Цепь электрода BIAS приведена на листе 2.']):text(t,339,238+8*a,2.1)
 text('Площадки NC* элементов защиты не имеют внутреннего соединения. Пары 1–10, 2–9, 4–7, 5–6 соединены внешними проводниками.',24,284,2.05)
 text('Входы каждой пары подключаются к отдельным электродам. SRB1 и SRB2 свободны. Цепи питания приведены на листе 5.',24,293,2.05)
 text('Обмен SPI и формирование такта приведены на листе 4. Крест обозначает вывод без внешнего соединения.',24,302,2.05)

