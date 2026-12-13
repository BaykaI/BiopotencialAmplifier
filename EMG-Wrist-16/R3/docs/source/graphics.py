"""Э3. УГО и цепи печатных листов. Координаты в миллиметрах, начало внизу слева."""
from design import *
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib import pyplot as plt
from contextlib import contextmanager
LW=.35
s=E.S25
b=E.S35

def numbered(names):
    return {str(i):z for i,z in enumerate(names.split(),1)}

class Drawing:
    def __init__(self,d,count):
        self.d=d
        self.count=count
        self.code=d.base+'Э3'
        self.file=BASE/(self.code+'.pdf')
        self.pdf=PdfPages(self.file)
        self.n=0
    def begin(self,caption,lead):
        self.n+=1
        self.d.titles.append(caption)
        self.sh=E.Sheet("A2",self.d.title+"\nСхема электрическая\nпринципиальная",self.code,scale="",sheet=str(self.n),sheets=str(self.count),ver='R3',doc="drawing",form="1" if self.n==1 else "2a")
        self.text(26,390,caption,E.S70,'left')
        self.text(582,390,lead,b,'right')
        self.line((26,382),(582,382),.5)
    def end(self):
        issues=self.sh.check()
        lint=sorted(set(N.lint_sheet(self.sh)))
        self.d.checks.append(dict(sheet=self.n,layout=issues,terms=lint))
        print("Э3",self.n,"Замечания",len(issues),"Термины",len(lint))
        for st in issues[:8]:print(st)
        self.sh.save(pdf=self.pdf)
        plt.close(self.sh.fig)
    def finish(self):
        self.pdf.close()
        assert self.n==self.count
        self.d.check_all()
        seal(self.file,self.code,self.d.title+'   Схема электрическая принципиальная',self.d.titles)
        self.d.cross()
    def text(self,x,y,t,sz=b,ha='center'):
        self.sh.text(x,y,str(t),ha=ha,size=sz)
    def line(self,a,z,w=LW):
        self.sh.line(a,z,w)
    def head(self,x,y,title):
        self.text(x,y,title,E.S50,'left')
    def note(self,x,y,lines,step=8):
        for i,z in enumerate(lines):self.text(x,y-i*step,z,b,'left')
    def wire(self,*points):
        for a,z in zip(points,points[1:]):assert a[0]==z[0] or a[1]==z[1],(a,z)
        U.wire(self.sh,points)
    def dot(self,x,y):
        U.junction(self.sh,(x,y))
    def mark(self,k,p,x,y,net=None):
        return self.d.used(k,p,self.n,x,y,net)
    def tag(self,x,y,name,side,width=18):
        # Имена на проводнике. Крест обозначает вывод без внешнего соединения.
        if not name:
            for n in [-1,1]:self.line((x-1.25,y-1.25*n),(x+1.25,y+1.25*n))
            return
        w=max(E.tw(name,s)+2,width)
        self.line((x,y),(x+w*side,y))
        self.text(x+side*1.1,y+2.95,name,s,'left' if side>0 else 'right')
    def contact(self,k,p,x,y,side):
        self.tag(x,y,self.mark(k,p,x,y),side)
    def common(self,k,points,pins,side,offset=8):
        pts=[points[str(p)]for p in pins]
        x=pts[0][0]+offset*side
        net=self.d.net(k,pins[0])
        for j,(p,pt) in enumerate(zip(pins,pts)):
            self.mark(k,p,*pt,net)
            self.wire(pt,(x,pt[1]))
            if j:self.wire((x,pts[j-1][1]),(x,pt[1]))
            if j<len(pts)-1:self.dot(x,pt[1])
        self.tag(x,pts[0][1],net,side)
    def tp(self,k,x,y):
        self.sh.circle((x,y),1.25,LW)
        self.line((x+1.25,y),(x+5,y))
        self.contact(k,1,x+5,y,1)
        self.text(x-2.5,y,self.d.label(k),b,'right')
    def device(self,k,x,top,w,h,func,part,names,left,right,pitch=8,add=17,inv=(),bi=(),free=(),section='',sub=()):
        """Поля выводов и номера. Свободные от автоматической маркировки выводы соединяет код листа."""
        ref=self.d.label(k)+section
        assert w>2*add
        with self.sh.group('ugo'):
            self.sh.rect(x,top-h,w,h,LW)
            self.sh.box(x,top-h,x+w,top,ref)
            for i in [x+add,x+w-add]:self.line((i,top),(i,top-h))
            self.text(x+w/2,top-6,func,E.S50 if E.tw(func,E.S50)<w-2*add-1 else b)
            for i,t in enumerate(sub):self.text(x+w/2,top-16-i*6,t,s)
            self.text(x+w/2,top+5.25,(ref+' '+part).strip(),b)
            for side,ports in [(-1,left),(1,right)]:
                for i,item in enumerate(ports):
                    if isinstance(item,tuple):p,off=item
                    else:p,off=item,7+i*pitch
                    z=x if side<0 else x+w
                    self.text(z-side*add/2,top-off,names[str(p)],s)
        arr={}
        for side,ports in [(-1,left),(1,right)]:
            for i,item in enumerate(ports):
                if isinstance(item,tuple):p,off=item
                else:p,off=item,7+i*pitch
                p=str(p)
                z=x if side<0 else x+w
                y=top-off
                assert top-h+3<y<top-2,(ref,p,y)
                key=names[p]
                assert E.tw(key,s)<=add-1.0,(p,key,E.tw(key,s),add)
                pin=z+side*9
                self.text(z+side*5,y+(3.75 if p in bi else 2.95),p,s)
                inv_here=p in inv
                if inv_here:self.sh.circle((z+side*1.1,y),1.1,LW)
                self.line((z+side*(2.2 if inv_here else 0),y),(pin,y))
                if p in bi:
                    for m in (-1,1):
                        z1=z+side*4.5+2.4*m
                        self.line((z1-1.35*m,y+1),(z1,y))
                        self.line((z1-1.35*m,y-1),(z1,y))
                if p not in free:self.contact(k,p,pin,y,side)
                arr[p]=(pin,y)
        return arr
    def connector(self,k,x,top,names,side=1,pitch=8,w=38,free=False,name='',rows=None):
        key=list(names)
        if rows is None:rows=[top-12-j*pitch for j in range(len(key))]
        yend=rows[-1]-pitch/2
        a=x+10
        with self.sh.group('ugo'):
            self.sh.box(x,yend,x+w,top,self.d.label(k))
            self.sh.rect(x,yend,w,top-yend,LW)
            self.line((a,yend),(a,top))
            self.line((x,top-8),(x+w,top-8))
            self.text(x+5,top-4,'Конт.',s)
            self.text((a+x+w)/2,top-4,'Цепь',s)
            self.text(x+w/2,top+5,(self.d.label(k)+' '+name).strip(),b)
            for i,(p,y) in enumerate(zip(key,rows)):
                self.text(x+5,y,p,s)
                self.text((a+x+w)/2,y,names[p],s)
                if i:
                    q=(y+rows[i-1])/2
                    self.line((x,q),(x+w,q),.25)
        end=x+w if side>0 else x
        out={}
        for p,y in zip(key,rows):
            self.line((end,y),(end+side*5,y))
            pt=end+side*5,y
            if not free:self.contact(k,p,*pt,side)
            out[p]=pt
        return out
    def part(self,k,x,y,auto=True,value=None,rev=False,offset=5.8):
        d=self.d
        value=d.val(k) if value is None else value
        kind=T.refkey(k)[0]
        if kind=='R':U.resistor(self.sh,(x-10,y))
        elif kind=='TH':
            with self.sh.group('ugo'):
                self.sh.box(x-5,y-2,x+5,y+2,d.label(k))
                self.sh.rect(x-5,y-2,10,4,LW)
                self.line((x-10,y),(x-5,y));self.line((x+5,y),(x+10,y))
                self.line((x-6,y-3.5),(x-3.5,y-3.5))
                self.line((x-3.5,y-3.5),(x+3.5,y+3.5))
            self.text(x-7,y-6,'−t°',s)
            offset=7
        elif kind=='C':U.capacitor(self.sh,(x-10,y),lead=9.25)
        elif kind in ('L','FB'):U.inductor(self.sh,(x-10,y),core=kind=='FB')
        elif kind=='F':U.fuse(self.sh,(x-10,y))
        elif kind in ('D','HL'):
            # Первый контакт — катод, второй — анод.
            shape='led' if kind=='HL' else ('schottky' if self.d.board=='main' and k=='D1' else 'zener')
            U.diode(self.sh,(x-10,y),lead=(20-5*math.sqrt(3)/2)/2,kind=shape)
            rev=True
            if kind=='HL':offset=9.5
        else:raise KeyError(k)
        if kind in ('C','L','FB','TH','HL') and value:
            self.text(x,y+max(offset,7.3),d.label(k)+' '+value,s)
        else:
            self.text(x,y+offset,d.label(k),b)
            if value:self.text(x,y-5.0,value,s)
        pts={}
        for side,p in ((-1,2 if rev else 1),(1,1 if rev else 2)):
            xx=x+side*10
            if auto:self.contact(k,p,xx,y,side)
            pts[p]=(xx,y)
        return pts
    def bank(self,x,y,ids,step=17.5):
        for i,k in enumerate(ids):self.part(k,x,y-step*i)
    def mos(self,k,x,y,ch):
        pts=U.mosfet(self.sh,(x,y),ch=ch)
        self.text(x+9,y+3,self.d.label(k),b,'left')
        self.text(x+9,y-2,self.d.bom[k][0],s,'left')
        for p,idx in [('G',1),('S',2),('D',3)]:
            xx,yy=pts[p]
            if p=='G':
                self.line((xx,yy),(xx-5,yy))
                self.text(xx-1,yy+3,str(idx),s)
                self.contact(k,idx,xx-5,yy,-1)
            else:
                end=yy+ (4 if p=='D' else -4)
                self.line((xx,yy),(xx,end))
                self.text(xx-2.25,yy,str(idx),s)
                self.contact(k,idx,xx,end,1)
    def table(self,x,y,widths,rows,pitch=9,heading=True):
        with self.sh.group("table"):
            w=sum(widths);ht=pitch*len(rows)
            self.sh.rect(x,y-ht,w,ht,LW)
            self.sh.box(x,y-ht,x+w,y,'таблица')
            for i in range(1,len(rows)):
                self.line((x,y-pitch*i),(x+w,y-pitch*i),LW if heading and i==1 else .25)
            xx=x
            for j,z in enumerate(widths):
                if j:self.line((xx,y),(xx,y-ht),.25)
                for i,row in enumerate(rows):
                    st=row[j]
                    sz=b if E.tw(st,b)<z-3 else s
                    assert E.tw(st,sz)<z-1.5,(st,z)
                    self.text(xx+z/2,y-(i+.5)*pitch,st,sz)
                xx+=z
