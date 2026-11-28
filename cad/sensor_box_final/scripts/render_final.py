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
import json, math as m_
from lib import U
from trimesh.transformations import rotation_matrix as RMx
Ld = lambda n: trimesh.load(f'out/{n}.stl')
g = json.load(open('out/rig.json')); BAYS = [tuple(b) for b in g['BAYS']]; XB, YM = g['XB'], g['YM']
def mv(m, x=0, y=0, z=0): m = m.copy(); m.apply_translation((x, y, z)); return m
def rot180(m): m = m.copy(); m.apply_transform(RMx(m_.pi, [0, 0, 1])); m.apply_translation((XB, YM, 0)); return m
base, lid, cup, kl, arm = (Ld(n) for n in ('box_01_unterteil', 'box_02_deckel', 'box_04_schirmbecher', 'box_05_becher_klappe', 'box_03_ausloese_arm'))
C = {'ref_esp32': '#3C3489', 'ref_cc1101_e07': '#185FA5', 'ref_ky038_big_sound': '#0F6E56', 'ref_lipo_1s_1200mAh': '#BA7517', 'ref_wandler': '#7a2e8e',
     'ref_servo_sg90': '#2E6FB7', 'ref_ky009_led': '#D4537E', 'ref_antenne_draht': '#B87333'}
refs = [(Ld(n), c) for n, c in C.items()]
render('out/final_box_geschlossen.png', [(base, '#C8C6BD'), (lid, '#B4B2A9'), (cup, '#B4B2A9'), (kl, '#E8742A')],
       [('LED-Fenster seitlich', (0, 21.45, 20.7), (-300, -170)), ('Geschlossene Antennenkappe (SMA-Stutzen innen)', (-5, 43.6, 16), (-330, 160)),
        ('Schnapphaken im Wandfenster', (33, 0, 27), (-120, 200)), ('Schirmbecher-Klappe', (53, 38, 34), (60, -220)), ('Laschenschlitz für das Rig', (94, 55, 34), (150, -150))],
       az=-128, el=24, dist=420, tgt=(45, 33, 14), title='Finale Sensor-Box im Crate-Stil: 107 × 71 × 34 mm, ca. 120 g')
lid_up = lid.copy(); lid_up.apply_transform(RMx(m_.pi, [1, 0, 0], [0, 33.6, 17])); lid_up.apply_translation((0, 84, -34 + 7.7))
cup_up = cup.copy(); cup_up.apply_transform(RMx(m_.pi, [1, 0, 0], [0, 33.6, 17])); cup_up.apply_translation((0, 84, -34 + 7.7))
render('out/final_box_offen.png', [(base, '#C8C6BD'), (lid_up, '#B4B2A9'), (cup_up, '#E8742A'), (arm, '#E8742A')] + refs,
       [('Kontroll-LED an der Seitenwand (Schiene)', (4.5, 21, 26), (-450, -60)), ('Antennendraht ~17 cm in Clips', (50, 61.5, 31.4), (-150, -250)),
        ('Kabeltunnel unter den Servo-Stützen', (90, 62, 3), (170, -120)), ('Schnapphaken', (33, 84 + 1.5, 4), (-300, -140)),
        ('Draht-Clips am Deckel', (44, 84 + 6.2, 2), (140, -200))],
       az=-62, el=50, dist=460, tgt=(52, 70, 8), title='Innen: LED seitlich, Antenne innen als Draht, Servokabel unten durch')
boxes = [U([mv(Ld(n), *b) for n in ('box_01_unterteil', 'box_02_deckel', 'box_04_schirmbecher')]) for b in BAYS]
from lib import U
mod, br = Ld('rig_01_modul_2er'), Ld('rig_02_bruecke_4er')
it2 = [(mod, '#185FA5')] + [(b, '#C8C6BD') for b in boxes]
render('out/final_rig_2er.png', it2, [('2er-Modul mit Haken, ca. 36 g', (51, 0, 40), (-200, -230)), ('2 Klettgurt-Schlitze', (27.6, 69.8, 40), (-330, -60))],
       az=-50, el=-28, dist=520, tgt=(52, 70, 20), title='2 Boxen: ein Modul, ca. 285 g gesamt')
it4 = [(mod, '#185FA5'), (rot180(mod), '#185FA5'), (br, '#E8742A')] + [(b, '#C8C6BD') for b in boxes] + [(rot180(b), '#C8C6BD') for b in boxes]
render('out/final_rig_4er.png', it4, [('2 gleiche Module, eins um 180° gedreht', (60, 0, 40), (-260, -200)), ('Brücke mit Stiften + Gurtschlitzen', (108, 70, 43), (120, -250))],
       az=-50, el=35, dist=700, tgt=(108, 70, 20), title='4 Boxen: 2 Module + Brücke, ca. 580 g gesamt')
print('ok')
