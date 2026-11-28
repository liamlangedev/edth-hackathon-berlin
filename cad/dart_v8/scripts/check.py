import json, math, itertools, trimesh, numpy as np
from lib import I, cylx
L = lambda n: trimesh.load(f'out/{n}.stl')
idx = json.load(open('out/index.json'))
M = {n: L(n) for n in idx['parts'] + idx['refs'] if not n.startswith('09_')}
skip = {('06_ausloese_scheibe','ref_servo_R'), ('ref_antenne_17cm','07_schirmhaube'), ('ref_antenne_17cm','04_heck_finnen_kern'),
        ('ref_auswurffeder','ref_fallschirm_paket'), ('ref_antenne_17cm','ref_auswurffeder'), ('ref_antenne_17cm','ref_fallschirm_paket')}
keys = list(M); bad = []
for a, b in itertools.combinations(keys, 2):
    if (a, b) in skip or (b, a) in skip: continue
    (a0, a1), (b0, b1) = M[a].bounds, M[b].bounds
    if np.any(a1 < b0) or np.any(b1 < a0): continue
    v = I(M[a], M[b]).volume
    if not (v < 0.5): bad.append((a, b, round(v, 2)))
for x in bad: print('KOLLISION', x)
print(f'Paare geprueft ({len(keys)} Teile), Kollisionen: {len(bad)}')
tail = M['04_heck_finnen_kern']; R = M['ref_servo_R']; K = M['05_sicherungskeil_ausloeseservo']
a = math.radians(225); w = 0
for d in np.arange(-5, 0.01, 0.5):
    m = R.copy(); m.apply_translation((d*math.cos(a), d*math.sin(a), 0)); w = max(w, I(m, tail).volume)
print(f'Einbauweg Servo R (5 mm): max {w:.2f} mm3')
w = 0
for dz in np.arange(0, 60.1, 2):
    m = K.copy(); m.apply_translation((0, 0, -dz)); w = max(w, I(m, tail).volume, I(m, R).volume)
print(f'Keil 05 von unten einschieben: max {w:.2f} mm3')
m = K.copy(); m.apply_translation((0.5*math.cos(a+math.pi), 0.5*math.sin(a+math.pi), 0))
print(f'Keil 05 haelt (0,5 mm nach innen trifft Lippe): {I(m, tail).volume:.1f} mm3')
bay = M['02_elektronik_bucht']
load = ['03_elektronik_schlitten','ref_esp32','ref_cc1101_433mhz','ref_elko_4700uF','ref_ky038_big_sound','ref_ky009_rgb_led']
w = 0
for dz in np.arange(0, 125.1, 2.5):
    for n in load:
        m = M[n].copy(); m.apply_translation((0, 0, -dz)); w = max(w, I(m, bay).volume)
print(f'Einschub Schlitten mit Platinen (125 mm): max {w:.2f} mm3')
for nm, los in (('Mikrofon->Schallgitter', cylx(1.0, 7.7, 25.5, cz=169.0)), ('LED->Lichtfenster', cylx(1.5, -25.0, -14.3, cy=12.5, cz=182.0))):
    blk = sum(I(los, M[k]).volume for k in keys if k not in ('ref_ky038_big_sound', 'ref_ky009_rgb_led'))
    print(f'Sichtlinie {nm}: blockiert {blk:.2f} mm3')
