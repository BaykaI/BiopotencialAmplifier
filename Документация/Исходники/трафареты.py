"""Экспорт верхнего слоя пасты для комплектаций отладочной платы ADS1299 R8.
Входной GTP из KiCad 10 с X2 и независимыми вспышками D03. Остальные форматы отклоняются.
"""
from pathlib import Path
import collections, csv, re, sys

def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return {r["Ref"] for r in csv.DictReader(f)}

def flashes(text, selected=None):
    assert "%TF.FileFunction,Paste,Top*%" in text and "%FSLAX46Y46*%" in text
    assert re.search(r"G3[67]\*|%LPC|%SR|%AB",text) is None
    aperture=part=None
    out=[]
    acc=collections.Counter()
    for line in text.splitlines():
        if line.startswith("D") and line.endswith("*"):
            assert re.fullmatch(r"D[1-9]\d+\*",line)
            aperture=line
        if line.startswith("%TO.C,"):
            part=line[6:-2]
            if selected is not None and part not in selected:continue
        if line.startswith("%TD*%"):part=None
        if line.startswith(("X","Y")) or re.search("D0[123]\\*$",line):
            assert aperture and part and re.fullmatch(r"X-?\d+Y-?\d+D03\*",line)
            if selected is not None and part not in selected:continue
            acc[part,aperture,line]+=1
        out.append(line)
    assert sum(acc.values())==sum(l.endswith("D03*") for l in out)
    return acc,"\n".join(out)+"\n"

base=Path(__file__).resolve().parents[2]/"К изготовлению"/"Отладочная"/"Монтаж"
raw=Path(sys.argv[1]).read_text("utf8")
full,_=flashes(raw)
assert len(full)==sum(full.values())==1152
expected=rows(base/"pos_all_smd.csv")
dnp={"R263","R265","R363","R365","R463","R465","R507"}
assert {a for a,_,_ in full}==expected|dnp
variants={"32CH":"all","16CH":"stage1","ADD_17-32":"stage2"}
result={}
for tag,bom in variants.items():
    use=rows(base/f"pos_{bom}_smd.csv")
    acc,s=flashes(raw,use)
    f=base/("ADS1299_R8_"+tag+"-F_Paste.gtp")
    f.write_text(s,encoding="utf8",newline="\n")
    check,_=flashes(f.read_text("utf8"))
    assert check==acc and {r for r,_,_ in check}==use and not use&dnp
    assert not (check-full)
    result[tag]=check
    print(tag,len(use),sum(check.values()))
assert result["32CH"]==result["16CH"]+result["ADD_17-32"]
