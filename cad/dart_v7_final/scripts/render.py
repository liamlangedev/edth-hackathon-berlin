import json, math, trimesh, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from lib import I, box
L = lambda n: trimesh.load(f'out/{n}.stl')
idx = json.load(open('out/index.json'))
COL = {'01':'#BA7517','02':'#B4B2A9','03':'#7F77DD','04':'#888780','05':'#D85A30','06':'#D85A30','07':'#1D9E75',
       '08':'#EF9F27','09':'#85B7EB','10':'#D4537E','ref_servo':'#E24B4A','ref_esp32':'#3C3489','ref_cc1101':'#185FA5',
       'ref_elko':'#3B6D11','ref_fallschirm':'#F5C4B3','ref_auswurf':'#5F5E5A','ref_antenne':'#2C2C2A','ref_ballast':'#444441',
       'asm_klappe':'#1D9E75','11':'#0F6E56','asm_klappenlager':'#0F6E56'}
def col(n):
    for k, c in COL.items():
        if n.startswith(k): return c
    return '#999999'
items = [(n, L(n)) for n in idx['parts'] + idx['refs'] if not n.startswith('12_')]
light = np.array([0.5, -0.6, 0.7]); light /= np.linalg.norm(light)
def draw(ax, m, c, alpha=1.0):
    tr = m.triangles; n = m.face_normals
    s = np.clip(n @ light, 0, 1) * 0.6 + 0.4
    rgb = np.array(matplotlib.colors.to_rgb(c))
    ax.add_collection3d(Poly3DCollection(tr, facecolors=np.clip(rgb[None] * s[:, None], 0, 1), edgecolors='none', alpha=alpha))
def view(fname, entries, zlim, elev=12, azim=-50, xy=95, title=None):
    fig = plt.figure(figsize=(7, 10), dpi=160); ax = fig.add_subplot(111, projection='3d')
    for n, m, c in entries: draw(ax, m, c)
    ax.set_xlim(-xy, xy); ax.set_ylim(-xy, xy); ax.set_zlim(*zlim)
    ax.set_box_aspect((2*xy, 2*xy, zlim[1]-zlim[0])); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
    plt.savefig(fname, bbox_inches='tight', facecolor='white', pad_inches=0.05); plt.close()
# 1) zusammengebaut aussen
ext = [(n, m, col(n)) for n, m in items if not n.startswith(('ref_esp','ref_cc','ref_elko','ref_fall','ref_auswurf','ref_ballast','ref_servo','03','05','06'))]
view('out/ansicht_zusammengebaut.png', ext, (-90, 540))
# 2) Halbschnitt (Teile mit y>0 entfernt -> Blick in den Rumpf)
cutter = box(-200, 200, -200, 0.0, -200, 600)
sec = []
for n, m in items:
    if n.startswith('ref_antenne'): sec.append((n, m, col(n))); continue
    try: c = I(m, cutter)
    except Exception: continue
    if c.volume > 1: sec.append((n, c, col(n)))
view('out/ansicht_schnitt.png', sec, (-90, 400), elev=5, azim=-90, xy=95)
# 3) Explosionszeichnung
off = {'01':-60,'02':-20,'03':-20,'04':25,'05':25,'06':25,'07':25,'asm_klappe':25,'ref_servo':25,'08':25,'10':70,'09':110,
       'ref_fall':150,'ref_auswurf':150,'ref_esp':-20,'ref_cc':-20,'ref_elko':-20,'ref_ballast':-60,'ref_ant':190}
side = {'03':-75,'ref_esp':-75,'ref_cc':-75,'ref_elko':-75,'05':70,'06':70}
exp = []
for n, m in items:
    dz = next((v for k, v in off.items() if n.startswith(k)), 0); dx = next((v for k, v in side.items() if n.startswith(k)), 0)
    mm = m.copy(); mm.apply_translation((dx, 0, dz)); exp.append((n, mm, col(n)))
view('out/ansicht_explosion.png', exp, (-150, 720), elev=10, azim=-60, xy=130)
print('ok')
