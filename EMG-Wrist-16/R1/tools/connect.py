"""КД жгута и проверка непрерывности по выгрузке зарегистрированных цепей платы R7."""
from draw_wrist import *
def adapter():
 sh=create(ad+'СБ','Переходник электродов\nСборочный чертёж','5:1',fmt='A2')
 x=100;y=160;k=5
 def tr(xx,yy):return x+k*float(xx),y+k*(30-float(yy))
 outline(sh,x,y,410,150,5)
 sh.dim((x,y),(x+410,y),-19,'82*')
 sh.dim((x,y),(x,y+150),-19,'30*','v')
 sh.text(305,380,'Вид со стороны установки соединителей',size=E.S70)
 sh.position((x+4,y+143),(60,340),1,ha='right')
 for a in ap:
  r=a['Ref'];cx,cy=tr(a['X_mm'],a['Y_mm'])
  if r.startswith('MH'):
   sh.circle((cx,cy),6);mid(sh,cx,cy,6)
  elif r.startswith('X'):
   sh.circle((cx,cy),3.75,E.LW_THIN);sh.circle((cx,cy),1.75)
   if a['Pin']=='1':
    sh.text(cx,320 if r!='X17'else 247,r,size=A)
  elif r.startswith('J'):
   sh.rect(cx-1.6,cy-1.6,3.2,3.2)
   if a['Pin']!='1':continue
   sh.text(cx,cy+6,'1')
   sh.text(cx-57.15,177,'XP'+r[1:]+' ('+r+')',size=L)
   for xx,yy,xe,ye in [(-3.18,27.96,-3.18,-4.1),(5.72,27.96,-3.18,27.96),(-1.98,26.77,-1.98,13.48),(4.52,26.77,-1.98,26.77),(-1.98,13.48,-3.18,13.48),(-1.98,9.38,-3.18,9.38),(-1.98,9.38,-1.98,-3.91),(-1.98,-3.91,4.52,-3.91),(4.52,-3.91,4.52,26.77),(-3.18,-4.1,-2.18,-5.1),(-2.18,-5.1,5.72,-5.1),(5.72,-5.1,5.72,27.96)]:
    sh.line((cx-k*yy,cy-k*xx),(cx-k*ye,cy-k*xe))
 sh.position((487,207),(496,220),2)
 sh.tnotes(['* Размеры для справок. Соединители показаны упрощённо. Обозначения в скобках соответствуют маркировке платы.',
 'Поз. 2 установить до прилегания к поз. 1. Ключи обратить в сторону площадок X1–X19. Паять со стороны выводов.',
 'Подключение выполнить по МГТУ.685624.367Э4. Через отверстия диаметром 2,4 мм закрепить оболочки кабеля стяжками.',
 'До подключения к усилителю проверить жгут на отсутствие замыканий и соответствие нумерации контактов.'],x=46,y=44,width=315,size=S,step=8)
 done(sh)
 spec(ad,'Переходник электродов',[('СБ','Сборочный чертёж','А2')],[(1,pcb2,'Плата печатная',1,'','А2')],[(2,'Вилка BH-20, 2 ряда по 10 контактов, шаг 2,54 мм',2,'XP1, XP2')])
def build():
 p=root/'validation'/'NETS_R7.csv'
 with p.open(encoding='utf-8-sig')as f:
  rd=csv.reader(f,delimiter=';');next(rd);n={(r,int(k)):net for r,_,k,net in rd}
 source={a['Ref']:a['Net'] for a in sp}
 assert len(n)==1324
 rows=[]
 for i in range(16):
  g=i//8+1;c=i%8;j='J'+str(g);u='U'+str(g)
  for k,key in enumerate('PN'):
   idx=1+2*k;e='E'+str(idx);x='X'+str(idx)
   assert source[e]==source[x]==key
   ref='R'+str(100*g+1+4*c+k)
   num=2*c+1+k;up=16-2*c-k
   assert n[j,num]==n[ref,1]==f'A{g}_J{c+1}{key}'
   assert n[u,up]==n[ref,2]==f'A{g}_IN{c+1}{key}'
   rows.append([f'{2*i+k+1:02d}',f'CH{i+1:02d}',key,e,x,f'X{i+1}.{1+k}',j+'.'+str(num),j+'.'+str(num),ref,u+'.'+str(up)])
 assert source['E2']==source['X2']=='BIAS'
 assert n['J1',18]==n['R163',2]=='A1_BIAS_J' and n['R163',1]==n['R162',2]=='BIAS_DRV' and n['R162',1]==n['U1',63]=='A1_BIASOUT'
 rows.append(['33','CH01','BIAS','E2','X2','X17.1','J1.18','J1.18','R163 / R162','U1.63'])
 for g in (1,2):
  j='J'+str(g)
  assert n[j,19]==n[j,20]=='GND'
  rows.append(['SH'+str(g),'','Экран','','',f'X{17+g}.1',j+'.19,20',j+'.19,20','','GND'])
 with (root/'wiring.csv').open('w',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f,delimiter=';')
  w.writerow(['Жила','Узел','Цепь','Контакт','Пайка сегмента','Переходник','Выход','Вход R7','Резистор R7','Вывод R7'])
  w.writerows(rows)
 print('32 входа и обратная связь, 2 экрана. Проверено по CSV KiCad и Э3.')
 return rows
