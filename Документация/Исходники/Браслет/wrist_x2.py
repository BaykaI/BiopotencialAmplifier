from pathlib import Path
import math,re
from shapely import Point,box,LineString,Polygon,union_all,STRtree
from shapely.affinity import translate
from collections import Counter,defaultdict



def geometry(path):
    path=Path(path)
    text=path.read_text('utf-8')
    assert '%FSLAX46Y46*%' in text and '%MOMM*%' in text
    items=[]
    pad,net,fn,region,xy=None,'','?',None,None
    ap={}
    for l in text.splitlines():
        if l.startswith('%LPC'):
            assert path.suffix in ('.gto','.gbo')
            break # silk line widths only
        if l.startswith('%TA.AperFunction,'):fn=l[17:-2].split(',')[0]
        if l.startswith('%TD*'): pad,net,fn=None,'','?'
        if l.startswith('%TD.AperFunction'): fn='?'
        if l.startswith('%TO.P,'):pad=tuple(l[6:-2].split(','))
        if l.startswith('%TO.N,'):net=l[6:-2]
        if l.startswith('%ADD'):
            num,kind,par=re.fullmatch(r'%ADD(\d+)([a-zA-Z]+),(.+)\*%',l).groups()
            args=list(map(float,par.split("X")))
            if kind=='C': p=Point(0,0).buffer(args[0]/2,24)
            elif kind=='R': x,y=args;p=box(-x/2,-y/2,x/2,y/2)
            else:
                assert kind=='RoundRect' and args[-1]==0
                p=Polygon(list(zip(args[1:9:2],args[2:9:2]))).buffer(args[0],24)
            ap[num]=(fn,p,args[0])
        if l.startswith('D'): code=l[1:-1]
        if l=='G36*':region=[]
        if l=='G37*':
            p=Polygon(region).buffer(0)
            items.append(dict(geom=p,kind='Region',net=net,pad=None,fn='Region',w=None,line=None,dark=True))
            region=None
        if not l.startswith('X'):continue
        x,y,d=re.fullmatch(r'X(-?\d+)Y(-?\d+)(?:I-?\d+J-?\d+)?D0(\d)\*',l).groups()
        pt=(int(x)/1e6,int(y)/1e6)
        if region is not None:
            assert d=='1' or not region
            region.append(pt)
        elif d!='2':
            func,sh,width=ap[code]
            flash=d=='3'
            p=translate(sh,*pt) if flash else LineString([xy,pt]).buffer(width/2,16)
            if not p.is_empty:
                items.append(dict(geom=p,kind='Flash' if flash else 'Line',net=net,pad=pad,fn=func,w=None if flash else width,line=None if flash else (xy,pt),dark=True,center=pt))
        xy=pt
    if path.suffix in ('.gtl','.gbl','.g1','.g2','.g3','.g4'):
        assert sum(i['kind']=='Flash' for i in items)==text.count('D03*')
        assert sum(i['kind']=='Region' for i in items)==text.count('G36*')
        if not all(i['net'] for i in items):
            print(path,Counter((i['fn'],i['pad']) for i in items if not i['net']).most_common(10))
    return items

def drill(files):
    holes=[]
    for f,plated in files:
        sizes={}
        for l in Path(f).read_text().splitlines():
            if l.startswith('T'):
                if 'C' in l:
                    k,v=l.split('C')
                    sizes[k]=float(v)
                else: size=sizes[l]
            if l.startswith('X'):
                x,y=map(float,l[1:].split('Y'))
                holes.append(dict(x=x,y=y,d=size,plated=plated,slot=None))
    return holes
