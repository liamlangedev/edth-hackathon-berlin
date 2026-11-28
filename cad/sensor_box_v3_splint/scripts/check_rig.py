import json, math, numpy as np, trimesh
from lib import I, U, RM
exec(open('build_box3.py').read().split('outer = rrect')[0].split('from lib import *')[1])
BAYS = [tuple(b) for b in json.load(open('out/rig.json'))['BAYS']]
Ld = lambda n: trimesh.load(f'out/{n}.stl')
rig = Ld('rig_01_abwurf_4x')
box_parts = ['box3_01_unterteil', 'box3_02b_deckel_drohne', 'box3_05_schirmfach_klappe', 'ref_servo_sg90', 'ref_cc1101_e07', 'ref_antenne_sma', 'ref_esp32', 'ref_ky038_big_sound']
closed = U([Ld(n) for n in box_parts] + [Ld('box3_03_ausloese_arm')])
opened = U([Ld(n) for n in box_parts] + [Ld('asm_arm_offen')])
arm = Ld('box3_03_ausloese_arm')
def to_rig(m, bay):
    ox, oy, rot = bay; m = m.copy()
    if rot: m.apply_transform(RM(math.radians(rot), [0, 0, 1]))
    m.apply_translation((ox, oy, 0)); return m
def mv(m, dz): m = m.copy(); m.apply_translation((0, 0, dz)); return m
c = (SHAFT[0], SHAFT[1], 0)
def rot_arm(d): m = arm.copy(); m.apply_transform(RM(math.radians(d), [0, 0, 1], c)); return m
res = {}
asm = [to_rig(closed, b) for b in BAYS]
res['Rig vs Box geschlossen (mm3, Ziel 0)'] = max(I(rig, a).volume for a in asm)
res['Boxen untereinander inkl. Antennen (mm3)'] = max(I(asm[i], asm[j]).volume for i in range(4) for j in range(i + 1, 4))
b0 = BAYS[0]
res['Arm dreht 0..60 Grad an der Lasche vorbei (mm3)'] = max(I(rig, to_rig(rot_arm(d), b0)).volume for d in range(0, 61, 5))
res['Box haelt (geschlossen 1 mm runter -> Lasche greift, mm3 > 0)'] = I(rig, to_rig(mv(closed, -1.0), b0)).volume
res['Box faellt frei (offen, 0..45 mm runter, max mm3, Ziel 0)'] = max(I(rig, to_rig(mv(opened, -dz), b0)).volume for dz in np.arange(0, 45.1, 3))
res['Einsetzen von unten bei offenem Arm (max mm3, Ziel 0)'] = max(I(rig, to_rig(mv(opened, -dz), b0)).volume for dz in np.arange(0, 20.1, 2))
for k, v in res.items(): print(f'{k}: {round(float(v), 2)}')
