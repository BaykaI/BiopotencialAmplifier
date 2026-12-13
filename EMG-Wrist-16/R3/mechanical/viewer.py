"""Pack STEP-derived meshes for the offline viewer. Delta + zigzag + varint triangle indices."""
import json, base64, struct
from pathlib import Path
src=Path(__file__).resolve().parent
scene=json.loads((src/'scene.json').read_text(encoding="utf-8"))
def encode(m):
    prior=0
    out=bytearray()
    count=len(base64.b64decode(m['v']))//6
    faces=base64.b64decode(m['f'])
    assert count>2 and len(faces)%6==0
    for (i,) in struct.iter_unpack('<H',faces):
        assert i<count
        delta=i-prior
        val=(delta << 1) ^ (delta >> 31)
        prior=i
        while val>=128:
            out.append((val&127)|128)
            val >>= 7
        out.append(val)
    return base64.b64encode(out).decode('ascii')
for m in scene['meshes'].values():
    m['f']=encode(m)
assert all(row[0] in scene['meshes']for row in scene['parts'])
template=(src/'viewer.template').read_text(encoding="utf-8")
assert template.count('@@SCENE@@')==1
page=template.replace('@@SCENE@@',json.dumps(scene,ensure_ascii=False,separators=(',',':')))
out=src.parent/'Wrist-EMG-16_R3.html'
out.write_text(page,encoding='utf-8',newline='\n')
print(out.name,len(scene['parts']),len(scene['meshes']),out.stat().st_size)

