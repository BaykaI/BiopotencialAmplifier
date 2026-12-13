"""Сверка выпуска R8. Запуск из R8 в Python KiCad 10 с shapely 2.x, networkx и pcb-routing-split."""
from pathlib import Path
import collections, csv, hashlib, json, os, re, struct, sys, tempfile, zipfile
import pcbnew as k
import networkx as nx
from shapely import Point,box,STRtree
from x2parse import geometry,drill
sys.path.insert(0, os.environ.get("PCB_SCRIPTS",str(Path.home()/".codex/skills/pcb-routing-split/scripts")))
from board_snapshot import capture

src=Path(__file__).resolve().parents[1]
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def table(p,sep=","):
    return list(csv.reader(p.read_text("utf-8-sig").splitlines(),delimiter=sep))
def refs(name):
    rows=table(src/(name+".csv"))[1:]
    names={q[0] for q in rows}
    assert len(names)==len(rows)
    return names

assert sys.flags.optimize==0
board=src/"ADS1299_R8.kicad_pcb"
audit=json.loads((src/"verification.json").read_text("utf8"))
assert digest(board)==audit["sha256"]["result"]
b=k.LoadBoard(str(board))
cur=capture(b)
assert len(cur["parts"])==419 and len(cur["tracks"])==2670 and len(cur["vias"])==703
drc=json.loads((src/"DRC.json").read_text("utf8"))
assert drc["source"]==board.name
assert not any(drc[key] for key in ("unconnected_items","violations","ignored_checks"))
bom=table(src/"BOM_R8.csv",";")[1:]
assert len(bom)==len({r[0] for r in bom})==364
all_refs=refs("pos_all")
manual=refs("manual_tht")
assert len(all_refs)==356 and len(manual)==7 and refs("pos_all_smd")==all_refs-manual
assert all_refs=={r[0] for r in bom if r[-1]=="1"}
for i,n in (("1",216),("2",140)):
    stage=refs("pos_stage"+i)
    assert len(stage)==n and stage=={r[0] for r in bom if r[-2]==i}
    assert stage-manual==refs("pos_stage"+i+"_smd")
assert refs("pos_stage1")|refs("pos_stage2")==all_refs
assert refs("pos_with_fiducials")==all_refs|{"FID1","FID2","FID3"}
angles={fp.GetReference():(k.ToMM(fp.GetPosition().x),-k.ToMM(fp.GetPosition().y),fp.GetOrientationDegrees())
        for fp in b.GetFootprints()}
for path in [*src.glob("pos_*.csv"),src/"manual_tht.csv"]:
    for r in table(path)[1:]:
        assert r[6]=="top"
        x,y,a=angles[r[0]]
        assert max(abs(x-float(r[3])),abs(y-float(r[4])),abs((a-float(r[5])+180)%360-180))<1e-5,r[0]
