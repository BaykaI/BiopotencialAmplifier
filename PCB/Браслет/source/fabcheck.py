"""Main PCB only, KiCad 10. Run from main with python source/fabcheck.py.
Requires Python 3.10+, Shapely 2.x and pcb-routing-split/scripts/review_gerbers.py.
No files on the source board are rewritten. The child process works on a snapshot.
The output contains no paste layers and is not an approval to fabricate.
"""
from pathlib import Path
import argparse, csv, hashlib, json, math, os, re, shutil, subprocess, sys
import tempfile, xml.etree.ElementTree as ET, zipfile
from collections import Counter, defaultdict
import shapely as sh
from shapely import Point, LineString, Polygon, box, STRtree
from shapely.affinity import translate

ROOT = Path(__file__).resolve().parents[1]
NAME = "Wrist_EMG16_R3"
CU = ("gtl","g1","g2","g3","g4","gbl")
LAYERS = "F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts"
EXT = CU + ("gts","gbs","gto","gbo","gm1")
TOL = 3e-6
def check(ok, *msg):
    if not ok:
        raise ValueError(" ".join(str(m) for m in msg))
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def write(p, data):
    Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
def csvrows(p, sep=","):
    with Path(p).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f, delimiter=sep))
def one(folder, ext):
    found=list(folder.glob("*."+ext))
    check(len(found)==1, "Ожидается один файл", ext, found)
    return found[0]
def check_inputs(snapshot, cli, result):
    pcb=NAME+".kicad_pcb"
    sch=NAME+".kicad_sch"
    def run(*args):
        subprocess.run([str(cli),*map(str,args)], cwd=snapshot,check=True)
    for refill in [False,True]:
        p=result/("DRC_refill.json" if refill else "DRC_saved.json")
        run("pcb","drc","--severity-all","--schematic-parity","--format","json","--output",p,
            *(["--refill-zones"] if refill else []),pcb)
        data=read(p)
        check(data["kicad_version"].startswith("10."),"Нужен KiCad 10")
        bad={k:len(data[k]) for k in ("violations","ignored_checks","unconnected_items","schematic_parity") if data[k]}
        check(not bad,p.name,bad,"Экспорт остановлен. Нужны чистая проверка и сохранённая заливка.")
    p=result/"ERC.json"
    run("sch","erc","--format","json","--output",p,sch)
    check(not any(z["violations"]for z in read(p)["sheets"]),"Найдены нарушения ERC")
    run("sch","export","netlist","--format","kicadxml","--output",result/"schematic.xml",sch)
    # Keep the schematic basename, excluding the build machine and temporary path.
    xml=result/"schematic.xml"
    xml.write_text(re.sub(r"<source>[^<]*</source>",f"<source>{sch}</source>",xml.read_text("utf8"),count=1),encoding="utf8")
def export(snapshot, cli, g, a):
    def run(*args):
        subprocess.run([str(cli),"pcb","export",*map(str,args),NAME+".kicad_pcb"],cwd=snapshot,check=True)
    run("gerbers","-l",LAYERS,"--subtract-soldermask","--precision","6","-o",str(g)+"/")
    run("drill","--format","excellon","--excellon-separate-th","--excellon-units","mm",
        "--excellon-zeros-format","decimal","-o",str(g)+"/")
    run("pos","--format","csv","--units","mm","--side","both","--exclude-dnp","-o",a/"positions.csv")
