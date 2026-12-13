"""Generate hidden-line-removed views and true central section from the exported STEP."""
from pathlib import Path
import math, json
from build123d import import_step, GeomType, Plane
OUT=Path(__file__).resolve().parent
assembly=import_step(OUT/'Housing_R1.step')
def sample(edge):
    n=1 if edge.geom_type==GeomType.LINE else max(12,math.ceil(edge.length*5))
    return [edge.position_at(i/n) for i in range(n+1)]
data={}
for key,d,u in [('front',(0,0,100),(0,1,0)),('top',(0,100,0),(0,0,-1)),('below',(0,-100,0),(0,0,1)),('side',(100,0,0),(0,1,0))]:
    a,h=assembly.project_to_viewport(d,viewport_up=u,look_at=(0,0,0))
    data[key]=[[[round(p.X,5),round(p.Y,5)] for p in sample(e)] for e in a if e.length>.0001]
    pts=sum(data[key],[])
    print(key,len(a),len(h),min(x for x,y in pts),max(x for x,y in pts),min(y for x,y in pts),max(y for x,y in pts))
data['section']=[]
for key in ['cradle','lid']:
    sh=import_step(OUT/'STEP'/(key+'.step'))
    cuts=sh.intersect(Plane.YZ)
    print(key,len(cuts.faces()))
    rings=[]
    for f in cuts.faces():
        for w in f.wires():
            n=len(w.edges())
            arr=[]
            for e in w.order_edges():
                pts=[[-round(v.Z,5),round(v.Y,5)]for v in sample(e)]
                if arr and math.dist(pts[0],arr[-1])>.001:pts=pts[::-1]
                if arr and math.dist(pts[0],arr[-1])>.001:
                    if len(arr)==2 and math.dist(pts[-1],arr[0])<.001:
                        arr.reverse()
                        pts.reverse()
                    elif math.dist(pts[0],arr[0])<.001:
                        arr.reverse()
                    else:raise ValueError((pts[:2],arr[-2:]))
                arr+=pts if not arr else pts[1:]
            assert math.dist(arr[0],arr[-1])<.001
            rings.append(arr)
    data['section'].append(rings)
(OUT/'views.json').write_text(json.dumps(data,separators=(',',':')),'utf8')

