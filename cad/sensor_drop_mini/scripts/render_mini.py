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
from lib import *
from lib import box as bx
exec(open('build_mini.py').read().split('# ---------------- Box-Unterteil')[0].split('from lib import *')[1])
Ld = lambda n: trimesh.load(f'out/{n}.stl')
W, H = 1800, 1200
rig, sv = Ld('mini_04_rig'), Ld('ref_servo_sg90_rig')
arm0, arm60, arm120 = Ld('mini_05_ausloese_arm_2fach'), Ld('asm_arm_60'), Ld('asm_arm_120')
bp = [('mini_01_box_unterteil', '#C8C6BD'), ('mini_02_box_deckel', '#B4B2A9'), ('mini_03_t_lasche', '#E8742A'), ('ref_antenne_sma', '#2C2C2A')]
def boxes(dzA=0, dzB=0):
    out = []
    for bay, dz in ((BAYS[0], dzA), (BAYS[1], dzB)):
        for n, c in bp: out.append((mv(to_rig(Ld(n), bay), z=dz), c))
    return out
render('out/mini_system.png', [(rig, '#185FA5'), (sv, '#2E6FB7'), (arm0, '#E8742A')] + boxes(),
       [('1 SG90 im Rig wirft beide Boxen ab', (0, 0, -20), (-470, 200)), ('Mini-Box 73 × 49 × 17 mm, ca. 48 g', (30, 40, -20), (120, 170)),
        ('Rig 79 × 122 mm, ca. 33 g inkl. Servo', (0, -55, 3), (-200, -230))],
       az=-55, el=-25, dist=430, tgt=(0, 0, -12), title='Mini-System für kleine Drohnen: 2 Boxen, zusammen ca. 135 g')
cl = bx(-25, 25, -25, 25, -40, -1.2)
tabs = [(to_rig(Ld('mini_03_t_lasche'), b), '#D85A30') for b in BAYS]
for d, a, ttl, dA, dB in ((0, arm0, '0°: beide Boxen hängen', 0, 0), (60, arm60, '60°: Box A fällt, Box B hängt noch', -12, 0), (120, arm120, '120°: auch Box B fällt', -12, -12)):
    tt = [(mv(tabs[0][0], z=dA), '#D85A30'), (mv(tabs[1][0], z=dB), '#D85A30')]
    render(f'out/mini_ablauf_{d:03d}.png', [(I(rig, cl), '#185FA5'), (sv, '#2E6FB7'), (a, '#E8742A')] + tt,
           [('Lasche Box A', (0, 17, -4), (120, -120)), ('Lasche Box B', (0, -17, -4), (-330, 100))],
           az=-70, el=55, dist=140, tgt=(0, 0, -6), title=f'Servo {ttl}')
b, l = Ld('mini_01_box_unterteil'), Ld('mini_02_box_deckel')
lu = l.copy(); lu.apply_transform(trimesh.transformations.rotation_matrix(m_.pi, [1, 0, 0], [0, 24.6, 8.45])); lu.apply_translation((0, 56, -8.45 + 4.2))
C = {'ref_esp32': '#3C3489', 'ref_lipo_300mAh': '#BA7517', 'ref_cc1101_e07': '#185FA5', 'ref_ky038': '#0F6E56', 'ref_antenne_sma': '#2C2C2A'}
render('out/mini_box_offen.png', [(b, '#C8C6BD'), (lu, '#B4B2A9'), (Ld('mini_03_t_lasche'), '#E8742A')] + [(Ld(n), c) for n, c in C.items()],
       [('ESP32 (Stiftleisten ab, Kabel angelötet)', (30, 32, 8), (-430, 150)), ('LiPo 300 mAh auf dem ESP32', (36, 30, 14), (-60, -250)),
        ('CC1101, Antenne klemmt an der Wand', (18, 9.6, 7), (-430, -40)), ('KY-038', (60, 9.6, 6), (140, 170)), ('T-Lasche (steckt von innen durch den Deckel)', (36.6, 8.1, 20), (140, -170))],
       az=-62, el=50, dist=260, tgt=(36, 45, 4), title='Mini-Box offen: kein Servo mehr in der Box')
print('ok')