def layer(path):
    """KiCad 10 X2, metric 4.6. Reject unsupported geometry rather than estimate it."""
    data=path.read_text("utf8")
    check("%MOMM*%"in data and "%FSLAX46Y46*%"in data and "%TF.FileFunction,"in data,"X2",path)
    silk=path.suffix in (".gto",".gbo")
    net,fn,pad,region,prev,dark="", "?",None,None,None,True
    ap={}; out=[];mode=1
    for line in data.splitlines():
        if line.startswith("%LP"):
            dark=line.startswith("%LPD")
            check(silk or dark,"Clear polarity unsupported",path)
        elif line.startswith("%TA.AperFunction,"):fn=line[17:-2].split(",")[0]
        elif line.startswith("%TD*"):net,fn,pad="","?",None
        elif line.startswith("%TD.AperFunction"):fn="?"
        elif line.startswith("%TO.P,"):pad=tuple(line[6:-2].split(","))
        elif line.startswith("%TO.N,"):net=line[6:-2]
        elif line.startswith("%ADD"):
            j,typ,params=re.fullmatch(r"%ADD(\d+)(C|R|O|RoundRect),(.+)\*%",line).groups()
            v=list(map(float,params.split("X")))
            if typ=="RoundRect":
                check(len(v)==10 and v[-1]==0,"RoundRect",line)
                geom=Polygon(list(zip(v[1:9:2],v[2:9:2]))).buffer(v[0],32)
            elif typ=="C":geom=Point(0,0).buffer(v[0]/2,48)
            elif typ=="R":geom=box(-v[0]/2,-v[1]/2,v[0]/2,v[1]/2)
            else:
                r=min(v)/2
                geom=LineString([(-v[0]/2+r,-v[1]/2+r),(v[0]/2-r,v[1]/2-r)]).buffer(r,48)
            ap[j]=(fn,geom,v[0],typ)
        elif line in ("G01*","G02*","G03*"):mode=int(line[2])
        elif line.startswith("D"):cur=ap[line[1:-1]]
        elif line=="G36*":region=[]
        elif line=="G37*":
            geom=Polygon(region).buffer(0)
            out.append(dict(geom=geom,net=net,pad=None,fn="Region",kind="Region",line=None,w=None,dark=dark))
            region=None
        elif line.startswith("X"):
            m=re.fullmatch(r"X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])\*",line)
            check(m,path,line)
            x,y,i,j,d=m.groups()
            pt=(int(x)/1e6,int(y)/1e6)
            if region is not None:
                check(i is None and (d=="1" or not region),"Region contour",path,line)
                region.append(pt)
            elif d!="2":
                what,base,width,typ=cur
                seg=None
                if d=="3":geom=translate(base,*pt);kind="Flash"
                elif i is None:
                    check(typ=="C" and mode==1,"Linear stroke",line)
                    seg=(prev,pt);geom=LineString(seg).buffer(width/2,32);kind="Line"
                else:
                    check(silk and mode in (2,3) and typ=="C","Unexpected arc",path,line)
                    cx,cy=prev[0]+int(i)/1e6,prev[1]+int(j)/1e6
                    r=math.dist((cx,cy),prev)
                    start=math.atan2(prev[1]-cy,prev[0]-cx)
                    end=math.atan2(pt[1]-cy,pt[0]-cx)
                    sign=1 if mode==3 else -1
                    span=sign*((sign*(end-start))%(2*math.pi) or 2*math.pi)
                    angles=[start+span*k/128 for k in range(129)]
                    geom=LineString([(cx+r*math.cos(t),cy+r*math.sin(t))for t in angles]).buffer(width/2,32)
                    seg=(prev,pt);kind="Arc"
                out.append(dict(geom=geom,net=net,pad=pad,fn=what,kind=kind,line=seg,
                                w=width if seg else None,dark=dark,center=pt))
            prev=pt
    check(region is None and sum(o["kind"]=="Flash" for o in out)==data.count("D03*"),"Flash count",path)
    check(sum(o["kind"]=="Region" for o in out)==data.count("G36*"),"Region count",path)
    return out
def outline(path):
    raw=path.read_text("utf8")
    corners=set();edges=set()
    for x,y,i,j,d in re.findall(r"X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([12])\*",raw):
        pt=int(x)/1e6,int(y)/1e6
        if d=="1":
            if i:
                center=prev[0]+int(i)/1e6,prev[1]+int(j)/1e6
                check(abs(math.dist(center,prev)-1.5)<TOL and abs(math.dist(center,pt)-1.5)<TOL,"R1.5")
                check(abs(math.dist(pt,prev)-math.sqrt(4.5))<TOL,"Дуга не равна 90 градусам")
                corners.add(center)
            else:edges.add(frozenset((pt,prev)))
        prev=pt
    check(corners=={(1.5,-1.5),(1.5,-36.5),(52.5,-1.5),(52.5,-36.5)} and raw.count("G02*")==4,"Габариты скруглений")
    check(edges=={frozenset(v) for v in [((0,-1.5),(0,-36.5)),((54,-1.5),(54,-36.5)),
                 ((1.5,0),(52.5,0)),((1.5,-38),(52.5,-38))]} and raw.count("D01*")==8,"Контур 54 × 38 мм")
    return box(1.5,-36.5,52.5,-1.5).buffer(1.5,96)
