from draw_wrist import *
sc=json.loads((root/'mechanical'/'scene.json').read_text('utf8'))
fit=json.loads((root/'mechanical'/'fit_check.json').read_text('utf8'))
places=[(p,math.radians(a),n[:4])for k,p,a,_,n in sc['parts']if k=='pcb']
assert len(places)==16
def lengths():
 rows=[]
 for i,(_,a,label)in enumerate(places):
  ng=3 if not i else 2
  arc=min(i,16-i)*fit['cord_loop_mm']/16
  blank=math.ceil((300*1.10+arc*1.10+40)/10)*10
  rows.append([label,'Центр'if i==0 else 'Лево'if i<=8 else'Право',ng,round(arc,1),blank,blank*ng])
 with (root/'wire_lengths.csv').open('w',encoding='utf-8-sig',newline='')as f:
  wr=csv.writer(f,delimiter=';')
  wr.writerow(['Сегмент','Ветвь','Жил','Оценка дуги, мм','Пробная длина жилы, мм','Суммарно, мм'])
  for r in rows:wr.writerow([str(i).replace('.',',') for i in r])
 print('Длина заготовок, мм',sum(i[-1] for i in rows))
def draw():
 sh=create(band+'ВО','Жгут электродный\nЧертёж общего вида','4:1',fmt='A2')
 x=209;y=186;k=4
 sh.text(x,391,'Вид со стороны выхода кабеля',size=E.S70)
 sh.text(x,379,'Держатели, проводники и корпус показаны упрощённо',size=S)
 for (a,b,_),ang,label in places:
  def loc(u,v):return (x+k*(a+u*math.cos(ang)-v*math.sin(ang)),y+k*(b+u*math.sin(ang)+v*math.cos(ang)))
  def poly(x0,x1,y0,y1,t=E.LW_MAIN):
   pts=[loc(xx,yy) for xx,yy in ((x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0))]
   for aa,bb in zip(pts,pts[1:]):sh.line(aa,bb,t)
  poly(-5.45,5.45,.55,6.50)
  poly(-4.5,4.5,1.20,2.2,E.LW_THIN)
  poly(-3,3,0,1.0)
  sh.text(*loc(0,-4),label,size=S)
 sh.text(x,y+15,'Оправка',size=L)
 sh.text(x,y+4,'66 × 48 мм',size=L)
 sh.text(x,y-14,'01–08     XP1',size=S)
 sh.text(x,y-23,'09–16     XP2',size=S)
 sh.rect(x-88,y+124,176,54.4)
 sh.line((x-88,y+160),(x+88,y+160))
 sh.circle((x,y+160),11.6)
 sh.circle((x,y+160),10.4)
 sh.text(x,y+140,'МГТУ.301172.371',size=S)
 sh.dim((x-158,y-21.8),(x+158,y-21.8),-123,'79*')
 sh.dim((x+21.8,y-122),(x+88,y+178.4),178-88,'75,1*','v')
 sh.text(490,384,'Комплект для сборки',size=E.S70)
 entries=[('Составная часть','Кол.','Примечание'),('МГТУ.685179.364','15','CH02–CH16'),('МГТУ.685179.364-01','1','CH01'),('МГТУ.468353.366','1','У стенда'),('Держатель основной','15','CH02–CH16'),('Держатель с вырезами','1','CH01'),('Корпус с крышкой','1','По чертежу ВО'),('Винт 2 × 8','4','Для пластмассы'),('Шнур эластичный','2','Диаметр 1,2 мм'),('Провод 36 AWG','33','По месту'),('Экран с выводом','2','Внешний кабель')]
 xx=408;yy=368;cols=[0,77,98,165]
 for c in cols:sh.line((xx+c,yy),(xx+c,yy-len(entries)*11),E.LW_THIN)
 for i,row in enumerate(entries):
  yt=yy-i*11;sh.line((xx,yt),(xx+165,yt),E.LW_THIN)
  for j,m in enumerate(row):sh.text(xx+(cols[j]+cols[j+1])/2,yt-5.5,m,size=S)
 sh.line((xx,yt-11),(xx+165,yt-11),E.LW_THIN)
 sh.tnotes(['* Размеры для справок. Ширина корпуса вдоль оси оправки 34 мм. Номинальный обхват по линии касания 180,19 мм.',
 'Начать с узла CH01 под корпусом. Контакты P установить со стороны выхода кабеля. По часовой стрелке от CH01 расположен CH16.',
 'Соединить узлы двумя шнурами. Натяжение и фиксацию концов подобрать на оправке. Проверить подвижность каждого узла.',
 'От CH02 до CH09 провести провода по левой стороне к CH01. От CH10 до CH16 вести по правой стороне. Оставить запас на изгиб. Выводы CH01 подвести прямо к кабелю.',
 'Провода сигнальных пар не сращивать. Сборку выполнить по схеме МГТУ.685624.367Э4. Экраны предусмотреть вне манжеты.',
 'Испытать манжету на оправке с имитатором сигналов. Длину наружного кабеля и крепление оболочки уточнить по результатам примерки.'],x=408,y=83,width=163,size=S,step=7)
 done(sh)
if __name__=='__main__':lengths();draw()

