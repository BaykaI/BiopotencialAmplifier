"""Independent manifold, orientation and volume checks of the exported binary STL files."""
from pathlib import Path
import math, json, struct
from collections import Counter
import numpy as np
root=Path(__file__).resolve().parent
result=json.loads((root/'fit_check.json').read_text('utf8'))
truth=result['stl_volumes_mm3']
out={}
for name,vol in truth.items():
    blob=(root/'STL'/(name+'.stl')).read_bytes()
    n=struct.unpack_from('<I',blob,80)[0]
    assert len(blob)==84+50*n
    v=np.asarray([struct.unpack_from('<9f',blob,96+i*50) for i in range(n)]).reshape(n,3,3)
    p=np.round(v,5)
    edges=Counter((tuple(f[j]),tuple(f[(j+1)%3]))for f in p for j in range(3))
    bad=sum(1 for (a,b),m in edges.items() if m!=1 or edges[b,a]!=1 or a==b)
    V=(np.cross(v[:,0],v[:,1])*v[:,2]).sum()/6
    m=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=-1).min()/2
    print(name,n,'triangles,',bad,'bad edges, volume',round(V,3),'CAD',vol,'min area',m)
    out[name]=dict(triangles=n,incorrect_edges=bad,mesh_volume_mm3=round(float(V),4),cad_volume_mm3=vol,
                   nominal_size_mm=np.round(np.ptp(v.reshape(-1,3),axis=0),4).tolist(),smallest_triangle_mm2=round(float(m),8))
    assert bad==0 and m>1e-10 and abs(V-vol)<.005*vol
(root/'mesh_check.json').write_text(json.dumps(out,indent=2),'utf8')
