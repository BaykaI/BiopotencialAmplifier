"""Временные габаритные модели и экспорт отдельных печатных узлов R3 через KiCad 10.

python viewer_models.py main /path/to/board.kicad_pcb /path/to/3D [--cli kicad-cli]
python viewer_models.py charger /path/to/board.kicad_pcb /path/to/3D [--cli kicad-cli]
Python 3.12, build123d 0.13, KiCad 10. Источник платы остаётся неизменным.
"""
from pathlib import Path
import argparse
import re
import subprocess
from tempfile import TemporaryDirectory
from build123d import Box, Cylinder, Pos, Color, Compound, export_step


def part(label, color, size, pos):
    p = Pos(*pos) * (Box(*size) if len(size)==3 else Cylinder(*size))
    p.label = label
    p.color = Color(*color)
    return p


def local(name, fp):
    # Размеры и высоты по circuit.json, wrist_r3.py и ведомости проводов R3.
    # Геометрия нижних контактов условная. Локальная Y модели противоположна Y KiCad.
    metal=(.73,.75,.77)
    gold=(.88,.69,.32)
    carbon=(.14,.16,.17)
    if name in ('J2','J3','TH1'):
        parts=[]
        dx=2.5 if name=='J3' else 2
        for i,col in enumerate(([(.86,.22,.11),carbon] if name!='TH1' else [(.33,.51,.68)]*2)):
            x=i*dx
            parts.extend([
                part("Wire",metal,(.145 if name=='TH1' else .17,2.4),(x,0,-1)),
                part("Insulation",col,(.36 if name=='TH1' else .43,1.8),(x,0,1.1))
            ])
        return parts
    if name=='L1':
        return [part("Ferrite",(.26,.26,.27),(3,3,1.42),(0,0,.79)),
                *[part("Contact",metal,(1,3,.08),(x,0,.04)) for x in (-1,1)]]
    if name=='U9':
        # Габарит с учётом посадки по механической сборке. Печатный рисунок антенны не показан.
        return [part("BT40 carrier",(.04,.33,.29),(16,14,.7),(0,0,.43)),
                part("Shield",metal,(10.5,13.4,1.42),(-2.45,0,1.49)),
                *[part("Contact",gold,(.64,.70,.08),(.8-1.1*i,y,.04))
                  for i in range(8) for y in (-6.65,6.65)]]
    pads=[]
    for number,location,shape in re.findall(r'\(pad "([^"]+)" .*?\(at ([^)]*)\).*?\(size ([^)]*)\)',fp,re.S):
        x,y=map(float,location.split()[:2])
        w,h=map(float,shape.split())
        if name=='Y1':
            # Выводы остаются под корпусом. Паяльные площадки выступают за его край.
            x*=.90
            y*=.84
            w,h=.74,.68
        pads.append(part("Contact "+number,gold,(w*.97,h*.97,.06),(x,-y,.03)))
    if name=='U8':
        assert len(pads)==14
        return [part("IMU",carbon,(3,2.5,.88),(0,0,.50)),
                part("Pin 1",metal,(.13,.01),(-1.16,.75,.945)),*pads]
    assert name=='Y1' and len(pads)==4
    return [part("Ceramic",(.88,.87,.82),(2.5,2,.48),(0,0,.30)),
            part("Lid",metal,(2.40,1.90,.30),(0,0,.69)),
            part("Pin 1",carbon,(.12,.01),(-.83,-.63,.845)),*pads]


def build(kind,board,output,cli):
    names={"main":("U8","U9","Y1","L1"),"charger":("J2","J3","TH1")}[kind]
    output.mkdir(parents=True,exist_ok=True)
    source=board.read_text('utf8')
    with TemporaryDirectory() as work:
        target=Path(work)/board.name
        added=[]
        def update(m):
            fp=m[0]
            ref=re.search(r'\(property "Reference" "(.*?)"',fp)[1]
            if ref not in names:
                return fp
            model=Compound(children=local(ref,fp))
            model.label=ref
            path=target.parent/(ref+'.step')
            export_step(model,path)
            if '(model "' in fp:
                fp=re.sub(r'\(model "[^"]+"','(model "${KIPRJMOD}/'+ref+'.step"',fp)
            else:
                marker=f'(model "${{KIPRJMOD}}/{ref}.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))'
                fp=fp[:-3]+'\n\t\t'+marker+'\n\t)'
            assert '${KIPRJMOD}/'+ref+'.step' in fp
            added.append(ref)
            return fp
        text=re.sub(r'\n\t\(footprint .*?\n\t\)',update,source,flags=re.S)
        assert sorted(added)==sorted(names)
        target.write_text(text,'utf8')
        for ext in ['glb','step']:
            options=['--include-pads','--include-silkscreen'] if ext=='glb' else []
            subprocess.run([cli,'pcb','export',ext,'--force','--no-dnp','--subst-models',*options,
                            '--output',str(output/('assembly.'+ext)),str(target)],check=True)
    assert source==board.read_text('utf8')


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('kind',choices=['main','charger'])
    args.add_argument('board',type=Path)
    args.add_argument('output',type=Path)
    args.add_argument('--cli',default='kicad-cli')
    a=args.parse_args()
    build(a.kind,a.board,a.output,a.cli)
