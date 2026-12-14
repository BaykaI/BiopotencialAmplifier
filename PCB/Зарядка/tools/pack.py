"""Package bare-PCB data only, once all mandatory file checks pass."""
import csv,hashlib,json,zipfile
from pathlib import Path
d=Path(__file__).resolve().parents[1]
v=d/'04_Verification'
check=json.loads((v/'release-check.json').read_text('utf8'))
b=next(d.glob('*.kicad_pcb'))
assert check['sha256'][b.name]==hashlib.sha256(b.read_bytes()).hexdigest()
assert check['nets_verified']==28 and not any(check[k]for k in ('erc_violations','drc_violations','netlist_mismatches','unconnected_items'))
files=sorted((d/'01_Gerber').glob('*'))
assert len(files)==10 and {p.suffix for p in files}=={'.drl','.gbl','.gbo','.gbs','.gbrjob','.gm1','.gtl','.gto','.gts'}
assert [p.name for p in files if p.suffix=='.drl']==[b.stem+'-NPTH.drl',b.stem+'-PTH.drl']
archive=b.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED)as z:
 for p in files:z.write(p,p.name)
with zipfile.ZipFile(archive)as z:
 assert z.testzip() is None
 assert all(z.read(p.name)==p.read_bytes()for p in files)
(v/'SHA256.txt').write_text(''.join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(d).as_posix()}\n"for p in [archive,b,b.with_suffix('.kicad_sch'),*files,*sorted((d/'02_Assembly').glob('*.*'))]),'utf8')
print(archive.name,'verified',hashlib.sha256(archive.read_bytes()).hexdigest())

