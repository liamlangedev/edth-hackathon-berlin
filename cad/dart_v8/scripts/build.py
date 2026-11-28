"""DART v6 - kompletter Neuaufbau.
Koordinaten: Z = Rumpfachse, Nasenspitze bei Z=0, Heck/Ballon oben. Fallrichtung = -Z (Nase voraus).
Alle Maße in mm."""
import math, json, numpy as np, trimesh
from shapely.geometry import Point, Polygon, LineString, box as sbox
from shapely.ops import unary_union
from shapely import affinity
from lib import *

R, RI = 28.0, 26.0          # Rumpf Ø56, Wand 2
SPO, SPI, SPL = 25.8, 23.8, 15.0   # Steckzapfen (0,2 mm Spiel radial)
LATCH_ANG = (30, 150, 270)
OUT = 'out/'

# ---------------------------------------------------------------- Rastverbindung
def spigot(zj):
    tip = zj + SPL
    ring = tube(SPI, SPO, zj - 0.5, tip)
    slots, bumps = [], []
    for a in LATCH_ANG:
        for c in (-3.6, 3.6):
            slots.append(rotz(box(22.8, 26.8, c - 0.6, c + 0.6, zj + 4, tip + 1), a))
        pts = []
        for y in (-2.5, 2.5):
            pts += [(25.6, y, tip - 4.5), (26.6, y, tip - 4.5), (26.6, y, tip - 3.5), (25.6, y, tip - 0.8)]
        bumps.append(rotz(hull(pts), a))
    return ring, slots, bumps

def windows(tip):
    return [rotz(box(25.5, 28.6, -3.5, 3.5, tip - 4.9, tip - 1.8), a) for a in LATCH_ANG]

def add_spigot(part, zj):
    ring, slots, bumps = spigot(zj)
    part = U([part, ring]); part = D(part, slots); return U([part] + bumps)

# ---------------------------------------------------------------- SG90 (Referenz, nicht drucken)
def sg90(x0, yc, zs):
    b = box(x0, x0 + 22.7, yc - 6.1, yc + 6.1, zs - 16.8, zs + 6)
    t = box(x0 + 15.9, x0 + 18.4, yc - 6.1, yc + 6.1, zs - 21.5, zs + 10.7)
    boss = cylx(5.9, x0 + 22.6, x0 + 26.7, cy=yc, cz=zs)
    sp = cylx(2.4, x0 + 26.6, x0 + 30.0, cy=yc, cz=zs)
    return U([b, t, boss, sp])

CL = 0.10   # Spiel Verzahnung (Final). Varianten 0.05 / 0.15 werden zusaetzlich exportiert
def spline_cutter(yc, zs, x0, x1, cl=None):
    return plate_yz(affinity.translate(spline_poly(cl=CL if cl is None else cl), yc, zs), x0, x1 - x0)

