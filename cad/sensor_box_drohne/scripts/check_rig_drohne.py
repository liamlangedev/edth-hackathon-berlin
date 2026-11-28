import json, math, itertools, numpy as np, trimesh
from lib import I, U, RM
from trimesh.transformations import rotation_matrix as RMx
exec(open('build_box_drohne.py').read().split('outer = rrect')[0].split('from lib import *')[1])
g = json.load(open('out/rig.json')); BAYS = [tuple(b) for b in g['BAYS']]; XB, YT, S = g['XB'], g['YT'], g['S']
Ld = lambda n: trimesh.load(f'out/{n}.stl')
mod0, arm0, sv, br, wg = (Ld(n) for n in ('rig_01_modul_2er', 'rig_02_doppelarm', 'ref_servo_rig', 'rig_03_bruecke_4er', 'rig_04_servo_wiege'))
print('Wiege vs Servo (Ziel 0):', round(I(wg, sv).volume, 2), '| Wiege vs Platte (nur Stifte, Ziel 0):', round(I(wg, mod0).volume, 2), '| Arm vs Wiege 0..120:', round(max(I(m_, wg).volume for m_ in [trimesh.load('out/rig_02_doppelarm.stl')]), 2))
mod = U([mod0, wg])
bp = ['box_01_unterteil', 'box_02_deckel', 'box_03_t_lasche', 'box_04_schirmbecher', 'box_05_becher_klappe', 'ref_cc1101_e07', 'ref_ky009_led', 'ref_esp32', 'ref_lipo_1s_1200mAh']
box_ = U([Ld(n) for n in bp]); tab = Ld('box_03_t_lasche')
def tr(m, bay):
    ox, oy, r = bay; m = m.copy()
    if r: m.apply_transform(RM(math.pi, [0, 0, 1])); m.apply_translation((ox, oy, 0))
    return m
def mv(m, x=0, y=0, z=0): m = m.copy(); m.apply_translation((x, y, z)); return m
def rarm(d): m = arm0.copy(); m.apply_transform(RM(math.radians(d), [0, 0, 1], [S[0], S[1], 0])); return m
arm60, arm120 = rarm(60), rarm(120)
rig = U([mod, sv])
B = [tr(box_, b) for b in BAYS]; T = [tr(tab, b) for b in BAYS]
r = {}
r['Modul+Servo vs Boxen (Ziel 0)'] = max(I(rig, b).volume for b in B)
r['Arm (0 Grad) vs Boxen ohne Lasche'] = max(I(arm0, tr(U([Ld(n) for n in bp if n != 'box_03_t_lasche']), b)).volume for b in BAYS)
r['Arm 0..120 frei an Modul'] = max(I(rarm(d), mod).volume for d in range(0, 121, 5))
r['Arm 0..120 vs Laschen (Ziel 0)'] = max(I(rarm(d), U(T)).volume for d in range(0, 121, 5))
held = lambda a, t: I(a, mv(t, z=-1.0)).volume > 0.5
for d, a in ((0, arm0), (60, arm60), (120, arm120)): r[f'Servo {d:3d}: Box1/Box2 gehalten'] = f'{held(a, T[0])} / {held(a, T[1])}'
# Abwurf: Kippen um die vorderen Haken, dann 45-Grad-Rampe abrutschen
HK_Z0 = ZT - 5.2
def release(bi, armpose):
    obst = U([mod, sv, armpose])
    A = np.array([17.0, 0, HK_Z0]); Bp = np.array([88.0, 0, HK_Z0]); ax = (Bp - A) / np.linalg.norm(Bp - A)
    P = np.array([46.0, 60.0, 30.0])
    def pose(th, s):
        m = box_.copy(); R = RMx(math.radians(th), ax, A)
        if (R @ np.r_[P, 1])[2] > P[2]: R = RMx(math.radians(-th), ax, A)
        m.apply_transform(R); m.apply_translation((0, s, -s * math.tan(math.radians(55)))); return tr(m, BAYS[bi])
    worst, path = 0, []
    for th in np.arange(0, 10.01, 1.0):
        for s in np.arange(0, 4.01, 0.25):
            v = I(pose(th, s), obst).volume
            if v < 0.5: break
        worst = max(worst, v); path.append((float(th), float(s), round(v, 2)))
    end = pose(path[-1][0], path[-1][1] + 6)
    slide = max(I(pose(path[-1][0], path[-1][1] + k), obst).volume for k in np.arange(0, 6.01, 0.5))
    drop = max(I(mv(end, z=-dz), obst).volume for dz in np.arange(0, 50.1, 5))
    return worst, slide, drop, path
for bi, a in ((1, arm60), (0, arm120)):
    w, sl, dr, path = release(bi, a)
    r[f'Box{bi+1} Abwurf: kippen max / abrutschen max / fallen max (mm3)'] = f'{w:.2f} / {sl:.2f} / {dr:.2f}'
    r[f'Box{bi+1} Pfad (Grad, Rutsch mm, Rest)'] = str([(p[0], p[1], p[2]) for p in path[::2]])
# 4 Boxen
def rot180(m): m = m.copy(); m.apply_transform(RM(math.pi, [0, 0, 1])); m.apply_translation((XB, YT, 0)); return m
modB = rot180(rig); BB = [rot180(b) for b in B]
r['4er: Modul A vs B'] = I(rig, modB).volume
r['4er: Bruecke vs Module (Ziel 0)'] = max(I(br, mod).volume, I(br, rot180(mod)).volume)
r['4er: Bruecke fixiert (0,5 mm versetzt > 0)'] = I(mv(br, x=0.5), mod).volume
r['4er: Boxen untereinander'] = max(I(a, b).volume for a, b in itertools.combinations(B + BB, 2))
r['4er: Module vs fremde Boxen'] = max(max(I(modB, b).volume for b in B), max(I(rig, b).volume for b in BB))
for k, v in r.items(): print(f'{k}: {v if isinstance(v, str) else round(float(v), 2)}')
pla = lambda n: Ld(n).volume / 1000 * 1.24 * 0.75
bx = sum(pla(n) for n in ['box_01_unterteil', 'box_02_deckel', 'box_04_schirmbecher', 'box_05_becher_klappe', 'box_03_t_lasche'])
el = {'ESP32': 10, 'CC1101': 4, 'Draht': 1, 'KY-038': 3, 'KY-009': 2, 'LiPo 1S 1200': 22, 'Wandler': 2, 'Kabel': 6, 'Schirm': 5}
bm = bx + sum(el.values()); m2 = pla('rig_01_modul_2er') + pla('rig_04_servo_wiege') + pla('rig_02_doppelarm') + 9
print(f'Box {bm:.0f} g | Modul inkl. Servo {m2:.0f} g | Bruecke {pla("rig_03_bruecke_4er"):.0f} g | 2 Boxen {2*bm+m2+5:.0f} g | 4 Boxen {4*bm+2*m2+pla("rig_03_bruecke_4er")+10:.0f} g')
