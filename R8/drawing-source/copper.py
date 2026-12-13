"""Подготовить слои чертежа из X2 именно этого проекта. Python и Shapely 2.x.
Промежуточный файл передать в plate.py. Координаты в мм, Y направлена вверх.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, zipfile, sys
from shapely import get_parts
from shapely.geometry.polygon import orient
from x2parse import geometry, drill

def rings(p):
    for g in get_parts(p):
        assert g.geom_type=="Polygon"
        poly=orient(g.simplify(0.0004),sign=1)
        for ring in [poly.exterior,*poly.interiors]:
            yield [(round(x,6),round(y,6)) for x,y in ring.coords]

root=Path(__file__).resolve().parents[1]
src=root/"МГТУ.758755.361Д33.zip"
data={"md5":hashlib.md5(src.read_bytes()).hexdigest(),"layers":{}}
with TemporaryDirectory() as loc,zipfile.ZipFile(src) as z:
    folder=Path(loc)
    for name in z.namelist():
        assert name==Path(name).name
        (folder/name).write_bytes(z.read(name))
    data["holes"]=drill([(p,"NPTH" not in p.name) for p in folder.glob("*.drl")])
    for ext in ["gtl","g1","g2","gbl"]:
        path=next(folder.glob("*."+ext))
        objects=geometry(path)
        # Сначала заливка, затем трассы и площадки для контрастных обзоров.
        groups={kind:[list(rings(p["geom"])) for p in objects if p["kind"]==kind]
                for kind in ("Region","Line","Flash")}
        data["layers"][ext]=dict(name=path.name,groups=groups)
assert len(data["holes"])==858
Path(sys.argv[1]).write_text(json.dumps(data,separators=(",",":")),"utf8")
