"""Sensor-Box v3: dicker (Platz fuer DuPont-Stecker), Servo-Splintausloeser, Fallschirm-Befestigung, Kabelfuehrung.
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
LIPO = (X0 + 36.0, X0 + 32.0, 35.0, 30.0, 5.0)
MIC = (B['ky038'][0] + 30.5, B['ky038'][1] + 7.5)
SMA = (B['cc1101'][1] + B['cc1101'][3] / 2, ZB_CC + 0.8)   # (y, z) der SMA-Achse
CHUTE = (53.25, 38.0)
POCKET = (33.0, 22.0, 73.5, 54.0)                # Schirmfach innen (x0, y0, x1, y1)
PK_DEPTH = 9.0                                   # Tiefe ab Deckeloberkante

base = U([ext(outer, 0, FLOOR), ext(outer.difference(inner), FLOOR, ZT)])
feat = []
# Platinenrahmen mit Kabelluecken
for n, (x, y, l, w, zb) in B.items():
    for yy in (y + 0.3, y + w - 1.8):
        feat.append(box(x + 2, x + l - 2, yy, yy + 1.5, FLOOR, zb))
    fence = sbox(x - 1.2, y - 1.2, x + l + 1.2, y + w + 1.2).difference(sbox(x - 0.2, y - 0.2, x + l + 0.2, y + w + 0.2))
    cut = [sbox(x - 3, y + w * 0.2, x + 0.5, y + w * 0.8)] if n == 'esp32' else []                 # USB-Seite offen
    if n == 'cc1101': cut = [sbox(x - 3, y - 2, x + 0.5, y + w + 2)]                                 # SMA-Seite ganz offen
    cut.append(sbox(x + l * 0.35, y - 2, x + l * 0.65, y + w + 2))
    feat.append(ext(fence.difference(unary_union(cut)), FLOOR, zb + 1.6 + 0.8))
lx, ly, ll, lw, lh = LIPO
lf = sbox(lx - 1.2, ly - 1.2, lx + ll + 1.2, ly + lw + 1.2).difference(sbox(lx - 0.3, ly - 0.3, lx + ll + 0.3, ly + lw + 0.3))
feat.append(ext(lf.difference(unary_union([sbox(lx + ll * 0.3, ly - 2, lx + ll * 0.7, ly + lw + 2), sbox(lx - 2, ly + 3, lx + 0.5, ly + 10)])), FLOOR, FLOOR + 3.0))
# Servo-Tasche: Fuss-Rahmen + Laschenstuetzen mit Kabelbinder-Loch
sf = sbox(SV_X - 1.2, SV_Y - 1.2, SV_X + 12.2 + 1.2, SV_Y + 22.8 + 1.2).difference(sbox(SV_X - 0.2, SV_Y - 0.2, SV_X + 12.4, SV_Y + 23.0))
feat.append(ext(sf.difference(sbox(SV_X + 3, SV_Y + 20, SV_X + 9, SV_Y + 26)), FLOOR, FLOOR + 4.0))   # hinten offen fuers Servokabel
TAB_Z = FLOOR + 15.9
for (y0, y1) in ((SV_Y - 4.5, SV_Y - 0.3), (SV_Y + 23.1, SV_Y + 27.3)):
    post = box(SV_X + 1.0, SV_X + 11.2, y0, y1, FLOOR, TAB_Z - 0.05)
    feat.append(D(post, [box(SV_X - 1, SV_X + 13.2, (y0 + y1) / 2 - 1.0, (y0 + y1) / 2 + 1.0, TAB_Z - 5.0, TAB_Z - 2.5)]))
# Antennen-Flansch: Wand an der SMA-Buchse auf 2,2 mm verstaerkt
feat.append(box(WALL - 0.1, WALL + 0.6, SMA[0] - 8, SMA[0] + 8, FLOOR, SMA[1] + 8))
# Kabelbinder-Oesen am Boden
def tie(cx, cy, ang=0):
    a = box(-4, 4, -3, 3, 0, 4.0)
    a = D(a, [box(-5, 5, -1.9, 1.9, -0.1, 2.0)])          # Tunnel fuer Kabelbinder bis 3,6 mm
    a.apply_transform(RM(math.radians(ang), [0, 0, 1])); a.apply_translation((cx, cy, FLOOR - 0.01)); return a
TIES = [(14.0, 58.5, 0), (28.0, 58.5, 0), (66.0, 26.0, 90)]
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
base = U([base] + feat)
cut = []
ex, ey, el, ew, _ = B['esp32']
cut.append(box(-1, WALL + 0.5, ey + ew / 2 - 5.5, ey + ew / 2 + 5.5, ZB - 0.4, ZBT + 4.6))          # USB-C
cut.append(cylx(3.3, -1, WALL + 0.7, cy=SMA[0], cz=SMA[1], sec=40))                                  # SMA-Gewinde 1/4"
for xs in (35.0, 68.0):
    for y0, y1 in ((WALL - 0.5, WALL + 0.01), (W - WALL - 0.01, W - WALL + 0.5)):
        cut.append(box(xs - 10, xs + 10, y0, y1, ZT - 2.4, ZT - 1.4))
base = D(base, cut)

# ---------------- Deckel
skirt_o = rrect(WALL + 0.15, WALL + 0.15, L - WALL - 0.15, W - WALL - 0.15, RC - WALL - 0.15)
skirt_i = rrect(WALL + 1.35, WALL + 1.35, L - WALL - 1.35, W - WALL - 1.35, max(RC - WALL - 1.35, 0.5))
lid = U([ext(outer, ZT, H), ext(skirt_o.difference(skirt_i), ZT - 3.0, ZT)])
bumps = []
for xs in (35.0, 68.0):
    bumps += [box(xs - 9, xs + 9, WALL + 0.15 - 0.45, WALL + 0.2, ZT - 2.3, ZT - 1.5),
              box(xs - 9, xs + 9, W - WALL - 0.2, W - WALL - 0.15 + 0.45, ZT - 2.3, ZT - 1.5)]
lugs = []
for a in A_LUG:                                                                     # Oesen fuer den Bogen-Splint
    lug = ext(sector(R_ARC - 3.2, R_ARC + 3.2, a - 4, a + 4), Z_ARM[0] - 1.6, ZT + 0.01)
    hole = ext(sector(R_ARC - 1.4, R_ARC + 1.4, a - 6, a + 6), Z_ARM[0] - 0.3, Z_ARM[1] + 0.3)
    lugs.append(D(lug, [hole]))
# Schirmfach: Mulde mit Absatz oben, auf dem die Klappe buendig aufliegt
P_in = rrect(*POCKET, 2.0)
P_reb = rrect(POCKET[0] - 1, POCKET[1] - 1, POCKET[2] + 1, POCKET[3] + 1, 3.0)
P_out = P_reb.buffer(1.2, 16)
Z_FL = H - PK_DEPTH
lid = D(lid, [ext(P_reb, ZT - 0.01, H + 1)])
tub = U([ext(P_out, Z_FL - 1.6, Z_FL), ext(P_out.difference(P_in), Z_FL - 0.01, ZT + 0.01)])
pad = box(CHUTE[0] - 7, CHUTE[0] + 7, CHUTE[1] - 4, CHUTE[1] + 4, Z_FL - 3.2, Z_FL - 1.5)                 # Verstaerkung Schirmleinen
lid = U([lid, tub, pad] + bumps + lugs)
lid = D(lid, [box(POCKET[0] + 8, POCKET[2] - 8, y0, y1, ZT + 0.4, ZT + 0.9) for y0, y1 in ((POCKET[1] - 1.4, POCKET[1] - 0.9), (POCKET[3] + 0.9, POCKET[3] + 1.4))])  # Rastrillen
lcut = []
for i in range(-1, 2):
    for j in range(-1, 2):
        lcut.append(cylz(0.8, ZT - 4, H + 1, cx=MIC[0] + 2.2 * i, cy=MIC[1] + 2.2 * j, sec=16))
for r in (R_ARC - 3.0, R_ARC + 3.0):                                                # Loecher fuer die Ballonleine
    px, py = polar(r, A_LINE); lcut.append(cylz(1.25, ZT - 4, H + 1, cx=px, cy=py, sec=20))
for dx in (-3.5, 3.5):                                                              # Schirmleinen im Fachboden
    lcut.append(cylz(1.5, Z_FL - 4, Z_FL + 0.5, cx=CHUTE[0] + dx, cy=CHUTE[1], sec=20))
lid = D(lid, lcut)

# ---------------- Ausloese-Arm mit Bogen-Splint (auf Servowelle, 25 Zaehne, Spiel 0,15)
def release_arm(rot=0.0):
    hub = cylz(5.0, Z_SPLINE_TOP - 3.0, Z_SPLINE_TOP + 0.0, cx=SHAFT[0], cy=SHAFT[1], sec=48)
    sp = trimesh.creation.extrude_polygon(affinity.translate(spline_poly(cl=0.15), SHAFT[0], SHAFT[1]), 3.4)
    sp.apply_translation((0, 0, Z_SPLINE_TOP - 3.2))
    a_arm = FINGER[1]
    arm = ext(sector(0.0, R_ARC + 1.1, a_arm - 9, a_arm + 9).union(Point(*SHAFT).buffer(4.5)), *Z_ARM)
    finger = ext(sector(R_ARC - 1.0, R_ARC + 1.0, FINGER[0], FINGER[1]), *Z_ARM)
    m = D(U([hub, arm, finger]), [sp])
    if rot: m.apply_transform(RM(math.radians(rot), [0, 0, 1], [SHAFT[0], SHAFT[1], 0]))
    return m
arm = release_arm()

# ---------------- Klappe fuer das Schirmfach (liegt buendig, 2 Rastnasen, 2 Loecher fuer die Reissleine)
kl = ext(rrect(POCKET[0] - 0.8, POCKET[1] - 0.8, POCKET[2] + 0.8, POCKET[3] + 0.8, 2.8), ZT, H)
kl = U([kl] + [box(POCKET[0] + 9, POCKET[2] - 9, y0, y1, ZT + 0.45, ZT + 0.85) for y0, y1 in ((POCKET[1] - 1.3, POCKET[1] - 0.7), (POCKET[3] + 0.7, POCKET[3] + 1.3))])
kl = D(kl, [cylz(1.1, ZT - 1, H + 1, cx=(POCKET[0] + POCKET[2]) / 2 + dx, cy=(POCKET[1] + POCKET[3]) / 2, sec=16) for dx in (-3, 3)]
          + [box(POCKET[2] - 6, POCKET[2] + 1, (POCKET[1] + POCKET[3]) / 2 - 4, (POCKET[1] + POCKET[3]) / 2 + 4, H - 0.6, H + 1)])  # Griffmulde
klappe = kl

# ---------------- Distanzscheiben fuer die SMA-Buchse
washers = U([D(cylz(5.0, 0, t, cx=14 * i, sec=48), [cylz(3.3, -1, t + 1, cx=14 * i, sec=40)]) for i, t in enumerate((0.5, 1.0))])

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
                      cylx(3.17, -5.5, cx - 1.6, cy=SMA[0], cz=SMA[1], sec=32)]),                                  # SMA-Gewinde durch die Wand
 'ref_antenne_sma': U([cylx(4.6, -10.0, -0.01, cy=SMA[0], cz=SMA[1], sec=6), cylx(3.0, -60.0, -10.0, cy=SMA[0], cz=SMA[1], sec=24)]),
 'ref_ky038_big_sound': board('ky038', [cylz(4.85, ZBT, ZBT + 6.7, cx=MIC[0], cy=MIC[1], sec=32),
                                        box(B['ky038'][0] + 12, B['ky038'][0] + 22, B['ky038'][1] + 2.5, B['ky038'][1] + 12.5, ZBT, ZBT + 5.0)]),
 'ref_lipo_500mAh': box(lx, lx + ll, ly, ly + lw, FLOOR, FLOOR + lh),
 'ref_servo_sg90': U([box(SV_X, SV_X + 12.2, SV_Y, SV_Y + 22.8, FLOOR, FLOOR + 22.7),
                      box(SV_X, SV_X + 12.2, SV_Y - 4.7, SV_Y + 22.8 + 4.7, TAB_Z, TAB_Z + 2.5),
                      cylz(5.9, FLOOR + 22.6, FLOOR + 26.7, cx=SHAFT[0], cy=SHAFT[1], sec=40),
                      cylz(2.4, FLOOR + 26.6, Z_SPLINE_TOP, cx=SHAFT[0], cy=SHAFT[1], sec=24)]),
}
lp = [polar(r, A_LINE) for r in (R_ARC - 3.0, R_ARC + 3.0)]
refs['ref_ballonleine'] = U([cylz(0.5, Z_ARM[0] - 1.2, H + 40, cx=p[0], cy=p[1], sec=10) for p in lp] +
                            [ext(sector(R_ARC - 3.5, R_ARC + 3.5, A_LINE - 0.9, A_LINE + 0.9), Z_ARM[0] - 1.7, Z_ARM[0] - 0.7)])
refs['asm_arm_offen'] = release_arm(OPEN_DEG)

parts = {'box3_01_unterteil': base, 'box3_02_deckel': lid, 'box3_03_ausloese_arm': arm, 'box3_05_schirmfach_klappe': klappe, 'box3_04_sma_distanzscheiben': washers}
for k, m in list(parts.items()) + list(refs.items()): m.export(f'out/{k}.stl')
json.dump({'parts': list(parts), 'refs': list(refs), 'H': H, 'ZT': ZT}, open('out/index.json', 'w'))
for k, m in parts.items():
    b = m.bounds[1] - m.bounds[0]
    print(f'{k:30s} watertight={m.is_watertight} V={m.volume/1000:5.1f} cm3  {b[0]:.1f} x {b[1]:.1f} x {b[2]:.1f}')
print('Gesamthoehe', round(H, 1))
