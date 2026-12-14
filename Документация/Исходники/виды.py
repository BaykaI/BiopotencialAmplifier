"""Вид К и изометрия трёх печатных узлов. Запуск python виды.py <каталог_для_листов>.

STEP и GLB из папок 3D сводятся с платой, спецификацией и Д33. Геометрия
проекций — векторная, с удалением невидимых линий в Open CASCADE. Нужны
Python 3.12, cadquery-ocp-novtk 8.0.1.1.0, matplotlib, numpy, pymupdf,
установленный gost-drafting и ESKD_FONT с чертёжным шрифтом типа Б.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import os
import re
import struct
import sys
import zipfile

import matplotlib
matplotlib.use('Agg')
import numpy as np
import pymupdf
from matplotlib.path import Path as VectorPath
from matplotlib.patches import PathPatch
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_PolyAlgo, HLRBRep_PolyHLRToShape
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

HERE = Path(__file__).resolve().parent
DOC = HERE.parent
ROOT = DOC.parent
SCRIPTS = Path(os.getenv("CODEX_HOME",Path.home()/".codex"))/"skills/gost-drafting/scripts"
sys.path.insert(0,str(SCRIPTS))
os.environ.setdefault("ESKD_FONT","C:/Windows/Fonts/GOST_BU.ttf")
import eskd as E
import normcheck as N

# Наименование каталога, СБ, формат и номер листа, габарит XY, сборка,
# число переходных, позиций, габарит по Z в STEP, привязки и масштабы.
PROJECTS = {
    'main': ('Браслет', 'МГТУ.468731.373СБ','A1',2,54.,38.,198,257,36,3.705,
             (37,44,10), (593,545,4)),
    'charger': ('Зарядка', 'МГТУ.436431.375СБ','A2',2,36.,26.,47,50,31,5.46,
                (43,35,10), (421,379,4)),
    'debug': ('Отладочная', 'МГТУ.468731.362СБ','A1',3,157.3,110.11,356,703,48,12.2,
              (42,44,2.5), (485,541,2))
}

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def one(paths):
    (path,)=paths
    return path

def vec(block,attr):
    return list(map(float,re.search(r'\('+attr+r' ([^)]*)\)',block)[1].split()))

def contour(px,py,w,h,r):
    """Плоский контур площадки со скруглениями в координатах модели."""
    if r<=0:
        return np.array([[px+u*w/2,py+v*h/2]for u,v in ((1,1),(-1,1),(-1,-1),(1,-1))])
    pts=[]
    for n,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for a in np.linspace(n*math.pi/2,(n+1)*math.pi/2,13):
            p=(px+u*(w/2-r)+r*math.cos(a),py+v*(h/2-r)+r*math.sin(a))
            if not pts or math.dist(p,pts[-1])>1e-6:
                pts.append(p)
    if math.dist(pts[0],pts[-1])<1e-6:
        pts.pop()
    return np.asarray(pts)

def parse_board(path,refs):
    pcb=path.read_text(encoding="utf-8")
    assert vec(pcb,"thickness")==[1.5]
    drills={}
    layout={}
    upper=[]
    bottom=[]
    for v in re.findall(r'(?ms)^\t\(via\b.*?^\t\)$',pcb):
        x,y=vec(v,"at")
        assert vec(v,"drill")==[.3]
        assert (x,y) not in drills
        drills[x,y]=(.3,.3,'via')
    for f in re.findall(r'(?ms)^\t\(footprint .*?^\t\)$',pcb):
        ref=re.search(r'\(property "Reference" "([^"]+)"',f)[1]
        assert '(layer "F.Cu")' in f.split('(property')[0]
        x,y,a=(vec(f,"at")+[0])[:3]
        assert a%90==0 and ref not in layout
        layout[ref]=(x,y,a)
        cs,sn=round(math.cos(math.radians(a))),round(math.sin(math.radians(a)))
        for p in re.findall(r'(?ms)^\t\t\(pad .*?^\t\t\)$',f):
            n,kind,shape=re.search(r'\(pad "([^"]*)" (\w+) (\w+)',p).groups()
            u,v,aa=(vec(p,"at")+[0])[:3]
            px,py=x+u*cs+v*sn,y-u*sn+v*cs
            w,h=vec(p,"size")
            if aa%180: w,h=h,w
            if '(drill ' in p:
                drill=vec(p.replace('(drill oval ','(drill '),"drill")
                dw,dh=drill[0],drill[-1]
                if aa%180: dw,dh=dh,dw
                assert (px,py) not in drills
                drills[px,py]=(dw,dh,ref)
                if kind=='np_thru_hole': continue
                target=bottom
            elif ref not in refs and ref.startswith(('J','TP','FID')):
                target=upper
            else:
                continue
            assert shape in ('roundrect','rect','oval','circle')
            r=vec(p,"roundrect_rratio")[0] if shape=='roundrect' else 0 if shape=='rect' else .5
            # В CAD приложении STEP положительная ось Y направлена вверх.
            target.append(contour(px,-py,w,h,r*min(w,h)))
    return layout,drills,upper,bottom

def drill_files(archive,drills):
    data=[]
    for file in archive.namelist():
        if not file.endswith('.drl'): continue
        tools={}
        for line in archive.read(file).decode('utf-8').splitlines():
            if match:=re.fullmatch(r'(T\d+)C([\d.]+)',line):
                tools[match[1]]=float(match[2])
            elif line in tools:
                tool=tools[line]
            elif line.startswith(('X','Y')):
                m=re.fullmatch(r'X([-\d.]+)Y([-\d.]+)(?:G85X([-\d.]+)Y([-\d.]+))?',line)
                assert m,line
                x,y=float(m[1]),-float(m[2])
                u,v=(float(m[3]),-float(m[4])) if m[3] else (x,y)
                data.append(((x+u)/2,(y+v)/2,tool+abs(x-u),tool+abs(y-v)))
    assert len(data)==len(drills)
    remaining=drills.copy()
    delta=0
    for x,y,w,h in data:
        pt=min(remaining,key=lambda p:math.dist((x,y),p))
        delta=max(delta,math.dist((x,y),pt))
        a,b,ref=remaining.pop(pt)
        assert delta<.00072 and abs(w-a)<1e-6 and abs(h-b)<1e-6,(x,y,pt,w,h,a,b)
    return delta

def check_models(step,glb,layout,refs):
    """Сверка таблиц связей STEP и корневых экземпляров GLB с KiCad."""
    data=glb.read_bytes()
    assert data[:4]==b'glTF'
    tree=json.loads(data[20:20+struct.unpack_from('<I',data,12)[0]])
    nodes=tree['nodes']
    instances={nodes[i]['name']:nodes[i] for i in nodes[0]['children']}
    assert refs=={r for r in instances if not r.startswith('=>')}
    # Верхняя плоскость площадок в GLB. В STEP нет слоя с контактными площадками.
    pads=one(m for m in tree['meshes'] if m['name'].endswith('_pad'))
    upper_z=1000*max(tree['accessors'][o['attributes']['POSITION']]['max'][1] for o in pads['primitives'])
    source=''.join(step.read_text(encoding='utf-8').splitlines())
    records=dict(re.findall(r'#(\d+) = (.*?);',source))
    def ids(n):
        return re.findall(r'#(\d+)',records[n])
    def point(n):
        return tuple(float(x)for x in re.search(r',\(([^()]+)\)\)',records[n])[1].split(','))
    step_at={}
    for m in re.finditer(r'CONTEXT_DEPENDENT_SHAPE_REPRESENTATION\(#(\d+),#(\d+)\)',source):
        occ=records[ids(m[2])[-1]]
        ref=re.search(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('\d+','([^']*)'",occ)[1]
        if ref not in refs:continue
        rel=re.search(r'REPRESENTATION_RELATIONSHIP_WITH_TRANSFORMATION\(#(\d+)\)',records[m[1]])[1]
        origin,zdir,xdir=ids(ids(rel)[-1])
        x,y,z=point(origin)
        ax,ay,az=point(xdir)
        assert ref not in step_at and point(zdir)==(0,0,1)
        step_at[ref]=(x,-y,z,math.degrees(math.atan2(ay,ax)))
    assert set(step_at)==refs,(refs-set(step_at))
    for ref in refs:
        node=instances[ref]
        x,y,a=layout[ref]
        xg,zg,yg=(val*1000 for val in node['translation'])
        q=node.get('rotation',(0,0,0,1))
        ag=math.degrees(math.atan2(q[1],q[3]))*2
        xs,ys,zs,at=step_at[ref]
        assert math.dist((xg,yg,zg),(xs,ys,zs))<1e-5 and math.dist((x,y),(xs,ys))<1e-5,ref
        assert max(abs((b-a+180)%360-180) for b in [ag,at])<1e-5,ref
    return upper_z

def edges(shape):
    result=[]
    if not shape.IsNull():
        it=TopExp_Explorer(shape, TopAbs_EDGE)
        edge=TopoDS.Edge if hasattr(TopoDS,'Edge') else TopoDS.Edge_s
        while it.More():
            e=BRepAdaptor_Curve(edge(it.Current()))
            a,b=e.Value(e.FirstParameter()),e.Value(e.LastParameter())
            result.append((a.X(),a.Y(),b.X(),b.Y()))
            it.Next()
    return np.asarray(result).reshape(-1,4)

def projection(step,upper,z,w,h,height):
    reader=STEPControl_Reader()
    reader.ReadFile(str(step))
    reader.TransferRoots()
    assembly=reader.OneShape()
    bb=Bnd_Box()
    BRepBndLib.AddOptimal_s(assembly,bb,False,False)
    u=bb.CornerMin().Coord()
    v=bb.CornerMax().Coord()
    assert math.dist((u[0],u[1],v[0],v[1]),(0,-h,w,0))<1e-4 and abs(v[2]-u[2]-height)<1e-4
    mesh=BRepMesh_IncrementalMesh(assembly,.02,False,.14,False)
    assert mesh.IsDone()
    # Дополняем геометрию STEP плоскими контактными площадками проводов,
    # контроля и реперов из PCB. К ним применяется то же скрытие рёбер.
    patches=[]
    for pad in upper:
        wire=BRepBuilderAPI_MakePolygon()
        for x,y in pad:
            wire.Add(gp_Pnt(x,y,z))
        wire.Close()
        face=BRepBuilderAPI_MakeFace(wire.Wire(),True).Face()
        BRepMesh_IncrementalMesh(face,.02,False,.14,False)
        patches.append(face)
    def run(view,right,extras):
        algo=HLRBRep_PolyAlgo()
        algo.Load(assembly)
        for obj in extras:algo.Load(obj)
        proj=gp_Ax2(gp_Pnt(0,0,0),gp_Dir(*view),gp_Dir(*right))
        algo.Projector(HLRAlgo_Projector(proj))
        algo.Update()
        result=HLRBRep_PolyHLRToShape()
        result.Update(algo)
        return np.vstack([edges(result.VCompound()),edges(result.OutLineVCompound())]).reshape(-1,2,2)
    # Приведённые коэффициенты по X, Y, Z у прямоугольной изометрии равны единице.
    iso=run((1,-1,1),(1,1,0),patches)*math.sqrt(1.5)
    rev=run((0,0,-1),(-1,0,0),[])
    return iso,rev

def strokes(sh,points,lw):
    if not len(points):return
    xy=np.asarray(points).reshape(-1,2)
    assert np.isfinite(xy).all()
    assert np.all(xy.min(axis=0)>[20,5]) and np.all(xy.max(axis=0)<[sh.W-5,sh.H-5])
    # Все линии хранятся в векторной форме с толщиной в миллиметрах, включая
    # штрихи маркировки. Упрощение пути Matplotlib здесь недопустимо.
    path=VectorPath(xy,np.tile(np.array([1,2],dtype=np.uint8),len(xy)//2))
    path.should_simplify=False
    sh.ax.add_patch(PathPatch(path,fill=False,edgecolor='k',linewidth=lw*72/25.4,capstyle='round'))

def pairs(points):
    return np.stack((points,np.roll(points,1,axis=0)),axis=1)

def back_view(sh,rev,drills,silk,bottom,rc,w,h,debug):
    x,y,k=rc
    origin=np.array([x+w*k,y])
    mirrored=np.array([-1,1])*k
    assert np.allclose(rev.reshape(-1,2).min(axis=0),[-w,-h],atol=.0002)
    assert np.allclose(rev.reshape(-1,2).max(axis=0),[0,0],atol=.0002)
    with sh.group('view'):
        sh.box(x,y-h*k,x+w*k,y,'Вид К')
        # Оборот с реальными концами выводов. В STEP нет контура вскрытия
        # площадок и слоя надписей, они восстанавливаются отдельно по ECAD.
        a=rev*k+origin
        centre=rev.mean(axis=1)
        edge=(centre[:,0]<-w+.0001)|(centre[:,0]>-.0001)|(centre[:,1]<-h+.0001)|(centre[:,1]>-.0001)
        edge|=((np.abs(centre[:,0]+w/2)>w/2-1.6)&(np.abs(centre[:,1]+h/2)>h/2-1.6))
        strokes(sh,a[edge],.5)
        strokes(sh,a[~edge],.18 if debug else .25)
        if bottom:
            strokes(sh,np.concatenate([pairs(pad*mirrored+origin) for pad in bottom]),.25)
        # У R8 маскированные переходы опущены, показаны только реальные
        # монтажные и крепёжные отверстия, включая свободный ряд J6.
        if debug:
            for (px,py),(dw,dh,ref)in drills.items():
                if ref.startswith('MH'):
                    ctr=np.array([px,-py])*mirrored+origin
                    strokes(sh,ctr+np.array([[[-5,0],[5,0]],[[0,-5],[0,5]]]),.2)
        lines=[]
        assert '%FSLAX46Y46*%' in silk
        for line in silk.splitlines():
            if line.startswith(('X','Y')):
                m=re.fullmatch(r'X(-?\d+)Y(-?\d+)D0([12])\*',line)
                assert m,line
                at=np.array([int(m[1]),int(m[2])])*1e-6*mirrored+origin
                if m[3]=='1': lines.append((prev,at))
                prev=at
        strokes(sh,lines,.50)
        # Надпись на маске имеет приоритет. Не смещаем ни один контур и
        # не меняем маркировку. Условные переходы под надписями опускаем.
        vias=[]
        if not debug:
            ink=np.asarray(lines)
            lo,hi=ink.min(axis=1),ink.max(axis=1)
            for (px,py),(dw,dh,ref) in drills.items():
                if ref!='via':continue
                ctr=np.array([px,-py])*mirrored+origin
                margin=k*dw/2+1.6
                if ((ctr>=lo-margin)&(ctr<=hi+margin)).all(axis=1).any():
                    continue
                vias.append(pairs(contour(px,-py,dw,dh,dw/2)*mirrored+origin))
            if vias:
                strokes(sh,np.concatenate(vias),.2)
    sh.text(x+w*k/2,y+17,'К (1) ('+E.scale_str(k)+')',size=2)
    return len(lines),len(vias)

def bounds_check(iso,rect,gap):
    """Проверка отсутствия пересечений изометрии и чужого вида или надписи."""
    x0,y0,x1,y1=rect
    box=np.array([x0-gap,y0-gap,x1+gap,y1+gap])
    low=iso.min(axis=1)
    high=iso.max(axis=1)
    overlap=((high>=box[:2])&(low<=box[2:])).all(axis=1)
    for a,b in iso[overlap]:
        start,end=0,1
        for u,v,lo,hi in zip(a,b,box[:2],box[2:]):
            if abs(u-v)<1e-10:continue
            u0,u1=sorted(((lo-u)/(v-u),(hi-u)/(v-u)))
            start=max(start,u0)
            end=min(end,u1)
        assert end<start, (a,b,rect)

def sheet_text(sh,code,iso):
    notes={
       'main': ['На обратной стороне платы элементы не устанавливаются.',
                'На виде К переходные отверстия под маркировкой не показаны.',
                'На изометрии экран модуля U9 и корпуса L1, U8, Y1 показаны упрощённо.'],
       'charger': ['На виде К показаны выводы J2, J3, TH1 и опоры J1.',
                   'Переходные отверстия под маркировкой не показаны.',
                   'Провода показаны укороченными, без головки TH1 и вилки.'],
       'debug': ['На виде К переходные отверстия под маской не показаны.',
                 'Показано исполнение на 32 канала с межрядным расстоянием',
                 '25,40 мм для J5, J6. Внутренний ряд J6 свободен.']
    }[code]
    x,y={'main':(54,89),'charger':(40,61),'debug':(52,83)}[code]
    size=3.5 if code=='charger' else 5
    for i,line in enumerate(notes):
        sh.text(x,y-i*size*1.9,line,ha='left',size=size/3.5)
    sh.fig.canvas.draw()
    for artist in sh.texts:
        box=artist.get_window_extent().transformed(sh.ax.transData.inverted())
        bounds_check(iso,box.extents,3)

def generate(code,out):
    nm,label,fmt,page,w,h,n,vias,numpos,height,xyz,revxyz=PROJECTS[code]
    debug=code=='debug'
    src=DOC/nm
    step=src/'3D'/('МГТУ.468731.362_R8.step' if debug else 'assembly.step')
    glb=src/'3D'/('ADS1299_R8.glb' if debug else 'assembly.glb')
    pcb=one((ROOT/'PCB'/nm).glob('*.kicad_pcb'))
    archive=one((ROOT/'К изготовлению'/nm).glob('*Д33.zip'))
    spec=src/'spec_positions.csv'
    rows=list(csv.DictReader(spec.read_text(encoding="utf-8-sig").splitlines(),delimiter=';'))
    refs={row['ref']for row in rows if row['ref']}
    assert len(refs)==n and len(rows)==n+1
    assert {int(r['position'])for r in rows}==set(range(1,numpos+1))
    assert archive.name==rows[0]['part']+'Д33.zip'
    layout,drills,upper,bottom=parse_board(pcb,refs)
    assert sum(1 for dw,dh,ref in drills.values()if ref=='via')==vias
    z=check_models(step,glb,layout,refs)
    with zipfile.ZipFile(archive) as az:
        assert az.testzip() is None
        delta=drill_files(az,drills)
        silk=az.read(one(f for f in az.namelist()if f.endswith('.gbo'))).decode()
        mask=az.read(one(f for f in az.namelist()if f.endswith('.gbs'))).decode()
    flashes=re.findall(r'X(-?\d+)Y(-?\d+)D03\*',mask)
    targets=[(px,-py)for (px,py),(_,_,ref) in drills.items()if ref!='via']
    assert len(flashes)==len(targets)
    for xx,yy in flashes:
        ctr=(int(xx)*1e-6,int(yy)*1e-6)
        close=min(targets,key=lambda t:math.dist(t,ctr))
        assert math.dist(ctr,close)<.00001
        targets.remove(close)

    iso,rev=projection(step,upper,z,w,h,height)
    ix,iy,ik=xyz
    rx,ry,rk=revxyz
    iso=(iso-iso.reshape(-1,2).min(axis=0))*ik+[ix,iy]
    apex=iso.reshape(-1,2)[np.argmax(iso.reshape(-1,2)[:,1])]
    bounds_check(iso,(rx,ry-h*rk,rx+w*rk,ry),6)
    assert not N.check_code(label)
    rev_tag='R8' if debug else 'R3'
    sh=E.Sheet(fmt,code=label,scale='',form='2a',sheet=str(page),
               sheets='4' if debug else '3',ver=rev_tag,doc='drawing')
    assert E.FONT_FILE and E.scale_str(ik)
    with sh.group('view'):
        # Единая диагональная проекция включает свободные углы. Контроль
        # пересечений учитывает фактические отрезки, а не общий прямоугольник.
        strokes(sh,iso,.25 if debug else .45)
    sh.text(apex[0],sh.H-40,'Изометрическая проекция ('+E.scale_str(ik)+')',size=2)
    nlines,shown=back_view(sh,rev,drills,silk,bottom,revxyz,w,h,debug)
    sheet_text(sh,code,iso)
    issues=list(map(str, sh.check()))
    lint=list(map(str,N.lint_sheet(sh)))
    pdf=out/(code+'.pdf')
    sh.save(pdf)
    with pymupdf.open(pdf)as d:
        assert len(d)==1 and not d[0].get_images()
        tx=d[0].get_text().replace(' ','')
        assert tx.count(label)==2 and rev_tag in tx and 'К(1)'in tx
        assert 'Изометрическаяпроекция' in tx
        d[0].get_pixmap(dpi=96,colorspace=pymupdf.csGRAY).save(out/(code+'.png'))
    result=dict(code=label,sheet=page,version=rev_tag,format=fmt,
                iso_scale=E.scale_str(ik),back_scale=E.scale_str(rk),
                isometric_axis_coefficients=[1,1,1],reverse_x=True,
                component_transforms_checked=n,positions_including_board=numpos,
                step_envelope_mm=[w,h,height],holes_checked=len(drills),
                max_drill_center_error_mm=round(delta,7),back_silkscreen_strokes=nlines,
                vias_shown=shown,vias_omitted=vias-shown,
                mounting_pads=len(bottom),top_contact_overlays=len(upper),
                visible_segments_iso=len(iso),visible_segments_reverse=len(rev),
                hashes={str(p.relative_to(ROOT).as_posix()):digest(p) for p in (step,glb,pcb,spec,archive)},
                check=issues,lint=lint)
    print(code, n, len(iso),issues,lint,flush=True)
    (out/(code+'_views.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--project',choices=list(PROJECTS))
    opt=parser.parse_args()
    opt.out.mkdir(exist_ok=True,parents=True)
    for code in ([opt.project] if opt.project else PROJECTS):
        generate(code,opt.out)
