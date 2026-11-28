"""Flache Sensor-Box: Unterteil + Rastdeckel, ohne Schrauben. Masse in mm.
Koordinaten: x = Laenge, y = Breite, z = Hoehe (Boden bei 0)."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union
from lib import *
WALL, FLOOR, LID = 1.6, 1.2, 1.2
IL, IW = 100.0, 64.0                     # Innenmass
L, W = IL + 2 * WALL, IW + 2 * WALL       # Aussenmass 103,2 x 67,2
H = 13.0                                  # Gesamthoehe
ZT = H - LID                              # Oberkante Wand = Unterkante Deckel (11,8)
RC = 5.0                                  # Eckradius
def rrect(x0, y0, x1, y1, r): return sbox(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, 16)
def ext(poly, z0, z1):
    ps = list(poly.geoms) if hasattr(poly, 'geoms') else [poly]
    ms = [trimesh.creation.extrude_polygon(p, z1 - z0) for p in ps if p.area > 0.01]
    m = trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]
    m.apply_translation((0, 0, z0)); return m
outer = rrect(0, 0, L, W, RC)
inner = rrect(WALL, WALL, L - WALL, W - WALL, RC - WALL)
ZB = FLOOR + 2.0                          # Platinen-Unterseite (2 mm Platz fuer Loetstellen)
ZBT = ZB + 1.6                            # Platinen-Oberseite
X0 = WALL                                 # Innenkante
B = {   # Platinen (x0, y0, laenge, breite) in Aussenkoordinaten
    'esp32':  (X0 + 2.0, X0 + 2.0, 55.0, 28.0),
    'cc1101': (X0 + 0.6, X0 + 34.0, 30.0, 17.0),   # Antennenende zeigt zur vorderen Stirnseite
    'ky038':  (X0 + 61.0, X0 + 2.0, 36.0, 15.0),
    'ky009':  (X0 + 76.0, X0 + 39.0, 20.0, 15.0),
}
LIPO = (X0 + 36.0, X0 + 32.0, 35.0, 30.0, 5.0)
POST = [(L - 6.6, W - 6.6)]                         # Eck-Oese fuer Bremsband
WIN = (WALL, 53.6, 15.6, W - WALL)                  # Brennfenster (x0, y0, x1, y1) inkl. Innenwand
WI = (WALL + 0.0, 54.8, 14.4, W - WALL)             # freie Oeffnung
MOS = (18.0, 55.0, 14.0, 9.0)                       # Tasche MOSFET (x, y, l, w)
MIC = (B['ky038'][0] + 30.5, B['ky038'][1] + 7.5)   # Mikrofon am Ende des KY-038
LED = (B['ky009'][0] + 10.0, B['ky009'][1] + 7.5)
# ---------------- Unterteil
base = U([ext(outer, 0, FLOOR), ext(outer.difference(inner), FLOOR, ZT)])
feat = []
for n, (x, y, l, w) in B.items():
    for yy in (y + 0.3, y + w - 1.8):                                         # Auflageleisten unter den Kanten
        feat.append(box(x + 2, x + l - 2, yy, yy + 1.5, FLOOR, ZB))
    fence = sbox(x - 1.2, y - 1.2, x + l + 1.2, y + w + 1.2).difference(sbox(x - 0.2, y - 0.2, x + l + 0.2, y + w + 0.2))
    cut = [sbox(x - 2, y + w * 0.3, x + 0.5, y + w * 0.7)] if n in ('esp32', 'cc1101') else []   # USB- bzw. Antennenseite offen
    cut.append(sbox(x + l * 0.35, y - 2, x + l * 0.65, y + w + 2))                    # Kabelluecken
    feat.append(ext(fence.difference(unary_union(cut)), FLOOR, ZBT + 0.8))
lx, ly, ll, lw, lh = LIPO
lf = sbox(lx - 1.2, ly - 1.2, lx + ll + 1.2, ly + lw + 1.2).difference(sbox(lx - 0.3, ly - 0.3, lx + ll + 0.3, ly + lw + 0.3))
feat.append(ext(lf.difference(sbox(lx + ll * 0.3, ly - 2, lx + ll * 0.7, ly + lw + 2)), FLOOR, FLOOR + 3.0))
for (px, py) in POST: feat.append(cylz(4.5, FLOOR - 0.1, ZT, cx=px, cy=py, sec=48))
# Brennfenster: Waende zur Elektronik + Steg fuer die Leine
feat.append(ext(sbox(WIN[0], WIN[1], WIN[2], WIN[3]).difference(sbox(WI[0] - 1, WI[1], WI[2], WI[3] + 1)), 0, ZT))
feat.append(box(WI[0], WI[2], (WI[1] + WI[3]) / 2 - 1.5, (WI[1] + WI[3]) / 2 + 1.5, 2.0, 5.0))
mx, my, ml, mw = MOS
mf = sbox(mx - 1.2, my - 1.2, mx + ml + 1.2, my + mw + 1.2).difference(sbox(mx - 0.3, my - 0.3, mx + ml + 0.3, my + mw + 0.3))
feat.append(ext(mf.difference(sbox(mx - 2, my + 2, mx + 0.5, my + mw - 2)), FLOOR, FLOOR + 3.0))
base = U([base] + feat)
cut = [cylz(2.0, -1, H + 1, cx=px, cy=py, sec=32) for px, py in POST]
ex, ey, el, ew = B['esp32']
cut.append(box(-1, WALL + 0.5, ey + ew / 2 - 5.5, ey + ew / 2 + 5.5, ZB - 0.4, ZBT + 4.6))  # USB-C-Schlitz
ANT = (B['cc1101'][1] + B['cc1101'][3] / 2, ZBT + 1.6)
cut.append(cylx(3.5, -1, WALL + 0.6, cy=ANT[0], cz=ANT[1], sec=32))             # Antenne direkt am CC1101 (SMA/Spirale/Draht)
for xs in (35.0, 68.0):                                                                 # Rastnuten
    for y0, y1 in ((WALL - 0.5, WALL + 0.01), (W - WALL - 0.01, W - WALL + 0.5)):
        cut.append(box(xs - 10, xs + 10, y0, y1, ZT - 2.4, ZT - 1.4))
cut.append(box(WI[0], WI[2], WI[1], WI[3] - 0.01, -1, FLOOR + 0.01))                              # Boden im Fenster offen
cut.append(box(WI[0] + 0.01, WI[2], WI[1], WI[3], FLOOR - 0.01, ZT + 1))
base = D(base, cut)
base = U([base, box(WI[0], WI[2], (WI[1] + WI[3]) / 2 - 1.5, (WI[1] + WI[3]) / 2 + 1.5, 2.0, 5.0)])     # Steg
base = D(base, [cylx(0.6, WI[2] - 0.5, WIN[2] + 0.5, cy=y, cz=8.0, sec=12) for y in (57.0, 62.5)])  # Loecher Heizdraht
# ---------------- Deckel (oben flach, Schuerze nach unten, Rastnasen)
skirt_o = rrect(WALL + 0.15, WALL + 0.15, L - WALL - 0.15, W - WALL - 0.15, RC - WALL - 0.15)
skirt_i = rrect(WALL + 1.35, WALL + 1.35, L - WALL - 1.35, W - WALL - 1.35, max(RC - WALL - 1.35, 0.5))
lid = U([ext(outer, ZT, H), ext(skirt_o.difference(skirt_i), ZT - 3.0, ZT)])
lid = D(lid, [cylz(4.75, ZT - 3.5, ZT + 0.01, cx=px, cy=py, sec=48) for px, py in POST] + [box(0, WIN[2] + 1.0, WIN[1] - 1.0, W + 1, ZT - 3.5, ZT + 0.01)])
bumps = []
for xs in (35.0, 68.0):
    bumps += [box(xs - 9, xs + 9, WALL + 0.15 - 0.45, WALL + 0.2, ZT - 2.3, ZT - 1.5),
              box(xs - 9, xs + 9, W - WALL - 0.2, W - WALL - 0.15 + 0.45, ZT - 2.3, ZT - 1.5)]
lid = U([lid] + bumps)
lcut = [cylz(2.0, ZT - 4, H + 1, cx=px, cy=py, sec=32) for px, py in POST]
for i in range(-1, 2):
    for j in range(-1, 2):
        lcut.append(cylz(0.8, ZT - 1, H + 1, cx=MIC[0] + 2.2 * i, cy=MIC[1] + 2.2 * j, sec=16))   # Schallloecher
lcut.append(cylz(2.5, ZT - 1, H + 1, cx=LED[0], cy=LED[1], sec=32))                           # LED-Fenster
lcut.append(box(WI[0], WI[2], WI[1], WI[3], ZT - 4, H + 1))
lid = D(lid, lcut)
# ---------------- Referenzteile
def board(n, comps):
    x, y, l, w = B[n]; return U([box(x, x + l, y, y + w, ZB, ZBT)] + comps)
refs = {
 'ref_esp32': board('esp32', [box(ex + 24, ex + 55, ey + 5, ey + 23, ZBT, ZBT + 3.2), box(ex - 1, ex + 7, ey + ew / 2 - 4.5, ey + ew / 2 + 4.5, ZBT, ZBT + 3.3)]),
 'ref_cc1101_433mhz': board('cc1101', [box(B['cc1101'][0] + 8, B['cc1101'][0] + 20, B['cc1101'][1] + 3, B['cc1101'][1] + 14, ZBT, ZBT + 2.0)]),
 'ref_ky038_big_sound': board('ky038', [cylz(4.85, ZBT, ZBT + 6.7, cx=MIC[0], cy=MIC[1], sec=32),
                                        box(B['ky038'][0] + 12, B['ky038'][0] + 22, B['ky038'][1] + 2.5, B['ky038'][1] + 12.5, ZBT, ZBT + 5.0)]),
 'ref_ky009_rgb_led': board('ky009', [box(LED[0] - 2.5, LED[0] + 2.5, LED[1] - 2.5, LED[1] + 2.5, ZBT, ZBT + 1.6)]),
 'ref_lipo_500mAh': box(lx, lx + ll, ly, ly + lw, FLOOR, FLOOR + lh),
 'ref_mosfet_modul': box(MOS[0], MOS[0] + MOS[2], MOS[1], MOS[1] + MOS[3], FLOOR, FLOOR + 4.5),
 'ref_heizdraht': U([cylx(0.25, 7.0, WI[2] + 1.0, cy=y, cz=8.0, sec=10) for y in (57.0, 62.5)] + [box(6.75, 7.25, 57.0, 62.5, 7.75, 8.25)]),
 'ref_ballonleine': U([cylz(0.5, 1.4, 60, cx=8.0, cy=yy, sec=10) for yy in ((WI[1] + WI[3]) / 2 - 2.0, (WI[1] + WI[3]) / 2 + 2.0)]
                      + [box(7.5, 8.5, (WI[1] + WI[3]) / 2 - 2.5, (WI[1] + WI[3]) / 2 + 2.5, 1.0, 1.9)]),
}
base.export('out/box_01_unterteil.stl'); lid.export('out/box_02_deckel.stl')
for k, m in refs.items(): m.export(f'out/{k}.stl')
json.dump({'parts': ['box_01_unterteil', 'box_02_deckel'], 'refs': list(refs)}, open('out/index.json', 'w'))
for k, m in (('Unterteil', base), ('Deckel', lid)):
    b = m.bounds[1] - m.bounds[0]
    print(f'{k:10s} watertight={m.is_watertight} V={m.volume/1000:5.1f} cm3  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
