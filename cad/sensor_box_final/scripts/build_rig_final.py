"""Modulares Abwurf-Rig (passiv, keine Elektrik).
2er-Modul: traegt 2 Boxen. 4 Boxen: 2 gleiche Module (eins um 180 Grad gedreht) + Bruecke obendrauf.
Box-Koordinaten wie build_box_final (Deckeloberkante z = H)."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from lib import *
exec(open('build_box_final.py').read().split('outer = rrect')[0].split('from lib import *')[1])

def ext(poly, z0, z1):
    ps = list(poly.geoms) if hasattr(poly, 'geoms') else [poly]
    ms = [trimesh.creation.extrude_polygon(p.buffer(0.001, join_style=2).simplify(0.01), z1 - z0) for p in ps if p.area > 0.01]
    for q in ms: q.merge_vertices()
    m = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    m.apply_translation((0, 0, z0)); return m

GAPY = 14.0                      # Abstand der 2 Boxen im Modul
GAPX = 16.0                     # Abstand der Boxen zwischen den Modulen (4er)
PAD = 2.0
Z_P0 = H + PAD; TP = 3.2; Z_P1 = Z_P0 + TP
RIB = 6.0
CL, GW, GD = 2.8, 1.6, 12.0
YM = 2 * W + GAPY               # Modullaenge 139,6
XB = 2 * L + GAPX               # Lage des gedrehten Moduls
MC = (L / 2, YM / 2)            # Modulmitte
BAYS = [(0.0, 0.0), (0.0, W + GAPY)]
HOLES_BR = [(L, 35.0), (L, YM - 35.0)]                    # Stiftloecher fuer die Bruecke
SLOT_X = (MC[0] - 24, MC[0] + 24)

def bay_poly(p, b): return affinity.translate(p, *b)
def bay_mesh(m, b): m = m.copy(); m.apply_translation((b[0], b[1], 0)); return m

A_TAB = A_LINE
TAB = sector(8.5, 15.5, A_TAB - 7.0, A_TAB + 7.0)
EYE = sector(R_ARC - FW - 0.45, R_ARC + FW + 0.45, A_TAB - 10, A_TAB + 10)
def tab_box():
    return D(ext(TAB, Z_FIN[0] - 2.0, Z_P0 + 0.01), [ext(EYE, Z_FIN[0] - 0.35, Z_FIN[1] + 0.35)])

ribs = []
for b in BAYS:
    r = sbox(0, 0, L, W)
    ribs += [bay_poly(r.exterior.buffer(RIB / 2, cap_style=2, join_style=2), b),
             bay_poly(LineString([(0, 0), (L, W)]).buffer(RIB / 2), b), bay_poly(LineString([(0, W), (L, 0)]).buffer(RIB / 2), b),
             bay_poly(Point(*polar(12, A_TAB)).buffer(10), b), bay_poly(Point(51.6, 33.6).buffer(6), b)]
ribs.append(sbox(MC[0] - 30, MC[1] - 30, MC[0] + 30, MC[1] + 30))                         # Nabe
ribs.append(sbox(L - 4.0, -3.0, L + 4.0, YM + 3.0))                                         # Innenkante breiter (Brueckenstifte)
plate = unary_union(ribs)
holes = [sbox(sx - 1.6, MC[1] - 13.5, sx + 1.6, MC[1] + 13.5) for sx in SLOT_X]             # Klettgurt 25 mm
holes += [Point(*p).buffer(1.6, 16) for p in HOLES_BR]
holes += [bay_poly(Point(51.6, 33.6).buffer(1.6, 12), b) for b in BAYS]                     # Reissleine Fallschirm
for (hx, hy) in ((14, -0.5), (24, -0.5), (14, YM + 0.5), (24, YM + 0.5)): holes.append(Point(hx, hy).buffer(1.6, 12))   # Kabelbinder
plate = plate.difference(unary_union(holes))
mod = ext(plate, Z_P0, Z_P1)
feat = []
for b in BAYS:
    feat.append(bay_mesh(tab_box(), b))
    for (px, py) in ((L - 8, 8), (8, W - 8), (L - 8, W - 8)):                       # vorne links keine Noppe (Kippachse)
        feat.append(cylz(3.0, H + 0.05, Z_P0 + 0.01, cx=b[0] + px, cy=b[1] + py, sec=24))
    for (cx_, cy_, sx, sy) in ((0, 0, -1, -1), (L, 0, 1, -1), (0, W, -1, 1), (L, W, 1, 1)):
        sb = lambda xa, xb, ya, yb: sbox(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))
        CLx = 6.0 if sx == 1 else CL; CLy = 6.0 if sy == 1 else CL                    # hinten/rechts Platz zum Abrutschen
        g = unary_union([sb(cx_ + sx * CLx, cx_ + sx * (CLx + GW), cy_ + sy * (CLy + GW), cy_ - sy * 14),
                         sb(cx_ + sx * (CLx + GW), cx_ - sx * 14, cy_ + sy * CLy, cy_ + sy * (CLy + GW))])
        gm = ext(bay_poly(g, b), Z_P0 - GD, Z_P0 + 0.01)
        feat.append(gm)
# ---- Einhaenge-Haken mit 45-Grad-Rampe (gegenueber dem Splint)
HK_Z0, HK_U = ZT - 5.2, 3.0
HOOKS = [('vorne', 17.0, 26.0), ('links', 16.0, 32.0)]
def hook_rig(side, a0, a1):
    plate = [(HK_U + 0.4, HK_Z0 - 1.6), (HK_U + 2.0, HK_Z0 - 1.6), (HK_U + 2.0, Z_P0 + 0.01), (HK_U + 0.4, Z_P0 + 0.01)]
    ramp = [(0.6, HK_Z0 - 1.6), (0.6, HK_Z0 + 0.1), (HK_U + 0.45, HK_Z0 + HK_U - 0.05), (HK_U + 0.45, HK_Z0 - 1.6)]   # 0,5 mm unter der 45-Grad-Leiste
    tr = (lambda u, z, x: (x, -u, z)) if side == 'vorne' else (lambda u, z, y: (-u, y, z))
    return U([hull([tr(u, z, t) for t in (a0, a1) for (u, z) in prof]) for prof in (plate, ramp)])
for b in BAYS:
    for (side, a0, a1) in HOOKS:
        hk = hook_rig(side, a0, a1); hk.apply_translation((b[0], b[1], 0)); feat.append(hk)
        pad = box(a0, a1, -6.0, 1.0, Z_P0, Z_P1) if side == 'vorne' else box(-6.0, 1.0, a0, a1, Z_P0, Z_P1)
        pad.apply_translation((b[0], b[1], 0)); feat.append(pad)
mod = U([mod] + feat)

# ---------------- Bruecke fuer 4 Boxen (liegt auf beiden Modulen, Stifte in die Innenkanten)
BX0, BX1 = SLOT_X[1] - 6, XB - SLOT_X[1] + 6
BY0, BY1 = MC[1] - 36, MC[1] + 36
br2d = rrect(BX0, BY0, BX1, BY1, 6)
bh = [sbox(sx - 1.6, MC[1] - 13.5, sx + 1.6, MC[1] + 13.5) for sx in (SLOT_X[1], XB - SLOT_X[1])]
bh += [sbox(BX0 + 14, BY0 + 8, XB / 2 - 9, BY1 - 8), sbox(XB / 2 + 9, BY0 + 8, BX1 - 14, BY1 - 8)]   # Gewicht sparen
br = ext(br2d.difference(unary_union(bh)), Z_P1, Z_P1 + 3.0)
pins = [cylz(1.45, Z_P1 - 2.8, Z_P1 + 0.01, cx=x, cy=y, sec=20) for (x, y) in HOLES_BR] + \
       [cylz(1.45, Z_P1 - 2.8, Z_P1 + 0.01, cx=XB - x, cy=YM - y, sec=20) for (x, y) in HOLES_BR]
bridge = U([br] + pins)

def rot_mod(m):                                     # zweites Modul: 180 Grad gedreht
    m = m.copy(); m.apply_transform(RM(math.pi, [0, 0, 1])); m.apply_translation((XB, YM, 0)); return m

mod.export('out/rig_01_modul_2er.stl'); bridge.export('out/rig_02_bruecke_4er.stl')
json.dump({'BAYS': BAYS, 'XB': XB, 'YM': YM, 'Z_P0': Z_P0, 'Z_P1': Z_P1}, open('out/rig.json', 'w'))
for n, m in (('Modul', mod), ('Bruecke', bridge)):
    b = m.bounds[1] - m.bounds[0]
    print(f'{n}: watertight={m.is_watertight} V={m.volume/1000:.1f} cm3  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
