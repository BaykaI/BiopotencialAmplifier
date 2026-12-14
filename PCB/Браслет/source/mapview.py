from pathlib import Path
import math,csv,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Circle,FancyBboxPatch
root=Path(__file__).resolve().parents[1]
parts=json.load(open(root/'source/circuit.json',encoding='utf8'))
fig=plt.figure(figsize=(10.8,7.6));ax=fig.add_axes([0,0,1,1]);ax.set_xlim(0,54);ax.set_ylim(38,0);ax.set_axis_off()
def box(x,y,w,h,fc,ec='none',rad=.08,yu=1):
 ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0,rounding_size='+str(rad),facecolor=fc,edgecolor=ec,lw=.6,zorder=yu))
def label(x,y,t,k=8,color='#e7f2ef',ang=0):
 ax.text(x,y,t,fontsize=k,ha='center',va='center',color=color,rotation=ang,zorder=5,family='DejaVu Sans')
box(27,19,54,38,'#15534d',rad=1.5)
box(51.5,19,5,37.36,'#416558',rad=.65)
with (root/'pins.csv').open(encoding='utf-8-sig')as f:
 for r in csv.DictReader(f,delimiter=';'):
  sx,sy=float(r['Pad_W_mm']),float(r['Pad_H_mm'])
  if int(r['Rotation_deg'])%180:sx,sy=sy,sx
  x,y=float(r['X_mm']),float(r['Y_mm'])
  box(x,y,sx,sy,'#f4cb7d' if r['Ref'][0]in 'JT'else '#cad8d3',yu=2)
  if r['Ref']in('J1','J2'):
   label(x,y,('%02d'%((int(r['Ref'][-1])-1)*8+int(r['Net'][4:-1])))+r['Net'][-1],5,'#18292a')
for ref,d in parts.items():
 x,y=d['x'],d['y'];w,h,z=d['box']
 if not z:
  if ref.startswith('FID'):ax.add_patch(Circle((x,y),.5,color='#eed396'))
  continue
 col={'C':'#b29670','R':'#252b33','L':'#545c68','F':'#475159','Y':'#b7bfc6'}.get(ref[0],'#202a32')
 box(x,y,w,h,col,'#1c3439',yu=3)
 if ref in ['U1','U2']:
  label(x,y-1.6,ref,10);label(x,y,'ADS1299',13);label(x,y+1.55,'CH 01–08' if ref=='U1' else 'CH 09–16',8)
  ax.add_patch(Circle((x-4,y-4),.28,color='#b3bfc1',zorder=4))
 elif ref=='U9':
  box(x-2.5,y,10.6,13.7,'#c7cecb','#93aa9c',.4,4)
  label(x-2.5,y-2.5,'Fanstel',10,'#19272d');label(x-2.5,y,'BT40',18,'#19272d');label(x-2.5,y+1.9,'nRF5340',9,'#19272d');label(x+5.25,y,'Антенна BLE',10,ang=90)
 elif ref[0]in'ULYQ' or ref=='D1':label(x,y,ref,8,'#202a32' if ref=='Y1'else '#e7f2ef',90 if w<h else 0)
for x,y,t in [(1.48,19,'B'),(36.9,36.2,'+'),(39.9,36.2,'−'),(42,36.15,'V'),(43.5,36.15,'C'),(45,36.15,'D'),(46.5,36.15,'R'),(48,36.15,'G')]:label(x,y,t,7,'#162a2b')
label(51.5,5.8,'RF',9);label(51.5,31.7,'RF',9)
fig.savefig(root/'review'/'placement.png',dpi=138,facecolor='white')

