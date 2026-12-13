"""Ведомость монтажа R8 и перечень связей для сравнения с печатной платой."""
import csv, json
from collections import Counter
import re
from pathlib import Path
from parts import items, pname, pins, values
from designations import OUTPUT, REVISION
from pe3 import expand, read_items, SOURCES, T
read_items()
out=OUTPUT
fp={r:items[r]['footprint'] for r in values}
stages={r:items[r]['stage'] for r in values}
assert set(stages)==set(values)==set(fp)
assert Counter(stages.values())=={'1': 216, '2': 140, 'DNP': 8}
with (out/f'BOM_{REVISION}.csv').open('w',encoding='utf-8-sig',newline='')as f:
    wr=csv.writer(f,delimiter=';',lineterminator='\n')
    wr.writerow(['Позиция KiCad','Позиция Э3','Номинал KiCad','Тип или артикул','Примечание ПЭ3','Посадочное место','Этап монтажа','Установить, шт.'])
    for ref in sorted(values,key=lambda r:T.refkey(pname(r))):
        name,note=SOURCES[pname(ref)]
        if isinstance(name,tuple):name=name[0]
        if ref.startswith('C'):
            assert name.startswith(('CL','GRM'))
            assert SOURCES[pname(ref)][0][1]==values[ref][:-1].replace('.',',')+' '+dict(n='нФ',u='мкФ',p='пФ')[values[ref][-1]]
        if ref.startswith('R'):
            assert SOURCES[pname(ref)][0][1]==values[ref].split(' ')[0].replace('.',',').replace('k',' кОм').replace('R',' Ом')
        assert ('не уст.' in note)==(stages[ref]=='DNP')
        wr.writerow([ref,pname(ref),values[ref],name,note,fp[ref],stages[ref],int(stages[ref]!='DNP')])
with (out/f'NETS_{REVISION}.csv').open('w',encoding='utf-8-sig',newline='')as f:
    wr=csv.writer(f,delimiter=';',lineterminator='\n')
    wr.writerow(['Позиция KiCad','Позиция Э3','Вывод','Цепь'])
    for ref in sorted(pins,key=lambda r:T.refkey(pname(r))):
        for n in sorted(pins[ref]):
            wr.writerow([ref,pname(ref),n,pins[ref][n] or 'N/C'])
print('Этапы',Counter(stages.values()),sum(map(len,pins.values())))
