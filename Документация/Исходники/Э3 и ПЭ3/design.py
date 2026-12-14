"""Электрические связи и имена R3. Востребованы KiCad CLI, gost-drafting и библиотека ГОСТ."""
from pathlib import Path
import math, collections, csv, json, os, re, sys, shutil, tempfile, subprocess
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parents[1]
SKILLS = Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))/"skills"
sys.path.insert(0,str(SKILLS/"gost-drafting"/"scripts"))
os.environ.setdefault("ESKD_FONT","C:/Windows/Fonts/GOST_BU.ttf")
os.environ["MPLBACKEND"]="Agg"
# Дата выпуска R3 для воспроизводимой метки времени Matplotlib.
os.environ.setdefault("SOURCE_DATE_EPOCH","1797120000")
import eskd as E, ugo as U, normcheck as N, textdocs as T
import matplotlib
import pymupdf as pdf
matplotlib.rcParams["pdf.fonttype"]=42
matplotlib.rcParams["pdf.compression"]=9
assert E.FONT_IS_GOST, "Укажите ESKD_FONT в окружении"
ASSEMBLY={"main":"МГТУ.468731.373","charger":"МГТУ.436431.375"}
TITLE={"main":"Усилитель биопотенциалов\nнаручный","charger":"Устройство зарядное"}
MAPPING={"FB":"L","TP":"X","Q":"VT","U":"DA","D":"VD","Y":"G","F":"FU","J":"X","TH":"RK"}
def pos(board,k):
    if k=="FB1":return "L2"
    if board=="main" and k=="U9":return "A1"
    if board=="main" and k=="U8":return "DD8"
    if board=="charger" and k=="J1":return "XS1"
    if board=="charger" and k=="J2":return "XP2"
    p,i=re.fullmatch(r'([A-Z]+)(\d+)',k).groups()
    return MAPPING.get(p,p)+i
def readcsv(path):
    with open(path,encoding='utf-8-sig',newline='')as f:return list(csv.reader(f,delimiter=';'))[1:]
def writecsv(file,rows):
    with open(BASE/file,'w',encoding='utf-8-sig',newline='')as f:csv.writer(f,delimiter=';',lineterminator='\n').writerows(rows)
def normval(v):
    for pre,s in [('MHz',' МГц'),('uH',' мкГн'),('k',' кОм'),('R',' Ом'),('M',' МОм'),('u',' мкФ'),('n',' нФ'),('p',' пФ'),('mA',' мА')]:
        if v.endswith(pre) and re.fullmatch(r'[\d.]+',v[:-len(pre)]):return v[:-len(pre)].replace('.',',')+s
    return {'2M70':'2,7 МОм','8k25':'8,25 кОм','11k8':'11,8 кОм','4u7/16V':'4,7 мкФ','47p/50V':'47 пФ','1k00':'1 кОм','47k0':'47 кОм','5k10':'5,1 кОм','10k0':'10 кОм','36k0':'36 кОм','220R@100MHz':'220 Ом'}.get(v,v)

