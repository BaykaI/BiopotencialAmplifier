"""Малосигнальная линейная модель одного входа R6–R8. Только Python 3."""
import math, csv
from pathlib import Path
from itertools import product
def h(f,rp,rn,cp,cn,cd,common):
    s=2j*math.pi*f
    # Узловые напряжения относительно идеальной земли фильтра
    a=1/rp+s*(cp+cd)
    b=-s*cd
    d=1/rn+s*(cn+cd)
    ip,inn=(1/rp,1/rn) if common else (0.5/rp,-0.5/rn)
    return (ip*(d+b)-inn*(a+b))/(a*d-b*b)
def db(t):
    return 20*math.log10(abs(t))
def case(r1,r2,cp_pf,cd_nf):
    r=4990
    cp=cp_pf*1e-12
    cd=cd_nf*1e-9
    q=(r+r1,r+r2,cp,cp,cd)
    lo,hi=0.0,1e6
    for _ in range(60):
        f=(lo+hi)/2
        if abs(h(f,*q,False))>math.sqrt(0.5):lo=f
        else:hi=f
    # 10 мВ синфазного напряжения на входах модели, 50 Гц, действующее значение
    corners=[abs(h(50,r*u+r1,r*v+r2,cp*w,cp*z,cd*t,True))*1e4
        for u,v,w,z in product((.99,1.01),repeat=4)for t in (.95,1.05)]
    return [r1,r2,cp_pf,cd_nf,hi,abs(h(50,*q,True))*1e4,max(corners),
        *(db(h(f,*q,False)) for f in (40,150,450,850,1000,2000))]
def main():
    def fmt(x):return str(round(x,5)).replace('.',',')
    p=Path(__file__).with_name('input_filter.csv')
    with p.open('w',encoding='utf-8-sig',newline='')as f:
        out=csv.writer(f,delimiter=';')
        out.writerow(['Zp, Ом','Zn, Ом','C на землю, пФ','C между P/N, нФ','f при -3,01 дБ, Гц','Из 10 мВ на 50 Гц, мкВ СКЗ','Макс. по углам допусков, мкВ СКЗ']+[f'{i} Гц, дБ'for i in [40,150,450,850,1000,2000]])
        for zp,zn in [(0,0),(5000,10000),(10000,10000),(20000,50000),(50000,100000)]:
            for cp,cd in [(1000,0),(1000,10),(220,10),(100,10),(220,4.7),(220,2.2),(220,0)]:
                row=case(zp,zn,cp,cd);out.writerow(map(fmt,row))
                if zp in (0,5000,20000) and (cp,cd) in [(1000,0),(220,10),(220,4.7)]: print(*[fmt(x)for x in row[:10]])
    assert abs(case(0,0,220,10)[4]-1/(2*math.pi*4990*20.22e-9))<1e-4
    assert case(5000,5000,220,10)[5]<1e-8
if __name__=='__main__':main()
