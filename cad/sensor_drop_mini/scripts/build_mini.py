"""Mini-System fuer kleine Drohnen: 2 Mini-Boxen + Rig mit EINEM SG90, der beide nacheinander abwirft.
Rig-Koordinaten: Servowelle bei (0,0), Unterseite Rig-Platte bei z = 0, Drohne oben.
Servo 0 Grad: beide gehalten | +60: Box A faellt | +120: Box B faellt."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from lib import *

def rrect(x0, y0, x1, y1, r): return sbox(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, 16)
def ext(poly, z0, z1):
    ps = list(poly.geoms) if hasattr(poly, 'geoms') else [poly]
    ms = [trimesh.creation.extrude_polygon(p.buffer(0.001, join_style=2).simplify(0.01), z1 - z0) for p in ps if p.area > 0.01]
    for q in ms: q.merge_vertices()
    m = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    m.apply_translation((0, 0, z0)); return m
def polar(r, deg, c=(0, 0)): return (c[0] + r * math.cos(math.radians(deg)), c[1] + r * math.sin(math.radians(deg)))
def sector(r0, r1, a0, a1, c=(0, 0), n=40):
    pts = [polar(r1, a0 + (a1 - a0) * i / n, c) for i in range(n + 1)] + [polar(r0, a1 - (a1 - a0) * i / n, c) for i in range(n + 1)]
    return Polygon(pts)
def mv(m, x=0, y=0, z=0): m = m.copy(); m.apply_translation((x, y, z)); return m

# ================= Mini-Box (lokale Koordinaten, Boden bei z = 0, Innenkante zum Servo bei y = 0)
WALL, FLOOR, LID = 1.6, 1.2, 1.2
IL, IW, IH = 70.0, 46.0, 14.5
BL, BW = IL + 2 * WALL, IW + 2 * WALL           # 73,2 x 49,2
ZT = FLOOR + IH; H = ZT + LID                   # 16,9
RC = 4.0
ZB = FLOOR + 2.0; ZBT = ZB + 1.6
X0 = WALL
ESP = (X0 + 0.5, X0 + 16.5, 55.0, 28.0)         # ohne Stiftleisten, Kabel angeloetet
CC = (X0 + 2.6, X0 + 0.5, 30.0, 15.0, FLOOR + 4.3)
KY = (X0 + 33.4, X0 + 0.5, 36.0, 15.0)
LIPO = (X0 + 18.5, X0 + 19.5, 35.0, 20.0, ZBT + 3.4, 6.5)
SMA = (CC[1] + CC[3] / 2, CC[4] + 0.8)
MIC = (KY[0] + 30.5, KY[1] + 7.5)

# ================= Rig-Geometrie
R_F = 17.0                                      # Radius Bogen-Splint
GAP_Y = 8.9                                     # Innenkante der Boxen
LID_Z = -8.0                                    # Deckeloberkante (Rig-z)
BOX_Z = LID_Z - H                               # Boxboden
Z_SPL = -0.6                                    # Oberkante Servo-Zahnwelle
Z_ARM = (Z_SPL - 2.7, Z_SPL - 0.7)
SV_X0 = -6.0                                    # Servokoerper x -6 .. 16,8, Welle bei 0
SV_BASE = Z_SPL - 30.4 + 0.0
TAB_Z = SV_BASE + 15.9                          # Unterkante Befestigungslaschen
TAB_A, TAB_B = 90.0, 270.0
FA = (70.0, 110.0)                              # Finger A (kurz), Speiche bei 110
FB = (170.0, 290.0)                             # Finger B (lang, nachlaufend), Speiche bei 290
BOX_X0 = -BL / 2                                  # Box A: lokale x=0 bei Rig x = -29,7
BAYS = [(BOX_X0, GAP_Y, 0), (-BOX_X0, -GAP_Y, 180)]
TAB_LOCAL = (0 - BOX_X0, R_F - GAP_Y)           # (29,7 / 8,1)

def to_rig(m, bay, z=BOX_Z):
    ox, oy, rot = bay; m = m.copy()
    if rot: m.apply_transform(RM(math.radians(rot), [0, 0, 1]))
    m.apply_translation((ox, oy, z)); return m
def poly_rig(poly, bay):
    ox, oy, rot = bay
    if rot: poly = affinity.rotate(poly, rot, origin=(0, 0))
    return affinity.translate(poly, ox, oy)

# ---------------- Box-Unterteil
outer = rrect(0, 0, BL, BW, RC); inner = rrect(WALL, WALL, BL - WALL, BW - WALL, RC - WALL)
base = U([ext(outer, 0, FLOOR), ext(outer.difference(inner), FLOOR, ZT)])
f = []
ex, ey, el, ew = ESP
for yy in (ey + 0.3, ey + ew - 1.8): f.append(box(ex + 8, ex + el - 2, yy, yy + 1.5, FLOOR, ZB))
f.append(ext(sbox(ex + el + 0.3, ey + 3, ex + el + 1.5, ey + ew - 3), FLOOR, ZBT + 1.0))           # Anschlag ESP32
cx, cy, cl, cw, cz = CC
for yy in (cy + 0.3, cy + cw - 1.8): f.append(box(cx + 4, cx + 6, yy, yy + 1.5, FLOOR, cz))
f.append(box(cx + cl - 2, cx + cl, cy + 2, cy + cw - 2, FLOOR, cz))
kx, ky, kl, kw = KY
for yy in (ky + 0.3, ky + kw - 1.8): f.append(box(kx + 2, kx + kl - 2, yy, yy + 1.5, FLOOR, ZB))
f.append(box(WALL - 0.1, WALL + 0.6, SMA[0] - 6.5, SMA[0] + 6.5, FLOOR, SMA[1] + 6.0))           # Antennen-Klemmwand 2,2 mm
base = U([base] + f)
cut = [box(-1, WALL + 0.5, ey + ew / 2 - 5.5, ey + ew / 2 + 5.5, ZB - 0.4, ZBT + 4.0),               # USB
       cylx(3.3, -1, WALL + 0.7, cy=SMA[0], cz=SMA[1], sec=40)]
for xs in (18.0, 55.0):
    for y0, y1 in ((WALL - 0.5, WALL + 0.01), (BW - WALL - 0.01, BW - WALL + 0.5)):
        cut.append(box(xs - 8, xs + 8, y0, y1, ZT - 2.4, ZT - 1.4))
base = D(base, cut)

# ---------------- Box-Deckel (Schlitz fuer die T-Lasche, Mikrofon-Loecher)
so = rrect(WALL + 0.15, WALL + 0.15, BL - WALL - 0.15, BW - WALL - 0.15, RC - WALL - 0.15)
si = rrect(WALL + 1.35, WALL + 1.35, BL - WALL - 1.35, BW - WALL - 1.35, max(RC - WALL - 1.35, 0.5))
lid = U([ext(outer, ZT, H), ext(so.difference(si), ZT - 3.0, ZT)] +
        [box(xs - 7, xs + 7, y0, y1, ZT - 2.3, ZT - 1.5) for xs in (18.0, 55.0)
         for (y0, y1) in ((WALL + 0.15 - 0.45, WALL + 0.2), (BW - WALL - 0.2, BW - WALL - 0.15 + 0.45))])
tx, ty = TAB_LOCAL
SLOT = sbox(tx - 2.1, ty - 3.1, tx + 2.1, ty + 3.1)
lid = D(lid, [ext(SLOT, ZT - 4, H + 1)] + [cylz(0.8, ZT - 4, H + 1, cx=MIC[0] + 2.2 * i, cy=MIC[1] + 2.2 * j, sec=16) for i in (-1, 0, 1) for j in (-1, 0, 1)])

# ---------------- T-Lasche (steckt von innen durch den Deckel, Auge oben fuer den Bogen-Splint)
eye_z = (Z_ARM[0] - 0.35 - BOX_Z, Z_ARM[1] + 0.35 - BOX_Z)     # in Box-Koordinaten
top_z = -0.3 - BOX_Z
stem = box(tx - 1.8, tx + 1.8, ty - 2.8, ty + 2.8, ZT - 0.01, top_z)
foot = box(tx - 1.8, tx + 1.8, ty - 4.3, ty + 5.3, ZT - 2.0, ZT)
eye = box(tx - 3, tx + 3, ty - 1.45, ty + 1.45, eye_z[0], eye_z[1])
lasche = D(U([stem, foot]), [eye])

# ---------------- Referenzen Box
refs_box = {
 'ref_esp32': U([box(ex, ex + el, ey, ey + ew, ZB, ZBT), box(ex + 24, ex + 55, ey + 5, ey + 23, ZBT, ZBT + 3.2),
                 box(ex - 1, ex + 7, ey + ew / 2 - 4.5, ey + ew / 2 + 4.5, ZBT, ZBT + 3.3)]),
 'ref_lipo_300mAh': box(LIPO[0], LIPO[0] + LIPO[2], LIPO[1], LIPO[1] + LIPO[3], LIPO[4], LIPO[4] + LIPO[5]),
 'ref_cc1101_e07': U([box(cx, cx + cl, cy, cy + cw, cz, cz + 1.6), box(cx + 6, cx + 24, cy + 2, cy + 13, cz - 2.5, cz),
                      box(cx + cl - 6, cx + cl - 1, cy + 2.5, cy + 12.5, cz + 1.6, cz + 4.1),
                      box(cx - 1.6, cx + 0.4, SMA[0] - 4.75, SMA[0] + 4.75, SMA[1] - 4.75, SMA[1] + 4.75),
                      cylx(3.17, -5.5, cx - 1.6, cy=SMA[0], cz=SMA[1], sec=32)]),
 'ref_antenne_sma': U([cylx(4.6, -10.0, -0.01, cy=SMA[0], cz=SMA[1], sec=6), cylx(3.0, -60.0, -10.0, cy=SMA[0], cz=SMA[1], sec=24)]),
 'ref_ky038': U([box(kx, kx + kl, ky, ky + kw, ZB, ZBT), cylz(4.85, ZBT, ZBT + 6.7, cx=MIC[0], cy=MIC[1], sec=32),
                 box(kx + 12, kx + 22, ky + 2.5, ky + 12.5, ZBT, ZBT + 5.0)]),
}

# ================= Rig
def sg90():
    b = box(SV_X0, SV_X0 + 22.8, -6.1, 6.1, SV_BASE, SV_BASE + 22.7)
    t = box(SV_X0 - 4.7, SV_X0 + 22.8 + 4.7, -6.1, 6.1, TAB_Z, TAB_Z + 2.5)
    return U([b, t, cylz(5.9, SV_BASE + 22.6, SV_BASE + 26.7, sec=40), cylz(2.4, SV_BASE + 26.6, Z_SPL, sec=24)])

def arm(rot=0.0):
    hub = cylz(5.0, Z_SPL - 3.0, Z_SPL, sec=48)
    sp = trimesh.creation.extrude_polygon(spline_poly(cl=0.15), 3.4); sp.apply_translation((0, 0, Z_SPL - 3.2))
    sA = sector(3.0, R_F + 1.1, FA[1] - 9, FA[1]).union(Point(0, 0).buffer(4.5))
    sB = sector(3.0, R_F + 1.1, FB[1] - 9, FB[1])
    fA = sector(R_F - 1.0, R_F + 1.0, *FA); fB = sector(R_F - 1.0, R_F + 1.0, *FB)
    m = D(U([hub, ext(unary_union([sA, sB, fA, fB]), *Z_ARM)]), [sp])
    if rot: m.apply_transform(RM(math.radians(rot), [0, 0, 1]))
    return m

TP = 3.0
ribs = []
for bay in BAYS:
    r = sbox(0, 0, BL, BW)
    ribs += [poly_rig(r.exterior.buffer(3.0, cap_style=2, join_style=2), bay),
             poly_rig(LineString([(0, 0), (BL, BW)]).buffer(3.0), bay), poly_rig(LineString([(0, BW), (BL, 0)]).buffer(3.0), bay)]
ribs.append(Point(0, 0).buffer(26))
plate2d = unary_union(ribs)
HOLE = unary_union([Point(0, 0).buffer(19.0, 64), sbox(SV_X0 - 5.0, -6.6, SV_X0 + 27.8, 6.6)])  # Servo + Arm von oben einsetzen
slots = [sbox(sx - 1.6, -24, sx + 1.6, -12) for sx in (-24, 24)] + [sbox(sx - 1.6, 12, sx + 1.6, 24) for sx in (-24, 24)]
plate2d = plate2d.difference(unary_union([HOLE] + slots))
rig = ext(plate2d, 0, TP)
feat = []
# Servo-Wiege: zwei Waende neben dem Servo, Boden unter dem Servo, Saeulen ausserhalb des Splint-Radius
WZ0 = SV_BASE - 1.2
for sy in (-1, 1):
    y0, y1 = sorted((sy * 6.5, sy * 8.0))
    w = box(-21.0, 23.0, y0, y1, WZ0, -4.6)
    for xe in (SV_X0 - 2.35, SV_X0 + 22.8 + 2.35):                                          # Kabelbinder ober/unter den Ohren
        w = D(w, [box(xe - 1.2, xe + 1.2, y0 - 1, y1 + 1, TAB_Z + 3.3, TAB_Z + 4.5), box(xe - 1.2, xe + 1.2, y0 - 1, y1 + 1, TAB_Z - 2.0, TAB_Z - 0.8)])
    feat += [w, box(-21.0, -19.0, y0, y1, -4.7, 0.01), box(19.5, 23.0, y0, y1, -4.7, 0.01)]
feat.append(box(-21.0, 23.0, -8.0, 8.0, WZ0, SV_BASE))
# Eck-Fuehrungen aussen
for bay in BAYS:
    for (cx_, cy_, sx, sy) in ((0, BW, -1, 1), (BL, BW, 1, 1), (0, 0, -1, -1), (BL, 0, 1, -1)):
        if cy_ == 0: continue                                                                    # Innenseite fuehrt die Servo-Wiege
        sb = lambda xa, xb, ya, yb: sbox(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))
        g = unary_union([sb(cx_ + sx * 0.8, cx_ + sx * 2.4, cy_ + sy * 2.4, cy_ - sy * 12),
                         sb(cx_ + sx * 2.4, cx_ - sx * 12, cy_ + sy * 0.8, cy_ + sy * 2.4)])
        feat.append(ext(poly_rig(g, bay), LID_Z - 10, 0.01))
    for (px, py) in ((6, BW - 6), (BL - 6, BW - 6), (6, 6), (BL - 6, 6)):                       # Auflagenoppen
        q = poly_rig(Point(px, py), bay); feat.append(cylz(2.5, LID_Z + 0.05, 0.01, cx=q.x, cy=q.y, sec=20))
rig = U([rig] + [m for m in feat if m is not None])

parts = {'mini_01_box_unterteil': base, 'mini_02_box_deckel': lid, 'mini_03_t_lasche': lasche,
         'mini_04_rig': rig, 'mini_05_ausloese_arm_2fach': arm()}
refs = {**refs_box, 'ref_servo_sg90_rig': sg90(), 'asm_arm_60': arm(60), 'asm_arm_120': arm(120)}
for k, m in list(parts.items()) + list(refs.items()): m.export(f'out/{k}.stl')
json.dump({'BAYS': BAYS, 'BOX_Z': BOX_Z, 'H': H, 'parts': list(parts), 'refs': list(refs)}, open('out/index.json', 'w'))
for k, m in parts.items():
    b = m.bounds[1] - m.bounds[0]
    print(f'{k:28s} watertight={m.is_watertight} V={m.volume/1000:5.2f} cm3  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
