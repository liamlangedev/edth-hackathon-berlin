import trimesh, numpy as np, sys
for f in ('platte_2_boxen', 'platte_modul_arme', 'platte_bruecke'):
    m = trimesh.load(f'out/{f}.stl')
    n = m.face_normals; c = m.triangles_center; a = m.area_faces
    down = (n[:, 2] < -0.72) & (c[:, 2] > 0.4)            # steiler als 44 Grad ueberhaengend, nicht auf dem Bett
    flat = down & (n[:, 2] < -0.99)                        # waagrechte Unterseiten (Bruecken oder freie Ueberhaenge)
    print(f'{f}: Ueberhang >45 Grad gesamt {a[down].sum():.0f} mm2, davon waagrecht {a[flat].sum():.0f} mm2')
    if flat.any():
        sub = m.submesh([np.where(flat)[0]], append=True)
        for p in sorted(sub.split(only_watertight=False), key=lambda q: -q.area)[:8]:
            b = p.bounds; print(f'   {p.area:6.1f} mm2  x {b[0][0]:.0f}-{b[1][0]:.0f}  y {b[0][1]:.0f}-{b[1][1]:.0f}  z {b[0][2]:.1f}  Spannweite {min(b[1][:2]-b[0][:2]):.1f} mm')
