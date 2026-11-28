import json, itertools, math, numpy as np, trimesh
from lib import I, U, RM
exec(open('build_box_final.py').read().split('outer = rrect')[0].split('from lib import *')[1])
Ld = lambda n: trimesh.load(f'out/{n}.stl')
idx = json.load(open('out/index.json'))
names = [n for n in idx['parts'] + idx['refs'] if n not in ('asm_arm_offen', 'ref_dupont_esp32')]
M = {n: Ld(n) for n in names}
skip = {frozenset(p) for p in [('box_03_ausloese_arm', 'ref_servo_sg90'), 
        ('box_02_deckel', 'box_04_schirmbecher'), ('box_04_schirmbecher', 'box_05_becher_klappe'), ('ref_cc1101_e07', 'ref_antenne_draht')]}
bad = [(a, b, round(I(M[a], M[b]).volume, 2)) for a, b in itertools.combinations(M, 2) if frozenset((a, b)) not in skip and I(M[a], M[b]).volume > 0.3]
print('Kollisionen:', bad or 'keine')
base, lid, arm, cup, kl = (M[n] for n in ('box_01_unterteil', 'box_02_deckel', 'box_03_ausloese_arm', 'box_04_schirmbecher', 'box_05_becher_klappe'))
def mv(m, x=0, y=0, z=0): m = m.copy(); m.apply_translation((x, y, z)); return m
def rot(m, d): m = m.copy(); m.apply_transform(RM(math.radians(d), [0, 0, 1], [SHAFT[0], SHAFT[1], 0])); return m
print('Becher/Deckel (Passung, Ziel ~0):', round(I(cup, lid).volume, 2), '| Becher kann nicht nach oben raus (0,5 mm hoch):', round(I(mv(cup, z=0.5), lid).volume, 1))
print('Klappe/Becher (Ziel ~0):', round(I(kl, cup).volume, 2), '| Rastleiste greift (0,4 mm hoch):', round(I(mv(kl, z=0.4), cup).volume, 2))
print('Deckel sitzt (Haken im Fenster, Ziel 0):', round(I(lid, base).volume, 2), '| Deckel haelt (0,5 mm hoch):', round(I(mv(lid, z=0.5), base).volume, 2))
print('Haken-Einfedern beim Aufsetzen (max mm3, klein = gut):', round(max(I(mv(lid, z=dz), base).volume for dz in (1, 2, 3, 4, 5)), 1))
print('Arm 0..60 frei an Deckel/Becher/Unterteil (max):', round(max(max(I(rot(arm, d), lid).volume, I(rot(arm, d), cup).volume, I(rot(arm, d), base).volume) for d in range(0, 61, 5)), 2))
sv = M['ref_servo_sg90']
print('Servo von oben einsetzen (max):', round(max(I(mv(sv, z=dz), base).volume for dz in np.arange(0, 20.1, 2)), 2))
led = M['ref_ky009_led']; ledb = I(led, trimesh.creation.box(bounds=[[3.6, 11, 13], [5.4, 31, 29]]))
cc = M['ref_cc1101_e07']
print('CC1101 mit SMA senkrecht einsetzen (max, Rastnasen federn):', round(max(I(mv(cc, z=dz), base).volume for dz in np.arange(0.5, 26.1, 1.5)), 2))
print('LED-Platine von oben einschieben (max):', round(max(I(mv(ledb, z=dz), base).volume for dz in np.arange(0.5, 16.1, 1.5)), 2))
w = M['ref_antenne_draht']
print('Antennendraht Abstand: zu LiPo/ESP32/Servo min (mm):', [round(float(trimesh.proximity.signed_distance(M[n], w.vertices).__abs__().min()), 1) for n in ('ref_lipo_1s_1200mAh', 'ref_esp32', 'ref_servo_sg90')])
