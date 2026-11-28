"""Rig-Modul fuer die Drohne: EIN SG90 zwischen zwei Boxen (Ruecken an Ruecken).
Servo 0 Grad: beide gehalten | +60: Box 2 faellt | +120: Box 1 faellt.
Jede Box haengt an 3 Punkten: 2 passive Haken vorne (45-Grad-Rampe) + T-Lasche hinten im Bogen-Splint.
4 Boxen: zwei gleiche Module (eins um 180 Grad gedreht) + Bruecke."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from lib import *
exec(open('build_box_drohne.py').read().split('outer = rrect')[0].split('from lib import *')[1])

def ext(poly, z0, z1):
    ps = list(poly.geoms) if hasattr(poly, 'geoms') else [poly]
    ms = [trimesh.creation.extrude_polygon(p.buffer(0.001, join_style=2).simplify(0.01), z1 - z0) for p in ps if p.area > 0.01]
    for q in ms: q.merge_vertices()
    m = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    m.apply_translation((0, 0, z0)); return m

S = S_RIG                                   # Servowelle (Modulkoordinaten = Koordinaten von Box 1)
YT = 2 * S[1]                               # Box 2 ist um 180 Grad um die Welle gedreht
Z_P0 = H + PAD_RIG; TP = 3.2; Z_P1 = Z_P0 + TP
Z_SPL = Z_P0 - 0.6
Z_FIN = (Z_SPL - 3.6, Z_SPL - 0.6); Z_ARM = Z_FIN          # Arm durchgehend 3 mm, flach druckbar
SV_BASE = Z_SPL - 30.4
EAR_Z = SV_BASE + 15.9
RIB, CL, GW, GD = 6.0, 2.8, 1.6, 18.0
HK_Z0, HK_U = ZT - 5.2, 3.0
HK_T = math.tan(math.radians(55))
HOOKS = [('vorne', 17.0, 26.0), ('vorne', 77.0, 88.0)]
GAPX = 12.0; XB = 2 * L + GAPX
A_B2 = (A_T + 180) % 360                    # Lasche Box 2 (faellt zuerst)
A_B1 = A_T                                  # Lasche Box 1
FA = (A_B2 - 20, A_B2 + 20)                 # kurzer Finger, Speiche vorn
FB = (A_B1 - 100, A_B1 + 20)                # langer, nachlaufender Finger
BAYS = [(0.0, 0.0, 0), (L, YT, 180)]

def tr_pt(p, bay):
    ox, oy, r = bay
    return (p[0], p[1]) if r == 0 else (ox - p[0], oy - p[1])
def tr_poly(poly, bay):
    ox, oy, r = bay
    return poly if r == 0 else affinity.translate(affinity.rotate(poly, 180, origin=(0, 0)), ox, oy)
def tr_mesh(m, bay):
    ox, oy, r = bay; m = m.copy()
    if r: m.apply_transform(RM(math.pi, [0, 0, 1])); m.apply_translation((ox, oy, 0))
    return m

# ---------------- Platte
ribs, holes, feat = [], [], []
for b in BAYS:
    r = sbox(0, 0, L, W)
    ribs += [tr_poly(r.exterior.buffer(RIB / 2, cap_style=2, join_style=2), b),
             tr_poly(LineString([(0, 0), (L, W)]).buffer(RIB / 2), b), tr_poly(LineString([(0, W), (L, 0)]).buffer(RIB / 2), b),
             tr_poly(Point(52, 35).buffer(6), b)]
    for (_, a0, a1) in HOOKS: ribs.append(tr_poly(sbox(a0, -6.0, a1, 1.0), b))
    holes.append(Point(*tr_pt((52, 35), b)).buffer(1.6, 12))                               # Reissleine Fallschirm
SLOT_Y = (51.0, YT - 51.0)
for y in SLOT_Y: ribs.append(sbox(34, y - 5, 69, y + 5)); holes.append(sbox(38.1, y - 1.6, 65.1, y + 1.6))   # Klettgurt 25 mm
ribs.append(sbox(S[0] - 38, S[1] - 13, S[0] + 38, S[1] + 13))                              # Band um den Servo
ribs.append(sbox(L - 4, -3, L + 4, YT + 3))                                                # Innenkante (Bruecke)
HOLES_BR = [(L, 35.0), (L, YT - 35.0)]
holes += [Point(*p).buffer(1.6, 16) for p in HOLES_BR]
holes.append(unary_union([Point(*S).buffer(28.5, 64), sbox(S[0] - 11.5, S[1] - 6.6, S[0] + 22.0, S[1] + 6.6)]))   # Servo + Arm von oben
for (hx, hy) in ((14, -0.5), (24, -0.5), (14, YT + 0.5), (24, YT + 0.5)): holes.append(Point(hx, hy).buffer(1.6, 12))
_plate_holes = holes
_ribs = ribs

def hook_rig(a0, a1):
    plate_ = [(HK_U + 0.4, HK_Z0 - 1.6), (HK_U + 2.0, HK_Z0 - 1.6), (HK_U + 2.0, Z_P0 + 0.01), (HK_U + 0.4, Z_P0 + 0.01)]
    ramp = [(0.6, HK_Z0 - 1.6), (0.6, HK_Z0 + 0.6 * HK_T - 0.5), (HK_U + 0.45, HK_Z0 + (HK_U + 0.45) * HK_T - 0.5), (HK_U + 0.45, HK_Z0 - 1.6)]   # 0,5 mm unter der 55-Grad-Leiste
    return U([hull([(t, -u, z) for t in (a0, a1) for (u, z) in prof]) for prof in (plate_, ramp)])
GUIDE_PADS = []
sb = lambda xa, xb, ya, yb: sbox(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))
for b in BAYS:
    for (_, a0, a1) in HOOKS: feat.append(tr_mesh(hook_rig(a0, a1), b))
    for (px, py) in ((8, 8), (L - 8, 8), (8, W - 8), (L - 8, W - 8)):
        q = tr_pt((px, py), b); feat.append(cylz(3.0, H + 0.05, Z_P0 + 0.01, cx=q[0], cy=q[1], sec=24))
    for (cx_, cy_, sx, sy) in ((0, 0, -1, -1), (L, 0, 1, -1), (0, W, -1, 1), (L, W, 1, 1)):
        CLx = CL; CLy = 6.0 if sy == 1 else CL                                             # hinten (zum Servo) Platz zum Abrutschen
        g = unary_union([sb(cx_ + sx * CLx, cx_ + sx * (CLx + GW), cy_ + sy * (CLy + GW), cy_ - sy * 14),
                         sb(cx_ + sx * (CLx + GW), cx_ - sx * 14, cy_ + sy * CLy, cy_ + sy * (CLy + GW))])
        feat.append(ext(tr_poly(g, b), Z_P0 - GD, Z_P0 + 0.01)); GUIDE_PADS.append(tr_poly(g.buffer(0.8, join_style=2), b))
# Servo-Wiege: eigenes Teil (aufrecht druckbar), 4 Saeulen mit Stift + Kabelbinder an die Platte
W0, W1 = S[0] - 33, S[0] + 33
COLS = [(x, S[1] + sy * 8.5) for x in (W0 + 2, W1 - 2) for sy in (-1, 1)]
cr = []
for sy in (-1, 1):
    y0, y1 = sorted((S[1] + sy * 6.5, S[1] + sy * 8.0))
    w = box(W0, W1, y0, y1, SV_BASE - 1.2, Z_FIN[0] - 1.0)
    for xe in (S[0] - 6 - 2.35, S[0] + 16.8 + 2.35):
        w = D(w, [box(xe - 1.2, xe + 1.2, y0 - 1, y1 + 1, EAR_Z + 3.3, EAR_Z + 4.5), box(xe - 1.2, xe + 1.2, y0 - 1, y1 + 1, EAR_Z - 2.0, EAR_Z - 0.8)])
    cr.append(w)
for (cx_, cy_) in COLS:
    col = box(cx_ - 2, cx_ + 2, cy_ - 2, cy_ + 2, SV_BASE - 1.2, Z_P0 - 0.05)
    col = D(col, [box(cx_ - 3, cx_ + 3, cy_ - 0.75, cy_ + 0.75, Z_P0 - 5.5, Z_P0 - 3.5)])                    # Kabelbinder-Durchgang
    cr += [col, cylz(1.45, Z_P0 - 0.06, Z_P0 + 2.8, cx=cx_, cy=cy_, sec=20)]                                 # Stift in die Platte
cr.append(D(box(W0, W1, S[1] - 8, S[1] + 8, SV_BASE - 1.2, SV_BASE), [box(S[0] + 12, S[0] + 20, S[1] - 3, S[1] + 3, SV_BASE - 2, SV_BASE + 1)]))
wiege = U(cr)
COLS_ = [(x, S[1] + sy * 8.5) for x in (S[0] - 31, S[0] + 31) for sy in (-1, 1)]
holes2 = list(_plate_holes) + [Point(*c).buffer(1.6, 16) for c in COLS_] + [sbox(c[0] - 3.6 if c[0] < S[0] else c[0] + 2.4, c[1] - 0.8, c[0] - 2.4 if c[0] < S[0] else c[0] + 3.6, c[1] + 0.8) for c in COLS_]
NOPPEN = [Point(*tr_pt(p, bb)).buffer(3.8) for bb in BAYS for p in ((8, 8), (L - 8, 8), (8, W - 8), (L - 8, W - 8))]
plate = unary_union(_ribs + GUIDE_PADS + NOPPEN).difference(unary_union(holes2))
mod = U([ext(plate, Z_P0, Z_P1)] + feat)

# ---------------- Doppel-Arm (25 Zaehne, Spiel 0,15)
def arm(rot=0.0):
    hub = cylz(5.0, Z_SPL - 3.6, Z_SPL, cx=S[0], cy=S[1], sec=48)
    sp = trimesh.creation.extrude_polygon(affinity.translate(spline_poly(cl=0.15), *S), 3.4); sp.apply_translation((0, 0, Z_SPL - 3.2))
    sp = U([sp, cylz(2.0, Z_SPL - 3.7, Z_SPL - 3.1, cx=S[0], cy=S[1], sec=24)])
    sec = lambda r0, r1, a0, a1: sector(r0, r1, a0, a1, c=S)
    inner = unary_union([sec(3.0, 7.5, FA[1] - 10, FA[1]), sec(3.0, 7.5, FB[1] - 10, FB[1]), Point(*S).buffer(4.5)])
    outer = unary_union([sec(6.8, R_T + FW + 0.1, FA[1] - 10, FA[1]), sec(6.8, R_T + FW + 0.1, FB[1] - 10, FB[1]),
                         sec(R_T - FW, R_T + FW, *FA), sec(R_T - FW, R_T + FW, *FB)])
    m = D(U([hub, ext(inner, *Z_ARM), ext(outer, *Z_FIN)]), [sp])
    if rot: m.apply_transform(RM(math.radians(rot), [0, 0, 1], [S[0], S[1], 0]))
    return m
def sg90():
    b = box(S[0] - 6, S[0] + 16.8, S[1] - 6.1, S[1] + 6.1, SV_BASE, SV_BASE + 22.7)
    t = box(S[0] - 10.7, S[0] + 21.5, S[1] - 6.1, S[1] + 6.1, EAR_Z, EAR_Z + 2.5)
    return U([b, t, cylz(5.9, SV_BASE + 22.6, SV_BASE + 26.7, cx=S[0], cy=S[1], sec=40), cylz(2.4, SV_BASE + 26.6, Z_SPL, cx=S[0], cy=S[1], sec=24)])

# ---------------- Bruecke (4 Boxen)
br2d = rrect(30, 28, XB - 30, YT - 28, 6)
bh = [sbox(38.1, y - 1.6, 65.1, y + 1.6) for y in SLOT_Y] + [sbox(XB - 65.1, y - 1.6, XB - 38.1, y + 1.6) for y in SLOT_Y]
bh += [Point(*S).buffer(30, 64), Point(XB - S[0], S[1]).buffer(30, 64), sbox(L - 8, 45, L + GAPX + 8, YT - 45)]
br = ext(br2d.difference(unary_union(bh)), Z_P1, Z_P1 + 3.0)
pins = [cylz(1.45, Z_P1 - 2.8, Z_P1 + 0.01, cx=x, cy=y, sec=20) for (x, y) in HOLES_BR] + \
       [cylz(1.45, Z_P1 - 2.8, Z_P1 + 0.01, cx=XB - x, cy=YT - y, sec=20) for (x, y) in HOLES_BR]
bridge = U([br] + pins)

parts = {'rig_01_modul_2er': mod, 'rig_02_doppelarm': arm(), 'rig_03_bruecke_4er': bridge, 'rig_04_servo_wiege': wiege}
refs = {'ref_servo_rig': sg90(), 'asm_arm_60': arm(60), 'asm_arm_120': arm(120)}
for k, m in list(parts.items()) + list(refs.items()): m.export(f'out/{k}.stl')
json.dump({'BAYS': BAYS, 'XB': XB, 'YT': YT, 'S': S, 'Z_P0': Z_P0, 'A_B1': A_B1, 'A_B2': A_B2}, open('out/rig.json', 'w'))
for k, m in parts.items():
    b = m.bounds[1] - m.bounds[0]
    print(f'{k:22s} watertight={m.is_watertight} V={m.volume/1000:5.1f} cm3  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
print('Laschen bei', round(A_B1, 1), '/', round(A_B2, 1), 'Grad, Radius', round(R_T, 1))
