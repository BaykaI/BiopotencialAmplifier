"""Bench calculations for R3. Pure Python. No SPICE models or measured voltages."""
from pathlib import Path
import math, json, csv, itertools

ROOT = Path(__file__).resolve().parents[1]
def rows(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter=';'))

def pins(source):
    return {p['Ref']+'.'+p['Pin']: p['Net'] for p in rows(source) if p['Pin']}

main = pins(ROOT/'main/pins.csv')
charger = pins(ROOT/'charger/02_Assembly/pins.csv')
mv = json.loads((ROOT/'main/source/circuit.json').read_text(encoding="utf-8"))
cv = {p["Ref"]: p["Value"] for p in rows(ROOT/'charger/02_Assembly/positions.csv')}

def check(d, ref, expected):
    for pin, net in enumerate(expected.split(), 1):
        key = f'{ref}.{pin}'
        assert d[key] == net, (key, d[key], net)
for ref, expected in {
    'J3':'OUT GND', 'J2':'BAT+ GND','TH1':'NTC GND',
    'U1':'VIN ISET TS GND STAT PG VSET BAT+ GND',
    'U2':'UV_OK GND SENSE REF REF BAT+',
    'U3':'T_OK NTC COLD GND NTC HOT T_OK VTHERM',
    'Q1':'GATE BAT+ MID','Q2':'GATE OUT MID','Q3':'GATE GND BLEED',
    'Q4':'ENABLE GND GATE','Q5':'USB_OFF GND ENABLE','Q6':'T_OK GND TS_R',
    'D3':'VIN GND','D4':'USB_OFF GND','F1':'VBUS VIN',
    'R7':'VBUS USB_OFF','R8':'GATE BAT+','R9':'OUT BLEED','R10':'USB_OFF GND',
    'R11':'UV_OK ENABLE','R12':'BAT+ SENSE','R13':'SENSE GND','R14':'SENSE UV_OK',
    'R15':'VTHERM NTC','R16':'VTHERM COLD','R17':'COLD HOT','R18':'HOT GND',
    'R19':'VTHERM T_OK','R20':'TS TS_R','R21':'VIN VTHERM',
    'C4':'BAT+ GND','C5':'VTHERM GND','C6':'T_OK GND'
}.items():
    check(charger, ref, expected)
for ref, expected in {
    'J4':'VBAT GND','Q1':'GND BAT_SAFE VBAT','U5':'SW_BST GND FB_BST BAT_BST BAT_BST',
    'R508':'AVDD AVDD_MON','R509':'AVDD_MON GND','R510':'BAT_SAFE VBAT_ADC',
    'R511':'VBAT_ADC GND','R615':'PWDN_N GND','R609':'CS1 PWDN_N','R610':'CS2 PWDN_N',
    'C157':'DVDD GND','C257':'DVDD GND','C158':'DVDD GND','C258':'DVDD GND'
}.items():
    check(main, ref, expected)
assert [main['U9.'+str(i)] for i in [5,6,9]] == ['VBAT_ADC','AVDD_MON','DVDD']
assert main['U9.F4']=='DVDD'
for ref, expected in [('R508','120k'),('R510','120k'),('R509','4.7k'),('R511','4.7k'),
                      ('R615','4.7k'),('R609','10k'),('R610','10k'),('C157','1u'),('C257','1u'),
                      ('C158','10u'),('C258','10u')]:
    assert mv[ref]['value']==expected,ref
for i, v in enumerate(['330k','182k','2M70','10k0','10k0','8k25','11k8','47k0','10k0','1k00'],12):
    assert cv['R'+str(i)] == v,(i,v,cv['R'+str(i)])
assert [cv['R3'],cv['R4']]==['10k0','36k0']
assert [cv['C5'],cv['C6']]==['100n','100n']

# Nominal NTC table at 5 deg C intervals, SEMITEC 103AT series.
table = [27.28,22.05,17.96,14.69,12.09,10.,8.313,6.940,5.827,4.911]
def temperature(r):
    for i, (hi,lo) in enumerate(zip(table,table[1:])):
        if hi >= r >= lo: return 5*(i+math.log(r/hi)/math.log(lo/hi))
    raise ValueError(f'Outside 0...45 deg C: {r} kOhm')

