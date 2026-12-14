"""Static R3 corners. All voltages in V, resistor values in kohm. This does not model thermal lag, U3 POR or plug transients."""
import csv, json, math
from pathlib import Path
from itertools import product

root=Path(__file__).resolve().parents[1]
with (root/'02_Assembly/positions.csv').open(encoding='utf-8-sig',newline='') as f:
    parts={i['Ref']:i['Value'] for i in csv.DictReader(f,delimiter=';')}
assert [parts[f'R{i}']for i in range(7,22)]==['1k00','47k0','1k00','47k0','47k0','330k','182k','2M70','10k0','10k0','8k25','11k8','47k0','10k0','1k00']
assert parts['U2']=='TLV3012BIDBVR' and parts['U3']=='TLV7042DDFR'
assert parts['TH1']=='103AT-2'
tolerance=(.985,1.015)  # 1% at 25C, plus a 0.5% drift budget
def bounds(xs):
    return [round(min(xs),5),round(max(xs),5)]

def trip(a,b,c,ref,vol,droop):
    k,h=330*a/(182*b),330*a/(2700*c)
    return ref*(1+k+h)-h*vol,(ref*(1+k+h)+h*droop)/(1+h)

# TI TLV3012B, table 6.9. Reference limits, <=9 mV input offset,
# 8 mV hysteresis (entire value counted each way), 4 mV residual model budget.
# Maximum rail error at 5 V, 5 mA used as an assumption at battery voltage.
uv=[trip(a,b,c,ref+err,vol,drop) for a,b,c,ref,err,vol,drop in
    product(*([tolerance]*3),[1.223,1.260],[-.021,.021],[0,.2],[0,.2])]
uv_nom=trip(1,1,1,1.242,0,0)
up,down=map(bounds,zip(*uv))
# One physical unit has a fixed board and reference. Allow errors with
# opposite polarities in the two directions to bound the actual gap.
gap=min(trip(a,b,c,ref-.021,.2,.2)[0]-trip(a,b,c,ref+.021,.2,.2)[1]
        for a,b,c,ref in product(*([tolerance]*3),[1.223,1.260]))
assert up[0]>down[1] and up[1]<4.0672
# SEMITEC AT, resistance table, 103AT. Log interpolation is a model.
table=[27.28,22.05,17.96,14.69,12.09,10,8.313,6.940,5.827,4.911]
def temperature(r):
    for n,(a,b) in enumerate(zip(table,table[1:])):
        if a>=r>=b:
            return 5*(n+math.log(a/r)/math.log(a/b))
    raise ValueError(r)

def window(r15,r16,r17,r18,err):
    # The COLD and HOT outputs are open-drain, in parallel.
    a,b,c=10*r16,8.25*r17,11.8*r18
    cold=(b+c)/(a+b+c)+err
    hot=c/(a+b+c)+err
    return tuple(10*r15*t/(1-t) for t in (cold,hot))

def sweep(v):
    # TI TLV7042, table 5.9. Vio 8 mV, VHYS 25 mV,
    # residual 7 mV for input bias, gain error, CMRR, supply and unmodelled effects.
    # +/-3% resistance versus table is a design/acceptance assumption.
    w=[window(*x)for x in product(*([tolerance]*4),[-.04/v,.04/v])]
    c,h=map(bounds,zip(*w))
    assert c[1]<table[0]*.97 and h[0]>table[-1]*1.03
    ct,ht=[bounds([temperature(x/e)for x,e in product(r,[.97,1.03])])for r in [c,h]]
    return dict(VTHERM_min=v,cold_kohm=c,hot_kohm=h,cold_C=ct,hot_C=ht)

def supply(vin):
    # Low-end estimate, TH1 shorted, T_OK low, U3 draws assumed 5 uA
    return round((vin-1.015*.005)/(1+1.015/.985*(1/10+1/30.05+1/47)),5)
assert supply(4.70)>4 and supply(2.80)>2.30
nom=window(1,1,1,1,0)
ts=[.0365*9.85,.0395*(10.15+.100)]  # Q6 on-resistance <=100 ohm assumed
assert .232<min(ts)<max(ts)<.83
result=dict(
    assumptions='Conditional static estimates only. See README for limits and acceptance tests.',
    UVLO=dict(nominal_rise_V=round(uv_nom[0],5),nominal_fall_V=round(uv_nom[1],5),
        rise_V=up,fall_V=down,separation_across_units_V=round(up[0]-down[1],5),min_separation_fixed_parts_V=round(gap,5),
        min_Q4_gate_V=round(down[0]-.2,5),
        max_R8_dc_uA_at_4V2=round(4200/(47*.985),3)),
    VTHERM=dict(low_at_VIN_4V7=supply(4.70),low_at_VIN_2V80=supply(2.80),R21C5_us_nominal=100,R19C6_ms_nominal=4.7),
    TH1=dict(nominal_cold_hot_kohm=[round(x,5)for x in nom],
        nominal_cold_hot_C=[round(temperature(x),3) for x in nom],normal=sweep(4),brownout=sweep(2.30),
        power_mW_max_5V25=round(5.25**2/(4*9.85),4),self_heating_C_at_2mW_per_K=round(5.25**2/(8*9.85),4)),
    TS_enabled_V=ts,TS_open_V=[2.3,2.9])
(root/'04_Verification/limits.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
print(json.dumps(result,indent=2))