def drills(g):
    hs=[]
    paths=list(g.glob("*.drl"))
    check(len(paths)==2 and sum("-PTH" in p.stem for p in paths)==1,"Excellon PTH/NPTH",paths)
    for p in paths:
        plated="-PTH" in p.stem
        s=p.read_text("utf8")
        check("METRIC"in s and "G90"in s and "G85"not in s and "1,6,"in s,"Excellon",p)
        tools={}
        for l in s.splitlines():
            if l.startswith("T"):
                if "C"in l:
                    k,v=l.split("C");tools[k]=float(v)
                else:dia=tools[l]
            if l.startswith("X"):
                x,y=map(float,l[1:].split("Y"))
                check(plated and dia>=.30,"Требуется сквозное металлизированное отверстие",l)
                hs.append(dict(x=x,y=y,d=dia,plated=True,slot=None))
    return hs
def match(snap,g,a,v,L):
    data=read(snap/"source/circuit.json")
    nc=read(snap/"source/nc.json")
    expected={(r,p):n or nc[r][p] for r,b in data.items()for p,n in b["pins"].items()}
    xml=ET.parse(v/"schematic.xml")
    sch={(t.attrib["ref"],t.attrib["pin"]):net.attrib["name"]
        for net in xml.findall(".//nets/net") for t in net.findall("node")}
    check(expected==sch,"XML схемы отличается от circuit.json или nc.json")
    footprints={z.attrib["ref"]:(z.findtext("value"),z.findtext("footprint"))for z in xml.findall(".//components/comp")}
    check(footprints=={r:(b["value"],b["footprint"])for r,b in data.items()},"Номиналы и корпуса")
    pads=[p for p in L["gtl"] if p["pad"] and p["pad"][1]]
    got={z["pad"][:2]:z["net"]for z in pads}
    check(len(got)==len(pads)==len(expected) and got==expected,
          "X2 отличается от схемы",list(set(got.items())^set(expected.items()))[:6])
    check(not any(i["pad"]and i["pad"][1]for e in CU[1:]for i in L[e]),"Неожиданные нижние/сквозные выводы")
    fid=[p for p in L["gtl"] if p["fn"]=="FiducialPad"]
    check(len(fid)==3,"Реперы")
    pinmap={(i["Ref"],i["Pin"]):(float(i["X_mm"]),-float(i["Y_mm"])) for i in csvrows(snap/"pins.csv",";")}
    check(set(pinmap)==set(got),"Контакты pins.csv и X2")
    for p in pads:
        check(math.dist(pinmap[p["pad"][:2]],p["center"])<TOL,"Положение площадки",p["pad"])
    bom=csvrows(snap/"BOM.csv",";")
    refs={ref:(q["Номинал"],q["Артикул или требование"],q["Корпус"])for q in bom for ref in q["Позиции"].split(", ")}
    check(refs=={ref:(c["value"],c["mpn"],c["footprint"])for ref,c in data.items()if c["mpn"]},"BOM")
    cpl=csvrows(a/"positions.csv")
    mounted=[q for q in cpl if q["Ref"] in refs]
    check(len(refs)==len(mounted) and set(refs)=={q["Ref"]for q in mounted},"Позиции монтажа")
    for q in cpl:
        p=data[q["Ref"]]
        check(q["Side"]=="top" and q["Val"]==p["value"] and q["Package"]==p["footprint"].split(":")[-1],
              "Позиция установки",q)
        check(abs(float(q["PosX"])-p["x"])<TOL and abs(float(q["PosY"])+p["y"])<TOL
              and abs(math.remainder(float(q["Rot"])-p["angle"],360))<TOL,"Координаты монтажа",q)
    with (a/"mount_only.csv").open("w",encoding="utf-8",newline="")as f:
        writer=csv.DictWriter(f,fieldnames=list(mounted[0]));writer.writeheader();writer.writerows(mounted)
    shutil.copyfile(snap/"BOM.csv",a/"BOM.csv")
    return dict(parts=len(data),mount=len(mounted),contacts=len(got),assigned=len(set(got.values())),
                named_nets=len({n for n in got.values()if not n.startswith("unconnected-")}),fiducials=len(fid))
