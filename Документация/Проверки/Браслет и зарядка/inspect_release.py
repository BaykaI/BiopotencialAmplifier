"""Independent dimensional checks on the two R3 fabrication outputs. Python 3.10+ and Shapely 2.x.
Run from the root of R3 using python verification/inspect_release.py.
Reads actual KiCad X2 via the two native project readers, never writes the boards.
"""
from pathlib import Path
import math, json, hashlib, sys, zipfile, itertools, csv
from collections import Counter
import shapely as sh

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'main/source'), str(ROOT/'charger/tools')]
from fabcheck import layer
from audit import load_layer

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def one(folder,suffix):
    (f,)=folder.glob('*.'+suffix)
    return f

def xy(o):return tuple(round(a,6)for a in o["center"])
def pad(o):return '.'.join(o['pad'][:2])

def measure(main):
    board=ROOT/('main' if main else 'charger')
    folder=board/'fabrication' if main else board
    source=folder/'01_Gerber'
    read=layer if main else load_layer
    copper=['gtl','g1','g2','g3','g4','gbl'] if main else ['gtl','gbl']
    artwork={s:read(one(source,s))for s in copper+['gts']}
    pcb=one(board,'kicad_pcb')
    archive=one(folder,'zip')
    with zipfile.ZipFile(archive)as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(list(source.glob('*')))
        for name in z.namelist():
            assert z.read(name)==(source/Path(name).name).read_bytes(),name
    data={'pcb':pcb.name,'pcb_sha256':digest(pcb),'zip':archive.name,'zip_sha256':digest(archive)}
    top=artwork['gtl']
    pads=[p for p in top if p.get('pad') and p['kind']=='Flash']
    via=[p for p in top if p['fn']=='ViaPad']
    mask={xy(o):o for o in artwork['gts'] if o['kind']=='Flash'}
    msk=sh.STRtree([o['geom'] for o in mask.values()])
    tree=sh.STRtree([o['geom']for o in top])
    webs=[];edges=[];arms=Counter(); close_vias=[]
    for p in pads:
        key=xy(p)
        w=mask[key]['geom']
        swell=[round(abs(a-b),5) for a,b in zip(p['geom'].bounds,w.bounds)]
        assert w.buffer(.000005).covers(p['geom']),pad(p)
        arms[tuple(swell)]+=1
        for j in msk.query(w,predicate='dwithin',distance=.45):
            t=msk.geometries[j]
            if t.equals(w):continue
            webs.append((round(w.distance(t),6),pad(p)))
        for j in tree.query(w,predicate='dwithin',distance=.40):
            q=top[j]
            if p['net']!=q['net']:edges.append((round(w.distance(q['geom']),6),pad(p),q['net']))
            if q['fn']=='ViaPad':
                close_vias.append((round(w.distance(sh.Point(*xy(q)))-.15,6),pad(p),p['net'],q['net']))
    data['mask']={'numbered_and_fiducial_pads':len(pads),'swell_lbrt_mm':{str(k):v for k,v in arms.items()},
                  'min_web_mm_pad':min(webs),'min_window_to_foreign_mm_pad_net':min(edges),
                  'min_window_to_drill_mm':min(close_vias),'windows_touching_same_net_via_ring':[v for v in close_vias if v[0]<.14999 and v[2]==v[3]]}
    assert min(webs)[0]>=.09999 and min(edges)[0]>=.09999
    assert min(min(a) for a in arms)>=.02499 and min(close_vias)[0]>.0
    data['via_count']=len(via)
    d={pad(p):p for p in pads}
    plane={};zone={};ts=[]
    for s in copper:
        arr=artwork[s]
        for net in sorted(set(x['net']for x in arr if x['kind']=='Region' and x['net'])):
            reg=sh.union_all([x['geom'] for x in arr if x['kind']=='Region' and x['net']==net],grid_size=.000001)
            other=[x['geom'] for x in arr if x['net']!=net]
            gap=float(sh.distance(reg,other).min())
            assert gap>=.19999,(s,net,gap)
            zone[s+'.'+net]=round(gap,6)
            if net=='GND':
                plane[s]=sh.union_all([x['geom']for x in arr if x['net']=='GND'])
        ts.extend((x['net'],s,sh.LineString(x['line']))for x in arr if x['kind']=='Line' and x['net']!='GND')
    data['min_foreign_zone_gap_mm']=zone
    gaps=[]
    for net in sorted(set(n for n,_,_ in ts)):
        discard=sh.union_all([sh.Point(*v['center']).buffer(.52)for v in via if v['net']==net]+
                       [p['geom'].buffer(.220) for p in pads if p['net']==net and p['fn']=='ComponentPad'])
        length=uncovered=remaining=0
        for n,s,line in ts:
            if n!=net:continue
            adjacent=('g1' if s in ['gtl','g2']else 'g4') if main else ('gbl' if s=='gtl' else 'gtl')
            gap=line.difference(plane.get(adjacent,sh.GeometryCollection()))
            length+=line.length
            uncovered+=gap.length
            remaining+=gap.difference(discard).length
        gaps.append([net,round(length,5),round(uncovered,5),round(remaining,5)])
    data['ref_nets']=len(gaps)
    data['exposed_traces_after_local_clearances']=[x for x in gaps if x[3]>.0001]
    with (HERE/board.name/'returns.csv').open('w',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(['net','axis_mm','over_gap_mm','outside_own_via_PTH_clearance_mm'])
        writer.writerows(gaps)
    if main:
        parts=json.loads((board/'source/circuit.json').read_text(encoding="utf-8"))
        bodies={}
        for ref,component in parts.items():
            # box already describes the physically placed orientation
            width,height,z=component['box']
            if not z:continue
            x,y=component['x'],component['y']
            bodies[ref]=sh.box(x-width/2,y-height/2,x+width/2,y+height/2)
        clearances=sorted((round(bodies[a].distance(bodies[b]),5),a,b)
                          for a,b in itertools.combinations(bodies,2))
        data['nominal_body_count']=len(bodies)
        data['body_gaps_below_0_6_mm']=[x for x in clearances if x[0]<.60]
        assert len(bodies)==198 and clearances[0][0]>0
        data['rightmost_copper_mm']={s:round(max(x['geom'].bounds[2]for x in artwork[s]),5)for s in copper}
        assert max(data['rightmost_copper_mm'].values())<=49.00001
        mpads={xy(p):p for p in pads if p['pad'][0]=='U8'}
        paste={xy(o):o for o in layer(one(board/'stencil','gtp')) if o['kind']=='Flash'}
        ratios=[paste[k]['geom'].area/o['geom'].area for k,o in mpads.items()]
        assert len(ratios)==14 and min(ratios)>=.7 and max(ratios)<=.9
        xc=sum(p[0] for p in mpads)/14;yc=sum(p[1] for p in mpads)/14
        bbox=sh.box(xc-1.5,yc-1.25,xc+1.5,yc+1.25)
        interior=sh.box(xc-.72,yc-.60,xc+.72,yc+.60)
        data['imu']={'paste_fraction_range':[round(min(ratios),4),round(max(ratios),4)],
            'via_rings_intersecting_body':sum(q['geom'].intersects(bbox)for q in via),
            'pour_under_body_mm2':round(sum(q['geom'].intersection(bbox).area for q in top if q['kind']=='Region'),6),
            'center_copper_mm2':round(sum(q['geom'].intersection(interior).area for q in top),6)}
        data['supply']={}
        for i in [1,2]:
            for pin,cap in [(48,'57'),(54,'43'),(59,'44')]:
                u=f'U{i}.{pin}';cr=f'C{i}{cap}.1'
                assert d[u]['net']==d[cr]['net']
                data['supply'][u+'_to_'+cr+'_edge_mm']=round(d[u]['geom'].distance(d[cr]['geom']),4)
            for pin in [51,53]:
                u=f'U{i}.{pin}'
                data['supply'][u+'_nearest_GND_via_xy']=min((round(d[u]['geom'].distance(q['geom']),5),[xy(q)[0],-xy(q)[1]])for q in via if q['net']=='GND')[1]
        data['supply']['C508_to_C509_neg_center_mm']=round(math.dist(xy(d['C508.2']),xy(d['C509.2'])),4)
        inputs={f'A{ic}_{port}{n}{leg}' for ic in (1,2) for port in ('J','IN')
                for n in range(1,9) for leg in ('P','N')}
        assert inputs <= {x['net'] for x in top}
        data['inputs_including_both_sides_of_filter']=len(inputs)
        data['input_vias']=sum(q['net'] in inputs for q in via)
        assert data['input_vias']==0
        assert not any(v for k,v in data['imu'].items() if k!='paste_fraction_range')
        assert not data['exposed_traces_after_local_clearances']
        data['signal_to_ground_via_max_mm']=round(max(min(math.dist(xy(t),xy(g)) for g in via if g['net']=='GND') for t in via if t['net']!='GND'),5)
    else:
        data['D3_pad_mm']=[round(r-l,4)for l,r in zip(d['D3.1']['geom'].bounds[:2],d['D3.1']['geom'].bounds[2:])]
        data['D3_gap_mm']=round(d['D3.1']['geom'].distance(d['D3.2']['geom']),5)
        assert data['D3_pad_mm']==[1.3,1.4] and data['D3_gap_mm']==1.6
        data['G85_count']=sum(t.read_text(encoding="utf-8").count('G85')for t in source.glob('*.drl'))
        assert data['G85_count']==4
    (HERE/board.name/'measurements.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    return data

if __name__=='__main__':
    for main in (True,False):
        r=measure(main)
        print(r['pcb'],r['mask']['min_web_mm_pad'],r.get('imu'),r['exposed_traces_after_local_clearances'])