class Design:
    def __init__(self,board):
        self.board=board
        self.root=BASE.parent/board
        self.path=self.root/('02_Assembly' if board=='charger' else '')
        self.base=ASSEMBLY[board]
        self.title=TITLE[board]
        self.pins=collections.defaultdict(dict)
        self.nets={}
        for k,p,n,*_ in readcsv(self.path/'pins.csv'):
            if not p or k.startswith('FID'): continue
            assert p not in self.pins[k] or self.pins[k][p]==n
            self.pins[k][p]=n
        self.bom={}
        for row in readcsv(self.path/'BOM.csv'):
            if not row:continue
            if board=='main':
                ref,qty,v,mpn,fp=row
                brand=''
            else:
                ref,qty,v,brand,mpn,fp,*_=row
            refs=re.findall('[A-Z]+[0-9]+',ref)
            if refs:assert len(refs)==int(qty),row
            for k in refs:
                if k.startswith("FID"):continue
                assert k in self.pins,k
                assert k not in self.bom,k
                self.bom[k]=(v,mpn,fp,brand)
        assert not [k for k in self.pins if k not in self.bom and not k.startswith(('J','TP'))]
        self.pname={k:pos(board,k) for k in self.pins}
        assert len(set(self.pname.values()))==len(self.pins)
        for suff in ['Э3','ПЭ3']:assert not N.check_code(self.base+suff)
        self.drawn={}
        self.pages=[]
        self.titles=[]
        self.checks=[]
    def label(self,k):return self.pname[k]
    def val(self,k):return normval(self.bom[k][0])
    def net(self,k,p):return self.pins[k][str(p)]
    def used(self,k,p,page,x,y,net=None):
        p=str(p)
        actual=self.net(k,p)
        if net is not None:assert net==actual,(k,p,net,actual)
        assert (k,p) not in self.drawn,(k,p)
        self.drawn[k,p]=(page,x,y,actual)
        return actual
    def check_all(self):
        missing={(k,p) for k in self.pins for p in self.pins[k]}-self.drawn.keys()
        assert not missing,sorted(missing)
        return len(self.drawn)
    def check_eda(self):
        cli=os.environ.get('KICAD_CLI') or shutil.which("kicad-cli") or "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'nets.xml'
            sch,=list(self.root.glob('*R3.kicad_sch' if self.board=='main' else '*.kicad_sch'))
            subprocess.run([cli,'sch','export','netlist','--format','kicadxml','-o',str(target),str(sch)],check=True)
            data=ET.parse(target)
        # На основной плате в BOM есть точные библиотечные имена посадочных мест.
        # Для зарядного устройства поле корпуса содержит описательный текст.
        symbols={c.attrib['ref']:c for c in data.findall('./components/comp') if not c.attrib['ref'].startswith('FID')}
        assert set(symbols)==set(self.pins),set(symbols)^set(self.pins)
        for k,(v,_,fp,_) in self.bom.items():
            value=symbols[k].findtext('value')
            assert value==v,(k,value,v)
            if self.board=='main':
                footprint=symbols[k].findtext('footprint')
                assert footprint==fp,(k,footprint,fp)
        eda={}
        for nd in data.findall('./nets/net'):
            name=nd.attrib['name'].split('/')[-1]
            if name.startswith('unconnected-'):name=''
            for e in nd.findall('node'):
                k,p=e.attrib['ref'],e.attrib['pin']
                if k.startswith('FID') or not p:continue
                assert eda.setdefault((k,p),name)==name
        expected={(k,p):n for k,pp in self.pins.items() for p,n in pp.items()}
        diffs=[(k,expected.get(k),eda.get(k)) for k in eda.keys()|expected.keys() if expected.get(k)!=eda.get(k)]
        assert not diffs,diffs
        return len(eda)
    def cross(self):
        out=[['KiCad','Э3 / ПЭ3','Вывод','Цепь','Лист Э3','X, мм','Y, мм']]
        for (k,p),(sheet,x,y,n) in sorted(self.drawn.items(),key=lambda z:T.refkey(self.label(z[0][0]))):
            out.append((k,self.label(k),p,n or 'Не подключён',sheet,round(x,3),round(y,3)))
        writecsv(self.board+'_pins.csv',out)
def seal(doc,code,title,toc,printing=True):
    with pdf.open(doc) as raw:
        assert len(toc)==len(raw)
        raw.set_metadata({'title':code+'   '+title.replace('\n',' '),'subject':'Wrist EMG-16 R3'})
        raw.set_toc([[1,s,i] for i,s in enumerate(toc,1)])
        for _,_,i,info in raw.get_toc(simple=False):
            raw.xref_set_key(info['xref'],'A',f"<</S/GoTo /D[{raw[i-1].xref} 0 R /Fit]>>")
        raw.xref_set_key(raw.pdf_catalog(),'OpenAction',f"[{raw[0].xref} 0 R /Fit]")
        blob=raw.tobytes(garbage=4,deflate=True,no_new_id=True)
    doc.write_bytes(blob)
    with pdf.open(doc)as d:
        for i,p in enumerate(d,1):
            units=72/25.4
            w,h=p.rect.width/units,p.rect.height/units
            graph='ПЭ3' not in code
            assert abs(w-(594 if graph else 210))<.05 and abs(h-(420 if graph else 297))<.05
            rec=[]
            for block in p.get_text('dict')['blocks']:
                for line in block.get('lines',[]):
                    st=''.join(obj['text'] for obj in line['spans'])
                    if code in st:
                        rec.append(tuple(v/units for v in line['bbox']))
            assert any(r[0]>w-143 and r[1]>h-61 for r in rec),(i,code,rec)
            assert any(r[0]<90 and r[1]<20 for r in rec)==graph,(i,code,rec)
            if printing:p.get_pixmap(dpi=144 if not graph else 112,colorspace=pdf.csGRAY).save(BASE/'preview'/f'{code}_{i}.png')
