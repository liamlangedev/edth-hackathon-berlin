exec(open('render_box3.py').read().split("L = lambda n")[0])
import json, math as m_
from trimesh.transformations import rotation_matrix as RM
Ld = lambda n: trimesh.load(f'out/{n}.stl')
BAYS = [tuple(b) for b in json.load(open('out/rig.json'))['BAYS']]
def to_rig(m, bay):
    ox, oy, rot = bay; m = m.copy()
    if rot: m.apply_transform(RM(m_.radians(rot), [0, 0, 1]))
    m.apply_translation((ox, oy, 0)); return m
rig = Ld('rig_01_abwurf_4x')
parts = [('box3_01_unterteil', '#C8C6BD'), ('box3_02b_deckel_drohne', '#B4B2A9'), ('box3_05_schirmfach_klappe', '#E8742A'), ('ref_antenne_sma', '#2C2C2A')]
items = [(rig, '#185FA5')]
for i, b in enumerate(BAYS):
    for n, c in parts:
        mm = to_rig(Ld(n), b)
        if i == 3: mm.apply_translation((0, 0, -70))
        items.append((mm, c))
render('out/rig_4x_unten.png', items,
       [('Rig: 217 × 146 mm, ca. 55 g PLA', (0, 60, 40), (-120, -260)), ('Box 4 ausgeklinkt (fällt)', (55, 36, -40), (160, 120)),
        ('Antennen zeigen nach außen', (-160, -36, 6), (-120, 150)), ('Klettgurt-Schlitze für die Drohne', (0, -24, 40), (-460, -170))],
       az=-50, el=-28, dist=650, tgt=(0, 0, 10), title='Abwurf-Rig für 4 Boxen (von unten): jede Box klinkt sich per Funk selbst aus')
items2 = [(rig, '#185FA5')] + [(to_rig(Ld(n), b), c) for b in BAYS for n, c in parts]
render('out/rig_4x_oben.png', items2,
       [('Nabe mit 4 Gurtschlitzen (25-mm-Klett)', (0, 0, 40), (120, -220)), ('Kabelbinder-Löcher für Landegestell', (-91, 69, 40), (-200, -150)),
        ('Öse für die Reißleine vom Schirmfach', (-54.2, -36.2, 40), (-380, 120))],
       az=-60, el=40, dist=600, tgt=(0, 0, 20), title='Draufsicht: Rig wird unter die Drohne geschnallt, keine Elektrik am Rig')
sv = to_rig(Ld('ref_servo_sg90'), BAYS[0]); a = to_rig(Ld('box3_03_ausloese_arm'), BAYS[0]); base = to_rig(Ld('box3_01_unterteil'), BAYS[0])
sx, sy = BAYS[0][0] + 90.1, BAYS[0][1] + 44.0
from lib import I, box as bx
rig_c = I(rig, bx(sx - 6, sx + 16, sy - 2, sy + 25, 0, 60))
render('out/rig_lasche_nah.png', [(rig_c, '#185FA5'), (base, '#C8C6BD'), (sv, '#2E6FB7'), (a, '#E8742A')],
       [('Lasche vom Rig greift durch den Deckelschlitz', (sx + 4, sy + 11.3, 33), (-470, -140)), ('Bogen-Splint durch das Auge der Lasche', (sx + 4.1, sy + 11.3, 29.9), (-470, 60)),
        ('Servo dreht 60° → Splint raus → Box fällt', (sx, sy, 31), (80, 160))],
       az=-150, el=22, dist=95, tgt=(sx + 2, sy + 8, 30), title='Aufhängung: dieselbe Mechanik wie beim Ballon, nur mit starrer Lasche')
print('ok')
