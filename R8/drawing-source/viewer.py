"""Build the portable assembly viewer. From R8 run python drawing-source/viewer.py (NumPy)."""
import base64
import csv
import gzip
import json
import struct
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def geometry():
    """Pack the triangle mesh from the KiCad GLB. Keep placements and normals."""
    with (ROOT / 'pos_stage2.csv').open(encoding='utf-8-sig', newline='') as src:
        stage2 = {r['Ref'] for r in csv.DictReader(src)}
    with (ROOT / 'ADS1299_R8.glb').open('rb') as src:
        assert src.read(4) == b'glTF'
        src.seek(12)
        length, kind = struct.unpack('<I4s', src.read(8))
        assert kind == b'JSON'
        doc = json.loads(src.read(length))
        length, kind = struct.unpack('<I4s', src.read(8))
        assert kind == b'BIN\x00'
        raw = src.read(length)

    def accessor(index):
        a = doc['accessors'][index]
        view = doc['bufferViews'][a['bufferView']]
        n = 3 if a['type'] == 'VEC3' else 1
        dtype = np.dtype({5126:'<f4', 5123:'<u2', 5125:'<u4'}[a['componentType']])
        offset = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        step = view.get('byteStride', n*dtype.itemsize)
        return np.ndarray((a['count'], n), dtype, raw, offset, (step, dtype.itemsize))

    palette = []
    for m in doc['materials']:
        rgb = m['pbrMetallicRoughness'].get('baseColorFactor', [1]*4)[:3]
        palette.append(np.rint(np.power(rgb, 1/2.2)*255).astype('u1'))
    vertices, batches, names = [], [[], [], [], []], set()
    vertex_count = 0

    def visit(i, rotation, shift, group=None):
        nonlocal vertex_count
        node = doc['nodes'][i]
        assert 'matrix' not in node and 'scale' not in node
        shift = shift + rotation @ np.array(node.get('translation', [0]*3))
        x,y,z,w = node.get('rotation', [0,0,0,1])
        q = np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
        rotation = rotation @ (np.eye(3) + 2*w*q + 2*q@q)
        if 'mesh' in node:
            for p in doc['meshes'][node['mesh']]['primitives']:
                assert p['mode'] == 4
                a = p['attributes']
                pos = (accessor(a['POSITION']) @ rotation.T + shift)*1000 - [78.65,0,55.055]
                normal = accessor(a['NORMAL']) @ rotation.T
                assert abs(pos).max() < 160
                data = np.empty((len(pos),12), 'u1')
                data[:,:6].view('<i2')[:] = np.rint(pos*200)
                data[:,6:9].view('i1')[:] = np.rint(normal*127).clip(-127,127)
                data[:,9:12] = palette[p['material']]
                vertices.append(data)
                batches[group].append(accessor(p['indices']).ravel().astype('<u4')+vertex_count)
                vertex_count += len(pos)
        for child in node.get('children', []):
            child_group = group
            if group is None:
                obj = doc['nodes'][child]
                ref = obj.get('name')
                if 'mesh' in obj:
                    child_group = 0
                else:
                    names.add(ref)
                    child_group = 3 if ref=='J6' else 2 if ref in stage2 else 1
                    if ref=='J6':
                        assert abs(obj['translation'][2]-.06960)<1e-8
            visit(child, rotation, shift, child_group)

    visit(doc['scenes'][0]['nodes'][0], np.eye(3), np.zeros(3))
    assert len(names)==356 and len(stage2)==140 and stage2<=names and 'J6' not in stage2
    draws = [np.concatenate(v) for v in batches]
    buf = np.concatenate(vertices).tobytes() + np.concatenate(draws).tobytes()
    counts = [len(g) for g in draws]
    print(vertex_count, 'vertices,',sum(counts)//3,'triangles')
    return vertex_count*12,counts,base64.b64encode(gzip.compress(buf,6,mtime=0)).decode('ascii')


PAGE = r'''<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>Усилитель биопотенциалов R8 · 3D</title>
<style>
*{box-sizing:border-box}body{margin:0;display:grid;grid-template-rows:auto minmax(0,1fr) auto;height:100dvh;color:#172e31;background:#f3f5f4;font:14px 'Segoe UI',sans-serif}
header,footer,nav,label{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header,footer{padding:18px 26px;justify-content:space-between}header{background:white;border-bottom:1px solid #dfe5e3}
h1{font-size:20px;margin:0 0 4px}small,footer{color:#536766}small{font-size:13px}nav{gap:7px}
label{gap:7px;font-weight:600}select,button{padding:9px 13px;border:1px solid #c9d6d3;border-radius:7px;background:white;color:inherit;font:inherit;cursor:pointer}
button:hover,select:hover{border-color:#127869}button[aria-pressed=true]{background:#085949;color:white}
main{position:relative;min-height:0}canvas{width:100%;height:100%;display:block;cursor:grab;touch-action:none}canvas:active{cursor:grabbing}
#msg{position:absolute;inset:42% 10% auto;text-align:center;pointer-events:none}
footer{padding-top:8px}#count{font-weight:600;color:#085949}
@media(max-width:700px){header,footer{padding:9px 12px;gap:7px}h1{font-size:16px}footer{font-size:12px}select,button{padding:6px 8px}#hint{display:none}}
</style>
<header><div><h1>Усилитель биопотенциалов · R8</h1><small>МГТУ.468731.362 &nbsp; / &nbsp; 157,30 × 110,11 мм</small></div>
<nav><label>Каналы<select id="stage"><option>32</option><option>16</option></select></label>
<label>Шаг J5–J6<select id="row"><option value="0">25,40 мм</option><option value="1">22,86 мм</option></select></label>
<button id="split" aria-pressed="false">Разнести</button></nav></header>
<main><canvas id="view" aria-label="Интерактивная модель печатного узла R8"></canvas><div id="msg">Подготовка модели…</div></main>
<footer><nav><button id="reset">Общий вид</button><button id="top">Сверху</button><button id="bottom">Снизу</button>
<button id="out" aria-label="Уменьшить">−</button><button id="in" aria-label="Увеличить">+</button></nav>
<span id="count"></span><span id="hint">Вращение левой кнопкой · Панорама правой · Масштаб колесом</span></footer>
<script>
'use strict';
const $=id=>document.getElementById(id);
async function start(){
const cv=$('view'),gl=cv.getContext('webgl2',{alpha:true,antialias:true});
if(!gl)throw Error('Для просмотра включите WebGL 2 в браузере.');
const compressed=Uint8Array.from(atob('@@DATA@@'),c=>c.charCodeAt(0));
const raw=await new Response(new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
const program=gl.createProgram();
function shader(type,src){
 const sh=gl.createShader(type);gl.shaderSource(sh,src);gl.compileShader(sh);
 if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
 gl.attachShader(program,sh);
}
shader(gl.VERTEX_SHADER,`#version 300 es
layout(location=0) in vec3 p;
layout(location=1) in vec3 n;
layout(location=2) in vec3 rgb;
uniform mat3 spin;
uniform vec3 move;
uniform vec4 clip;
out vec3 normal, color;
void main(){
 vec3 pos=spin*(p*0.005+move);
 gl_Position=vec4(pos.xy*clip.xy+clip.zw,-pos.z*0.007,1.);
 color=rgb;normal=spin*n;
}`);
shader(gl.FRAGMENT_SHADER,`#version 300 es
precision highp float;
in vec3 normal,color;
out vec4 frag;
void main(){
 vec3 n=normalize(normal);
 if(n.z<0.) n=-n;
 vec3 light=normalize(vec3(-.6,.8,.82));
 float diff=max(0.,dot(n,light));
 float spec=pow(max(0.,dot(n,normalize(light+vec3(0.,0.,1.)))),40.);
 frag=vec4(color*(.59+.47*diff+.12*n.z)+.17*spec,1.);
}`);
gl.linkProgram(program);
if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
gl.useProgram(program);
const offset=@@OFFSET@@,counts=@@COUNTS@@;
for(const [target,data] of [[gl.ARRAY_BUFFER,new Uint8Array(raw,0,offset)],[gl.ELEMENT_ARRAY_BUFFER,new Uint8Array(raw,offset)]]){
 gl.bindBuffer(target,gl.createBuffer());gl.bufferData(target,data,gl.STATIC_DRAW);
}
for(const [i,t,k] of [[0,gl.SHORT,0],[1,gl.BYTE,6],[2,gl.UNSIGNED_BYTE,9]]){
 gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,t,i>0,12,k);
}
gl.enable(gl.DEPTH_TEST);
const loc=s=>gl.getUniformLocation(program,s),spin=loc('spin'),clip=loc('clip'),move=loc('move');
let yaw=-.32,pitch=.72,scale=1,tx=0,ty=0,split=false,drag;
function draw(){
 const d=Math.min(window.devicePixelRatio||1,2),w=Math.max(2,Math.round(cv.clientWidth*d)),h=Math.max(2,Math.round(cv.clientHeight*d));
 if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
 gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 const a=Math.cos(yaw),b=Math.sin(yaw),u=Math.cos(pitch),v=Math.sin(pitch);
 gl.uniformMatrix3fv(spin,false,[a,b*u,-b*v,0,v,u,b,-a*u,a*v]);
 const z=scale*1.83*Math.min(w/191,h/148);
 gl.uniform4f(clip,z/w,z/h,tx,ty);
 let base=0;
 counts.forEach((n,i)=>{
   gl.uniform3f(move,0,split?(i===0?-10:10):0,i===3?2.54*Number($('row').value):0);
   if(i!==2||$('stage').value==='32')gl.drawElements(gl.TRIANGLES,n,gl.UNSIGNED_INT,base);
   base+=n*4;
 });
 $('count').textContent=($('stage').value==='32'?'356':'216')+' компонентов · '+Math.round(scale*100)+' %';
}
function zoom(f,x=0,y=0){
 const s=Math.max(.35,Math.min(16,scale*f));
 tx=x+(tx-x)*s/scale;ty=y+(ty-y)*s/scale;scale=s;draw();
}
cv.onpointerdown=e=>{drag=[e.clientX,e.clientY,e.button!==0||e.shiftKey];cv.setPointerCapture(e.pointerId)};
cv.onlostpointercapture=()=>drag=null;
cv.oncontextmenu=e=>e.preventDefault();
cv.onpointermove=e=>{
 if(!drag)return;
 const x=e.clientX-drag[0],y=e.clientY-drag[1];
 drag[0]=e.clientX;drag[1]=e.clientY;
 if(drag[2]){tx+=2*x/cv.clientWidth;ty-=2*y/cv.clientHeight}else{yaw+=x*.008;pitch+=y*.008}
 draw();
};
cv.addEventListener('wheel',e=>{e.preventDefault();zoom(Math.exp(-e.deltaY*.0015),2*e.offsetX/cv.clientWidth-1,1-2*e.offsetY/cv.clientHeight)},{passive:false});
$('in').onclick=()=>zoom(1.3);$('out').onclick=()=>zoom(1/1.3);
for(const [id,x,y] of [['reset',-.32,.72],['top',0,0],['bottom',0,Math.PI]]){
 $(id).onclick=()=>{yaw=x;pitch=y;tx=ty=0;scale=1;draw()};
}
$('split').onclick=()=>{split=!split;$('split').setAttribute('aria-pressed',String(split));draw()};
$('stage').onchange=$('row').onchange=draw;
new ResizeObserver(draw).observe(cv);
$('msg').hidden=true;draw();
}
start().catch(e=>{$('msg').textContent=e.message;console.error(e)});
</script></html>'''


if __name__ == '__main__':
    offset, counts, data = geometry()
    html = PAGE.replace('@@COUNTS@@',json.dumps(counts)).replace('@@OFFSET@@',str(offset))
    (ROOT/'assembly.html').write_text(html.replace('@@DATA@@',data),encoding='utf-8')
