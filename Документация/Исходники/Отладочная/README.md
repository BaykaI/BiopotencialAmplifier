# Исходные данные и проверка R8

Команды ниже выполняются из подкаталога R8 [подготовленной рабочей копии](../README.md). Для выпуска применены KiCad 10.0.7 с библиотеками символов и 3D-моделей, Python 3.12, NumPy, Matplotlib, ReportLab, PyMuPDF, Poppler (pdftoppm), Shapely 2.x, шрифт GOST_BU.ttf и скрипты [gost-drafting](https://github.com/BaykaI/ClaudeGOST) из пользовательского каталога Codex. Переменная ESKD_FONT указывает на чертёжный шрифт, KICAD10_SYMBOL_DIR — на каталог символов.

## Схемы и перечни

В components.json хранятся состав и соединения, в division.json — группы позиций спецификации. Базовые обозначения изделий и ревизия указаны в designations.py.

```powershell
$env:SCHEMES_OUTPUT = (Resolve-Path KD).Path
python drawing-source/single_sheet.py --check
python drawing-source/schemes.py
python drawing-source/pe3.py
python drawing-source/assembly.py
```

Последняя команда также формирует BOM_R8.csv и NETS_R8.csv в SCHEMES_OUTPUT. Перед заменой корневых файлов сравнить их содержимое. После сверки оставить в KD только PDF и изображения листов. Программные схемы строятся непосредственно по компонентам и соединениям.

## Сборочные документы

```powershell
python drawing-source/spec.py
python drawing-source/spec_board.py
python drawing-source/copper.py copper.json
python drawing-source/plate.py copper.json
python drawing-source/book.py
```

Полный СБ из четырёх листов выпускается [общим генератором](../README.md) в копии репозитория. Для отладки первых двух листов в подготовленном дереве R8 выполните `python drawing-source/sb.py --out ../ПробаСБ`. Команда book.py берёт полный СБ из KD.

Сборочный чертёж узла читает штатную модель GLB. Для разреза платы используется стек проекта KiCad. Проводящие слои берутся из Д33. Промежуточный copper.json нужен только для построения листов. Утилита x2parse.py рассчитана на подмножество X2 и Excellon в данном архиве. Применение к другому формату требует проверки поддерживаемых команд. При повторном экспорте Д33 меняются контрольные суммы. Обновить Д33-УЛ, чертёж платы, единый PDF и манифесты.

## Трёхмерная сборка

В проекте сохранены две местные габаритные модели. Их создаёт envelopes.py с build123d 0.13. Остальные части берутся из KICAD10_3DMODEL_DIR. Базовые команды KiCad для сборки на 32 канала приведены ниже.

```powershell
kicad-cli pcb export glb --no-dnp --subst-models --include-pads --include-silkscreen -o ADS1299_R8.glb ADS1299_R8.kicad_pcb
kicad-cli pcb export step --no-dnp --subst-models -o МГТУ.468731.362_R8.step ADS1299_R8.kicad_pcb
python drawing-source/viewer.py
```

Для первого этапа в копии проекта при экспорте скрыты 3D-модели всех 140 позиций pos_stage2.csv. Для исполнения с расстоянием между рядами 22,86 мм в другой копии задано локальное смещение модели J6 по X на −2,54 мм. После поворота корпуса это соответствует Y = 72,14 мм на плате. Координаты отверстий, площадок и самого посадочного места в обеих копиях сохранены. Для просмотра в браузере viewer.py использует полный GLB и перечень второго этапа.

## Проверка выпуска

В Python из KiCad с NetworkX, Shapely 2.x и [pcb-routing-split](https://github.com/BaykaI/ClaudePCB) выполнить `python drawing-source/verify_release.py`. Путь к скриптам навыка можно задать в PCB_SCRIPTS. Проверка рассчитана на конкретную ревизию и запускается с включёнными assert. Она сверяет контрольную сумму проекта, отчёт DRC, состав и координаты трёх вариантов моделей, физическую связность X2 и сверловку с площадками и цепями. Повторный запуск самого DRC выполняется отдельно.

```powershell
kicad-cli pcb drc --refill-zones --format json --severity-all -o drc-repeat.json ADS1299_R8.kicad_pcb
```

В verification.json раздел geometry относится к однократному переносу из R7_fixed. SHA-256 исходной платы указан в поле input. Для сравнения с опубликованной R7 см. таблицу в [описании выпуска](../../Отладочная/README.md).
