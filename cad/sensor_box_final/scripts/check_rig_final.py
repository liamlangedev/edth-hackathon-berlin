import json, math, itertools, numpy as np, trimesh
from lib import I, U, RM
exec(open('build_box_final.py').read().split('outer = rrect')[0].split('from lib import *')[1])
g = json.load(open('out/rig.json')); BAYS = [tuple(b) for b in g['BAYS']]; XB, YM = g['XB'], g['YM']
Ld = lambda n: trimesh.load(f'out/{n}.stl')
mod, br = Ld('rig_01_modul_2er'), Ld('rig_02_bruecke_4er')
bp = ['box_01_unterteil', 'box_02_deckel', 'box_04_schirmbecher', 'box_05_becher_klappe', 'ref_servo_sg90', 'ref_cc1101_e07', 'ref_ky009_led', 'ref_esp32', 'ref_lipo_1s_1200mAh']
closed = U([Ld(n) for n in bp] + [Ld('box_03_ausloese_arm')]); opened = U([Ld(n) for n in bp] + [Ld('asm_arm_offen')])
arm = Ld('box_03_ausloese_arm')
def mv(m, x=0, y=0, z=0): m = m.copy(); m.apply_translation((x, y, z)); return m
def rot180(m): m = m.copy(); m.apply_transform(RM(math.pi, [0, 0, 1])); m.apply_translation((XB, YM, 0)); return m
def rarm(d): m = arm.copy(); m.apply_transform(RM(math.radians(d), [0, 0, 1], [SHAFT[0], SHAFT[1], 0])); return m
r = {}
boxes = [mv(closed, *b) for b in BAYS]
r['2er: Modul vs Boxen (Ziel 0)'] = max(I(mod, b).volume for b in boxes)
r['2er: Boxen untereinander'] = I(boxes[0], boxes[1]).volume
r['Arm 0..60 frei an der Lasche'] = max(I(mod, mv(rarm(d), *BAYS[0])).volume for d in range(0, 61, 5))
r['Box haelt (geschlossen, 1 mm runter > 0)'] = I(mod, mv(closed, *BAYS[0], z=-1)).volume
r['Senkrecht faellt sie NICHT (Haken halten, > 0 gewollt)'] = max(I(mod, mv(opened, *BAYS[0], z=-dz)).volume for dz in np.arange(0, 45.1, 3))
for i, b in enumerate(BAYS):
    r[f'Box {i+1} senkrecht gehalten (> 0 gewollt; Abwurf: release_sim.py)'] = max(I(mod, mv(opened, *b, z=-dz)).volume for dz in np.arange(0, 45.1, 5))
modB = rot180(mod); boxesB = [rot180(b) for b in boxes]
allb = boxes + boxesB
r['4er: Modul A vs Modul B'] = I(mod, modB).volume
r['4er: Bruecke vs Module (nur Stifte in Loechern, Ziel 0)'] = max(I(br, mod).volume, I(br, modB).volume)
r['4er: Bruecke haelt Module (Stifte 0,5 mm versetzt > 0)'] = I(mv(br, x=0.5), mod).volume
r['4er: Boxen untereinander'] = max(I(a, b).volume for a, b in itertools.combinations(allb, 2))
r['4er: Module vs fremde Boxen'] = max(max(I(mod, b).volume for b in boxesB), max(I(modB, b).volume for b in boxes))
for k, v in r.items(): print(f'{k}: {round(float(v), 2)}')
pla = lambda n: Ld(n).volume / 1000 * 1.24 * 0.75
bx = sum(pla(n) for n in ['box_01_unterteil', 'box_02_deckel', 'box_04_schirmbecher', 'box_05_becher_klappe', 'box_03_ausloese_arm'])
el = {'ESP32': 10, 'CC1101': 4, 'Antennendraht': 1, 'KY-038': 3, 'KY-009': 2, 'SG90': 9, 'LiPo': 22, 'Wandler': 2, 'Kabel': 8, 'Schirm': 5}
box_m = bx + sum(el.values())
print(f'Box: Druck {bx:.0f} g + Teile {sum(el.values())} g = {box_m:.0f} g | Modul {pla("rig_01_modul_2er"):.0f} g | Bruecke {pla("rig_02_bruecke_4er"):.0f} g')
print(f'2 Boxen gesamt: {2*box_m + pla("rig_01_modul_2er") + 5:.0f} g | 4 Boxen gesamt: {4*box_m + 2*pla("rig_01_modul_2er") + pla("rig_02_bruecke_4er") + 10:.0f} g')