def harness(rows):
 sh=create(band+'Э4','Жгут электродный\nСхема электрическая соединений',fmt='A2')
 def block(x,y,w,h,t):
  sh.rect(x,y,w,h)
  sh.text(x+w/2,y+h/2,t,size=L)
 sh.text(304,393,'Электродная манжета на 16 каналов. Соединения со стендом',size=E.S70)
 def line(x,y,xx,t):
  sh.line((x,y),(xx,y),E.LW_THIN);sh.text((x+xx)/2,y+5,t,size=S)
 for g in (1,2):
  y=357-33*(g-1)
  block(42,y-10,63,20,'CH01–CH08'if g==1 else'CH09–CH16')
  line(105,y,187,'8 пар'+(' и BIAS' if g==1 else '')+', SH'+str(g))
  block(187,y-10,109,20,('X1–X8, X17, X18' if g==1 else 'X9–X16, X19')+'     XP'+str(g))
  line(296,y,388,'20 жил, 1 к 1')
  block(388,y-10,60,20,f'XP{g} (J{g})')
  line(448,y,502,'8 пар')
  block(502,y-10,56,20,f'DA{g} (U{g})')
 sh.text(241,378,'Переходник МГТУ.468353.366',size=S)
 sh.text(472,378,'Усилитель МГТУ.468731.362',size=S)
 sh.text(304,298,'Таблица соединений',size=L)
 for g in (0,1):
  x=37+272*g;y=287
  positions=[0,21,49,71,112,151,192,226,256]
  tt=[['Жила','Узел','Цепь','Электрод','Переходник','Соединитель','Резистор','Вход']]
  arr=rows[g*16:g*16+16]+([rows[32],rows[33]]if not g else [rows[34]])
  for no,part,net,e,p,inp,j,_,res,u in arr:tt.append([no,part,net,(e+' / '+p if e else 'Свободно'),inp,j,res,u])
  for a in positions:sh.line((x+a,y),(x+a,y-len(tt)*10),E.LW_THIN)
  for i,r in enumerate(tt):
   yy=y-i*10
   sh.line((x,yy),(x+256,yy),E.LW_MAIN if i==1 else E.LW_THIN)
   for k,t in enumerate(r):sh.text(x+(positions[k]+positions[k+1])/2,yy-5,t,size=S)
  sh.line((x,yy-10),(x+256,yy-10),E.LW_THIN)
 sh.tnotes(['CH01 — МГТУ.685179.364-01. Прочие узлы — МГТУ.685179.364. Вид со стороны выхода кабеля. От CH01 считать против часовой стрелки. Выводы P расположить со стороны выхода кабеля.',
 'В манжете вести жилы попарно в один слой. Свить пары только во внешнем кабеле. Провода экранов подвести только к X18 и X19. На манжете экраны изолировать. Центральный электрод установить только на CH01.',
 'Соединить одноимённые вилки J1 и J2 переходника и усилителя прямыми шлейфами. Контакты 17 и контакт 18 вилки J2 на переходнике свободны. Обозначения таблицы приведены по маркировке плат.',
 'Выход смещения U1.63 направлен к E2. Входы и выход смещения проверить на имитаторе сигналов. Длину проводов уточнить после примерки.'],x=39,y=39,width=343,size=S,step=7)
 done(sh)
if __name__=='__main__':adapter();harness(build())