def board_check(L,H,board,require_connected=True):
    # Independent conductive graph. Connect coincidences within each copper layer
    # and join the same through via across all six layers. Do not equate pad numbers.
    parent=[];pads=defaultdict(list);names={};viaids=defaultdict(list)
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    def join(i,j):
        i,j=root(i),root(j)
        if i!=j:parent[max(i,j)]=min(i,j)
    hs={(h["x"],h["y"]):h["d"] for h in H}
    check(len(hs)==len(H),"Совпадающие координаты отверстий")
    offsets=[]
    keep=box(49,-38,54,0)
    proj=board.buffer(-.4+TOL)
    mmins={};minedges={};minholes={};wmins={};maskmins={}
    masktree={}
    for side in ("gts","gbs"):
        ma=[p["geom"]for p in L[side]]
        tree=STRtree(ma);masktree[side]=tree
        gap=min((p.distance(ma[j])for i,p in enumerate(ma) for j in tree.query(p,predicate="dwithin",distance=1)
                 if i<j),default=None)
        if gap is not None:check(gap>=.1-TOL,"Перемычка маски",side,gap)
        maskmins[side]=gap
    for side in CU:
        items=L[side]
        raw=[p["geom"]for p in items]
        via={}
        for p in items:
            if p["fn"]!="ViaPad":continue
            # Metric Excellon output is rounded to 0.001 mm per axis.
            q=p["center"]
            c=[pt for pt in hs if max(abs(x-y)for x,y in zip(q,pt))<=.0005001]
            check(len(c)==1 and c[0]not in via,"Неоднозначное сверление",q,c)
            via[c[0]]=p; offsets.append(math.dist(q,c[0]))
        check(set(via)==set(hs),"Отверстия и центр площадок переходов",side,len(via),len(hs))
        for pt,p in via.items():
            check(min(p["geom"].bounds[2]-p["geom"].bounds[0],p["geom"].bounds[3]-p["geom"].bounds[1])>=hs[pt]+.30-TOL,
                  "Поясок перехода",pt)
        geoms=[];nets=[];me=math.inf;mw=math.inf
        mtree=masktree.get("gts" if side=="gtl"else "gbs"if side=="gbl"else "")
        for i,p in enumerate(items):
            geo=raw[i];net=p["net"]
            if p["fn"]=="FiducialPad":net="@"+p["pad"][0]
            check(net,"Атрибут X2 не задаёт цепь",side,p["fn"],p.get("center"))
            check(proj.covers(geo),"Медь ближе 0,4 мм к краю",side,net,geo.bounds)
            check(geo.intersection(keep).area<1e-8,"Медь под антенной U9",side,net,geo.bounds)
            me=min(me,geo.distance(board.boundary))
            if p["line"]:
                mw=min(mw,p["w"])
                check(p["w"]>=.15-TOL,"Ширина дорожки",side,net)
            if p["pad"] and mtree is not None:
                check(any(mtree.geometries[j].buffer(TOL).covers(geo)for j in mtree.query(geo)),"Окно маски",side,p["pad"])
            geoms.append(geo);nets.append(net)
        mmed=math.inf;mdr=math.inf
        tree=STRtree(geoms)
        for pt,d in hs.items():
            center=Point(pt);n=via[pt]["net"]
            for j in tree.query(center,predicate="dwithin",distance=d/2+.6):
                if nets[j]!=n:
                    gap=center.distance(geoms[j])-d/2;mdr=min(mdr,gap)
                    check(gap>=.25-TOL,"Сверление до чужой меди",side,n,nets[j],pt,gap)
                elif items[j]["pad"]:
                    check(center.distance(geoms[j])>=d/2-TOL,"Сверление в площадке",side,pt,items[j]["pad"])
            if mtree is not None:
                check(not any(center.distance(mtree.geometries[j])<d/2-TOL for j in mtree.query(center.buffer(d/2))),
                      "Открытое сверление в маске",side,pt)
        # Through-hole bores remove copper. Split the real resulting conductive pieces.
        bore=[Point(pt).buffer(d/2,48)for pt,d in hs.items()]
        bt=STRtree(bore)
        layer_geoms=[];layer_nets=[];base=len(parent)
        for i,p in enumerate(items):
            g=geoms[i];net=nets[i]
            holes=bt.query(g,predicate="intersects")
            if len(holes):g=g.difference(sh.union_all([bore[j]for j in holes]))
            pieces=[a for a in sh.get_parts(g) if a.area>1e-11]
            if p["pad"] or p["fn"]=="ViaPad":check(len(pieces)==1,"Разделение площадки",side,p.get("center"))
            for piece in pieces:
                idx=len(parent);parent.append(idx);names[idx]=net
                if p["pad"] and p["pad"][1]:pads[net].append((idx,p["pad"][:2]))
                if p["fn"]=="ViaPad":viaids[p["center"]].append(idx)
                layer_geoms.append(piece);layer_nets.append(net)
        tree=STRtree(layer_geoms)
        for i,g in enumerate(layer_geoms):
            for j in tree.query(g,predicate="dwithin",distance=.4):
                if j<=i:continue
                h=layer_geoms[j];n,m=layer_nets[i],layer_nets[j]
                if n==m:
                    if g.intersects(h) and g.intersection(h).area>1e-11:join(base+i,base+j)
                else:
                    gap=g.distance(h);mmed=min(mmed,gap)
                    check(gap>=.15-TOL,"Межсетевой зазор",side,n,m,gap,g.bounds,h.bounds)
        for dst,val in [(mmins,mmed),(minedges,me),(minholes,mdr),(wmins,mw)]:
            dst[side]=None if math.isinf(val)else round(val,6)
    for pt,ids in viaids.items():
        check(len(ids)==6 and len({names[i]for i in ids})==1,"Несовпадение переходов",pt)
        for i in ids[1:]:join(ids[0],i)
    missing={n:len({root(i)for i,_ in points})for n,points in pads.items() if len({root(i)for i,_ in points})>1}
    connected_roots={root(i)for pp in pads.values()for i,_ in pp}
    isolated=Counter(names[i]for i in parent if root(i)not in connected_roots and not names[i].startswith("@"))
    if require_connected:
        check(not missing,"Разорванные цепи X2",missing)
        check(not isolated,"Участки без электрического контакта с выводами",dict(isolated))
        check(len(hs)>0,"Нет сквозных переходов")
    return dict(max_drill_center_offset_mm=round(max(offsets,default=0),7),through_vias=len(hs),drills_mm=dict(Counter(hs.values())),unconnected=missing,isolated=dict(isolated),
                min_track_mm=wmins,min_clearance_within_0_4_mm=mmins,min_edge_mm=minedges,
                min_drill_clearance_within_0_6_mm=minholes,min_mask_web_within_1_mm=maskmins)
