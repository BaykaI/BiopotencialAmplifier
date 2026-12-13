from pathlib import Path
for part in ['base','adc','dig','psu']:
 exec(compile(Path(__file__).with_name('wr_'+part+'.py').read_text('utf8'),'wr_'+part+'.py','exec'))
begin(1,'','Общие данные','Листы электрической схемы','A3')
titlebar('ЭМГ · 16 каналов · R3','Рабочая схема наручного усилителя биопотенциалов. Прототип для стендовой отладки.')
section('Функциональные листы',24,33)
for j,m in enumerate(sheets[:-1]):
 x,y=25,48+30*j;w,h=120,19
 name=str(m['ii'])+'   '+m['label']
 v=f'(sheet(at {xy(x,y)})(size {xy(w,h)})(exclude_from_sim no)(in_bom yes)(on_board yes)(dnp no)'+stroke(.42)+'(fill(color 0 0 0 0))'+f'(uuid "{m["id"]}")'
 v+=prop('Sheetname',name,x+4,y+5,False,'left',2.45,True)
 v+=prop('Sheetfile',m['filename'],x,y+h+1,True,'left',1.8)
 v+=f'(instances(project "{schname}" (path "/{rootid}" (page "{m["ii"]}")))))'
 items.append(v)
 text(m['caption'],x+4,y+13,1.9)
section('Общие цепи',158,33)
for i,(a,b,c) in enumerate([('DVDD, AVDD, GND','Питание цифровой и аналоговой частей','2–5'),('SCK, MOSI, MISO','Шина данных АЦП','2–4'),('CS1, CS2','Выбор преобразователя','2–4'),('DRDY1, DRDY2','Готовность данных','2–4'),('CLK1, CLK2','Тактирование от общего генератора','2–4'),('START, RESET_N, PWDN_N','Управление преобразованием','2–4'),('BIAS_PAD','Выход общего электрода J3','2'),('SWCLK, SWDIO, MCU_RESET_N','Интерфейс отладки J5','4'),('VBAT, BAT_SAFE','Питание от аккумулятора','4–5')]):
 y=52+11*i
 text(a,158,y,1.8);text(b,223,y,1.8);text(c,307,y,1.8)
for x,t in [(158,'Цепь'),(223,'Назначение'),(303,'Листы')]:text(t,x,42,1.95,'left',True)
line(157,47,318,47)
section('Монтажные реперы',158,153)
for j in range(3):fid('FID'+str(j+1),217+j*24,155)
section('Указания',24,172)
for k,t in enumerate(['Позиционные обозначения соответствуют исходному файлу платы R3.','Одинаковые метки соединяют цепи на одном и разных листах.','Суффикс _M обозначает сторону контроллера у последовательного резистора.','Крестом отмечены свободные выводы. Номиналы приведены по перечню.','Проверять на стенде с имитатором сигналов. Схема опытная.']):text(t,24,182+k*8,1.87)
assert set(D)==set(placed),set(D)^set(placed)
print(len(placed),'symbols',collections.Counter(placed.values()))
def sym(a,b):return '(symbol '+q(a)+b+')'
meta='(version 20250114)(generator "eeschema")(generator_version "10.0")'
for m in sheets:
 product=f'(kicad_sch\n{meta}\n(uuid "{m["id"]}")(paper "{m["paper"]}")\n'
 product+=f'(title_block(title "{title}")(rev "R3")(comment 1 "{code}")(comment 2 "Схема электрическая принципиальная"))\n'
 product+='(lib_symbols\n'+'\n'.join(sym('WristEMG:'+k,v)for k,v in m['lib'].items())+')\n'
 product+='\n'.join(m['items'])+'\n'
 if m['ii']==1:product+='(sheet_instances(path "/" (page "1")))\n'
 product+='(embedded_fonts no)\n)\n'
 f=dest/m['filename'];f.parent.mkdir(exist_ok=True,parents=True);f.write_text(product,'utf8',newline='\n')
(dest/'WristEMG.kicad_sym').write_text('(kicad_symbol_lib\n'+meta+'\n'+'\n'.join(sym(k,v)for k,v in alllib.items())+'\n)\n','utf8',newline='\n')
(dest/'sym-lib-table').write_text('(sym_lib_table\n (version 7)\n  (lib (name "WristEMG") (type "KiCad") (uri "$'+'{KIPRJMOD}/WristEMG.kicad_sym") (options "") (descr "Wrist EMG16 R3"))\n)\n','utf8',newline='\n')
wks=runpy.run_path(str(Path.home()/'.codex/skills/gost-drafting/scripts/kicad_wks.py'))
wks['build']().dump(dest/'ESKD_R3.kicad_wks')
pro=json.loads((main/(schname+'.kicad_pro')).read_text('utf8'))
pro['schematic']['page_layout_descr_file']='ESKD_R3.kicad_wks'
(dest/(schname+'.kicad_pro')).write_text(json.dumps(pro,ensure_ascii=False,indent=2),'utf8')
shutil.copy2(main/'fp-lib-table',dest/'fp-lib-table')
shutil.copytree(main/'Wrist.pretty',dest/'Wrist.pretty',dirs_exist_ok=True)
if 'install' in sys.argv:
 for f in [*(m['filename']for m in sheets),'WristEMG.kicad_sym','sym-lib-table','ESKD_R3.kicad_wks']:
  p=main/f;p.parent.mkdir(exist_ok=True,parents=True)
  shutil.copy2(dest/f,p)

