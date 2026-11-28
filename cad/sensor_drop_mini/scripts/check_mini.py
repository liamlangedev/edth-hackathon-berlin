import json, itertools, math, numpy as np, trimesh
from lib import I, U, RM
exec(open('build_mini.py').read().split('# ---------------- Box-Unterteil')[0].split('from lib import *')[1])
Ld = lambda n: trimesh.load(f'out/{n}.stl')
idx = json.load(open('out/index.json'))
box_parts = ['mini_01_box_unterteil', 'mini_02_box_deckel', 'mini_03_t_lasche', 'ref_esp32', 'ref_lipo_300mAh', 'ref_cc1101_e07', 'ref_antenne_sma', 'ref_ky038']
M = {n: Ld(n) for n in box_parts}
skip = {frozenset(p) for p in [('ref_antenne_sma', 'ref_cc1101_e07'), ('mini_02_box_deckel', 'mini_03_t_lasche')]}
bad = [(a, b, round(I(M[a], M[b]).volume, 2)) for a, b in itertools.combinations(M, 2) if frozenset((a, b)) not in skip and I(M[a], M[b]).volume > 0.3]
print('Box intern Kollisionen:', bad or 'keine')
lt = M['mini_03_t_lasche']; lid = M['mini_02_box_deckel']
print('T-Lasche im Deckelschlitz (Ueberlappung, Ziel ~0):', round(I(lt, lid).volume, 2), '| haengt am Deckel (0,5 mm runter):', round(I(mv(lt, z=-0.5), lid).volume, 2))
box_all = U([M[n] for n in box_parts])
rig, sv = Ld('mini_04_rig'), Ld('ref_servo_sg90_rig')
arms = {d: (Ld('mini_05_ausloese_arm_2fach') if d == 0 else Ld(f'asm_arm_{d}')) for d in (0, 60, 120)}
A = to_rig(box_all, BAYS[0]); B = to_rig(box_all, BAYS[1])
r = {}
r['Rig vs Boxen/Servo/Arm (Ziel 0)'] = max(I(rig, x).volume for x in (A, B, sv, arms[0]))
r['Box A vs Box B / Servo'] = max(I(A, B).volume, I(A, sv).volume, I(B, sv).volume)
def armrot(d): m = arms[0].copy(); m.apply_transform(RM(math.radians(d), [0, 0, 1])); return m
r['Arm dreht 0..120 frei an Rig/Servo (max)'] = max(max(I(armrot(d), rig).volume, 0) for d in range(0, 121, 5))
tA = to_rig(M['mini_03_t_lasche'], BAYS[0]); tB = to_rig(M['mini_03_t_lasche'], BAYS[1])
r['Arm vs Laschen im Drehbereich 0..120 (Ziel 0)'] = max(I(armrot(d), U([tA, tB])).volume for d in range(0, 121, 5))
def held(d, t): return I(arms[d], mv(t, z=-1.0)).volume > 0.5
for d in (0, 60, 120): r[f'Servo {d:3d} Grad: A gehalten / B gehalten'] = f'{held(d, tA)} / {held(d, tB)}'
r['Box A faellt frei bei 60 Grad (max, Ziel 0)'] = max(I(U([rig, sv, arms[60]]), mv(A, z=-dz)).volume for dz in np.arange(0, 40.1, 4))
r['Box B faellt frei bei 120 Grad (max, Ziel 0)'] = max(I(U([rig, sv, arms[120]]), mv(B, z=-dz)).volume for dz in np.arange(0, 40.1, 4))
r['Servo von oben einsetzen (max)'] = max(I(rig, mv(sv, z=dz)).volume for dz in np.arange(0, 40.1, 4))
for k, v in r.items(): print(f'{k}: {v if isinstance(v, str) else round(float(v), 2)}')
pla = (Ld('mini_01_box_unterteil').volume + Ld('mini_02_box_deckel').volume + Ld('mini_03_t_lasche').volume) / 1000 * 1.24 * 0.8
el = {'ESP32-DevKit ohne Stiftleisten': 8, 'CC1101 E07': 4, 'SMA-Antenne': 8, 'KY-038': 3, 'LiPo 300 mAh': 7, 'Kabel': 3}
bx = pla + sum(el.values()); rg = Ld('mini_04_rig').volume / 1000 * 1.24 * 0.8 + Ld('mini_05_ausloese_arm_2fach').volume / 1000 * 1.24 + 9
print(f'Box: Druck {pla:.0f} g + Elektronik {sum(el.values())} g = {bx:.0f} g | Rig inkl. SG90: {rg:.0f} g | gesamt: {2 * bx + rg + 5:.0f} g (mit Klett)')
