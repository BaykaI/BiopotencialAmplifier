"""Check R1 wiring against the assembly CSVs, package Gerber X2/Excellon."""
import csv, json, zipfile, hashlib
from pathlib import Path

base = Path(__file__).resolve().parents[1]
def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, delimiter=';'))

def pins(side):
    return {f"{r['Ref']}.{r['Pin']}":r['Net'] for r in read(base/side/'02_Assembly'/'pins.csv')}

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def check_wiring():
    s, a = pins('segment'), pins('adapter')
    rows = read(base.parent/'wiring.csv')
    assert len(rows)==35
    signals = set()
    for r in rows:
        net = r['Цепь']
        dest = r['Переходник']
        assert r['Вход R7'] == r['Выход']
        if net=='Экран':
            header = r['Выход'].split('.')[0]
            key = r['Жила']
            assert a[dest] == a[header+'.19'] == a[header+'.20'] == key
        else:
            assert s[r['Контакт']+'.1'] == s[r['Пайка сегмента']+'.1'] == net
            key = r['Узел']+net if net!='BIAS' else net
            assert a[dest] == a[r['Выход']] == key
            if net=='BIAS':
                assert r['Узел']=='CH01' and r['Выход']=='J1.18'
        assert key not in signals
        signals.add(key)
    assert signals == set(a.values()) - {'N/C'}
    assert {x for x in a if a[x]=='N/C'} == {'J1.17','J2.17','J2.18','MH1.','MH2.','MH3.','MH4.'}
    print('35/35 harness connections correspond to the adapter and segment, 3 NC verified.')

def pack(side):
    root = base/side
    board, = root.glob('*.kicad_pcb')
    code = board.stem
    verify = root/'04_Verification'
    report = json.loads((verify/'X2-check.json').read_text('utf8'))
    drawing = json.loads((verify/'drawing.json').read_text('utf8'))
    assert digest(board)==report['sha256']
    assert drawing['code']==code and drawing['fields_2_26'] and not drawing['geometry'] and not drawing['terminology']
    for extension in ('.pdf','.png'):
        assert (base.parent/'KD'/(code+extension)).stat().st_size>10000
    files = sorted((root/'01_Gerber').glob('*'))
    assert len(files)==10 and {p.suffix for p in files} == {'.drl','.gbl','.gbo','.gbs','.gbrjob','.gm1','.gtl','.gto','.gts'}
    assert sorted(p.name for p in files if p.suffix=='.drl') == [code+'-NPTH.drl', code+'-PTH.drl']
    archive = root/(code+'.zip')
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p,p.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for p in files:
            assert z.read(p.name)==p.read_bytes()
    print(archive.name,len(files),'files verified',digest(archive))
    (verify/'SHA256.txt').write_text(''.join(f"{digest(p)}  {p.relative_to(root).as_posix()}\n" for p in [board,archive,*files]),'utf8')

if __name__=='__main__':
    check_wiring()
    for name in ['segment','adapter']:
        pack(name)