def skill_review(path,L,H,board,g,a,v):
    """Retain the installed rules. Supply the verified X2/Excellon objects in memory."""
    src=path.read_text(encoding="utf-8")
    scope={"__file__":str(path),"__name__":"review_gerbers"}
    src=src.replace("from gerbonara import ExcellonFile, GerberFile","")
    exec(compile(src,str(path),"exec"),scope)
    scope["load_gerber"]=lambda f:L[Path(f).suffix[1:]]
    scope["load_holes"]=lambda files:H
    scope["load_outline"]=lambda f:(board,board.boundary)
    original=scope["load_set"]
    def load_set(folder):
        cu,other,drill,job,cpl,drc=original(folder)
        check(len(cu)==6 and len(drill)==2 and "Profile"in other,"Неполный комплект")
        check(job==read(one(g,"gbrjob")),"Проверить данные стека")
        other.update({"SolderMask,Top":str(one(g,"gts")),"SolderMask,Bot":str(one(g,"gbs"))})
        return cu,other,drill,job,str(a/"positions.csv"),drc
    scope["load_set"]=load_set
    argv=sys.argv
    report=v/"review_gerbers.md"
    try:
        sys.argv=[path.name,"--dir",str(g),"--cpl",str(a/"positions.csv"),"--out",str(report)]
        scope["main"]()
    finally:sys.argv=argv
    s=report.read_text(encoding="utf-8")
    m=re.search(r"Итог: исправить (\d+), желательно (\d+), внимание (\d+)",s)
    check(m,"Отчёт review_gerbers не завершён")
    return dict(zip(["исправить","желательно","внимание"],map(int,m.groups())))