for suffix,loadset,z in (("",all_refs,.06960),("_16CH",refs("pos_stage1"),.06960),("_J6_22.86",all_refs,.07214)):
    raw=(src/("ADS1299_R8"+suffix+".glb")).read_bytes()
    assert raw[:4]==b"glTF" and struct.unpack("<I",raw[8:12])[0]==len(raw)
    nodes=json.loads(raw[20:20+struct.unpack("<I",raw[12:16])[0]])["nodes"]
    assert collections.Counter(n["name"] for n in nodes if re.fullmatch("[A-Z]+[0-9]+",n.get("name","")))==collections.Counter(loadset)
    assert abs(next(n for n in nodes if n.get("name")=="J6")["translation"][2]-z)<1e-8
    step=(src/("МГТУ.468731.362_R8"+suffix+".step")).read_text("utf8")
    parts=re.findall(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\(\s*'\d+',\s*'([A-Z]+[0-9]+)',\s*'',\s*#5,",step)
    assert collections.Counter(parts)==collections.Counter(loadset)
temp=tempfile.TemporaryDirectory()
folder=Path(temp.name)
with zipfile.ZipFile(src/"МГТУ.758755.361Д33.zip") as archive:
    assert len(archive.namelist())==12
    for name in archive.namelist():
        assert name==Path(name).name
        (folder/name).write_bytes(archive.read(name))
nets={(r[0],r[2]):r[3] for r in table(src/'NETS_R8.csv',';')[1:]}
assert len(nets)==1324
def xy(v):return (v[0],-v[1])
pads=collections.Counter((p['ref'],p['num'],p['net'] or 'N/C',xy(p['at'])) for p in cur['pads'] if p['num'])
assert all(nets[(r,p)]==net for r,p,net,pt in pads)
assert set((q[0],q[1]) for q in pads)==set(nets)

layers=['gtl','g1','g2','gbl']
data={layer:geometry(next(folder.glob('*.'+layer))) for layer in layers+['gts','gbs']}
drills=drill([(f,'NPTH' not in f.name) for f in folder.glob('*.drl')])
holes={(q['x'],q['y']):q for q in drills}
assert len(holes)==len(drills)==858
assert collections.Counter(v['d'] for v in drills)=={.3:703,1.:66,1.15:84,3.2:5}
assert {xy(v['at']) for v in cur['vias']}=={pt for pt,h in holes.items() if h['d']==.3}
assert {(xy(p['at']),p['drill'][0]) for p in cur['pads'] if p['drill'][0]>0}=={(pt,h['d']) for pt,h in holes.items() if h['d']!=.3}
actual=collections.Counter((i['pad'][0],i['pad'][1],i['net'],i['center']) for i in data['gtl'] if i['pad'] and i['pad'][1])
assert actual==pads and sum(actual.values())==1346
G=nx.Graph()
clearance={}
opening=box(0,-98.8,5,-69.8)
margins={}
for layer in layers:
    objs=data[layer]
    tree=STRtree([q['geom'] for q in objs])
    by_hole={q['center']:(layer,i)for i,q in enumerate(objs) if q['fn'] in ('ViaPad','ComponentPad')}
    assert set(by_hole)=={pt for pt,h in holes.items() if h['plated']}
    nearest=1.
    dist=100.
    assert not len(tree.query(opening.buffer(-.00001),predicate='intersects')),layer
    for i,q in enumerate(objs):
        geom=q['geom']
        net=q['net']
        G.add_node((layer,i),net=net)
        for j in tree.query(geom,predicate='dwithin',distance=.4):
            if j<=i:continue
            u=objs[j]
            gap=u['geom'].distance(geom)
            if u['net']!=net and u['net'] and net:
                nearest=min(nearest,gap)
            if gap<1e-7:
                assert net==u['net'] and net,(layer,i,j,net,u['net'])
                G.add_edge((layer,i),(layer,int(j)))
    for pt,h in holes.items():
        dot=Point(pt)
        if h['plated']:
            G.add_edge(by_hole[pt],('drill',pt))
        if layer in ('gtl','gbl') and h['d']==.3:
            pass
    clearance[layer]=round(nearest,6)
    assert nearest>=.14999,(layer,nearest)
    if layer in ('gtl','gbl'):
        masks=STRtree([q['geom'] for q in data[{'gtl':'gts','gbl':'gbs'}[layer]]])
        for pt,h in holes.items():
            if h['d']==.3:
                dot=Point(pt)
                dist=min(dist,dot.distance(masks.geometries[masks.nearest(dot)])-.15)
        assert dist>=.14999
        margins[layer]=round(dist,6)
cc=collections.Counter()
for group in nx.connected_components(G):
    names={G.nodes[q].get('net') for q in group}-{'',None}
    assert len(names)<=1
    if not names:continue
    name=names.pop()
    if name=='N/C':
        assert len([1 for l,i in group if l=='gtl' and data[l][i]['pad']])==1
    else:cc[name]+=1
assert set(cc)==set(nets.values())-{"N/C"} and all(v==1 for v in cc.values()),[(n,v)for n,v in cc.items() if v!=1]
computed=dict(named_connected=len(cc),logical=len(nets),numbered_pads=sum(actual.values()),drills=len(drills),
    clearance_mm=clearance,via_hole_to_mask_mm=margins,antenna_window_clear=True)
assert computed==audit["x2"]
temp.cleanup()
print("R8 OK",computed)
