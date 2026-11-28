import math, json, trimesh, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Rectangle
from shapely.geometry import MultiPoint
from trimesh.transformations import rotation_matrix as RM
from lib import I
BED_X, BED_Y, BED_Z, RAND, ABST = 250.0, 210.0, 210.0, 5.0, 8.0
XZ = np.array([[0,0,-1,0],[0,1,0,0],[1,0,0,0],[0,0,0,1]], float)   # lokale x-Achse -> z (nach oben)
def orient(n):
    m = trimesh.load(f'out/{n}.stl')
    m = trimesh.util.concatenate([x for x in m.split(only_watertight=False) if abs(x.volume) > 1.0])   # Splitter ohne Volumen weg
    if n.startswith(('01', '07')): m.apply_transform(RM(math.pi, [1, 0, 0]))           # kopfueber
    if n.startswith(('05', '06', '08')): m.apply_transform(RM(math.radians(-225), [0, 0, 1]))
    if n.startswith(('05', '06', '08')): m.apply_transform(XZ)                          # flach bzw. Scheibe unten
    if n.startswith('08'): m.apply_transform(RM(math.pi/2, [0, 0, 1]))
    m.apply_translation(-m.bounds[0])
    m.update_faces(m.nondegenerate_faces(height=1e-4)); m.remove_unreferenced_vertices(); m.merge_vertices(digits_vertex=5)
    return m
NAME = {'01':'Nase + Stange','02':'Elektronik-Bucht','03':'Schlitten','04':'Heck + Finnen','05':'Keil','06':'Ausloese-Scheibe',
        '07':'Schirmhaube','08':'Ballon-Kupplung','09':'Passungstest'}
idx = json.load(open('out/index.json'))
P = {n[:2]: orient(n) for n in idx['parts']}
P['06s'] = orient('06s_scheibe_spiel015')
NAME['06s'] = 'Ausloese-Scheibe 0,15'
PLATES = {'04er': [('04', 5, 5), ('08', 184, 5), ('05', 216, 5), ('06s', 222, 40), ('03', 200, 120)],
          '06er': [('01', 5, 5), ('02', 71, 5), ('07', 137, 5), ('06s', 210, 10)]}
report, allm = {}, []
for k, lay in PLATES.items():
    placed = []
    for nr, x, y in lay:
        m = P[nr].copy(); m.apply_translation((x, y, 0)); placed.append((nr, m))
    hulls = {nr: MultiPoint(m.vertices[:, :2]).convex_hull for nr, m in placed}
    ok = True; msgs = []
    for nr, m in placed:
        b = m.bounds
        inside = b[0][0] >= RAND - 1e-6 and b[0][1] >= RAND - 1e-6 and b[1][0] <= BED_X - RAND and b[1][1] <= BED_Y - RAND and b[1][2] <= BED_Z
        if not inside: ok = False; msgs.append(f'{nr} ausserhalb {np.round(b,1).tolist()}')
    nrs = list(hulls)
    for i in range(len(nrs)):
        for j in range(i + 1, len(nrs)):
            d = hulls[nrs[i]].distance(hulls[nrs[j]])
            if d < ABST - 1e-6: ok = False; msgs.append(f'{nrs[i]}-{nrs[j]} Abstand {d:.1f}')
    mind = min(hulls[nrs[i]].distance(hulls[nrs[j]]) for i in range(len(nrs)) for j in range(i + 1, len(nrs)))
    plate = trimesh.util.concatenate([m for _, m in placed]); plate.export(f'out/00_platte_{k}_v8.stl')
    hmax = plate.bounds[1][2]
    report[k] = dict(ok=ok, teile=[n for n, _ in placed], min_abstand_mm=round(mind, 1), max_hoehe_mm=round(hmax, 1),
                     belegt_x=round(plate.bounds[1][0], 1), belegt_y=round(plate.bounds[1][1], 1), fehler=msgs)
    print(f'Platte {k}:', report[k])
    fig, ax = plt.subplots(figsize=(10, 8.6), dpi=130)
    ax.add_patch(Rectangle((0, 0), BED_X, BED_Y, fc='#F1EFE8', ec='#444441', lw=1.2))
    ax.add_patch(Rectangle((RAND, RAND), BED_X - 2*RAND, BED_Y - 2*RAND, fc='none', ec='#888780', lw=0.6, ls='--'))
    for nr, m in placed:
        h = hulls[nr]; ax.add_patch(MPoly(np.array(h.exterior.coords), closed=True, fc='#85B7EB', ec='#0C447C', lw=0.8, alpha=0.9))
        c = h.centroid; ax.text(c.x, c.y, f'{nr}\n{NAME[nr]}\nh={m.bounds[1][2]:.0f}', ha='center', va='center', fontsize=8, color='#042C53')
    ax.set_xlim(-5, BED_X + 5); ax.set_ylim(-5, BED_Y + 5); ax.set_aspect('equal')
    ax.set_title(f'Druckplatte {k}-Duese (MK4S 250 x 210 mm, Rand 5 mm, Abstand >= 8 mm, h = Hoehe in mm)', fontsize=10)
    ax.set_xlabel('mm'); plt.savefig(f'out/00_platte_{k}_v8.png', bbox_inches='tight', facecolor='white'); plt.close()
    for nr, m in placed:
        mm = m.copy(); mm.apply_translation(((0 if k == '04er' else 270), 0, 0)); allm.append(mm)

json.dump(report, open('out/druckplatten_pruefung_04_06.json', 'w'), indent=1)
