#!/usr/bin/env python3
"""Passkontrolle Dart v4 + Vorschau."""
import sys
import numpy as np
import trimesh
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import make_dart as d

out = sys.argv[1] if len(sys.argv) > 1 else "."
L = lambda n: trimesh.load(f"{out}/lite_{n}.stl")  # make_dart.py schreibt lite_*.stl
nose, mid, tail, ring, sled, sep = (L(n) for n in ("nose", "mid", "tail", "ring", "sled", "sep"))
vol = lambda a, b: trimesh.boolean.boolean_manifold([a, b], operation="intersection").volume
r1 = ring.copy().apply_translation([0, 0, d.SEAM1]); r2 = ring.copy().apply_translation([0, 0, d.SEAM2])
print("Ueberschneidungen (mm3, soll 0):")
for a, b, n in [(r1, nose, "Ring1/Nase"), (r1, mid, "Ring1/Mitte"), (r2, mid, "Ring2/Mitte"), (r2, tail, "Ring2/Heck"),
                (sled, mid, "Schlitten/Mitte"), (sep, tail, "Zwischenboden/Heck"), (mid, tail, "Mitte/Heck")]:
    print(f"  {n:20s} {vol(a, b):7.2f}")
z0, z1 = d.sled_span(); yt, yb = d.SLED_Y + d.SLED_T, d.SLED_Y
keep = {"ESP32 60x32x22": d.box(-16, 16, yt, yt + 22, z0 + 2, z0 + 62),
        "CC1101 42x26x22": d.box(-13, 13, yt, yt + 22, z0 + 64, z0 + 106),
        "GPS 36x26x12": d.box(-13, 13, yt, yt + 12, z0 + 107, z0 + 143),
        "LiPo 50x34x8": d.box(-17, 17, yb - 8.3, yb - 0.3, z0 + 20, z0 + 70)}
solids = d.union([mid, sled, r1, r2])
for n, k in keep.items():
    print(f"  {n:20s} Kollision: {vol(k, solids):6.2f}")
servo = d.box(d.PX0 + .2, d.PX1 - .2, d.SY - d.SV_W / 2, d.SY + d.SV_W / 2, d.HT - d.SV_DEPTH + .2, d.HT + 9)
print(f"  Servo-Platzhalter Kollision: {vol(servo, tail):.2f}")
# Horn: Arm 5 mm breit, 2.5 mm dick, vom Wellenzentrum bis 3 mm hinter das Loch, in 5-Grad-Schritten
worst = 0.0
for ang in np.arange(-d.HORN_SWING, d.HORN_SWING + 1, 5.0):
    arm = d.box(-2.5, 2.5, 0, d.HORN_R + 3, d.PIN_Z - 2.5, d.PIN_Z + 0.5)
    arm.apply_transform(trimesh.transformations.rotation_matrix(np.radians(-ang), [0, 0, 1]))
    arm.apply_translation([d.SX, d.SY, 0])
    worst = max(worst, vol(arm, tail))
print(f"  Servohorn-Schwenk -35..+35 Grad, groesste Kollision: {worst:.2f}")
pin = [[x, d.PIN_Y, d.PIN_Z] for x in np.linspace(d.HOOK_X0 - 16, d.PIN_TIP, 40)]
print("  Stiftweg frei:", not tail.contains(np.array(pin)).any())
cab = [[d.PX1 + 1.5, d.SY, d.HT - 10], [d.PX1 + 1.5, d.SY, d.TOP - 3], [0, d.SY, d.TOP - 6], [0, d.SY + 3, d.TOP - 11.5], [0, 0, d.TOP - 22]]
print("  Kabelweg frei:", not tail.contains(np.array(cab)).any())
t1 = d.PIN_TIP - d.CHEEKS[1][1] + 1.5; t2 = d.PIN_TIP - d.CHEEKS[0][1] + 1.5
ang = lambda t: np.degrees(np.arcsin((d.HOOK_X0 - t - d.SX) / d.HORN_R))
print(f"  Stufe 1 (Ballon frei): Stiftweg {t1:.1f} mm -> Horn auf {ang(t1):+.0f} Grad")
print(f"  Stufe 2 (Hauptschirm): Stiftweg {t2:.1f} mm -> Horn auf {ang(t2):+.0f} Grad (Endanschlag -35)")
print(f"  seitlicher Versatz des Hakens: max {d.HORN_R * (1 - np.cos(np.radians(d.HORN_SWING))) / 2:.1f} mm")
ai = d.loft([d.sec(0, 1, d.WALL), d.sec(1, 1, d.WALL)]).volume
print(f"  Schirmraum ueber dem Zwischenboden: {ai * (d.CAN_H - d.SHELF_Z - 1.2) / 1000:.0f} cm3")
print(f"  Gesamtlaenge {d.HT + d.CAN_H:.0f} mm, Rumpf {2*d.HX:.1f} x {2*d.HY:.1f} mm, hoechstes Druckteil {max(m.extents[2] for m in (nose, mid, tail)):.0f} mm")

grey, dark, red = np.array([.62, .65, .70]), np.array([.32, .34, .38]), np.array([.85, .2, .15])
nose_o = d.loft([d.sec(t * (d.NOSE_L - d.STRAIGHT), d.nose_scale(t)) for t in np.linspace(0, 1, 22)] + [d.sec(d.NOSE_L)])
mid_o = d.loft([d.sec(d.SEAM1), d.sec(d.SEAM2)])
fig = plt.figure(figsize=(13, 9), facecolor="#0c0e12")
light = np.array([.2, -.8, .5]); light /= np.linalg.norm(light)
for i, (e, a) in enumerate([(10, -65), (8, -5), (50, 60)]):
    ax = fig.add_subplot(1, 3, i + 1, projection="3d", facecolor="#0c0e12")
    er, ar = np.radians(e), np.radians(a)
    cam = np.array([np.cos(er) * np.cos(ar), np.cos(er) * np.sin(ar), np.sin(er)])
    for m, c in ((nose_o, red), (mid_o, grey), (tail, dark)):
        k = m.face_normals @ cam > 0.0
        sh = .25 + .75 * np.clip(m.face_normals[k] @ light, 0, 1)
        ax.add_collection3d(Poly3DCollection(m.vertices[m.faces][k], facecolors=np.outer(sh, c), edgecolors="none"))
    ax.set_xlim(-85, 85); ax.set_ylim(-85, 85); ax.set_zlim(0, 340)
    ax.set_box_aspect((170, 170, 340), zoom=1.1); ax.view_init(elev=e, azim=a); ax.set_axis_off()
plt.subplots_adjust(0, 0, 1, 1, 0, 0)
fig.savefig(f"{out}/preview.png", dpi=120, facecolor=fig.get_facecolor())
print("render ok")