def pocket(x0, yc, zs, rails, wedge=None):
    """statische Halterung im Heck (lokal: Welle zeigt +X).
    wedge = (xw0, xl): Keil fuellt x in [xw0, x0], Lippen (Hinterschnitt) bei x in [xl, xw0]."""
    feats = []
    zlo, zhi = zs - 21.5, zs + 10.7
    def chamfered(xa, xb, ya, yb, zb, zt):
        # Unterkante faellt mit 45 Grad zur Wand hin ab -> druckbar ohne Stuetzen
        poly = Polygon([(xa, zb), (xb, zb - (xb - xa)), (xb, zt), (xa, zt)])
        return plate_xz(poly, ya, yb - ya)
    for (ya, yb, xa, xb) in rails:
        feats.append(chamfered(xa, xb, ya, yb, zlo, zhi))
    feats.append(chamfered(x0 + 18.5, 25.5, yc - 6.1, yc + 6.1, zlo, zs - 17.0))   # unterer Laschen-Anschlag
    feats.append(box(x0 + 18.5, 25.5, yc - 6.1, yc + 6.1, zs + 6.2, zhi))         # oberer Laschen-Anschlag
    extra = []
    if wedge:
        xw0, xl, mode = wedge
        for (ya, yb) in ((yc - 6.25, yc - 4.75), (yc + 4.75, yc + 6.25)):
            feats.append(box(xl, xw0, ya, yb, zs - 16.8, zhi))
        if mode == 'unten':   # Keil kommt von unten, oberer Anschlag
            feats.append(box(xl, x0, yc - 6.25, yc + 6.25, zs + 6.3, zs + 8.3))
            k = box(xw0 + 0.05, x0 - 0.02, yc - 6.05, yc + 6.05, zs - 16.8, zs + 6.0)
            grip = box(xw0 + 0.05, x0 - 0.02, yc - 2, yc + 2, zs - 22.8, zs - 16.8)
            extra.append(U([k, grip]))
        else:                 # Keil kommt von oben durch den Schirmfach-Boden, Kragen liegt auf
            k = box(xw0 + 0.05, x0 - 0.02, yc - 6.05, yc + 6.05, zs - 16.8, 320.0)
            fl = box(xw0 - 1.0, x0 + 0.8, yc - 7.5, yc + 7.1, 320.0, 321.5)
            extra.append(U([k, fl]))
            extra.append(box(xw0 - 0.15, x0 + 0.15, yc - 6.2, yc + 6.2, 315, 322))   # Oeffnung im Boden
    hole = cylx(7.0, 20, 31, cy=yc, cz=zs)
    return feats, hole, extra

SERVOS = {
    # name: (phi, yc, x0, zs, rails, wedge)  -- v8: nur noch der Ausloese-Servo
    'R': (225,  0.0, 0.5, 262.0, [(-7.45, -6.25, -6.0, 25.5), (6.25, 7.45, -6.0, 25.5)], (-4.5, -6.0, 'unten')),
}

parts, refs = {}, {}

# ---------------------------------------------------------------- 1 Nase mit Ballastkammer und Stange
L_N = 60.0
rho = (R**2 + L_N**2) / (2 * R)
def r_og(z): return math.sqrt(max(rho**2 - (L_N - z)**2, 0)) + R - rho
zs_ = np.linspace(0, L_N, 25)
outer = [(0.0, 0.0)] + [(r_og(z), z) for z in zs_[1:]] + [(R, 75.0), (0.0, 75.0), (0.0, 0.0)]
nose = trimesh.creation.revolve(np.array(outer), sections=96)
cav = [(0.0, 15.0)] + [(max(r_og(z) - 2.5, 0.5), z) for z in np.linspace(15, 60, 19)] + \
      [(25.5, 68.0), (SPI, 70.0), (SPI, 76.0), (0.0, 76.0), (0.0, 15.0)]
nose = D(nose, [trimesh.creation.revolve(np.array(cav), sections=96)])
stake = cylz(4.0, -76, 4)
tip = trimesh.creation.icosphere(subdivisions=3, radius=4.0); tip.apply_translation((0, 0, -76))
nose = U([nose, stake, tip])
nose = D(nose, [cylz(1.65, -60, 17)])                      # Bohrung fuer optionalen Stahlstift Ø3
nose = add_spigot(nose, 75.0)
parts['01_nase_mit_stange'] = nose

# ---------------------------------------------------------------- 2 Elektronik-Bucht
bay = tube(RI, R, 75, 200)
bay = U([bay, tube(SPI, RI + 0.5, 195, 200)])                 # Schulter fuer Zapfen = oberer Schlitten-Anschlag
rails = []
for s in (-1, 1):
    for (xa, xb) in ((-10.5, -9.1), (-6.9, -5.5)):
        rails.append(box(xa, xb, min(s * 22.6, s * 26.8), max(s * 22.6, s * 26.8), 92, 194.5))
bay = U([bay, I(U(rails), cylz(26.8, 90, 196))])
bay = D(bay, windows(90.0) + [box(-9, 3, 23, 29, 93, 107)])  # Rastfenster unten + USB-C-Schlitz
# Schallgitter vor dem KY-038-Mikrofon (+X-Seite) und Lichtfenster vor der KY-009-LED (-X-Seite)
SOUND = [cylx(1.0, 18, 31, cy=yy, cz=zz) for yy in (-4.5, -1.5, 1.5, 4.5) for zz in (162.0, 165.5, 169.0, 172.5, 176.0)]
LIGHT = [cylx(3.2, -31, -14.5, cy=12.5, cz=182.0)]
bay = D(bay, SOUND + LIGHT)
bay = add_spigot(bay, 200.0)
parts['02_elektronik_bucht'] = bay

