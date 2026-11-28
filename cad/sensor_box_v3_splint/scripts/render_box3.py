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
import math as m_
base, lid, arm = L('box3_01_unterteil'), L('box3_02_deckel'), L('box3_03_ausloese_arm')
C = {'ref_esp32': '#3C3489', 'ref_dupont_esp32': '#888780', 'ref_cc1101_e07': '#185FA5', 'ref_ky038_big_sound': '#0F6E56',
     'ref_lipo_500mAh': '#BA7517', 'ref_servo_sg90': '#2E6FB7', 'ref_antenne_sma': '#2C2C2A'}
refs = [(L(n), c) for n, c in C.items()]
SH = (90.1, 44.0); lp = lambda r, a=70: (SH[0] + r * m_.cos(m_.radians(a)), SH[1] + r * m_.sin(m_.radians(a)))
line = L('ref_ballonleine')
kl = L('box3_05_schirmfach_klappe')
render('out/box3_geschlossen.png', [(base, '#C8C6BD'), (lid, '#B4B2A9'), (kl, '#E8742A'), (L('ref_antenne_sma'), '#2C2C2A'), (line, '#E24B4A')],
       [('Ballonleine: Schlaufe durch 2 Löcher, unten vom Splint gehalten', (*lp(15), 50), (40, -120)),
        ('Schirmfach-Klappe (Reißleine zieht sie ab)', (53, 38, 34), (-220, -200)), ('Mikrofon-Löcher', (94.1, 11.1, 34), (60, 170)),
        ('USB-C', (0, 17.6, 6), (-200, 120)), ('SMA-Antenne: Mutter klemmt Modul an die 2,2-mm-Wand', (-5, 43.6, 6.3), (-260, 170))],
       az=-58, el=30, dist=420, tgt=(30, 33, 12), title='Sensor-Box v3 mit Splintauslöser und Schirmfach: 103 × 67 × 34 mm, ca. 102 g')
lid_up = lid.copy(); lid_up.apply_transform(trimesh.transformations.rotation_matrix(m_.pi, [1, 0, 0], [0, 33.6, 34 / 2])); lid_up.apply_translation((0, 84, -34 + 6.8))
render('out/box3_offen.png', [(base, '#C8C6BD'), (lid_up, '#B4B2A9'), (arm, '#E8742A')] + refs,
       [('ESP32 mit DuPont-Steckern', (30, 17, 22), (-430, 120)), ('CC1101 E07 (Stifte nach oben)', (18, 43, 9), (-430, -60)),
        ('LiPo (später, jetzt USB-C)', (55, 48, 6.2), (-80, -270)), ('KY-038 Big Sound', (85, 11, 9), (130, 190)),
        ('SG90 aufrecht, wo früher die LED war', (90, 50, 20), (150, -80)), ('Auslöse-Arm mit Bogen-Splint', (95, 52, 30.5), (150, -10)),
        ('Kabelhaken an der Rückwand', (45, 63, 23), (-120, -230)), ('Deckel innen: Splint-Ösen', (85, 84 + 15, 6), (120, -140))],
       az=-62, el=52, dist=420, tgt=(52, 72, 8), title='Innenaufbau v3: Servo statt LED, Kabelbinder-Ösen und Haken für die Kabel')
op = L('asm_arm_offen'); lid_cut = lid.copy()
render('out/box3_splint_geschlossen.png', [(base, '#C8C6BD'), (L('ref_servo_sg90'), '#2E6FB7'), (arm, '#E8742A'), (line, '#E24B4A')],
       [('Bogen-Splint läuft durch die Leinenschlaufe', (*lp(12), 29.6), (-460, -100)), ('Leine (zum Ballon)', (*lp(15), 45), (90, -90)),
        ('Servo-Welle', (90.1, 44, 31), (-380, 80))],
       az=-130, el=35, dist=110, tgt=(92, 50, 26), title='Geschlossen: Leinenzug drückt quer auf den Splint, nicht auf den Servo')
render('out/box3_splint_offen.png', [(base, '#C8C6BD'), (L('ref_servo_sg90'), '#2E6FB7'), (op, '#E8742A'), (line, '#E24B4A')],
       [('Servo dreht 60°: Splint ist aus der Schlaufe raus', (*lp(12, 130), 29.6), (-460, -80)), ('Schlaufe frei, Box fällt', (*lp(15), 45), (90, -90))],
       az=-130, el=35, dist=110, tgt=(92, 50, 26), title='Ausgelöst: Schlaufe rutscht nach oben aus dem Deckel')
kl_up = kl.copy(); kl_up.apply_transform(trimesh.transformations.rotation_matrix(m_.radians(-35), [0, 1, 0], [33, 0, 34])); kl_up.apply_translation((-6, 0, 14))
render('out/box3_schirmfach.png', [(base, '#C8C6BD'), (lid, '#B4B2A9'), (kl_up, '#E8742A'), (L('ref_antenne_sma'), '#2C2C2A')],
       [('Schirmfach ca. 40 × 32 × 8 mm (für 30–40-cm-Nylonschirm)', (60, 45, 27), (60, -230)),
        ('Schirmleinen hier festknoten (2 Löcher)', (53.25, 38, 25.2), (-460, -60)),
        ('Klappe: 2 Rastnasen, 2 Löcher für Reißleine', (40, 38, 50), (-430, -120)), ('Rastrille', (53, 21.2, 33.3), (-160, 190))],
       az=-70, el=48, dist=300, tgt=(50, 35, 22), title='Schirmfach offen: Schirm rein, Klappe drauf, Reißleine an die Ballonleine')
print('ok')
