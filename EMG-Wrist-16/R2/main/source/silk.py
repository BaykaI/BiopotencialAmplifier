"""Make local per-project variants with 0.15 mm ink. Keep KiCad footprint references and pad geometry."""
from pathlib import Path
import os,json,re,sys
source=Path(__file__).parent
root=source.parent
dest=Path(sys.argv[1])
lib=Path(os.environ.get("KICAD10_FOOTPRINT_DIR","C:/Program Files/KiCad/10.0/share/kicad/footprints"))
def wide(s):
 return re.sub(r'\(width 0\.12\)(?=\s*\(type \w+\)\s*\)\s*(?:\(fill \w+\)\s*)?\(layer "[FB]\.SilkS"\))','(width 0.15)',s)
tab=(root/'fp-lib-table').read_text('utf8')
refs={v['footprint']for v in json.loads((source/'circuit.json').read_text('utf8')).values()}
for ref in sorted(refs):
 name,obj=ref.split(':')
 if name=='Wrist':continue
 name+='.pretty'
 out=dest/'libraries'/name;out.mkdir(parents=True,exist_ok=True)
 orig=(lib/name/(obj+'.kicad_mod')).read_text('utf8')
 (out/(obj+'.kicad_mod')).write_text(wide(orig),'utf8')
 tab=tab.replace('${KICAD10_FOOTPRINT_DIR}/'+name,'${KIPRJMOD}/libraries/'+name)
(dest/'fp-lib-table').write_text(tab,'utf8')
path=dest/'Wrist_EMG16_R2.kicad_pcb'
s=path.read_text('utf8')
print(s.count('(width 0.12)'),wide(s).count('(width 0.12)'))
path.write_text(wide(s),'utf8')
