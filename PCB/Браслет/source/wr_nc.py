from pathlib import Path
import json,sys,xml.etree.ElementTree as ET,collections
work=Path(__file__).resolve().parent
src=work
scratch=Path(sys.argv[1]).resolve()
assert scratch.is_dir() and scratch!=work
D=json.loads((src/'circuit.json').read_text('utf8'))
xml=ET.parse(scratch/'test.xml')
components={c.attrib['ref']:(c.findtext('value'),c.findtext('footprint')) for c in xml.findall('.//components/comp')}
assert components=={r:(c['value'],c['footprint'])for r,c in D.items()}
xml_nets=[(e.attrib['name'],[(i.attrib['ref'],i.attrib['pin'])for i in e.findall('node')]) for e in xml.findall('.//nets/net')]
pairs={(r,p):n for r,d in D.items()for p,n in d['pins'].items()}
seen=set()
nc=collections.defaultdict(dict)
for n,keys in xml_nets:
 assert keys and n
 if n.startswith('unconnected-'):
  assert len(keys)==1
  r,p=keys[0]
  assert pairs[r,p]=='' and p not in nc[r]
  nc[r][p]=n
  seen.add((r,p))
 else:
  for key in keys:
   assert key not in seen and pairs[key]==n,(key,n,pairs[key])
   seen.add(key)
assert set(pairs)==seen
assert all(len(d['pins'])==0 or all((p in nc.get(r,{}))==(not n)for p,n in d['pins'].items()) for r,d in D.items())
print(len(components),'references',len(pairs),'pins',sum(len(q)for q in nc.values()),'NC',len(set(o for o in pairs.values()if o)),'named nets',len(xml_nets),'including NC')
if 'write' in sys.argv:(src/'nc.json').write_text(json.dumps(nc,indent=2,ensure_ascii=False,sort_keys=True)+'\n','utf8',newline='\n')
if 'test' in sys.argv:
 import pcbnew as k
 bname='Wrist_EMG16_R3.kicad_pcb'
 b=k.LoadBoard(str(scratch/bname))
 assert len(b.GetFootprints())==len(components)
 for f in b.GetFootprints():
  r=f.GetReference()
  for p in f.Pads():
   idx=p.GetNumber()
   if not idx:continue
   n=nc.get(r,{}).get(idx)
   if n:
    assert p.GetNetname() in ['',n]
    if b.FindNet(n) is None:b.Add(k.NETINFO_ITEM(b,n))
    p.SetNet(b.FindNet(n))
   else:assert p.GetNetname()==pairs[r,idx]
 k.SaveBoard(str(scratch/bname),b)

