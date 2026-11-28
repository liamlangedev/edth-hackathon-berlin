import json, math, trimesh, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.patches import Polygon as MPoly
from trimesh.transformations import rotation_matrix as RM
exec(open('render.py').read().split('def view')[0])   # Farben, Laden, draw()
LAB = {'01_nase_mit_stange':'1 Nase + Stange','02_elektronik_bucht':'2 Elektronik-Bucht','03_elektronik_schlitten':'3 Schlitten',
       '04_heck_finnen_kern':'4 Heck mit Finnen','05_sicherungskeil_klappenservo':'5 Keil','06_sicherungskeil_ausloeseservo':'6 Keil',
       '07_steuerklappe':'7 Klappe','asm_klappe_Y':'7 Klappe','08_ausloese_scheibe':'8 Ausloese-Scheibe','09_schirmhaube':'9 Schirmhaube',
       '10_ballon_kupplung':'10 Ballon-Kupplung','ref_servo_X':'SG90 Klappe','ref_servo_Y':'SG90 Klappe','ref_servo_R':'SG90 Ausloesung',
       'ref_esp32':'ESP32','ref_cc1101_433mhz':'CC1101 433 MHz','ref_elko_4700uF':'Elko 4700 uF','ref_fallschirm_paket':'Fallschirm',
       'ref_auswurffeder':'Feder','11_klappenlager':'11 Klappenlager','ref_antenne_17cm':'Antenne 17 cm','ref_ballast':'Ballast ca. 125 g'}
H = RM(math.pi/2, [0, 1, 0])   # Achse liegend: z -> x
def lay(m):
    m = m.copy(); m.apply_transform(H); return m   # neue x = z, neue z = -x
def view3d(fname, entries, xlim, elev=18, azim=-62, yz=100, labels=None, ZOOM=1.45):
    fig = plt.figure(figsize=(16, 5.2), dpi=150); ax = fig.add_subplot(111, projection='3d')
    for n, m, c in entries: draw(ax, lay(m), c)
    ax.set_xlim(*xlim); ax.set_ylim(-yz, yz); ax.set_zlim(-yz, yz)
    ax.set_box_aspect((xlim[1]-xlim[0], 2*yz, 2*yz), zoom=ZOOM); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
    fig.subplots_adjust(0, 0, 1, 1)
    plt.savefig(fname, facecolor='white'); plt.close()
ext = [(n, m, col(n)) for n, m in items if not n.startswith(('ref_esp','ref_cc','ref_elko','ref_fall','ref_auswurf','ref_ballast','ref_servo','03','05','06'))]
view3d('out/ansicht_zusammengebaut.png', ext, (-90, 540), elev=20, azim=-55)
view3d('out/ansicht_zusammengebaut_2.png', ext, (-90, 540), elev=-15, azim=-125)
# Explosionszeichnung (liegend, Teile entlang der Achse auseinander)
off = {'11':25,'asm_klappenlager':25,'01':-70,'ref_ballast':-70,'02':-25,'03':-25,'ref_esp':-25,'ref_cc':-25,'ref_elko':-25,'04':25,'05':25,'06':25,'07':25,
       'asm_klappe':25,'ref_servo':25,'08':25,'10':75,'09':120,'ref_fall':165,'ref_auswurf':165,'ref_ant':200}
side = {'03':-90,'ref_esp':-90,'ref_cc':-90,'ref_elko':-90,'05':0,'06':0,'08':0,'10':0}
exp = []
for n, m in items:
    dz = next((v for k, v in off.items() if n.startswith(k)), 0); dx = next((v for k, v in side.items() if n.startswith(k)), 0)
    mm = m.copy(); mm.apply_translation((dx, 0, dz)); exp.append((n, mm, col(n)))
view3d('out/ansicht_explosion.png', exp, (-170, 740), elev=22, azim=-70, yz=130, ZOOM=1.3)
# 2D-Laengsschnitt in der Ebene y = -3 mm (Blick von -y)
fig, ax = plt.subplots(figsize=(16, 5.6), dpi=150)
order = sorted(items, key=lambda t: (not t[0].startswith('ref_'), t[0]))
done = set()
for n, m in items:
    try: sec = m.section(plane_origin=[0, -3.0, 0], plane_normal=[0, 1, 0])
    except Exception: sec = None
    if sec is None: continue
    p2, T = sec.to_planar()
    for poly in p2.polygons_full:
        pts = np.array(poly.exterior.coords)
        # zurueck in 3D, dann (z, x) zeichnen
        P = trimesh.transform_points(np.c_[pts, np.zeros(len(pts))], T)
        ax.add_patch(MPoly(np.c_[P[:, 2], P[:, 0]], closed=True, fc=col(n), ec='#2C2C2A', lw=0.3, alpha=0.95))
        for h in poly.interiors:
            H2 = trimesh.transform_points(np.c_[np.array(h.coords), np.zeros(len(h.coords))], T)
            ax.add_patch(MPoly(np.c_[H2[:, 2], H2[:, 0]], closed=True, fc='white', ec='#2C2C2A', lw=0.3))
ann = [('Stange (in den Boden)', -60, 0, -60, -45), ('Ballast ~125 g', 32, 0, 30, -48), ('Elko 4700 uF', 108, -17, 95, -52),
       ('ESP32 (USB-C unten)', 135, 2, 140, 48), ('CC1101 433 MHz', 155, -12, 175, -52), ('Klappen-Servo X', 286, 10, 262, 52),
       ('Klappen-Nabe (Klappe sitzt hinter der Finne)', 291, 27, 300, 82), ('Ausloese-Servo (225 Grad)', 257, -8, 235, -60),
       ('Fallschirm + Feder', 340, 0, 345, -55), ('Schirmhaube', 357, 20, 375, 50), ('Antenne 17 cm: durch Mitte und Haube nach oben', 358, 0, 395, 25)]
for t, x, y, tx, ty in ann:
    ax.annotate(t, (x, y), (tx, ty), fontsize=8, color='#2C2C2A', arrowprops=dict(arrowstyle='-', lw=0.5, color='#5F5E5A'))
ax.set_xlim(-90, 540); ax.set_ylim(-95, 95); ax.set_aspect('equal'); ax.axis('off')
ax.set_title('Laengsschnitt bei y = -3 mm  (Nase links = Fallrichtung, Masse in mm)', fontsize=10, color='#444441')
for z in (0, 75, 200, 305, 358):
    ax.plot([z, z], [-93, -88], color='#888780', lw=0.5); ax.text(z, -92, f'{z}', fontsize=7, ha='center', va='top', color='#888780')
plt.savefig('out/ansicht_schnitt.png', bbox_inches='tight', facecolor='white'); plt.close()
print('ok')
