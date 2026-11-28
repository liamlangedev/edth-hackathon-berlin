import json, math, trimesh, numpy as np
L = lambda n: trimesh.load(f'out/{n}.stl')
idx = json.load(open('out/index.json'))
rows = []
for n in idx['parts']:
    if n.startswith('12_'): continue
    m = L(n); k = 2 if n in ('07_steuerklappe', '11_klappenlager') else 1
    rows.append((n, m.volume/1000*1.24*0.9*k, m.center_mass[2]))
comp = {'ref_servo_X': 9, 'ref_servo_Y': 9, 'ref_servo_R': 9, 'ref_esp32': 10, 'ref_cc1101_433mhz': 5,
        'ref_elko_4700uF': 9, 'ref_fallschirm_paket': 15, 'ref_auswurffeder': 3}
for n, g in comp.items(): rows.append((n, g, L(n).center_mass[2]))
rows += [('Kabel/Jumper', 8, 190), ('Stahlstift 3x75 in Stange', 4.2, -22), ('Antennendraht', 1, 360)]
m0 = sum(r[1] for r in rows); cg0 = sum(r[1]*r[2] for r in rows)/m0
# Barrowman (Nase voraus)
d, Rr = 56.0, 28.0
cn_n, x_n = 2.0, 0.466*60
Cr, Ct, s, Xr, Xb, N = 80.0, 35.0, 55.0, 45.0, 221.0, 4
Lf = math.hypot(s, Xr + (Ct-Cr)/2)
cn_f = (1 + Rr/(s+Rr)) * (4*N*(s/d)**2) / (1 + math.sqrt(1 + (2*Lf/(Cr+Ct))**2))
x_f = Xb + Xr*(Cr+2*Ct)/(3*(Cr+Ct)) + (Cr+Ct - Cr*Ct/(Cr+Ct))/6
cp = (cn_n*x_n + cn_f*x_f)/(cn_n + cn_f)
bal = L('ref_ballast'); zb = bal.center_mass[2]; vb = bal.volume/1000
out = {'masse_ohne_ballast_g': round(m0,1), 'cg_ohne_ballast_mm': round(cg0,1), 'cp_mm': round(cp,1),
       'cn_finnen': round(cn_f,2), 'ballast_schwerpunkt_mm': round(zb,1), 'ballastkammer_cm3': round(vb,1)}
for marg in (1.0, 1.5):
    target = cp - marg*d
    mb = max(0.0, m0*(cg0 - target)/(target - zb))
    out[f'ballast_fuer_{marg}_kaliber_g'] = round(mb,1)
mb = out['ballast_fuer_1.0_kaliber_g']; mt = m0 + mb
out['gesamtmasse_mit_ballast_g'] = round(mt,1)
out['kammer_max_stahlkugeln_g'] = round(vb*0.6*7.85,0); out['kammer_max_bleischrot_g'] = round(vb*0.6*11.3,0)
rho, g = 1.2, 9.81
for v in (5.0, 4.0):
    A = 2*mt/1000*g/(rho*0.8*v*v); out[f'schirm_D_cm_fuer_{v:.0f}ms'] = round(math.sqrt(4*A/math.pi)*100,0)
out['freifall_endgeschw_ms_Cd0.6'] = round(math.sqrt(2*mt/1000*g/(rho*0.6*math.pi*0.028**2)),1)
json.dump(out, open('out/masse_stabilitaet.json','w'), indent=1)
for r in sorted(rows, key=lambda r: -r[1]): print(f'{r[0]:34s} {r[1]:6.1f} g  z={r[2]:6.1f}')
print(json.dumps(out, indent=1))
