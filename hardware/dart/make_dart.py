#!/usr/bin/env python3
"""
DART LITE - leichter Sensorknoten mit Fallschirm-Ausloesung. Spitze (stumpf) unten, Heck oben.
Ausgelegt fuer Prusa MK4/MK4S (250 x 210 x 220 mm), PLA, alle Teile ohne Stuetzen,
Nahtflaeche auf dem Druckbett.

Teile:
  lite_nose.stl   stumpfe Knautschnase, 60 mm
  lite_mid.stl    Elektronikrohr, 160 mm, innen Fuehrungsrippen fuer den Schlitten
  lite_tail.stl   Heck, 60 mm + Ausloesekopf (Servo MG90S zieht einen Drahtstift)
  lite_ring.stl   Kupplungsring, 2x drucken
  lite_sled.stl   Elektronikschlitten (oben Boards, unten LiPo)

Verschraubung: je Naht 4 x M3x6 (2 pro Teil, je eine pro Breitseite) radial in den Ring,
Vorbohrung 2,6 mm selbstschneidend. Masse in mm.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import Polygon

# ---------------------------------------------------------------- Parameter
WALL = 0.9                         # 2 Bahnen mit 0,6er Duese, 3 Bahnen mit 0,4er
HX, HY, CH = 21.4, 18.4, 4.07       # Aussenquerschnitt (halb), Fase
NOSE_L, MID_L, TAIL_L = 45.0, 158.0, 50.0
STRAIGHT = 9.0
SEAM1, SEAM2 = NOSE_L, NOSE_L + MID_L
TOP = SEAM2 + TAIL_L
TAIL_S = 1.0                      # Skalierung am Heckende
NOSE_S0 = 0.30                     # stumpfe Nasenkuppe

RING_GAP, RING_T, RING_HALF = 0.2, 1.6, 6.0
SCREW_DZ = 3.5
D_CLEAR, D_PILOT = 3.4, 2.6

SLED_Y, SLED_T = -8.0, 1.2         # Schlittenunterseite, Dicke
RAIL = 1.2
FIN_T = 0.9

# Servo MG90S / SG90 (Nennmasse - am echten Servo nachmessen)
SV_L, SV_W, SV_GAP, SV_DEPTH = 22.8, 12.2, 0.4, 17.0
SV_SHAFT_OFF, SV_PITCH = 6.2, 27.8
HORN_R, HORN_Z = 14.0, 14.5        # Loch im Servohorn / Hoehe Horn ueber Kopf
HEAD_H = 17.0
HT = TOP + HEAD_H
CAN_H = 62.0                       # Fallschirmrohr ueber dem Kopf (22 mm Mechanik + 40 mm Schirme)
SHELF_Z = 22.0                     # Auflage fuer den Zwischenboden ueber der Mechanik
HORN_SWING = 35.0                  # Horn steht in Grundstellung +35 Grad, Endstellung -35 Grad


# ---------------------------------------------------------------- Helfer
def ring_pts(hx, hy, c, z):
    c = min(c, 0.45 * min(hx, hy))
    return np.array([(hx, -hy + c, z), (hx, hy - c, z), (hx - c, hy, z), (-hx + c, hy, z),
                     (-hx, hy - c, z), (-hx, -hy + c, z), (-hx + c, -hy, z), (hx - c, -hy, z)])


def loft(sections):
    rings = [ring_pts(hx, hy, c, z) for z, hx, hy, c in sections]
    tris = []
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for j in range(8):
            j2 = (j + 1) % 8
            tris += [(r0[j], r0[j2], r1[j2]), (r0[j], r1[j2], r1[j])]
    c0, c1 = np.array([0, 0, rings[0][0][2]]), np.array([0, 0, rings[-1][0][2]])
    for j in range(8):
        j2 = (j + 1) % 8
        tris += [(c0, rings[0][j2], rings[0][j]), (c1, rings[-1][j], rings[-1][j2])]
    m = trimesh.Trimesh(vertices=np.array(tris, dtype=float).reshape(-1, 3),
                        faces=np.arange(len(tris) * 3).reshape(-1, 3))
    m.merge_vertices()
    m.fix_normals()
    if m.volume < 0:
        m.invert()
    assert m.is_volume
    return m


def sec(z, s=1.0, d=0.0):
    return (z, HX * s - d, HY * s - d, max(CH * s - 0.586 * d, 0.2))


def nose_scale(t):
    return NOSE_S0 + (1 - NOSE_S0) * (1.5 * t - 0.5 * t * t)   # max. ca. 32 Grad Ueberhang, ohne Stuetzen


def tail_scale(z):
    if z <= SEAM2 + STRAIGHT:
        return 1.0
    return 1.0 + (TAIL_S - 1.0) * (z - SEAM2 - STRAIGHT) / (TAIL_L - STRAIGHT)


def bool_(a, b, op):
    return trimesh.boolean.boolean_manifold([a, b], operation=op)


def union(parts):
    out = parts[0]
    for p in parts[1:]:
        out = bool_(out, p, "union")
    return out


def diff(a, parts):
    for p in parts:
        a = bool_(a, p, "difference")
    return a


def box(x0, x1, y0, y1, z0, z1):
    return trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]).apply_translation(
        [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])


def cyl_z(dia, z0, z1, x=0.0, y=0.0, n=40):
    return trimesh.creation.cylinder(radius=dia / 2, height=z1 - z0, sections=n).apply_translation(
        [x, y, (z0 + z1) / 2])


def cyl_axis(dia, a0, a1, axis, p, q, n=32):
    """Zylinder entlang x oder y von a0 bis a1; p, q = die beiden anderen Koordinaten."""
    c = trimesh.creation.cylinder(radius=dia / 2, height=a1 - a0, sections=n)
    if axis == "y":
        c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        return c.apply_translation([p, (a0 + a1) / 2, q])
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    return c.apply_translation([(a0 + a1) / 2, p, q])


def seam_screws(seam, side, dia):
    return [cyl_axis(dia, -HY - 4, HY + 4, "y", 0.0, seam + side * SCREW_DZ)]


def hull(points):
    return trimesh.convex.convex_hull(np.array(points, dtype=float))


# ---------------------------------------------------------------- Teile
def build_nose():
    taper = NOSE_L - STRAIGHT
    ts = np.linspace(0.0, 1.0, 22)
    outer = loft([sec(t * taper, nose_scale(t)) for t in ts] + [sec(NOSE_L)])
    inner = loft([sec(1.3, nose_scale(1.3 / taper), WALL)]
                 + [sec(t * taper, nose_scale(t), WALL) for t in ts if t * taper > 1.8]
                 + [sec(NOSE_L + 1, 1, WALL)])
    return diff(diff(outer, [inner]), seam_screws(SEAM1, -1, D_CLEAR))


def sled_span():
    return SEAM1 + RING_HALF + 0.4, SEAM2 - RING_HALF - 0.4


def build_mid():
    body = diff(loft([sec(SEAM1), sec(SEAM2)]), [loft([sec(SEAM1 - 1, 1, WALL), sec(SEAM2 + 1, 1, WALL)])])
    # Fuehrungsrippen: je Seite zwei, bilden eine Nut fuer den Schlitten. Unten 45 Grad angeschraegt.
    z0, z1 = sled_span()
    xi = HX - WALL
    rails = []
    for sx in (-1, 1):
        for y0 in (SLED_Y - 0.25 - RAIL, SLED_Y + SLED_T + 0.25):
            xw, xt = sx * (xi + 0.3), sx * (xi - RAIL)
            pts = [(xw, y0, z0), (xw, y0 + RAIL, z0), (xw, y0, z1), (xw, y0 + RAIL, z1),
                   (xt, y0, z0 + RAIL + 0.3), (xt, y0 + RAIL, z0 + RAIL + 0.3), (xt, y0, z1), (xt, y0 + RAIL, z1)]
            rails.append(hull(pts))
    body = union([body] + rails)
    return diff(body, seam_screws(SEAM1, +1, D_CLEAR) + seam_screws(SEAM2, -1, D_CLEAR))


def build_ring():
    do = WALL + RING_GAP
    ring = diff(loft([sec(-RING_HALF, 1, do), sec(RING_HALF, 1, do)]),
                [loft([sec(-RING_HALF - 1, 1, do + RING_T), sec(RING_HALF + 1, 1, do + RING_T)])])
    return diff(ring, [cyl_axis(D_PILOT, -HY - 4, HY + 4, "y", 0.0, z) for z in (-SCREW_DZ, SCREW_DZ)])


def build_sled():
    z0, z1 = sled_span()
    hw = HX - WALL - 0.3
    plate = box(-hw, hw, SLED_Y, SLED_Y + SLED_T, z0 + 0.3, z1 - 0.3)
    cuts = []
    for zc in np.linspace(z0 + 14, z1 - 14, 7):          # Fenster: Gewicht sparen, Kabelbinder, Kabel
        for sx in (-1, 1):
            cuts.append(box(sx * 10 - 7.5, sx * 10 + 7.5, SLED_Y - 1, SLED_Y + SLED_T + 1, zc - 7, zc + 7))
    return diff(plate, cuts)


# Kopf-Geometrie (Ausloesung)
HXT, HYT = HX * TAIL_S, HY * TAIL_S
PX0 = -(SV_L + SV_GAP) / 2
PX1 = -PX0
SY = -8.0                                   # Mitte Servo in y
SX = PX0 + SV_GAP / 2 + SV_SHAFT_OFF        # Wellenachse
PIN_Y = SY + HORN_R * (1 + np.cos(np.radians(HORN_SWING))) / 2
PIN_Z = HT + HORN_Z
HOOK_X0 = SX + HORN_R * np.sin(np.radians(HORN_SWING))     # Drahthaken in Grundstellung
# drei Backen: zwischen 2 und 3 haengt die Ballonschlaufe, zwischen 1 und 2 die Bremsschirm-Schlaufe
CHEEKS = [(SX + 12.0, SX + 14.2), (SX + 17.2, SX + 19.4), (SX + 22.4, SX + 24.6)]
PIN_TIP = SX + 25.5


def build_tail():
    z0 = SEAM2
    outer = loft([sec(z0), sec(TOP)])
    # Innendach als 45-Grad-Pyramide statt flacher Bruecke
    inner = loft([sec(z0 - 1, 1, WALL), sec(TOP - 19.0, 1, WALL), (TOP - 2.0, 5.0, 4.0, 1.0)])
    fin_x = [(8, z0 + 8), (20, z0 + 8), (42, z0 + 34), (42, z0 + 42), (8, z0 + 49)]
    fin_y = [(6, z0 + 8), (17, z0 + 8), (34, z0 + 28), (34, z0 + 36), (6, z0 + 49)]
    fins = []
    for poly, angles in ((fin_x, (0, 180)), (fin_y, (90, 270))):
        for ang in angles:
            f = trimesh.creation.extrude_polygon(Polygon(poly), height=FIN_T)
            f.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
            f.apply_translation([0, FIN_T / 2, 0])
            f.apply_transform(trimesh.transformations.rotation_matrix(np.radians(ang), [0, 0, 1]))
            fins.append(f)
    body = diff(union([outer] + fins), [inner])

    head = loft([sec(TOP - 0.5), sec(HT)])
    can = diff(loft([sec(HT - 0.5), sec(HT + CAN_H)]), [loft([sec(HT, 1, WALL), sec(HT + CAN_H + 1, 1, WALL)])])
    cheeks = [box(x0, x1, PIN_Y - 5, PIN_Y + 5, HT - 0.5, HT + HORN_Z + 5.5) for x0, x1 in CHEEKS]
    lug = box(-16, -4, 10.5, 14.0, HT - 0.5, HT + 13)           # Anker fuer die Fangleinen des Hauptschirms
    # Auflagen fuer den Zwischenboden (45 Grad, ohne Stuetzen druckbar)
    zt = HT + SHELF_Z
    shelves = []
    for sgn in (-1, 1):
        xw, xt = sgn * (HX - WALL + 0.3), sgn * (HX - WALL - 2.2)
        shelves.append(hull([(xw, -6, zt - 2.8), (xw, 6, zt - 2.8), (xw, -6, zt), (xw, 6, zt),
                             (xt, -6, zt - 0.4), (xt, 6, zt - 0.4), (xt, -6, zt), (xt, 6, zt)]))
        yw, yt = sgn * (HY - WALL + 0.3), sgn * (HY - WALL - 2.2)
        shelves.append(hull([(-6, yw, zt - 2.8), (6, yw, zt - 2.8), (-6, yw, zt), (6, yw, zt),
                             (-6, yt, zt - 0.4), (6, yt, zt - 0.4), (-6, yt, zt), (6, yt, zt)]))
    body = union([body, head, can, lug] + cheeks + shelves)

    cuts = [box(PX0, PX1, SY - (SV_W + SV_GAP) / 2, SY + (SV_W + SV_GAP) / 2, HT - SV_DEPTH, HT + 1)]
    for xa, xb in ((PX0 - 3.2, PX0 + 0.1), (PX1 - 0.1, PX1 + 3.2)):      # Kabelnuten
        cuts.append(box(xa, xb, SY - 3, SY + 3, HT - SV_DEPTH, HT - 7))
    cuts.append(box(PX0 + 1.0, PX1 - 1.0, SY - 4.5, SY + 4.5, TOP - 12, HT - SV_DEPTH + 0.1))  # Schacht
    cuts.append(box(PX0 - 3.2, PX1 + 3.2, SY - 3, SY + 3, TOP - 6, HT - SV_DEPTH + 0.1))      # Nut -> Schacht
    for sx in (-1, 1):
        cuts.append(cyl_z(1.7, HT - 6, HT + 1, x=sx * SV_PITCH / 2, y=SY, n=24))
    cuts.append(cyl_axis(3.0, CHEEKS[0][0] - 1, CHEEKS[2][1] + 1, "x", PIN_Y, PIN_Z))   # Stiftbohrung
    cuts.append(cyl_axis(4.0, 9.5, 15.0, "y", -10.0, HT + 8))                           # Ankerloch
    cuts.append(cyl_axis(3.0, -HY - 2, -HY + 3, "y", 12.0, z0 + 30))                    # Antenne seitlich
    body = diff(body, cuts)
    return diff(body, seam_screws(SEAM2, +1, D_CLEAR))


def build_sep():
    """Zwischenboden: liegt lose auf den Auflagen, trennt Servo/Horn von den Schirmen."""
    z = HT + SHELF_Z
    plate = loft([sec(z, 1, WALL + 0.4), sec(z + 1.2, 1, WALL + 0.4)])
    slots = [box(CHEEKS[0][0] - 2, HX, PIN_Y - 5, PIN_Y + 5, z - 1, z + 3),     # Schlaufen am Stift
             box(-16, -4, 8.0, HY, z - 1, z + 3)]                                 # Fangleinen am Anker
    return diff(plate, slots)


def main(out_dir="."):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    parts = {"lite_nose.stl": build_nose(), "lite_mid.stl": build_mid(), "lite_tail.stl": build_tail(),
             "lite_ring.stl": build_ring(), "lite_sled.stl": build_sled(), "lite_sep.stl": build_sep()}
    for name, m in parts.items():
        print(f"{name}: watertight={m.is_watertight}, volume={m.volume/1000:.1f} cm3, "
              f"extents={[round(float(x), 1) for x in m.extents]}")
        m.export(out / name)
    return parts


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
