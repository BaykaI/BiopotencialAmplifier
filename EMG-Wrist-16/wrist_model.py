"""Parametric appearance study. Millimetres; build123d 0.13. No production tolerances."""
from pathlib import Path
import argparse
import base64
import json
import math
import numpy as np
from build123d import (Box, Color, Compound, Cylinder, Ellipse, Pos, Rot,
                       Vector, export_step, extrude, fillet)

OUT = Path(__file__).resolve().parent
A, B = 33.0, 24.0             # ellipse at nominal skin contact
BAND_WIDTH = 24
PAIR_PITCH = 12.0             # axial separation
models = {}
instances = []


def rounded(x, y, z, radius):
    box = Box(x, y, z)
    return fillet(box.edges(), radius)


def ellipse_solid(a, b, height):
    return Pos(0, 0, -height/2) * extrude(Ellipse(a, b), amount=height)


def define(key, shape, rgb):
    if not shape.is_valid or len(shape.solids()) != 1:
        raise ValueError(f'Invalid part: {key}')
    models[key] = (shape, rgb)


def put(key, xyz=(0, 0, 0), angle=0, layer=0, label=None):
    instances.append((key, xyz, angle, layer, label or key))


def make_band():
    ring = ellipse_solid(A+4.4, B+4.4, BAND_WIDTH) - ellipse_solid(A+2.35, B+2.35, 30)
    define('strap', fillet(ring.edges(), .55), '#344957')
    put('strap')
    define('pad', rounded(8.9, 2.45, 21.3, 1.15), '#22323a')
    puck = Rot(90, 0, 0) * Cylinder(3.25, 1.3)
    define('electrode', fillet(puck.edges(), .37), '#c9b481')
    bias = Rot(90, 0, 0) * Cylinder(2.4, 1.3)
    define('bias', fillet(bias.edges(), .35), '#ccae78')
    # Equal arc lengths around an ellipse, then offset along the true normal.
    theta = np.linspace(0, 2*math.pi, 4097)
    arc = np.r_[0, np.cumsum(np.hypot(np.diff(A*np.cos(theta)), np.diff(B*np.sin(theta))))]
    for i in range(16):
        t = np.interp((i+.5)*arc[-1]/16, arc, theta)
        p = np.array([A*math.cos(t), B*math.sin(t)])
        n = np.array([math.cos(t)/A, math.sin(t)/B])
        n /= np.linalg.norm(n)
        angle = math.degrees(math.atan2(n[1], n[0]))-90
        def place(key, offset, z, suffix):
            xy = p+offset*n
            put(key, (float(xy[0]), float(xy[1]), z), angle, 0, f'CH{i+1:02d}_{suffix}')
        place('pad', 1.6, 0, 'carrier')
        for side, z in [('P', -PAIR_PITCH/2), ('N', PAIR_PITCH/2)]:
            place('electrode', .38, z, side)
        if i == 11:
            place('bias', .38, 0, 'BIAS')


def make_capsule():
    # Casing follows the strap crown, then opens onto a flat electronics tray.
    exterior = Pos(0, 28.1, 0) * rounded(42, 22.2, 30, 4)
    cavity = Pos(0, 39.05, 0) * rounded(38.4, 19.2, 26.4, 1.9)
    saddle = exterior - ellipse_solid(A+4.4, B+4.4, 50)
    stop = Pos(0, 52.3, 0) * Box(65, 30, 50)
    define('cradle', saddle - cavity - stop, '#3c505b')
    put('cradle')
    define('lid', rounded(41.8, 2.9, 29.8, 1.42), '#273942')
    put('lid', (0, 38.83, 0), layer=3)
    define('light', rounded(6.8, .48, 1.6, .22), '#e59a50')
    put('light', (-12, 40.37, 6), layer=3)
    define('key', rounded(9, .8, 3.2, .38), '#526670')
    put('key', (10, 40.47, 5.2), layer=3)
    define('battery', rounded(30, 3.6, 19.5, 1.1), '#9caaaf')
    put('battery', (0, 31.52, 0), layer=1, label='LiPo_envelope')
    define('board', rounded(34.8, .85, 23, .36), '#28746b')
    put('board', (0, 34.28, 0), layer=2)
    define('afe', rounded(10, 1.0, 10, .22), '#283235')
    for z in [-5.45,5.45]:
        put('afe', (-9.6,35.22,z), layer=2,label='ADS1299_'+str(z))
    define('radio', rounded(14, 1.8, 10.4, .45), '#a1aaa8')
    put('radio', (6,35.62,-2), layer=2, label='radio_envelope')
    define('connector', rounded(14, 1.1, 3.2, .3), '#c3ae91')
    put('connector',(6,35.28,7.3),layer=2)


def export(scene_file):
    solids = []
    for key, xyz, angle, layer, label in instances:
        shape, rgb = models[key]
        part = (Pos(*xyz) * Rot(0, 0, angle)) * shape
        part.label = label
        part.color = Color(rgb)
        solids.append(part)
    assembly = Compound(children=solids, label='Wrist_EMG_16_concept')
    export_step(assembly, OUT/'Wrist-EMG-16.step')
    if scene_file:
        geometry = {}
        for key,(shape,color) in models.items():
            verts, tris = shape.tessellate(.11,.20)
            def encode(arr):
                return base64.b64encode(arr.tobytes()).decode('ascii')
            v=np.rint(np.array([tuple(v) for v in verts])*100).astype('<i2')
            f=np.array(tris,dtype='<u2')
            geometry[key]=dict(v=encode(v),f=encode(f),color=color)
        scene_file.write_text(json.dumps(dict(meshes=geometry, parts=instances),separators=(',',':')),encoding='utf-8')
    print(f'{len(solids)} parts, {len(models)} unique geometries')


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--scene',type=Path)
    args=p.parse_args()
    make_band()
    make_capsule()
    export(args.scene)
