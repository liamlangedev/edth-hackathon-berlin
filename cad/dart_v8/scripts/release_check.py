import math, trimesh, numpy as np
from lib import I, RM, TM
disc = trimesh.load('out/06_ausloese_scheibe.stl')
hood = trimesh.load('out/07_schirmhaube.stl')
ball = trimesh.load('out/08_ballon_kupplung.stl')
tail = trimesh.load('out/04_heck_finnen_kern.stl')
u = [math.cos(math.radians(225)), math.sin(math.radians(225)), 0]
def at(theta):  # Drehrichtung: Zapfen wandert Richtung lokales +y
    d = disc.copy(); d.apply_transform(RM(-math.radians(theta), u, [0, 0, 262])); return d
def hit(a, b):
    return I(a, b).volume
def lift(m, dz):
    m = m.copy(); m.apply_translation((0, 0, dz)); return m
def free(theta, part):
    """kann das Teil bei Winkel theta 40 mm nach oben weg, ohne den Zapfen zu treffen?"""
    d = at(theta)
    return max(hit(d, lift(part, dz)) for dz in np.arange(0, 40.1, 1.0))
# Richtung pruefen: welches Vorzeichen bewegt den Zapfen entlang des Schlitzes?
for sgn in (1, -1):
    ok = all(hit(at(sgn*t), hood) < 0.05 and (t > 60 or hit(at(sgn*t), ball) < 0.05) for t in range(0, 121, 10))
    if ok: break
print('Drehsinn', sgn, 'Zapfen laeuft frei durch beide Schlitze 0..120 Grad:', ok)
print('Scheibe trifft Heck bei 0..120 Grad (max mm3):', round(max(hit(at(sgn*t), tail) for t in range(0,121,15)),2))
for t in (0, 30, 60):
    print(f'{t:4d} Grad  Ballon frei: {free(sgn*t, ball) < 0.05}   Haube frei: {free(sgn*t, hood) < 0.05}')
for t in (90, 120):
    print(f'{t:4d} Grad  Haube frei: {free(sgn*t, hood) < 0.05}')