# ---------------------------------------------------------------- 3 Elektronik-Schlitten
sled = box(-9, -7, -23.4, 23.4, 90.3, 194.2)
sled = D(sled, [box(-10, -6, -10, 10, 176, 186), box(-10, -6, -6, 6, 127, 134)])  # Kabeldurchfuehrungen
f = []
for s in (-1, 1):                                             # ESP32-DevKit 55x28, Bauteile zur Platte
    f += [box(-7, -3, min(s*13, s*14.5), max(s*13, s*14.5), 104, 161),
          box(-7, -0.3, min(s*14.3, s*15.5), max(s*14.3, s*15.5), 104, 161),
          box(-1.3, -0.3, min(s*13.3, s*15.5), max(s*13.3, s*15.5), 104, 161),
          box(-7, -0.3, min(s*12.5, s*15.5), max(s*12.5, s*15.5), 101, 104)]
    f += [box(-11, -9, min(s*7.3, s*8.6), max(s*7.3, s*8.6), 138, 170),           # CC1101 30x17
          box(-13.6, -9, min(s*8.7, s*9.7), max(s*8.7, s*9.7), 138, 170),
          box(-13.6, -12.6, min(s*7.5, s*9.7), max(s*7.5, s*9.7), 138, 170),
          box(-13.6, -9, min(s*7.3, s*9.7), max(s*7.3, s*9.7), 136, 138)]
sector = Point(0, 0).buffer(9.6, 64).difference(Point(0, 0).buffer(8.15, 64)).intersection(
    Polygon([(0, 0)] + [(30 * math.cos(math.radians(a)), 30 * math.sin(math.radians(a))) for a in range(-125, 126, 5)]))
for z0 in (96, 116):                                         # Klemmen fuer Elko Ø16x32
    c = trimesh.creation.extrude_polygon(sector, 4); c.apply_translation((-17.3, 0, z0)); f.append(c)
# KY-038 Big Sound (PCB 36 x 15, Mikrofon zeigt nach +X zum Schallgitter), Vorderseite ueber dem ESP32
for s in (-1, 1):
    f += [box(-7, -1.0, min(s*6.3, s*7.6), max(s*6.3, s*7.6), 163, 194.2),       # Auflage
          box(-7, 1.6, min(s*7.7, s*8.9), max(s*7.7, s*8.9), 163, 194.2),         # Seitenwand
          box(0.7, 1.6, min(s*6.4, s*8.9), max(s*6.4, s*8.9), 163, 194.2),        # Lippe
          box(-7, 1.6, min(s*6.3, s*8.9), max(s*6.3, s*8.9), 161.5, 163)]         # unterer Anschlag
# KY-009 SMD-RGB-LED (PCB 20 x 15, LED zeigt nach -X zum Lichtfenster), Rueckseite oben
for (ya, yb) in ((3.8, 6.2), (18.8, 21.2)):
    lo, hi = (ya, ya + 1.2) if ya < 10 else (yb - 1.2, yb)
    f += [box(-11, -9, max(ya, 5.0) if ya < 10 else ya, min(yb, 20.0) if ya > 10 else yb, 172, 192),
          box(-13.6, -9, lo, hi, 172, 192),
          box(-13.6, -12.7, min(ya, yb), max(ya, yb), 172, 192),
          box(-13.6, -9, min(ya, yb), max(ya, yb), 170.3, 172)]
sled = U([sled] + f)
parts['03_elektronik_schlitten'] = sled

