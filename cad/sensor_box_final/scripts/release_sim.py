import json, math, numpy as np, trimesh
from lib import I, U
from trimesh.transformations import rotation_matrix as RMx
exec(open('build_box_final.py').read().split('outer = rrect')[0].split('from lib import *')[1])
Ld = lambda n: trimesh.load(f'out/{n}.stl')
HK_Z0 = ZT - 5.2
box_ = U([Ld(n) for n in ('box_01_unterteil', 'box_02_deckel', 'box_04_schirmbecher', 'asm_arm_offen', 'ref_servo_sg90')])
mod = Ld('rig_01_modul_2er')
A = np.array([0.0, 24.0, HK_Z0]); B = np.array([21.5, 0.0, HK_Z0]); ax = (B - A) / np.linalg.norm(B - A)
P = np.array([94.2, 55.3, 29.4])
def pose(th, s):
    m = box_.copy(); R = RMx(math.radians(th), ax, A)
    if (R @ np.r_[P, 1])[2] > P[2]: R = RMx(math.radians(-th), ax, A)
    m.apply_transform(R); m.apply_translation((s, s, -s)); return m
path, worst = [], 0.0
for th in np.arange(0, 10.01, 1.0):
    for s in np.arange(0, 4.01, 0.25):
        v = I(pose(th, s), mod).volume
        if v < 0.5: break
    worst = max(worst, v); path.append((th, s, round(v, 2)))
print('Kippen (Grad), noetiges Abrutschen (mm), Rest-Ueberschneidung (mm3):'); [print('  ', p) for p in path]
th_end, s_end = path[-1][0], path[-1][1]
slide = max(I(pose(th_end, s_end + k), mod).volume for k in np.arange(0, 6.01, 0.5))
end = pose(th_end, s_end + 6)
drop = max(I(trimesh.Trimesh(vertices=end.vertices + [0, 0, -dz], faces=end.faces), mod).volume for dz in np.arange(0, 40.1, 4))
print('Weiter abrutschen 6 mm (max):', round(slide, 2), '| danach frei fallen (max):', round(drop, 2))
P_drop = 75 * math.sin(math.radians(th_end)); print('Servo-Seite sinkt dabei um ca.', round(P_drop, 1), 'mm')
for th, s in ((3, 0.25), (3, 1.0), (5, 1.0)):
    x = I(pose(th, s), mod)
    print('th', th, 's', s, [ (round(abs(p.volume),1), p.bounds.round(1).tolist()) for p in x.split(only_watertight=False) if abs(p.volume) > 0.2])
