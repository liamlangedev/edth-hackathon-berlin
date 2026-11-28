import os; os.environ['PYOPENGL_PLATFORM'] = 'osmesa'
import math, trimesh, numpy as np, pyrender, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
W, H = 1800, 1200
def look(eye, tgt):
    f = np.array(tgt, float) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f)
    M = np.eye(4); M[:3, 0] = r; M[:3, 1] = u; M[:3, 2] = -f; M[:3, 3] = eye; return M
def render(fname, items, labels, az, el, dist, tgt, title):
    sc = pyrender.Scene(bg_color=[1, 1, 1, 0], ambient_light=[0.3, 0.3, 0.3])
    for m, c in items:
        mat = pyrender.MetallicRoughnessMaterial(baseColorFactor=list(matplotlib.colors.to_rgb(c)) + [1], metallicFactor=0.0, roughnessFactor=0.8)
        sc.add(pyrender.Mesh.from_trimesh(m, material=mat, smooth=False))
    a, e = math.radians(az), math.radians(el)
    eye = np.array(tgt) + dist * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    pose = look(eye, tgt); cam = pyrender.PerspectiveCamera(yfov=math.radians(30), aspectRatio=W / H); sc.add(cam, pose=pose)
    sc.add(pyrender.DirectionalLight(intensity=1.9), pose=look(eye + np.array([40, -60, 120]), tgt))
    sc.add(pyrender.DirectionalLight(intensity=0.7), pose=look(np.array(tgt) + np.array([-80, 100, 40]), tgt))
    col, dep = pyrender.OffscreenRenderer(W, H).render(sc); col = col.copy(); col[dep == 0] = 255
    P = cam.get_projection_matrix(W, H) @ np.linalg.inv(pose)
    fig = plt.figure(figsize=(W / 150, H / 150), dpi=150); ax = fig.add_axes([0, 0, 1, 1]); ax.imshow(col); ax.axis('off')
    for txt, p3, off in labels:
        q = P @ np.r_[p3, 1]; q = q[:3] / q[3]; x, y = (q[0] + 1) / 2 * W, (1 - q[1]) / 2 * H
        ax.annotate(txt, (x, y), (x + off[0], y + off[1]), fontsize=11, color='#2C2C2A',
                    arrowprops=dict(arrowstyle='-', lw=0.7, color='#5F5E5A'), bbox=dict(fc='white', ec='none', alpha=0.85, pad=1.5))
    ax.text(30, 50, title, fontsize=13, color='#444441'); plt.savefig(fname, facecolor='white'); plt.close()
L = lambda n: trimesh.load(f'out/{n}.stl')
base, lid = L('box_01_unterteil'), L('box_02_deckel')
C = {'ref_esp32': '#3C3489', 'ref_cc1101_433mhz': '#185FA5', 'ref_ky038_big_sound': '#0F6E56', 'ref_ky009_rgb_led': '#D4537E', 'ref_lipo_500mAh': '#BA7517', 'ref_mosfet_modul': '#444441', 'ref_heizdraht': '#E24B4A', 'ref_ballonleine': '#2C2C2A'}
refs = [(L(n), c) for n, c in C.items()]
ant = trimesh.creation.cylinder(radius=0.6, height=170, sections=12); ant.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0])); ant.apply_translation((-85, 44.1, 6.4))
render('out/box_geschlossen.png', [(base, '#C8C6BD'), (lid, '#B4B2A9'), (ant, '#2C2C2A'), (L('ref_ballonleine'), '#2C2C2A')],
       [('Brennfenster: Ballonleine läuft um einen Steg', (8, 60, 13), (-420, -110)), ('Mikrofon-Löcher', (94.1, 11.1, 13), (-120, 230)),
        ('LED-Fenster', (87.6, 48.1, 13), (-60, -170)), ('USB-C', (0, 17.6, 6.5), (-250, 130)),
        ('Antenne direkt aus dem CC1101 (Öffnung Ø 7 mm)', (-60, 44.1, 6.4), (-120, 160)), ('Öse für Bremsband (optional)', (96.6, 60.6, 13), (40, -150))],
       az=-58, el=32, dist=380, tgt=(25, 33, 4), title='Sensor-Box v2 mit Brenndraht: 103 × 67 × 13 mm, ca. 62 g')
lid_up = lid.copy(); lid_up.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0], [0, 33.6, 6.5])); lid_up.apply_translation((0, 82, -6))
render('out/box_offen.png', [(base, '#C8C6BD'), (lid_up, '#B4B2A9')] + refs,
       [('ESP32 (ohne Stiftleisten)', (40, 17, 8), (-420, 170)), ('CC1101 433 MHz', (18, 44, 7), (-380, -80)),
        ('LiPo 1S 500 mAh', (55, 48, 6.2), (-60, -260)), ('KY-038 Big Sound', (85, 11, 9), (120, 190)),
        ('KY-009 RGB-LED', (87.6, 48, 6.5), (170, -40)), ('MOSFET (schaltet den Heizdraht)', (25, 59.5, 5.7), (-200, -200)), ('Deckel (Innenseite): Schürze mit 4 Rastnasen', (35, 82 + 66, 2), (-260, -140))],
       az=-62, el=50, dist=380, tgt=(52, 70, 4), title='Innenaufbau: alles flach nebeneinander, Platinen stecken in Rahmen')
render('out/box_brennfenster_nah.png', [(base, '#C8C6BD')] + refs,
       [('Ballonleine (Schlaufe)', (8, 58, 30), (160, -60)), ('Steg: Leine läuft drunter durch', (8, 60.2, 3.5), (-470, 120)),
        ('Heizdraht 3 mm über dem Steg', (10, 57, 8), (-470, -30)), ('Anschlüsse durch die Wand zum MOSFET', (15, 62.5, 8), (120, 150)),
        ('MOSFET', (25, 59.5, 5.7), (140, 60))],
       az=-125, el=38, dist=120, tgt=(14, 58, 8), title='Brennfenster: Strom an → Heizdraht glüht → Leine schmilzt → Box fällt')
print('ok')
