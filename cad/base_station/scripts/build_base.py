"""Base Station: Gehaeuse (senkrecht) + Mast/Stativ-Halter.
Koordinaten: x = Breite, y = Hoehe (y = 0 unten, Antenne oben), z = Tiefe (z = 0 Rueckwand aussen, Front bei z = DEP).
Druck: Unterteil mit der Rueckwand aufs Bett, Deckel mit der Front aufs Bett, Halter flach."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union
from lib import *

def rrect(x0, y0, x1, y1, r): return sbox(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, 16)
def ext(poly, z0, z1):
    ps = list(poly.geoms) if hasattr(poly, 'geoms') else [poly]
    ms = [trimesh.creation.extrude_polygon(p.buffer(0.001, join_style=2).simplify(0.01), z1 - z0) for p in ps if p.area > 0.01]
    for q in ms: q.merge_vertices()
    m = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    m.apply_translation((0, 0, z0)); return m
def cyly(r, y0, y1, cx=0, cz=0, sec=48):
    m = trimesh.creation.cylinder(radius=r, height=y1 - y0, sections=sec)
    m.apply_transform(RM(-math.pi / 2, [1, 0, 0])); m.apply_translation((cx, (y0 + y1) / 2, cz)); return m

WALL, BACK, LIDT = 2.0, 2.0, 2.0
IW, IH, ID = 66.0, 120.0, 44.0                   # tiefer: Pins + DuPont-Stecker zeigen zur OLED-Seite (vorn)
W, HH = IW + 2 * WALL, IH + 2 * WALL            # 70 x 124
DEP = BACK + ID                                    # Oberkante Unterteil (vorn offen)
RC = 5.0
X0, Y0 = WALL, WALL
# Bauteile
BOARD = (X0 + 2.0, Y0 + 3.0, 29.0, 113.0, 20.0)   # TTGO ESP32 + 18650 + OLED: Akkuhalter hinten (20 mm), Platine, vorn OLED + Pins
OLED = (BOARD[0] + BOARD[2] / 2, BOARD[1] + 0.55 * BOARD[3])   # Annahme: Display etwa mittig auf dem Board
CC = (X0 + 41.0, 15.0, 30.0)                      # CC1101 E07: x-Mitte, Breite, Laenge (senkrecht, SMA oben)
SMA_Z = BACK + 16.0
CC_Y1 = HH - WALL - 2.05                           # Oberkante Modulplatine (SMA-Flansch liegt an der Deckwand)
CAP = (X0 + 41.0, 52.0, 8.2, 30.0)                # Kondensator 4700 uF/16 V: x, y-Mitte, Radius, Laenge (liegend)
CAP_Z = BACK + 9.0

outer = rrect(0, 0, W, HH, RC)
inner = rrect(WALL, WALL, W - WALL, HH - WALL, RC - WALL)
base = U([ext(outer, 0, BACK), ext(outer.difference(inner), BACK, DEP)])
f = []
bx, by, bw, bl, bh = BOARD
f += [box(bx - 1.2, bx - 0.2, by + 10, by + bl - 10, BACK - 0.01, BACK + 6), box(bx + bw + 0.2, bx + bw + 1.2, by + 10, by + bl - 10, BACK - 0.01, BACK + 6),
      box(bx + 4, bx + bw - 4, by + bl + 0.3, by + bl + 1.5, BACK - 0.01, BACK + 6)]                     # Fuehrungen + Anschlag oben
cx, cw, cl = CC
f.append(D(box(cx - cw / 2 - 2, cx + cw / 2 + 2, CC_Y1 - cl - 3, CC_Y1 - cl + 2, BACK - 0.01, SMA_Z + 4),
           [box(cx - cw / 2 - 0.3, cx + cw / 2 + 0.3, CC_Y1 - cl - 0.5, CC_Y1 - cl + 3, SMA_Z - 5, SMA_Z + 5)]))   # U-Schlitz fuer das untere Modulende
f.append(box(cx - 8, cx + 8, HH - WALL - 1.0, HH - WALL + 0.01, SMA_Z - 8, SMA_Z + 8))                       # Deckwand am SMA auf 3 mm
kx, ky, kr, kl = CAP
for yy in (ky - kl / 2 + 4, ky + kl / 2 - 4):                                                               # Kondensator-Wiege
    cr = D(box(kx - kr - 1.5, kx + kr + 1.5, yy - 2, yy + 2, BACK - 0.01, CAP_Z), [cyly(kr + 0.3, yy - 3, yy + 3, cx=kx, cz=CAP_Z)])
    cr = D(cr, [box(kx - kr - 3, kx + kr + 3, yy - 0.8, yy + 0.8, BACK + 0.6, BACK + 2.2)])                 # Kabelbinder
    f.append(cr)
base = U([base] + f)
cut = [box(bx + 1, bx + bw - 1, -1, WALL + 0.5, BACK + 8, BACK + 32),                                       # USB-Ende unten (USB + Schalter)
       box(-1, WALL + 0.5, by + 1, by + 24, BACK + 15, BACK + 29),                                              # Schalter ON/OFF seitlich unten links
       cyly(3.3, HH - WALL - 1.5, HH + 1, cx=cx, cz=SMA_Z, sec=40)]                                          # SMA durch die Deckwand
SNAP_Y = (32.0, 92.0); Z_C = DEP - 4.2
for ys in SNAP_Y:
    cut += [box(-1, WALL + 0.01, ys - 5.5, ys + 5.5, DEP - 6.6, Z_C), box(W - WALL - 0.01, W + 1, ys - 5.5, ys + 5.5, DEP - 6.6, Z_C)]
TIES = [(W / 2 + sx * 10, yy) for sx in (-1, 1) for yy in (30.0, 94.0)]                                    # Kabelbinder-Paare fuer den Halter
for (tx, ty) in TIES:
    for dy in (-4, 4): cut.append(box(tx - 0.9, tx + 0.9, ty + dy - 2.0, ty + dy + 2.0, -1, BACK + 1))
PINS = [(W / 2, 20.0), (W / 2, HH - 20.0)]
# Crate-Baender: hinten (aufs Bett) und vorne (mit 55-Grad-Schraege darunter)
ring = outer.buffer(1.5, 16, join_style=2).difference(outer.buffer(-0.05))
crate = [ext(ring, 0, 3.0), ext(ring, DEP - 3.0, DEP)] + [ext(outer.buffer(1.5 * (k + 1) / 8, 16, join_style=2).difference(outer.buffer(-0.05)), DEP - 3.0 - 2.2 + 2.2 * k / 8 - 0.01, DEP - 3.0 - 2.2 + 2.2 * (k + 1) / 8 + 0.01) for k in range(8)]
base = D(U([base] + crate), cut)

# ---------------- Deckel (Front): OLED-Fenster, Schnapphaken
so = rrect(WALL + 0.15, WALL + 0.15, W - WALL - 0.15, HH - WALL - 0.15, RC - WALL - 0.15)
si = rrect(WALL + 1.35, WALL + 1.35, W - WALL - 1.35, HH - WALL - 1.35, max(RC - WALL - 1.35, 0.5))
skirt = so.difference(si)
for ys in SNAP_Y: skirt = skirt.difference(sbox(-1, ys - 6, W + 1, ys + 6))
lid = U([ext(outer.buffer(1.5, 16, join_style=2), DEP, DEP + LIDT), ext(skirt, DEP - 3.0, DEP)])
hooks = []
for ys in SNAP_Y:
    for side in (0, 1):
        xs = WALL + 0.15 if side == 0 else W - WALL - 0.15; d = -1 if side == 0 else 1
        hooks.append(box(*sorted((xs, xs - d * 1.2)), ys - 5.0, ys + 5.0, DEP - 6.5, DEP + 0.01))
        hooks.append(hull([(x, y, z) for y in (ys - 4.0, ys + 4.0) for (x, z) in ((xs - d * 0.3, DEP - 6.5), (xs + d * 0.8, Z_C - 0.35), (xs + d * 0.8, Z_C - 0.05), (xs - d * 0.3, Z_C - 0.05))]))
lid = U([lid] + hooks)
WIN = (OLED[0] - 13.0, OLED[1] - 20.0, OLED[0] + 13.0, OLED[1] + 20.0)                                       # 26 x 40 mm (Lage noch nicht vermessen)
lid = D(lid, [ext(rrect(*WIN, 2.0), DEP - 1, DEP + LIDT + 1)])

# ---------------- Halter: V-Nut fuer Stangen 15-40 mm, 2 Klett-Schlitze, 1/4"-Stativmutter
HW, HL, HT = 56.0, 104.0, 4.0
hx0, hy0 = W / 2 - HW / 2, (HH - HL) / 2
hp = rrect(hx0, hy0, hx0 + HW, hy0 + HL, 4)
holes = []
for (tx, ty) in TIES:
    for dy in (-4, 4): holes.append(sbox(tx - 0.9, ty + dy - 2.0, tx + 0.9, ty + dy + 2.0))
for yy in (hy0 + 28.0, hy0 + HL - 28.0):
    for sx in (-1, 1): holes.append(sbox(W / 2 + sx * 22 - 1.6, yy - 13.5, W / 2 + sx * 22 + 1.6, yy + 13.5))   # Klettband 25 mm
halter = ext(hp.difference(unary_union(holes)), -HT, 0)
# V-Rippen (hinten, z negativ); Innenflaechen 45 Grad
for sx in (-1, 1):
    pts = [(W / 2 + sx * 6.0, -HT), (W / 2 + sx * 16.0, -HT), (W / 2 + sx * 16.0, -HT - 10.0)]
    halter = U([halter, hull([(x, y, z) for y in (hy0 + 2, hy0 + HL - 2) for (x, z) in pts])])
# Stativ-Block unten mit 1/4"-20-Mutter (Schluesselweite 11,1 mm)
blk = box(W / 2 - 11, W / 2 + 11, hy0, hy0 + 16, -HT - 12.0, -HT + 0.01)
hexp = trimesh.creation.extrude_polygon(Polygon([(6.45 * math.cos(math.radians(30 + 60 * i)), 6.45 * math.sin(math.radians(30 + 60 * i))) for i in range(6)]), 5.9)
hexp.apply_transform(RM(-math.pi / 2, [1, 0, 0])); hexp.apply_translation((W / 2, hy0 + 4.0 + 5.9, -HT - 6.0))
nslot = box(W / 2 - 5.6, W / 2 + 5.6, hy0 + 4.0, hy0 + 9.9, -HT - 13, -HT - 6.0)                            # Mutter von der Seite einschieben
halter = D(U([halter, blk]), [cyly(3.4, hy0 - 1, hy0 + 15, cx=W / 2, cz=-HT - 6.0, sec=32), hexp, nslot])

# ---------------- Referenzen
refs = {
 'ref_ttgo_18650_oled': U([box(bx + 3, bx + bw - 3, by + 20, by + bl - 22, BACK, BACK + bh), box(bx, bx + bw, by, by + bl, BACK + bh, BACK + bh + 1.6),
                          box(OLED[0] - 13, OLED[0] + 13, OLED[1] - 9, OLED[1] + 9, BACK + bh + 1.6, BACK + bh + 4.5)]),
 'ref_pins_dupont': U([box(bx + 0.5, bx + 3.0, by + 25, by + bl - 10, BACK + bh + 1.6, BACK + bh + 1.6 + 20.0),
                       box(bx + bw - 3.0, bx + bw - 0.5, by + 25, by + bl - 10, BACK + bh + 1.6, BACK + bh + 1.6 + 20.0)]),
 'ref_cc1101_e07_sma': U([box(cx - cw / 2, cx + cw / 2, CC_Y1 - cl, CC_Y1, SMA_Z - 0.8, SMA_Z + 0.8), box(cx - 4.75, cx + 4.75, CC_Y1, CC_Y1 + 1.0, SMA_Z - 4.75, SMA_Z + 4.75),
                         cyly(3.17, CC_Y1 + 1.0, HH + 6.0, cx=cx, cz=SMA_Z, sec=32)]),
 'ref_antenne_433': U([cyly(4.6, HH + 0.5, HH + 10.0, cx=cx, cz=SMA_Z, sec=6), cyly(4.0, HH + 10.0, HH + 180.0, cx=cx, cz=SMA_Z, sec=24)]),
 'ref_kondensator_4700uF': cyly(kr, ky - kl / 2, ky + kl / 2, cx=kx, cz=CAP_Z, sec=40),
 'ref_stativschraube': cyly(3.15, hy0 - 15, hy0 + 12, cx=W / 2, cz=-HT - 6.0, sec=24),
}
parts = {'base_01_gehaeuse': base, 'base_02_frontdeckel': lid, 'base_03_halter': halter}
for k, m in list(parts.items()) + list(refs.items()): m.export(f'out/{k}.stl')
json.dump({'parts': list(parts), 'refs': list(refs), 'W': W, 'HH': HH, 'D': DEP}, open('out/index.json', 'w'))
for k, m in parts.items():
    b = m.bounds[1] - m.bounds[0]
    print(f'{k:22s} watertight={m.is_watertight} V={m.volume/1000:5.1f} cm3  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
