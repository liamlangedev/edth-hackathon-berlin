exec(open('render_box.py').read().split("L = lambda n")[0])
import json, math as m_
from lib import U, I, box as bx
from trimesh.transformations import rotation_matrix as RMx
W_, H_ = 1800, 1200
L = 103.2
Ld = lambda n: trimesh.load(f'out/{n}.stl')
g = json.load(open('out/rig.json')); BAYS = [tuple(b) for b in g['BAYS']]; XB, YT, S = g['XB'], g['YT'], g['S']
def tr(m, bay):
    ox, oy, r = bay; m = m.copy()
    if r: m.apply_transform(RMx(m_.pi, [0, 0, 1])); m.apply_translation((ox, oy, 0))
    return m
def rot180(m): m = m.copy(); m.apply_transform(RMx(m_.pi, [0, 0, 1])); m.apply_translation((XB, YT, 0)); return m
def rarm(d): m = Ld('rig_02_doppelarm'); m.apply_transform(RMx(m_.radians(d), [0, 0, 1], [S[0], S[1], 0])); return m
mod, sv = Ld('rig_01_modul_2er'), Ld('ref_servo_rig')
shell = U([Ld(n) for n in ('box_01_unterteil', 'box_02_deckel', 'box_04_schirmbecher')]); kl = Ld('box_05_becher_klappe'); tl = Ld('box_03_t_lasche')
boxes = [(tr(shell, b), '#C8C6BD') for b in BAYS] + [(tr(kl, b), '#E8742A') for b in BAYS] + [(tr(tl, b), '#D85A30') for b in BAYS]
render('out/drohne_rig_2er.png', [(mod, '#185FA5'), (sv, '#2E6FB7'), (rarm(0), '#E8742A')] + boxes,
       [('1 SG90 im Rig, zwischen den Boxen', (S[0] + 5, S[1], 20), (-470, 200)), ('2 Haken vorne je Box (45°-Rampe)', (21, -4, 30), (-420, -120)),
        ('T-Lasche statt Servo in der Box', (46, 60, 40), (150, -230))],
       az=-55, el=-22, dist=560, tgt=(52, 85, 20), title='Rig-Modul: 1 Servo wirft 2 Boxen nacheinander ab (60° / 120°)')
cl = bx(S[0] - 40, S[0] + 40, S[1] - 40, S[1] + 40, 0, 41.9)
for d, t in ((0, 'Servo 0°: beide Boxen hängen'), (60, 'Servo 60°: Box 2 frei, Box 1 hängt'), (120, 'Servo 120°: beide frei')):
    render(f'out/drohne_ablauf_{d:03d}.png', [(I(mod, cl), '#185FA5'), (sv, '#2E6FB7'), (rarm(d), '#E8742A')] + [(tr(tl, b), '#D85A30') for b in BAYS],
           [('Lasche Box 1', (46, 60, 38), (-380, 120)), ('Lasche Box 2', (L - 46, YT - 60, 38), (120, -140))],
           az=-70, el=55, dist=200, tgt=(S[0], S[1], 34), title=t)
it4 = [(mod, '#185FA5'), (rot180(mod), '#185FA5'), (Ld('rig_03_bruecke_4er'), '#8a5a2b'), (sv, '#2E6FB7'), (rot180(sv), '#2E6FB7')] + boxes + [(rot180(m), c) for m, c in boxes]
render('out/drohne_rig_4er.png', it4, [('2 Module + Brücke, 2 Servos', (XB / 2, YT / 2, 45), (120, -230))], az=-50, el=35, dist=760, tgt=(XB / 2, YT / 2, 20),
       title='4 Boxen: 2 gleiche Module (eins gedreht) + Brücke')
b0 = Ld('box_01_unterteil'); lu = Ld('box_02_deckel'); lu.apply_transform(RMx(m_.pi, [1, 0, 0], [0, 33.6, 17])); lu.apply_translation((0, 84, -34 + 7.7))
C = {'ref_esp32': '#3C3489', 'ref_cc1101_e07': '#185FA5', 'ref_ky038_big_sound': '#0F6E56', 'ref_lipo_1s_1200mAh': '#BA7517', 'ref_wandler': '#7a2e8e', 'ref_ky009_led': '#D4537E', 'ref_antenne_draht': '#B87333'}
render('out/drohne_box_offen.png', [(b0, '#C8C6BD'), (lu, '#B4B2A9'), (tl, '#D85A30')] + [(Ld(n), c) for n, c in C.items()],
       [('Kein Servo mehr: Platz frei', (90, 50, 3), (170, -120)), ('Antennendraht jetzt vorne', (50, 6.2, 31.6), (-200, 200)), ('T-Lasche', (46, 60, 38), (-200, -200)),
        ('2 Einhängeleisten vorne', (21, -1.5, 31), (-430, 120))],
       az=-62, el=50, dist=460, tgt=(52, 70, 8), title='Box für die Drohne: Akku 1S 1200 mAh, Wandler, LED, Funk, Mikrofon')
print('ok')