def uv(a,b,f,v,voh_drop,vol):
    # kOhm and V. SENSE=(VBAT/a+Vout/f)/(1/a+1/b+1/f).
    k = 1+a/b+a/f
    return ((v*k + voh_drop*a/f)/(1+a/f), v*k - vol*a/f)

def temp_limit(a,b,c,upper,offset,ntc_ratio):
    results=[]
    for tap in [b+c,c]:
        ratio=tap/(a+b+c)+offset
        r=upper*ratio/(1-ratio)
        results.append([r,temperature(r/ntc_ratio)])
    return results

def span(a):
    a=list(a)
    return [round(min(a),5),round(max(a),5)]

def check_limits():
    # Worst independent directions, not a statistical guarantee.
    tol = [.99,1.01]
    uv_lo,uv_hi,hyst = [],[],[]
    for da,db,df,ref,offset,voh,vol in itertools.product(tol,tol,tol,[1.223,1.260],[-.016,.016],[0,.2],[0,.2]):
        # Sensitivity envelope includes comparator offset, hysteresis, drift allowance.
        falling,rising=uv(330*da,182*db,2700*df,ref+offset,voh,vol)
        uv_lo.append(falling)
        uv_hi.append(rising)
        hyst.append(rising-falling)
    tm=[]
    # 3.6 V lower rail for ratios, nominal R(T) curve scaled +/-3%, comparator error +/-25 mV.
    for pa,pb,pc,pu,ofs,ntc in itertools.product(tol,tol,tol,tol,[-.025,.025],[.97,1.03]):
        tm.append(temp_limit(10*pa,8.25*pb,11.8*pc,10*pu,ofs/3.6,ntc))
    nominal=temp_limit(10,8.25,11.8,10,0,1)
    # VTHERM passive load excluding microamp Iq.
    vt=5/(1+1/30.05+1/20)
    pmax=5.5**2/(4*9.9)
    sa_max=4.7*1.01/(120*.99+4.7*1.01)
    assert min(uv_lo)>3.0 and max(uv_hi)<4.06 and min(hyst)>.24
    assert min(x[0][1] for x in tm)>1.0 and max(x[1][1] for x in tm)<44.0
    assert 5.25*sa_max<.3
    return {
        'method':'Independent corners for engineering sensitivity only. Conditions in POWER_REVIEW.md.',
        'uv':{'fall_rise_nominal_V':uv(330,182,2700,1.242,0,0),'fall_V':span(uv_lo),
              'rise_V':span(uv_hi),'same_unit_hysteresis_V':span(hyst),
              'divider_uA_at_3V_off':3000/(330+1/(1/182+1/2700))},
        'ntc':{'order':'cold, hot, each [kOhm, C]', 'nominal':nominal,
               'cold_C':span(x[0][1] for x in tm),'hot_C':span(x[1][1] for x in tm),
               'rail_at_25C_5V':vt,'at_25C_mW':vt**2/40,'max_bound_mW':pmax,
               'rise_est_C_at_2mW_per_C':pmax/2,'gate_rc_ms':47*.1,
               'TS_enabled_V_excluding_Q6_drop':[.0365*9.9,.0395*10.1]},
        'charger':{'CC_mA_min_typ_max':[270/10.1,30.,330/9.9],'CV_full_V':[4.1*.992,4.1*1.008]},
        'saadc':{'factor':124.7/4.7,'U9.5_V_at_4.10':4.1*4.7/124.7,
                 'U9.6_V_at_4.99':4.99*4.7/124.7,'U9.5_max_V_at_4.20':4.2*sa_max,
                 'U9.6_max_V_at_5.25':5.25*sa_max,'tau_us':120*4.7/124.7,
                 'total_uA_dividers_at_4.10_4.99':9090/124.7},
        'start':{'CS_V_at_10uA_per_ADS_input_excl_GPIO':(4*.010*4.7+.010*10)*1.01,
                 'VIL_V_at_DVDD_2.8':.2*2.8,
                 'SET_tau_ms':49.9*4.7,'AVDD_5_tau_s':49.9*4.7*5/1000}
    }

if __name__ == '__main__':
    dst=Path(__file__).with_name('power.json')
    dst.write_text(json.dumps(check_limits(),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(dst.name, 'OK')

