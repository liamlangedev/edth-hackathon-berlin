"""Sensor-Box FINAL (Drohne): Servo-Splint, Laschenschlitz, Schirmbecher, Schnapphaken, 4,7-mm-Antennenwand, Servokabelkanaele.
Masse in mm. x = Laenge, y = Breite, z = Hoehe (Boden bei 0)."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from lib import *

WALL, FLOOR, LID = 1.6, 1.2, 1.2
IL, IW = 100.0, 64.0
L, W = IL + 2 * WALL, IW + 2 * WALL          # 103,2 x 67,2
RC = 5.0
X0 = WALL

# ---------------- Servo SG90 aufrecht (Welle nach oben)
SV_X, SV_Y = 84.0, 38.0                       # Ecke des Gehaeuses (12,2 breit in x, 22,8 lang in y)
SHAFT = (SV_X + 6.1, SV_Y + 6.0)              # Welle 6 mm vom vorderen Ende
Z_SPLINE_TOP = FLOOR + 30.4
ZT = Z_SPLINE_TOP + 1.2                       # Unterkante Deckel
H = ZT + LID                                  # Gesamthoehe ca. 33,8
R_ARC = 12.0                                  # Radius des Bogen-Splints
A_LUG = (55.0, 85.0)                          # Winkel der Deckel-Oesen (Grad, gegen x-Achse)
A_LINE = 70.0                                 # Leine laeuft zwischen den Oesen durch
FINGER = (45.0, 105.0)                         # Bogen-Splint im geschlossenen Zustand
OPEN_DEG = 60.0                               # Drehung zum Ausloesen
Z_ARM = (Z_SPLINE_TOP - 2.7, Z_SPLINE_TOP - 0.7)
Z_FIN = (Z_SPLINE_TOP - 3.7, Z_SPLINE_TOP - 0.7)       # Splint 3 mm hoch
FW = 1.5                                               # halbe Splintbreite (3 mm)

def rrect(x0, y0, x1, y1, r): return sbox(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, 16)
def ext(poly, z0, z1):
    ps = list(poly.geoms) if hasattr(poly, 'geoms') else [poly]
    ms = [trimesh.creation.extrude_polygon(p, z1 - z0) for p in ps if p.area > 0.01]
    m = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    m.apply_translation((0, 0, z0)); return m
def polar(r, deg, c=SHAFT): return (c[0] + r * math.cos(math.radians(deg)), c[1] + r * math.sin(math.radians(deg)))
def sector(r0, r1, a0, a1, c=SHAFT, n=40):
    pts = [polar(r1, a0 + (a1 - a0) * i / n, c) for i in range(n + 1)] + [polar(r0, a1 - (a1 - a0) * i / n, c) for i in range(n + 1)]
    return Polygon(pts)

outer = rrect(0, 0, L, W, RC)
inner = rrect(WALL, WALL, L - WALL, W - WALL, RC - WALL)
ZB = FLOOR + 2.0; ZBT = ZB + 1.6
ZB_CC = FLOOR + 4.3                           # CC1101 hoeher, damit die SMA-Buchse ueber dem Boden liegt
B = {   # Platinen (x0, y0, laenge, breite, z_unten)
    'esp32':  (X0 + 2.0, X0 + 2.0, 55.0, 28.0, ZB),
    'cc1101': (X0 + 2.6, X0 + 34.5, 30.0, 15.0, ZB_CC),   # E07-M1101D, umgedreht: Stifte nach oben, SMA an der Wand
    'ky038':  (X0 + 61.0, X0 + 2.0, 36.0, 15.0, ZB),
}
LIPO = (38.7, 34.3, 40.0, 30.0, 13.0)                   # 1S-LiPo bis 40 x 30 x 13 mm (1000-1200 mAh)
Z_RIB = FLOOR + 2.0
MIC = (B['ky038'][0] + 30.5, B['ky038'][1] + 7.5)
SMA = (B['cc1101'][1] + B['cc1101'][3] / 2, ZB_CC + 0.8)   # (y, z) der SMA-Achse
CHUTE = (52.0, 38.0)
POCKET = (32.0, 22.0, 72.0, 54.0)                # Schirmfach innen (x0, y0, x1, y1)
PK_DEPTH = 9.0                                   # Tiefe ab Deckeloberkante

base = U([ext(outer, 0, FLOOR), ext(outer.difference(inner), FLOOR, ZT)])
feat = []
# Platinenrahmen mit Kabelluecken
for n, (x, y, l, w, zb) in B.items():
    for yy in (y + 0.3, y + w - 1.8):
        feat.append(box(x + 2, x + l - 2, yy, yy + 1.5, FLOOR, zb))
    fence = sbox(x - 1.2, y - 1.2, x + l + 1.2, y + w + 1.2).difference(sbox(x - 0.2, y - 0.2, x + l + 0.2, y + w + 0.2))
    cut = [sbox(x - 3, y + w * 0.2, x + 0.5, y + w * 0.8)] if n == 'esp32' else []                 # USB-Seite offen
    if n == 'cc1101': cut = [sbox(x - 3, y - 2, x + 3.5, y + w + 2)]                                 # SMA-Seite ganz offen
    cut.append(sbox(x + l * 0.35, y - 2, x + l * 0.65, y + w + 2))
    feat.append(ext(fence.difference(unary_union(cut)), FLOOR, zb + 1.6 + 0.8))
lx, ly, ll, lw, lh = LIPO
# Akkufach: Rahmen 6 mm hoch, Auflagerippen mit Kabelbinder-Kanal darunter (Binder laeuft laengs um den Akku)
BAY = (36.0, 32.9, 81.2, W - WALL + 0.05)
bf = sbox(BAY[0], BAY[1], BAY[2], BAY[3]).difference(sbox(BAY[0] + 1.2, BAY[1] + 1.2, BAY[2] - 1.2, BAY[3] + 1))
bf = bf.difference(unary_union([sbox(BAY[0] - 1, ly + 12, BAY[2] + 1, ly + 18), sbox(lx + 8, BAY[1] - 1, lx + 14, BAY[1] + 2)]))   # Binder- und Kabelluecken
feat.append(ext(bf, FLOOR, FLOOR + 6.0))
for (y0, y1) in ((ly + 1, ly + 11), (ly + 19, ly + 29)):
    for xx in (lx + 2, lx + 13, lx + 24, lx + 35):
        feat.append(box(xx, xx + 3, y0, y1, FLOOR - 0.01, Z_RIB))
# Halter Spannungswandler (Mini-360 o. ae., bis 18 x 12 mm), Kabelbinder-Schlitze
CONV = (61.0, 20.6, 18.0, 12.0)
cf = sbox(CONV[0] - 1.2, CONV[1] - 1.2, CONV[0] + CONV[2] + 1.2, CONV[1] + CONV[3] + 1.2).difference(sbox(CONV[0] - 0.2, CONV[1] - 0.2, CONV[0] + CONV[2] + 0.2, CONV[1] + CONV[3] + 0.2))
cf = cf.difference(unary_union([sbox(CONV[0] + 6, CONV[1] - 2, CONV[0] + 12, CONV[1] + CONV[3] + 2), sbox(CONV[0] - 2, CONV[1] + 3, CONV[0] + CONV[2] + 2, CONV[1] + 9)]))
feat.append(ext(cf, FLOOR, FLOOR + 3.5))
# CC1101: Rastnasen auf den Laengsrahmen (Modul haelt ohne Antennenmutter)
_cx, _cy, _cl, _cw, _cz = B['cc1101']
for yy, d in ((_cy - 0.2, 1), (_cy + _cw + 0.2, -1)):
    for xs in (_cx + 9, _cx + 19):
        feat.append(hull([(x, y, z) for x in (xs, xs + 4) for (y, z) in ((yy - d * 1.0, _cz + 1.65), (yy + d * 0.7, _cz + 1.65), (yy + d * 0.0, _cz + 2.6), (yy - d * 1.0, _cz + 2.6))]))
        feat.append(box(xs, xs + 4, *sorted((yy - d * 1.0, yy - d * 0.0)), FLOOR, _cz + 2.6))
# Servo-Tasche: Fuss-Rahmen + Laschenstuetzen mit Kabelbinder-Loch
sf = sbox(SV_X - 1.2, SV_Y - 1.2, SV_X + 12.2 + 1.2, SV_Y + 22.8 + 1.2).difference(sbox(SV_X - 0.2, SV_Y - 0.2, SV_X + 12.4, SV_Y + 23.0))
feat.append(ext(sf.difference(unary_union([sbox(SV_X + 2, SV_Y + 20, SV_X + 10.2, SV_Y + 26), sbox(SV_X + 2, SV_Y - 3, SV_X + 10.2, SV_Y + 1)])), FLOOR, FLOOR + 4.0))   # beide Enden offen fuers Servokabel
TAB_Z = FLOOR + 15.9
for (y0, y1, ty0, ty1) in ((SV_Y - 4.5, SV_Y - 0.3, SV_Y - 2.4, SV_Y + 0.1), (SV_Y + 23.1, W - WALL + 0.1, SV_Y + 22.7, SV_Y + 25.6)):
    post = box(SV_X + 1.0, SV_X + 11.2, y0, y1, FLOOR, TAB_Z - 0.05)
    yc = (SV_Y - 2.4) if y0 < SV_Y else (SV_Y + 25.2)
    feat.append(D(post, [box(SV_X - 1, SV_X + 13.2, yc - 1.0, yc + 1.0, TAB_Z - 5.0, TAB_Z - 2.5),            # Kabelbinder
                         box(SV_X - 1, SV_X + 13.2, ty0, ty1, FLOOR - 0.01, FLOOR + 4.5)]))                      # Kabeltunnel am Boden
# Antennen-Flansch: Wand an der SMA-Buchse auf 2,2 mm verstaerkt
feat.append(box(WALL - 0.1, WALL + 0.6, SMA[0] - 8, SMA[0] + 8, FLOOR, SMA[1] + 8))
SMA_OUT = 5.0                                                                                    # geschlossene Kappe fuer den SMA-Stutzen
feat.append(box(-SMA_OUT, 0.01, SMA[0] - 7.5, SMA[0] + 7.5, 0, ZT))                                 # Antennenkappe aussen, volle Hoehe
# Kabelbinder-Oesen am Boden
def tie(cx, cy, ang=0):
    a = box(-4, 4, -3, 3, 0, 4.0)
    a = D(a, [box(-5, 5, -1.9, 1.9, -0.1, 2.0)])          # Tunnel fuer Kabelbinder bis 3,6 mm
    a.apply_transform(RM(math.radians(ang), [0, 0, 1])); a.apply_translation((cx, cy, FLOOR - 0.01)); return a
TIES = [(14.0, 58.5, 0), (28.0, 58.5, 0), (84.5, 27.0, 90)]
feat += [tie(*t) for t in TIES]
# Kabelhaken oben an der Rueckwand (und einer an der linken Wand)
def hook_back(cx):
    yw = W - WALL
    arm = box(cx - 3, cx + 3, yw - 5.0, yw + 0.1, 21.0, 22.6)
    lip = box(cx - 3, cx + 3, yw - 5.0, yw - 4.0, 22.6, 25.6)
    gus = hull([(x, y, z) for x in (cx - 3, cx + 3) for (y, z) in ((yw + 0.1, 15.5), (yw + 0.1, 21.0), (yw - 5.0, 21.0))])
    return U([arm, lip, gus])
feat += [hook_back(x) for x in (20.0, 45.0, 72.0)]
feat.append(U([box(WALL - 0.1, WALL + 5.0, 54.0, 60.0, 21.0, 22.6), box(WALL + 4.0, WALL + 5.0, 54.0, 60.0, 22.6, 25.6),
               hull([(x, y, z) for y in (54.0, 60.0) for (x, z) in ((WALL - 0.1, 15.5), (WALL - 0.1, 21.0), (WALL + 5.0, 21.0))])]))
# Kontroll-LED KY-009: senkrecht an der linken Wand, LED zeigt durchs Seitenfenster, von oben einschieben
LED_Y = (12.2, 30.7); LED_Z = (13.2, 28.2); LED_C = (21.45, 20.7)
feat += [box(WALL - 0.1, 3.6, 12.0, 30.5, 12.6, 14.2), box(3.6, 5.4, 11.0, 30.5, 12.6, 13.2), box(5.4, 6.4, 12.0, 27.5, 12.6, 15.5),
         D(box(WALL - 0.1, 6.4, 9.5, 12.0, 12.6, 28.5), [box(3.6, 5.4, 11.0, 12.1, 13.1, 29)])]
def vclip(cx, zc):                                                                   # senkrechter Clip, Draht laeuft in z
    yw = W - WALL
    c = box(cx - 2.0, cx + 2.0, yw - 3.0, yw + 0.1, zc - 1.5, zc + 1.5)
    return D(c, [box(cx - 0.6, cx + 0.6, yw - 2.2, yw - 0.8, zc - 2, zc + 2), box(cx - 0.45, cx + 0.45, yw - 3.1, yw - 2.0, zc - 2, zc + 2)])
ANT_X = (6.0, 98.5)
feat += [vclip(x, z) for x in ANT_X for z in (11.0, 21.0)]
# ---- Army-Crate-Panzerung: Eckschutz ueber volle Hoehe, Baender oben/unten, senkrechte Rippen
CR_C, CR_R = 2.0, 1.5                                        # Eckschutz / Rippen stehen so weit ab
def corner_guard(cx, cy, sx, sy):
    leg = 14.0
    sq = sbox(min(cx, cx - sx * leg), min(cy, cy - sy * leg), max(cx, cx - sx * leg), max(cy, cy - sy * leg)).buffer(CR_C + 1, join_style=2)
    sq = sq.intersection(sbox(min(cx - sx * leg, cx + sx * 9), min(cy - sy * leg, cy + sy * 9), max(cx - sx * leg, cx + sx * 9), max(cy - sy * leg, cy + sy * 9)))
    g = outer.buffer(CR_C, 16).intersection(sq)
    return U([ext(g.difference(outer.buffer(-0.05)), 0, ZT), ext(g.difference(outer.buffer(0.2, 16)), ZT - 0.01, H)])
CRATE = [corner_guard(0, 0, -1, -1), corner_guard(L, 0, 1, -1), corner_guard(0, W, -1, 1), corner_guard(L, W, 1, 1)]
ring = outer.buffer(CR_R, 16, join_style=2).difference(outer.buffer(-0.05))
CRATE += [ext(ring, 0, 4.0), ext(ring, ZT - 3.4, ZT)]
for x in (15.0, 46.5, 80.0):                                               # Laengswaende (zwischen den Rastfenstern)
    for y0, y1 in ((-CR_R, 0.05), (W - 0.05, W + CR_R)): CRATE.append(box(x - 1.5, x + 1.5, y0, y1, 0, ZT))
for y in (22.0, 45.0): CRATE.append(box(L - 0.05, L + CR_R, y - 1.5, y + 1.5, 0, ZT))   # rechte Wand
feat += CRATE
# ---- Einhaengeleisten (gegenueber dem Servo-Splint): Keil, oben buendig, Unterseite 45 Grad
HK_Z0 = ZT - 5.2                                   # Unterkante der Schraege an der Wand (27,6)
HK_U = 3.0                                         # Ueberstand nach aussen
HOOKS = [('vorne', 17.0, 26.0), ('links', 16.0, 32.0)]
def ledge(side, a0, a1):
    prof = [(-0.05, HK_Z0), (HK_U, HK_Z0 + HK_U), (HK_U, ZT), (-0.05, ZT)]          # (u nach aussen, z)
    if side == 'vorne': pts = [(x, -u, z) for x in (a0, a1) for (u, z) in prof]
    else:               pts = [(-u, y, z) for y in (a0, a1) for (u, z) in prof]
    return hull(pts)
feat += [ledge(*h) for h in HOOKS]
base = U([base] + feat)
cut = []
ex, ey, el, ew, _ = B['esp32']
cut.append(box(-3, WALL + 0.5, ey + ew / 2 - 5.5, ey + ew / 2 + 5.5, ZB - 0.4, ZBT + 4.6))          # USB-C
cut.append(box(-1, WALL + 0.7, LED_C[0] - 3.0, LED_C[0] + 3.0, LED_C[1] - 2.0, LED_C[1] + 2.0))           # LED-Fenster seitlich
cut += [cylx(3.4, -SMA_OUT + 1.0, WALL + 0.7, cy=SMA[0], cz=SMA[1], sec=40), box(-SMA_OUT + 1.0, WALL + 0.7, SMA[0] - 3.4, SMA[0] + 3.4, SMA[1], ZT + 1)]   # Schlitz von oben, aussen 1 mm geschlossen
SNAP_X = (33.0, 60.0)
Z_C = ZT - 4.2                                                                       # Rastkante
for xs in SNAP_X:                                                                    # Rastfenster durch die Wand
    cut += [box(xs - 5.5, xs + 5.5, -3, WALL + 0.01, ZT - 6.6, Z_C), box(xs - 5.5, xs + 5.5, W - WALL - 0.01, W + 3, ZT - 6.6, Z_C)]
base = D(base, cut)

# ---------------- Deckel
skirt_o = rrect(WALL + 0.15, WALL + 0.15, L - WALL - 0.15, W - WALL - 0.15, RC - WALL - 0.15)
skirt_i = rrect(WALL + 1.35, WALL + 1.35, L - WALL - 1.35, W - WALL - 1.35, max(RC - WALL - 1.35, 0.5))
skirt = skirt_o.difference(skirt_i)
for xs in SNAP_X: skirt = skirt.difference(sbox(xs - 6.0, -1, xs + 6.0, W + 1))                    # Platz fuer die Schnapphaken
lid = U([ext(outer, ZT, H), ext(skirt, ZT - 3.0, ZT)])
hooks = []
for xs in SNAP_X:
    for side in (0, 1):
        ys = WALL + 0.15 if side == 0 else W - WALL - 0.15                                         # Aussenflaeche Schuerze
        d = -1 if side == 0 else 1                                                                  # nach aussen
        tab = box(xs - 5.0, xs + 5.0, *sorted((ys, ys - d * 1.2)), ZT - 6.5, ZT + 0.01)
        barb = hull([(x, y, z) for x in (xs - 4.0, xs + 4.0) for (y, z) in ((ys - d * 0.3, ZT - 6.5), (ys + d * 0.8, Z_C - 0.35), (ys + d * 0.8, Z_C - 0.05), (ys - d * 0.3, Z_C - 0.05))])
        hooks += [tab, barb]
lugs = []
for a in A_LUG:                                                                     # Oesen fuer den Bogen-Splint
    lug = ext(sector(R_ARC - 3.9, R_ARC + 3.9, a - 4.5, a + 4.5), Z_FIN[0] - 1.6, ZT + 0.01)
    hole = ext(sector(R_ARC - FW - 0.45, R_ARC + FW + 0.45, a - 7, a + 7), Z_FIN[0] - 0.35, Z_FIN[1] + 0.35)
    lugs.append(D(lug, [hole]))
ANT_Y = W - 6.2
def hclip(cx):                                                                       # Clip am Deckel, Draht laeuft in x
    c = box(cx - 2.0, cx + 2.0, ANT_Y - 1.5, ANT_Y + 1.5, ZT - 2.2, ZT + 0.01)
    return D(c, [box(cx - 3, cx + 3, ANT_Y - 0.6, ANT_Y + 0.6, ZT - 1.8, ZT - 0.6), box(cx - 3, cx + 3, ANT_Y - 0.45, ANT_Y + 0.45, ZT - 2.3, ZT - 1.7)])
lid = U([lid] + hooks + lugs + [hclip(x) for x in (9.0, 26.0, 44.0, 62.0, 80.0, 95.0)])
# Schirmbecher: separates Teil, Deckel hat nur eine Oeffnung (kein Ueberhang mehr im Druck)
P_in = rrect(*POCKET, 2.0)
P_reb = rrect(POCKET[0] - 1, POCKET[1] - 1, POCKET[2] + 1, POCKET[3] + 1, 3.0)
P_out = P_reb.buffer(1.2, 16)
Z_FL = H - PK_DEPTH
SLOT = sector(8.1, 15.9, A_LINE - 8.5, A_LINE + 8.5)                                # Schlitz fuer die Rig-Lasche
lcut = [ext(P_out, ZT - 1, H + 1), ext(SLOT, ZT - 4, H + 1)]
for i in range(-1, 2):
    for j in range(-1, 2):
        lcut.append(cylz(0.8, ZT - 4, H + 1, cx=MIC[0] + 2.2 * i, cy=MIC[1] + 2.2 * j, sec=16))
lid = D(lid, lcut)
TK = 1.6                                                                            # Klappendicke
cup = U([ext(P_out.buffer(-0.12, 16), Z_FL - 1.6, H), ext(P_out.buffer(2.0, 16), ZT - 1.2, ZT - 0.02)] +
          [ext(P_out.buffer(2.0 * (k + 1) / 6, 16), ZT - 1.2 - 2.0 + 2.0 * k / 6 - 0.01, ZT - 1.2 - 2.0 + 2.0 * (k + 1) / 6 + 0.01) for k in range(6)])   # 45-Grad-Stuetzschraege
cup = D(cup, [ext(P_in, Z_FL, H + 1), ext(P_reb, H - TK, H + 1)] +
             [box(POCKET[0] + 7, POCKET[2] - 7, y0, y1, H - TK + 0.5, H - TK + 1.1) for y0, y1 in ((POCKET[1] - 1.5, POCKET[1] - 0.9), (POCKET[3] + 0.9, POCKET[3] + 1.5))] +
             [cylz(1.5, Z_FL - 4, Z_FL + 0.5, cx=CHUTE[0] + dx, cy=CHUTE[1], sec=20) for dx in (-3.5, 3.5)])
cup = U([cup, D(box(CHUTE[0] - 7, CHUTE[0] + 7, CHUTE[1] - 4, CHUTE[1] + 4, Z_FL - 3.2, Z_FL - 1.55),
                [cylz(1.5, Z_FL - 4, Z_FL, cx=CHUTE[0] + dx, cy=CHUTE[1], sec=20) for dx in (-3.5, 3.5)])])

# ---------------- Ausloese-Arm mit Bogen-Splint (auf Servowelle, 25 Zaehne, Spiel 0,15)
def release_arm(rot=0.0):
    hub = cylz(5.0, Z_SPLINE_TOP - 3.0, Z_SPLINE_TOP + 0.0, cx=SHAFT[0], cy=SHAFT[1], sec=48)
    sp = trimesh.creation.extrude_polygon(affinity.translate(spline_poly(cl=0.15), SHAFT[0], SHAFT[1]), 3.4)
    sp.apply_translation((0, 0, Z_SPLINE_TOP - 3.2))
    a_arm = FINGER[1]
    arm = ext(sector(3.0, R_ARC + FW + 0.1, a_arm - 10, a_arm + 10).union(Point(*SHAFT).buffer(4.5)), *Z_ARM)
    spoke = ext(sector(6.8, R_ARC + FW + 0.1, a_arm - 10, a_arm + 10), *Z_FIN)
    finger = ext(sector(R_ARC - FW, R_ARC + FW, FINGER[0], FINGER[1]), *Z_FIN)
    m = D(U([hub, arm, spoke, finger]), [sp])
    if rot: m.apply_transform(RM(math.radians(rot), [0, 0, 1], [SHAFT[0], SHAFT[1], 0]))
    return m
arm = release_arm()

# ---------------- Klappe fuer den Schirmbecher (1,6 mm, durchgehende Rastleisten, 2 Loecher fuer die Reissleine)
kl = ext(P_reb.buffer(-0.15, 16), H - TK, H)
kl = U([kl] + [box(POCKET[0] + 8, POCKET[2] - 8, y0, y1, H - TK + 0.6, H - TK + 1.0) for y0, y1 in ((POCKET[1] - 1.4, POCKET[1] - 0.8), (POCKET[3] + 0.8, POCKET[3] + 1.4))])
kl = D(kl, [cylz(1.1, H - 3, H + 1, cx=(POCKET[0] + POCKET[2]) / 2 + dx, cy=(POCKET[1] + POCKET[3]) / 2, sec=16) for dx in (-3, 3)]
          + [box(POCKET[2] - 5, POCKET[2] + 2, (POCKET[1] + POCKET[3]) / 2 - 4, (POCKET[1] + POCKET[3]) / 2 + 4, H - 0.6, H + 1)])
klappe = kl

# ---------------- Referenzteile
def board(n, comps):
    x, y, l, w, zb = B[n]; return U([box(x, x + l, y, y + w, zb, zb + 1.6)] + comps)
cx, cy, cl, cw, czb = B['cc1101']
refs = {
 'ref_esp32': board('esp32', [box(ex + 24, ex + 55, ey + 5, ey + 23, ZBT, ZBT + 3.2), box(ex - 1, ex + 7, ey + ew / 2 - 4.5, ey + ew / 2 + 4.5, ZBT, ZBT + 3.3),
                              box(ex + 2, ex + 53, ey + 1.2, ey + 3.7, ZBT, ZBT + 2.5), box(ex + 2, ex + 53, ey + ew - 3.7, ey + ew - 1.2, ZBT, ZBT + 2.5)]),
 'ref_dupont_esp32': U([box(ex + 2, ex + 53, ey + 1.2, ey + 3.7, ZBT + 2.5, ZBT + 16.5), box(ex + 2, ex + 53, ey + ew - 3.7, ey + ew - 1.2, ZBT + 2.5, ZBT + 16.5)]),
 'ref_cc1101_e07': U([board('cc1101', [box(cx + 6, cx + 24, cy + 2, cy + 13, czb - 2.5, czb)]),           # Abschirmblech nach unten
                      box(cx + cl - 6, cx + cl - 1, cy + 2.5, cy + 12.5, czb + 1.6, czb + 4.1),  # Stiftleiste oben
                      box(cx - 1.6, cx + 0.4, SMA[0] - 4.75, SMA[0] + 4.75, SMA[1] - 4.75, SMA[1] + 4.75),          # SMA-Flansch
                      cylx(3.17, -3.5, cx - 1.6, cy=SMA[0], cz=SMA[1], sec=32)]),                                  # SMA-Gewinde durch die Wand
 'ref_ky038_big_sound': board('ky038', [cylz(4.85, ZBT, ZBT + 6.7, cx=MIC[0], cy=MIC[1], sec=32),
                                        box(B['ky038'][0] + 12, B['ky038'][0] + 22, B['ky038'][1] + 2.5, B['ky038'][1] + 12.5, ZBT, ZBT + 5.0)]),
 'ref_ky009_led': U([box(3.7, 5.3, *LED_Y, *LED_Z), box(2.1, 3.7, LED_C[0] - 2.5, LED_C[0] + 2.5, LED_C[1] - 2.5, LED_C[1] + 2.5),
                     box(4.0, 5.0, LED_Y[1], LED_Y[1] + 7.3, 17.0, 24.0), box(3.2, 5.8, LED_Y[1] + 7.3, LED_Y[1] + 17.3, 16.5, 24.5)]),
 'ref_lipo_1s_1200mAh': box(lx, lx + ll, ly, ly + lw, Z_RIB, Z_RIB + lh),
 'ref_wandler': box(CONV[0], CONV[0] + CONV[2], CONV[1], CONV[1] + CONV[3], FLOOR, FLOOR + 5.0),
 'ref_servo_sg90': U([box(SV_X, SV_X + 12.2, SV_Y, SV_Y + 22.8, FLOOR, FLOOR + 22.7),
                      box(SV_X, SV_X + 12.2, SV_Y - 4.7, SV_Y + 22.8 + 4.7, TAB_Z, TAB_Z + 2.5),
                      cylz(5.9, FLOOR + 22.6, FLOOR + 26.7, cx=SHAFT[0], cy=SHAFT[1], sec=40),
                      cylz(2.4, FLOOR + 26.6, Z_SPLINE_TOP, cx=SHAFT[0], cy=SHAFT[1], sec=24)]),
}
ZW = ZT - 1.2
YV = W - WALL - 1.5
pts = [(ANT_X[0], SMA[0], ZB_CC + 1.9), (ANT_X[0], YV, ZB_CC + 1.9), (ANT_X[0], YV, ZT - 4.5), (ANT_X[0], ANT_Y, ZW),
       (ANT_X[1], ANT_Y, ZW), (ANT_X[1], YV, ZT - 4.5), (ANT_X[1], YV, 4.0)]
segs = []
for p, q in zip(pts[:-1], pts[1:]):
    sp = trimesh.creation.icosphere(subdivisions=1, radius=0.5)
    segs.append(hull(np.vstack([sp.vertices + np.array(p), sp.vertices + np.array(q)])))
refs['ref_antenne_draht'] = U(segs)
ANT_LEN = sum(np.linalg.norm(np.subtract(q, p)) for p, q in zip(pts[:-1], pts[1:]))
print('Drahtweg', round(ANT_LEN), 'mm')
refs['asm_arm_offen'] = release_arm(OPEN_DEG)

parts = {'box_01_unterteil': base, 'box_02_deckel': lid, 'box_03_ausloese_arm': arm, 'box_04_schirmbecher': cup, 'box_05_becher_klappe': klappe}
for k, m in list(parts.items()) + list(refs.items()): m.export(f'out/{k}.stl')
json.dump({'parts': list(parts), 'refs': list(refs), 'H': H, 'ZT': ZT}, open('out/index.json', 'w'))
for k, m in parts.items():
    b = m.bounds[1] - m.bounds[0]
    print(f'{k:30s} watertight={m.is_watertight} V={m.volume/1000:5.1f} cm3  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
print('Gesamthoehe', round(H, 1))
