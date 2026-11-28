exec(open('render_box.py').read().split("L = lambda n")[0])
import math as m_
from lib import U, box as bx
from trimesh.transformations import rotation_matrix as RMx
R_UP = RMx(m_.pi / 2, [1, 0, 0])
def Ld(n):
    m = trimesh.load(f'out/{n}.stl'); m.apply_transform(R_UP); return m
P = lambda x, y, z: (x, -z, y)
_render = render
def render(path, items, labels, **kw):
    kw['tgt'] = P(*kw['tgt']); _render(path, items, [(t, P(*p), o) for (t, p, o) in labels], **kw)
g, l, h = Ld('base_01_gehaeuse'), Ld('base_02_frontdeckel'), Ld('base_03_halter')
pole = trimesh.creation.cylinder(radius=12.5, height=300, sections=48); pole.apply_transform(RMx(-m_.pi / 2, [1, 0, 0])); pole.apply_translation((35, 62, -4 - 12.5 - 3.5)); pole.apply_transform(R_UP)
C = {'ref_ttgo_18650_oled': '#3C3489', 'ref_pins_dupont': '#d0d0d0', 'ref_cc1101_e07_sma': '#185FA5', 'ref_kondensator_4700uF': '#1d1d1d', 'ref_antenne_433': '#2C2C2A'}
render('out/base_geschlossen.png', [(g, '#5b6638'), (l, '#66713f'), (h, '#2c3036'), (Ld('ref_antenne_433'), '#2C2C2A'), (Ld('ref_ttgo_18650_oled'), '#3C3489'), (pole, '#9a9a9a')],
       [('433-MHz-Antenne oben (SMA)', (41, 200, 14), (120, -100)), ('OLED-Fenster', (16.5, 66, 30), (-420, -80)), ('USB unten, Schalter seitlich', (0, 18, 24), (-380, 150)),
        ('Halter an Stange Ø 15–40 mm (Klett)', (35, 62, -25), (180, 120))],
       az=-125, el=12, dist=620, tgt=(35, 110, 0), title='Base Station: Gehäuse 73 × 127 × 46 mm, am Mast oder Stativ')
lid_off = l.copy(); lid_off.apply_translation((95, 0, 0))
render('out/base_offen.png', [(g, '#5b6638'), (lid_off, '#66713f')] + [(Ld(n), c) for n, c in C.items()],
       [('TTGO ESP32 + 18650 + OLED', (17, 60, 19), (-430, 0)), ('CC1101, SMA klemmt an der 3-mm-Deckwand', (41, 105, 14), (150, -160)),
        ('Kondensator 4700 µF in Wiege', (41, 52, 14), (160, 60)), ('Schnapphaken', (2, 92, 26), (-380, -160))],
       az=-115, el=30, dist=560, tgt=(80, 62, 20), title='Innen: Board liegt mit dem Akku auf der Rückwand')
render('out/base_halter.png', [(g, '#5b6638'), (h, '#2c3036'), (Ld('ref_stativschraube'), '#888')],
       [('V-Nut für Stangen', (35, 62, -14), (150, -150)), ('2 Klettband-Schlitze je Seite', (57, 28, -4), (150, 100)), ('1/4"-Stativmutter (seitlich einschieben)', (35, 10, -10), (-450, 140))],
       az=60, el=15, dist=420, tgt=(35, 55, -5), title='Rückseite: Halter mit V-Nut und Stativgewinde')
print('ok')
