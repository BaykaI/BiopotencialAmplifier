"""Автономный просмотрщик 3D из проверенных GLB печатных узлов R3.
python viewer.py main /path/to/3D /path/to/mount_only.csv
python viewer.py charger /path/to/3D /path/to/top-pos.csv
Требуется NumPy. GLB и STEP должны находиться в одном каталоге.
"""
import argparse
import base64
import csv
import gzip
import json
import re
import struct
from collections import Counter
from pathlib import Path
import numpy as np


def geometry(folder, positions, kind):
    main = kind == 'main'
    with positions.open(encoding='utf-8-sig',newline='') as src:
        data = list(csv.DictReader(src))
    assert len(data)==(198 if main else 44)
    assert all(r["Side"]=="top" for r in data)
    expected={r['Ref']:(r['Val'],float(r['PosX']),-float(r['PosY']),float(r['Rot'])) for r in data}
    if not main:
        # Начала жгутов и выводов выносного датчика. Центр первого отверстия.
        expected.update(J2=('Пара к аккумулятору',27,19.5,0),J3=('Пара к усилителю',31,5.5,0),TH1=('Пара к датчику',16,21.5,0))
    assert len(expected)==(198 if main else 47)
    step=(folder/'assembly.step').read_text('utf8')
    parts=re.findall(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\(\s*'\d+',\s*'([A-Z]+[0-9]+)',\s*'',\s*#5,",step)
    assert Counter(parts)==Counter(expected.keys())
    center=([27.,0.,19.] if main else [18.,0.,13.])
    with (folder/'assembly.glb').open('rb') as src:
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
    vertices, batches, names = [], [[]], set()
    labels = [['','',0,0]]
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
                pos = (accessor(a['POSITION']) @ rotation.T + shift)*1000 - center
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
                    assert ref in expected and ref not in names, ref
                    names.add(ref)
                    text,x0,y0,angle=expected[ref]
                    origin=np.array(obj["translation"])*1000
                    assert np.max(np.abs(origin[[0,2]]-[x0,y0]))<0.00001,(ref,origin)
                    x,y,z,w=obj.get('rotation',[0,0,0,1])
                    alpha=np.degrees(2*np.arctan2(y,w))
                    assert abs(x)+abs(z)<1e-8 and abs((alpha-angle+180)%360-180)<1e-5,(ref,angle,alpha)
                    labels.append([ref,text,x0,y0])
                    child_group=len(labels)-1
                    batches.append([])
            visit(child, rotation, shift, child_group)

    visit(doc['scenes'][0]['nodes'][0], np.eye(3), np.zeros(3))
    assert names==set(expected)
    draws = [np.concatenate(v) for v in batches]
    buf = np.concatenate(vertices).tobytes() + np.concatenate(draws).tobytes()
    counts = [len(g) for g in draws]
    print(vertex_count, 'vertices,',sum(counts)//3,'triangles')
    return labels,vertex_count*12,counts,base64.b64encode(gzip.compress(buf,6,mtime=0)).decode('ascii')


PAGE = r'''<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>@@TITLE@@ · 3D</title>
<style>
*{box-sizing:border-box}body{margin:0;display:grid;grid-template-rows:auto minmax(0,1fr) auto;height:100dvh;color:#172e31;background:#f3f5f4;font:14px 'Segoe UI',sans-serif}
header,footer,nav,label{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header,footer{padding:18px 26px;justify-content:space-between}header{background:white;border-bottom:1px solid #dfe5e3}
h1{font-size:20px;margin:0 0 4px}small,footer{color:#536766}small{font-size:13px}nav{gap:7px}
label{gap:7px;font-weight:600}select,button{padding:9px 13px;border:1px solid #c9d6d3;border-radius:7px;background:white;color:inherit;font:inherit;cursor:pointer}
button:hover,select:hover{border-color:#127869}button[aria-pressed=true]{background:#085949;color:white}
main{position:relative;min-height:0}canvas{width:100%;height:100%;display:block;cursor:grab;touch-action:none}canvas:active{cursor:grabbing}
#msg{position:absolute;inset:42% 10% auto;text-align:center;pointer-events:none}
footer{padding-top:8px;background:#fff;border-top:1px solid #dfe5e3}#note{font-size:12px;width:100%;text-align:center}#choose{max-width:210px}#solo[aria-pressed=true]{background:#085949;color:white}#count{font-weight:600;color:#085949}
@media(max-width:700px){header,footer{padding:9px 12px;gap:7px}h1{font-size:16px}footer{font-size:12px}select,button{padding:6px 8px}#hint{display:none}}
</style>
<header><div><h1>@@TITLE@@</h1><small>@@ID@@ &nbsp; / &nbsp; @@DIMS@@ &nbsp; / &nbsp; @@TOT@@</small></div>
<nav><label>Позиция<select id="choose"><option value="0">Вся сборка</option></select></label>
<button id="solo" aria-pressed="false">Скрыть детали</button>
<button id="split" aria-pressed="false">Разнести</button></nav></header>
<main><canvas id="view" aria-label="Интерактивная модель печатного узла R3"></canvas><div id="msg">Подготовка модели…</div></main>
<footer><nav><button id="reset">Общий вид</button><button id="top">Сверху</button><button id="bottom">Снизу</button>
<button id="out" aria-label="Уменьшить">−</button><button id="in" aria-label="Увеличить">+</button></nav>
<span id="count"></span><span id="hint">Вращение левой кнопкой · Панорама правой · Масштаб колесом</span><span id="note">@@INFO@@</span></footer>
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
uniform float pick;
uniform vec4 clip;
out vec3 normal, color;
void main(){
 vec3 pos=spin*(p*0.005+move);
 gl_Position=vec4(pos.xy*clip.xy+clip.zw,-pos.z*0.007,1.);
 color=mix(rgb,vec3(1.,.36,.06),pick);normal=spin*n;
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
const pick=loc('pick'),labels=@@LABELS@@,ratio=@@RATIO@@;
let selected=0,solo=false;
for(const i of labels.map((_,i)=>i).slice(1).sort((a,b)=>labels[a][0].localeCompare(labels[b][0],'ru',{numeric:true}))){
 const [n,t]=labels[i];$('choose').add(new Option(n+' · '+t,String(i)));
}
let yaw=-.32,pitch=.72,scale=1,tx=0,ty=0,split=false,drag;
function draw(){
 const d=Math.min(window.devicePixelRatio||1,2),w=Math.max(2,Math.round(cv.clientWidth*d)),h=Math.max(2,Math.round(cv.clientHeight*d));
 if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
 gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 const a=Math.cos(yaw),b=Math.sin(yaw),u=Math.cos(pitch),v=Math.sin(pitch);
 gl.uniformMatrix3fv(spin,false,[a,b*u,-b*v,0,v,u,b,-a*u,a*v]);
 const z=scale*1.89*Math.min(w/64,h/51)/ratio;
 gl.uniform4f(clip,z/w,z/h,tx,ty);
 let base=0;
 counts.forEach((n,i)=>{
   gl.uniform3f(move,0,split?(i===0?-3.8:3.8)*ratio:0,0);
   gl.uniform1f(pick,selected && selected===i ? .85 : 0);
   if(i===0||!solo)gl.drawElements(gl.TRIANGLES,n,gl.UNSIGNED_INT,base);
   base+=n*4;
 });
 $('count').textContent=(selected?labels[selected].slice(0,2).join(' · ')+' · ':'')+Math.round(scale*100)+' %';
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
$('split').onclick=()=>{solo=false;$('solo').setAttribute('aria-pressed','false');split=!split;$('split').setAttribute('aria-pressed',String(split));draw()};
$('choose').onchange=()=>{
 selected=Number($('choose').value);
 if(selected){solo=false;$('solo').setAttribute('aria-pressed','false')}
 draw();
};
$('solo').onclick=()=>{
 solo=!solo;
 $('solo').setAttribute('aria-pressed',String(solo));
 if(solo){selected=0;$('choose').value='0';split=false;$('split').setAttribute('aria-pressed','false')}
 draw();
};
new ResizeObserver(draw).observe(cv);
$('msg').hidden=true;draw();
}
start().catch(e=>{$('msg').textContent=e.message;console.error(e)});
</script></html>'''



if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=['main','charger'])
    parser.add_argument('folder',type=Path)
    parser.add_argument('positions',type=Path)
    args=parser.parse_args()
    main=args.kind=='main'
    labels,offset,counts,data=geometry(args.folder,args.positions,args.kind)
    subs={
        "TITLE":"Наручный усилитель · R3" if main else "Зарядное устройство · R3",
        "ID":"МГТУ.468731.373" if main else "МГТУ.436431.375",
        "DIMS":"54 × 38 мм" if main else "36 × 26 мм",
        "TOT":"198 компонентов" if main else "44 компонента и 3 пары проводов",
        "INFO":("Упрощены корпуса L1, U8, U9 и Y1. Антенна U9 показана по габариту модуля." if main else
                "J2, J3 и TH1 показаны условными концами проводов. Датчик и жгуты расположены за пределами платы."),
        "RATIO":"1.0" if main else "0.68",
        "LABELS":json.dumps(labels,ensure_ascii=False).replace("<","\\u003c"),
        "COUNTS":json.dumps(counts),"OFFSET":str(offset),"DATA":data
    }
    out=PAGE
    for key,value in subs.items():
        out=out.replace('@@'+key+'@@',value)
    assert '@@' not in out
    (args.folder/'assembly.html').write_text(out,encoding='utf-8',newline='\n')
    print(args.kind,len(labels)-1,'позиций сверено')