def snapshot_inputs(root):
    pages=[NAME+".kicad_"+ext for ext in ("pcb","pro","dru","sch")]
    files=pages+["fp-lib-table","sym-lib-table","WristEMG.kicad_sym","ESKD_R3.kicad_wks",
                 "pins.csv","BOM.csv","source/circuit.json","source/nc.json"]
    for folder in ("AFE1","AFE2","Power","Digital","Wrist.pretty"):
        ext="*.kicad_mod" if folder.endswith(".pretty")else "*.kicad_sch"
        files.extend(p.relative_to(root).as_posix()for p in (root/folder).glob(ext))
    files.extend(p.relative_to(root).as_posix()for p in (root/"libraries").rglob("*.kicad_mod"))
    return {f:digest(root/f)for f in sorted(files)}
def bundle(cli,path,out):
    check(not out.exists(),"Папка уже существует, для нового выпуска задайте другой --out",out)
    check(out.parent.is_dir(),"Не найден родительский каталог",out.parent)
    initial=snapshot_inputs(ROOT)
    with tempfile.TemporaryDirectory(prefix="wrist_check_",dir=out.parent)as tmp:
        snap=Path(tmp)/"source_copy";dst=Path(tmp)/"release"
        g=dst/"01_Gerber";a=dst/"02_Assembly";v=dst/"03_Verification"
        for folder in (snap,g,a,v):folder.mkdir(parents=True)
        for f in initial:
            (snap/f).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/f,snap/f)
        check(snapshot_inputs(snap)==initial,"Исходники изменились при копировании")
        check_inputs(snap,cli,v)
        export(snap,cli,g,a)
        check(digest(snap/(NAME+".kicad_pcb"))==initial[NAME+".kicad_pcb"],"Изменение платы при экспорте")
        job=read(one(g,"gbrjob"))
        gs=job["GeneralSpecs"]
        check(gs["BoardThickness"]==1.5 and gs["Finish"]=="ENIG" and gs["LayerNumber"]==6,"Стек платы",gs)
        cu=[q["Thickness"]for q in job["MaterialStackup"]if q["Type"]=="Copper"]
        check(cu==[.018]*6,"Фольга",cu)
        check({p["Path"]for p in job["FilesAttributes"]}=={one(g,e).name for e in EXT},"Слои .gbrjob")
        for f in job["FilesAttributes"]:
            check("%TF.FileFunction,"+f["FileFunction"].replace("SolderMask","Soldermask") in (g/f["Path"]).read_text("utf8"),"Атрибут X2",f)
        L={e:layer(one(g,e))for e in EXT if e!="gm1"}
        H=drills(g);B=outline(one(g,"gm1"))
        details=match(snap,g,a,v,L)
        geo=board_check(L,H,B)
        review=skill_review(path,L,H,B,g,a,v)
        # Excellon NPTH is empty by construction and is kept out of the PCB order.
        npth=next(g.glob("*-NPTH.drl"))
        npth.rename(v/npth.name)
        check(len(list(g.iterdir()))==13 and "-PTH"in one(g,"drl").name,"Проверить содержимое Gerber")
        check(not any(p.suffix in (".gtp",".gbp")for p in g.iterdir()),"Слой пасты")
        counts=Counter(p["net"]for p in L["gtl"]if p["fn"]=="ViaPad")
        versions=dict(kicad=read(v/"DRC_saved.json")["kicad_version"],python=sys.version.split()[0],
                      shapely=sh.__version__,review_gerbers_sha256=digest(path))
        write(v/"source_sha256.json",initial)
        write(v/"checks.json",dict(parts=details,geometry=geo,review=review,versions=versions,
                                   through_vias_by_net=counts,stack=job["MaterialStackup"]))
        package=dst/(NAME+"_Gerber.zip")
        with zipfile.ZipFile(package,"w",compression=zipfile.ZIP_DEFLATED)as z:
            for p in sorted(g.iterdir()):z.write(p,p.name)
        with zipfile.ZipFile(package)as z:
            check(z.testzip()is None and all(z.read(p.name)==p.read_bytes()for p in g.iterdir()),"Архив ZIP")
        note=f"""# Основная плата R3. Проверка комплекта

Получены файлы для согласования с изготовителем. Допуск к изготовлению и монтажу требует отдельного решения.

- Для заказа одиночной платы подготовлен архив {package.name}. В нём шесть слоёв меди, маска и маркировка с двух сторон, контур, задание Gerber и сквозное металлизированное сверление. Слои пасты и пустой NPTH в архив не входят.
- Контур по средней линии 54 × 38 мм, скругления 1,5 мм. Программа учитывает обводку контура 0,05 мм в размере из .gbrjob. Толщина платы по проекту 1,5 мм, исходная фольга 18 мкм, покрытие ENIG. Стек и итоговую толщину согласовать с изготовителем.
- Таблицы установки в 02_Assembly даны в координатах KiCad в миллиметрах, ось Y направлена вверх. Таблица mount_only.csv содержит только покупные позиции. Отдельно проверить угол и центр захвата U9, конвенцию углов всех корпусов и порядок установки.
- При монтаже в Резоните согласовать групповую заготовку не менее 70 × 70 мм, технологические поля не менее 5 мм и реперы на них. В архиве размещена одна плата.

## Автоматические проверки

KiCad {versions["kicad"]}. DRC сохранённых и повторно заполненных зон, проверка соответствия схеме и ERC прошли без нарушений по активным правилам. Исключения и перечни неиспользуемых проверок приведены в отчётах KiCad. Выгружены сохранённые зоны.

Проверено {details["parts"]} обозначений, {details["mount"]} покупных компонентов и {details["contacts"]} нумерованных контактов. Именованных сетей {details["named_nets"]}. Сопоставлены Gerber X2, выводы XML, перечень, таблица контактов и координаты установки. Независимый граф учитывает вырезы от {len(H)} сквозных сверлений, их металлизацию и пересечения меди внутри каждого слоя. Обрывов и изолированных участков по этой модели нет. Координаты Excellon могут округляться на 0,5 мкм по каждой оси.

Минимумы на слое и результаты сопоставления приведены в [checks.json](03_Verification/checks.json). Значение null означает отсутствие соответствующей геометрии или соседей в радиусе поиска. Межсетевые зазоры анализируются в пределах 0,4 мм, расстояния от края отверстия до чужой меди в пределах 0,6 мм, перемычки маски в пределах 1 мм. Проверена зона антенны за X = 49 мм на всех слоях меди. Ширина дорожек проверяется для штрихов, ширина всех сужений в полигонах не гарантируется. Анализ использует полигональную аппроксимацию дуг.

## Замечания до заказа

В [отчёте по правилам pcb-routing-split](03_Verification/review_gerbers.md) замечаний «исправить» {review["исправить"]}, «желательно» {review["желательно"]}, «внимание» {review["внимание"]}. Отчёт получен на тех же геометрических данных через адаптер чтения X2 и Excellon. Требуются разбор каждого замечания, ручная проверка контуров питания и развязки AVDD, DVDD и проверка радиочасти в корпусе. Уточнить размеры проводников, маску, маркировку, металлизацию и сверление по DFM производителя. Параметры шума и качество радиосвязи требуют испытаний.
"""
        (dst/"README.md").write_text(note,encoding="utf-8")
        files=sorted(p for p in dst.rglob("*")if p.is_file())
        (dst/"SHA256.txt").write_text("".join(digest(p)+"  "+p.relative_to(dst).as_posix()+"\n" for p in files),encoding="utf-8")
        check(snapshot_inputs(ROOT)==initial,"В процессе проверки проект изменён")
        check(not out.exists(),"Папка занята",out)
        dst.rename(out)
    print("Комплект",out)
    print("Контакты",details["contacts"],"сквозные переходы",len(H),"замечания",review)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"fabrication",help="New directory for a complete run")
    parser.add_argument("--skill",type=Path,default=Path.home()/".codex/skills/pcb-routing-split/scripts/review_gerbers.py")
    parser.add_argument("--cli",default=shutil.which("kicad-cli") or "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")
    args=parser.parse_args()
    check(args.skill.is_file(),"Не найден review_gerbers.py",args.skill)
    bundle(args.cli,args.skill.resolve(),args.out.resolve())
if __name__=="__main__":
    main()

