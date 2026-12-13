"""Пересборка документации из текущих файлов R3. Запускать без режима -O."""
from design import *
from graphics import Drawing
import main, charger
from parts import printlist
import hashlib

def verify(d,refs):
    path=BASE/(d.base+'Э3.pdf')
    with pdf.open(path)as doc:
        parts=[]
        for i,page in enumerate(doc,1):
            raw=page.get_text()
            expected={d.label(k) for (k,p),(sheet,x,y,n) in d.drawn.items()if sheet==i}
            printed=set(re.findall(r'(?<![A-Z0-9_])(?:A|C|DA|DD|FU|G|HL|L|R|RK|VD|VT|X|XS|XP)\d+(?![A-Z0-9_])',raw))
            assert expected<=printed,(i,expected-printed)
            parts.extend(expected)
        raw='\n'.join(page.get_text()for page in doc)
        missing=[s for s in {n for pp in d.pins.values()for n in pp.values()if n} if s not in raw]
        assert not missing,missing
    assert len(set(parts))==len(parts)
    gaps=N.check_refs(parts,refs)
    assert not gaps,gaps
    return len(parts)
def run(board):
    d=Design(board)
    netcount=d.check_eda()
    q=Drawing(d,4 if board=='main' else 1)
    if board=='main':main.build(q)
    else:charger.build(q)
    q.finish()
    refs,terms=printlist(d)
    checked=verify(d,refs)
    # Учитываем файлы проекта R3, исключая временные копии для независимых проверок.
    sources=list(d.root.glob('*.kicad_sch'))
    if board=='main':
        for folder in ['AFE1','AFE2','Digital','Power']:
            child,=(d.root/folder).glob('*.kicad_sch')
            sources.append(child)
    meta=dict(assembly=d.base,schematic=d.base+'Э3',parts_list=d.base+'ПЭ3',
              positions=checked,values_checked=len(d.bom),logical_pins=netcount,net_labels=len({v for z in d.pins.values()for v in z.values()if v}),
              layout=d.checks,parts_list_lint=terms,
              input_sha256={f.relative_to(BASE.parent).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()for f in
                [d.path/'pins.csv', d.path/'BOM.csv', *sorted(d.root.glob('BT40.json')), *sorted(sources)]})
    assert all(not x['layout']for x in d.checks),d.checks
    (BASE/(board+'_checks.json')).write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(board,'Проверено',checked,'позиций и',netcount,'выводов')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Для сборки требуются активные проверки assert')
    (BASE/'preview').mkdir(exist_ok=True)
    for board in sys.argv[1:] or ['main','charger']:run(board)