# ---------------------------------------------------------------- 4 Heck mit Finnen, Servotaschen, Kern
tail = tube(RI, R, 200, 305)
tail = U([tail, tube(SPI, RI + 0.5, 300, 305), tube(SPI, SPO, 300, 320), cylz(SPO, 318, 320)])
FIN_TIP = 83.0
fin_poly = Polygon([(25.5, 221), (FIN_TIP, 266), (FIN_TIP, 301), (25.5, 301)])   # volle Finne, keine Klappe
fin = plate_xz(fin_poly, -1.2, 2.4)                                                # zentrisch (Ebene durch die Achse)
tail = U([tail] + [rotz(fin, a) for a in (0, 90, 180, 270)])
feats_all, holes, clips = [], [], {}
for n, (phi, yc, x0, zs, rl, wedge) in SERVOS.items():
    feats, hole, extra = pocket(x0, yc, zs, rl, wedge)
    if n == 'R': hole = U([hole, cylx(10.8, 27.3, 31, cy=yc, cz=zs)])
    feats_all += [rotz(m, phi) for m in feats]
    holes.append(rotz(hole, phi))
    refs[f'ref_servo_{n}'] = rotz(sg90(x0, yc, zs), phi)
    if extra: clips[n] = rotz(extra[0], phi)
    if len(extra) > 1: holes.append(rotz(extra[1], phi))
tail = U([tail, I(U(feats_all), cylz(26.8, 216, 305))])
tail = D(tail, holes + windows(215.0) + [cylz(2.2, 316, 330, cx=4, cy=4)])
seat = tube(16, 17.5, 320, 322)   # Sitz fuer Auswurffeder ca. Ø 30-32 mm
eye = D(box(19.5, 23.3, -2.5, 2.5, 320, 326), [box(20.5, 22.3, -3, 3, 319, 323.5)])
tail = U([tail, seat, rotz(eye, 45)])
parts['04_heck_finnen_kern'] = tail
parts['05_sicherungskeil_ausloeseservo'] = clips['R']

# ---------------------------------------------------------------- 6 Ausloese-Scheibe (auf Servo R)
zr = 262.0
disc = D(cylx(10, 27.8, 31.8, cz=zr), [spline_cutter(0, zr, 27.5, 30.8)])
for cl in (0.05, 0.15):
    d2 = U([D(cylx(10, 27.8, 31.8, cz=zr), [spline_cutter(0, zr, 27.5, 30.8, cl)]), cylx(2.0, 31.6, 37.3, cz=zr + 7), cylx(3.25, 37.3, 38.8, cz=zr + 7)])
    rotz(d2, 225).export(OUT + f'alt_06_ausloese_scheibe_spiel_{cl:.2f}.stl')
disc = U([disc, cylx(2.0, 31.6, 37.3, cz=zr + 7), cylx(3.25, 37.3, 38.8, cz=zr + 7)])
parts['06_ausloese_scheibe'] = rotz(disc, 225)

# ---------------------------------------------------------------- J-Schlitze (Ballon 0->60 Grad, Schirm 0->120 Grad)
def jslot(theta_end):
    arc = LineString([(7 * math.sin(math.radians(t)), zr + 7 * math.cos(math.radians(t)))
                      for t in np.linspace(-6, theta_end, 40)])
    ye, ze = 7 * math.sin(math.radians(theta_end)), zr + 7 * math.cos(math.radians(theta_end))
    exitl = LineString([(ye, ze), (ye, 240)])
    return unary_union([arc.buffer(2.25, 16), exitl.buffer(2.25, 16)])

# ---------------------------------------------------------------- 9 Schirmhaube mit Lasche
HT = 358.0
hood = U([tube(RI, 27.6, 305.0, HT), cylz(27.6, HT - 1.6, HT)])
hood = D(hood, [cylz(2.0, HT - 3, HT + 2, cx=4, cy=4)])
fair = D(box(27.0, 33.5, -4, 4, HT - 5, HT), [cylz(1.75, HT - 6, HT + 1, cx=30.8, cy=0)])   # Seil-Lasche seitlich, buendig mit Deckel
tongue_h = plate_yz(sbox(-6, 248, 12, 309).difference(jslot(120)), 32.0, 2.0)
bridge = hull([(x, y, z) for y in (-6, 12) for (x, z) in ((26.4, 305), (26.4, 320), (34, 305), (34, 309))])
hood = U([hood, rotz(U([fair, tongue_h, bridge]), 225)])
parts['07_schirmhaube'] = hood

