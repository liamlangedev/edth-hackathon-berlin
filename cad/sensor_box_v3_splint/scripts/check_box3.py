import json, itertools, math, trimesh, numpy as np
from lib import I, RM
exec(open('build_box3.py').read().split('outer = rrect')[0].split('from lib import *')[1])  # Konstanten
idx = json.load(open('out/index.json'))
L_ = lambda n: trimesh.load(f'out/{n}.stl')
M = {n: L_(n) for n in idx['parts'] + idx['refs'] if n not in ('box3_04_sma_distanzscheiben',)}
closed = {k: v for k, v in M.items() if k != 'asm_arm_offen'}
skip = {frozenset(p) for p in [('box3_03_ausloese_arm', 'ref_servo_sg90'), ('ref_antenne_sma', 'ref_cc1101_e07'),
                               ('ref_esp32', 'ref_dupont_esp32'), ('box3_02_deckel', 'box3_05_schirmfach_klappe')]}
bad = [(a, b, round(I(closed[a], closed[b]).volume, 2)) for a, b in itertools.combinations(closed, 2)
       if frozenset((a, b)) not in skip and I(closed[a], closed[b]).volume > 0.3]
print('Kollisionen (geschlossen):', bad or 'keine')
arm, lid, base, line = M['box3_03_ausloese_arm'], M['box3_02_deckel'], M['box3_01_unterteil'], M['ref_ballonleine']
c = (SHAFT[0], SHAFT[1], 0)
def rot(m, d): m = m.copy(); m.apply_transform(RM(math.radians(d), [0, 0, 1], c)); return m
sweep = max(max(I(rot(arm, d), lid).volume, I(rot(arm, d), base).volume) for d in range(0, 61, 5))
print('Arm dreht 0..60 Grad frei (max mm3):', round(sweep, 2))
o = rot(arm, 60)
print('Leine nach 60 Grad frei (Ueberschneidung Leine/Arm):', round(I(o, line).volume, 2))
# geschlossen: liegt der Splint IN der Leinenschlaufe? (Schlaufe = Bereich zwischen den Leinenstraengen unter dem Deckel)
from shapely.geometry import Point
inside = I(arm, trimesh.creation.cylinder(radius=0.01, height=1) ) if False else None
p_in = polar(R_ARC, A_LINE)
print('Splint geschlossen bei Leinenwinkel (Abstand Splintbogen zur Leinenmitte):', 'ja' if FINGER[0] < A_LINE < FINGER[1] else 'nein',
      '| nach dem Oeffnen:', 'frei' if not (FINGER[0] + 60 < A_LINE < FINGER[1] + 60) else 'nicht frei')
# Deckel mit offenem Arm senkrecht aufsetzen
w = max(I(lambda_m, o).volume for lambda_m in [(lambda dz: (lambda m: (m.apply_translation((0, 0, dz)) or m))(lid.copy()))(dz) for dz in np.arange(0, 12.1, 1.0)])
print('Deckel aufsetzen bei offenem Arm (max mm3):', round(w, 2))
lid_up = lid.copy(); lid_up.apply_translation((0, 0, 2.0))
print('Rastnasen ueberdecken beim Aufschieben (gewollt):', round(I(lid_up, base).volume, 1), 'mm3')
# Servo von oben einsetzen
sv = M['ref_servo_sg90']; w = 0
for dz in np.arange(0, 20.1, 2.0):
    s = sv.copy(); s.apply_translation((0, 0, dz)); w = max(w, I(s, base).volume)
print('Servo von oben einsetzen (max mm3):', round(w, 2))
# Masse
pla = sum(trimesh.load(f'out/{n}.stl').volume for n in idx['parts']) / 1000 * 1.24 * 0.9
comp = {'ESP32-DevKit': 10, 'CC1101 E07 mit SMA': 4, 'Antenne SMA': 8, 'KY-038': 3, 'LiPo 500 mAh': 10, 'SG90': 9, 'Kabel/DuPont': 8}
m = pla + sum(comp.values()); A = 0.1032 * 0.0672
print(f'Masse: Druckteile {pla:.0f} g + Teile {sum(comp.values())} g = {m:.0f} g')
for lab, cda in (('taumelnd', 0.8 * A), ('flach', 1.17 * A), ('mit 30-cm-Schirm', 0.8 * math.pi / 4 * 0.3 ** 2 + 1.17 * A), ('mit 40-cm-Schirm', 0.8 * math.pi / 4 * 0.4 ** 2 + 1.17 * A)):
    print(f'  {lab:18s} {math.sqrt(2 * m / 1000 * 9.81 / (1.2 * cda)):.1f} m/s')
