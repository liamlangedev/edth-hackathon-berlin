"""Abwurf-Rig fuer 4 Sensor-Boxen v3 unter einer Drohne (ohne eigene Elektrik).
Jede Box haengt an einer starren Lasche, die durch einen Schlitz im Deckel greift.
Der Bogen-Splint der Box faehrt durch das Auge der Lasche -> Box klinkt sich selbst per Funk aus.
Koordinaten: z wie bei der Box (Deckeloberkante bei z = H). Rig liegt darueber."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from lib import *
exec(open('build_box3.py').read().split('outer = rrect')[0].split('from lib import *')[1])

GAP = 2.6                      # halber Abstand zwischen den Boxen
PAD = 2.0                      # Auflagenoppen: Luft zwischen Deckel und Rig-Platte
Z_P0 = H + PAD                 # Unterseite Platte
TP = 3.2                       # Plattendicke
Z_P1 = Z_P0 + TP
RIB = 6.0
CL, GW, GD = 0.8, 1.6, 12.0    # Fuehrung: Spiel, Wandstaerke, Tiefe

# Platzierung: linke Spalte Antenne nach -x (rot 0), rechte Spalte gedreht (rot 180) -> Antenne nach +x
BAYS = [(-GAP - L, -GAP - W, 0), (-GAP - L, GAP, 0), (GAP + L, -GAP, 180), (GAP + L, GAP + W, 180)]

def to_rig(m, bay):
    ox, oy, rot = bay; m = m.copy()
    if rot: m.apply_transform(RM(math.radians(rot), [0, 0, 1]))
    m.apply_translation((ox, oy, 0)); return m
def pt_rig(p, bay):
    ox, oy, rot = bay
    return (ox + p[0], oy + p[1]) if rot == 0 else (ox - p[0], oy - p[1])
def poly_rig(poly, bay):
    ox, oy, rot = bay
    if rot: poly = affinity.rotate(poly, rot, origin=(0, 0))
    return affinity.translate(poly, ox, oy)

# --- Lasche (im Box-Koordinatensystem), haengt von der Platte durch den Deckelschlitz
A_TAB = A_LINE                                    # 70 Grad, zwischen den Deckel-Oesen (55/85)
TAB = sector(9.2, 14.8, A_TAB - 6.5, A_TAB + 6.5)
EYE = sector(R_ARC - 1.45, R_ARC + 1.45, A_TAB - 9, A_TAB + 9)
Z_TAB0 = Z_ARM[0] - 1.9
SLOT = sector(8.8, 15.2, A_TAB - 8.0, A_TAB + 8.0)   # Schlitz im Deckel (statt der 2 Leinenloecher)
def tab_box():
    t = ext(TAB, Z_TAB0, Z_P0 + 0.01)
    t = D(t, [ext(EYE, Z_ARM[0] - 0.35, Z_ARM[1] + 0.35)])
    return t

# --- Platte: Rahmen + Diagonalen je Bucht + Nabe mit Gurtschlitzen
ribs = []
for bay in BAYS:
    r = sbox(0, 0, L, W)
    ribs.append(poly_rig(r.exterior.buffer(RIB / 2, cap_style=2, join_style=2), bay))
    ribs.append(poly_rig(LineString([(0, 0), (L, W)]).buffer(RIB / 2), bay))
    ribs.append(poly_rig(LineString([(0, W), (L, 0)]).buffer(RIB / 2), bay))
    ribs.append(poly_rig(Point(*polar(12, A_TAB)).buffer(10), bay))                 # Laschen-Insel
    ribs.append(poly_rig(Point(51.6, 33.6).buffer(6), bay))                          # Oese Reissleine
HUB = sbox(-32, -32, 32, 32)
plate2d = unary_union(ribs + [HUB])
holes = [sbox(sx - 1.6, -13, sx + 1.6, 13) for sx in (-24, 24)]                       # Gurtschlitze 25-mm-Klett
holes += [sbox(-13, sy - 1.6, 13, sy + 1.6) for sy in (-24, 24)]
for bay in BAYS:
    holes.append(Point(*pt_rig((51.6, 33.6), bay)).buffer(1.6, 12))                  # Reissleine Fallschirm
xs = L + GAP; ys = W + GAP
for sx in (-1, 1):                                                                     # Kabelbinder-Loecher aussen (Landegestell/Arme)
    for sy in (-1, 1):
        for d in (0, 1):
            holes.append(Point(sx * (xs - 14 - 6 * d), sy * (ys - 2.5)).buffer(1.6, 12))
plate2d = plate2d.difference(unary_union(holes))
rig = ext(plate2d, Z_P0, Z_P1)

feat = []
for bay in BAYS:
    feat.append(to_rig(tab_box(), bay))
    # Auflagenoppen auf dem Deckelrand (vier Ecken)
    for (px, py) in ((8, 8), (L - 8, 8), (8, W - 8), (L - 8, W - 8)):
        q = pt_rig((px, py), bay); feat.append(cylz(3.0, H + 0.05, Z_P0 + 0.01, cx=q[0], cy=q[1], sec=24))
    # Eck-Fuehrungen (L-Winkel aussen an der Box), unten mit Einfuehrschraege
    for (cx_, cy_, sx, sy) in ((0, 0, -1, -1), (L, 0, 1, -1), (0, W, -1, 1), (L, W, 1, 1)):
        g = Polygon([(cx_ + sx * CL, cy_ + sy * CL), (cx_ + sx * (CL + GW), cy_ + sy * CL), (cx_ + sx * (CL + GW), cy_ - sy * 14),
                     (cx_ + sx * CL, cy_ - sy * 14)])
        g2 = Polygon([(cx_ + sx * CL, cy_ + sy * CL), (cx_ - sx * 14, cy_ + sy * CL), (cx_ - sx * 14, cy_ + sy * (CL + GW)),
                      (cx_ + sx * (CL + GW), cy_ + sy * (CL + GW)), (cx_ + sx * (CL + GW), cy_ + sy * CL)])
        gp = unary_union([g.buffer(0), g2.buffer(0)])
        gm = ext(poly_rig(gp, bay), Z_P0 - GD, Z_P0 + 0.01)
        feat.append(gm)
rig = U([rig] + feat)

# --- Deckel-Variante fuer die Drohne: Schlitz statt der zwei Leinenloecher
lid = trimesh.load('out/box3_02_deckel.stl')
lid_d = D(lid, [ext(SLOT, ZT - 4, H + 1)])

lid_d.export('out/box3_02b_deckel_drohne.stl')
rig.export('out/rig_01_abwurf_4x.stl')
b = rig.bounds[1] - rig.bounds[0]
print(f'Rig: watertight={rig.is_watertight} V={rig.volume/1000:.1f} cm3 ~{rig.volume/1000*1.24*0.75:.0f} g  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
print(f'Deckel Drohne: watertight={lid_d.is_watertight}')
json.dump({'BAYS': BAYS, 'Z_P0': Z_P0, 'Z_P1': Z_P1}, open('out/rig.json', 'w'))