# ---------------------------------------------------------------- 10 Ballon-Kupplung
bt = sbox(-6, 248, 12, 322).difference(jslot(60)).difference(Point(3, 316.5).buffer(2.5, 24))
parts['08_ballon_kupplung'] = rotz(plate_yz(bt, 34.5, 2.0), 225)

# ---------------------------------------------------------------- 12 Passungstest Verzahnung
pt = []
for i, cl in enumerate((0.05, 0.10, 0.15)):
    hb = D(cylz(5, 0, 4, cx=14 * i), [trimesh.creation.extrude_polygon(affinity.translate(spline_poly(cl=cl), 14 * i, 0), 4.2)])
    pt += [hb] + [box(14 * i - 3.5 + 2.6 * j, 14 * i - 2.0 + 2.6 * j, 3.5, 7.5, 0, 1.2) for j in range(i + 1)]
pt += [box(4, 10, -1.5, 1.5, 0, 2.0), box(18, 24, -1.5, 1.5, 0, 2.0)]
parts['09_passungstest_verzahnung'] = U(pt)

# ---------------------------------------------------------------- Referenzteile (nicht drucken)
refs['ref_esp32'] = U([box(-3, -1.4, -14, 14, 106, 161), box(-6.2, -3, -9, 9, 136, 161),
                       box(-6.2, -3, -4.5, 4.5, 104.5, 112),
                       box(-1.4, 7, -12.7, -10.2, 108, 159), box(-1.4, 7, 10.2, 12.7, 108, 159)])
refs['ref_cc1101_433mhz'] = U([box(-12.6, -11, -8.5, 8.5, 140, 170), box(-14.6, -12.6, -5, 5, 148, 160),
                              box(-12.6, -10.2, -5, 5, 135, 140), cylz(3.2, 170, 182, cx=-15, cy=0)])
refs['ref_elko_4700uF'] = cylz(8.0, 92, 124, cx=-17.3, cy=0)
refs['ref_ky038_big_sound'] = U([box(-1.0, 0.6, -7.5, 7.5, 163.2, 199.2),            # Platine
                                 cylx(4.85, 0.6, 7.6, cz=168.7),                      # Elektret-Mikrofon
                                 box(0.6, 10.6, -2.3, 2.3, 179, 188.5),               # Poti
                                 box(-0.6, 1.8, -5.1, 5.1, 199.2, 207.2),             # Stiftleiste (abgewinkelt)
                                 box(-1.6, 2.8, -5.3, 5.3, 207.2, 221.2)])            # DuPont-Stecker
refs['ref_ky009_rgb_led'] = U([box(-12.6, -11.0, 5.0, 20.0, 172.2, 192.2),
                               box(-14.2, -12.6, 10.0, 15.0, 179.5, 184.5),           # 5050-LED
                               box(-12.8, -10.8, 7.5, 17.5, 192.2, 200.2),
                               box(-13.8, -9.8, 7.3, 17.7, 200.2, 214.2)])
refs['ref_fallschirm_paket'] = D(cylz(21, 327, 355), [cylz(1.5, 320, 360, cx=4, cy=4)])
refs['ref_auswurffeder'] = tube(14.0, 15.5, 322, 345)
refs['ref_antenne_17cm'] = cylz(0.7, 300, 531, cx=4, cy=4)
refs['ref_ballast'] = trimesh.creation.revolve(np.array(
    [(0, 16)] + [(max(r_og(z) - 2.6, 0.5), z) for z in np.linspace(16, 45, 12)] + [(0, 45), (0, 16)]), sections=48)

for k, m in list(parts.items()) + list(refs.items()):
    m.export(OUT + k + '.stl')
json.dump({'parts': list(parts), 'refs': list(refs)}, open(OUT + 'index.json', 'w'))
for k, m in parts.items():
    b = m.bounds
    print(f'{k:34s} watertight={m.is_watertight} V={m.volume/1000:6.1f} cm3  '
          f'Groesse {b[1][0]-b[0][0]:5.1f} x {b[1][1]-b[0][1]:5.1f} x {b[1][2]-b[0][2]:5.1f}')
