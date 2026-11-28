exec(open('render_box.py').read().split("L = lambda n")[0])
from lib import I, box as bx
exec(open('build_box_final.py').read().split('outer = rrect')[0].split('from lib import *')[1])
W, H_ = 1800, 1200
globals()['H'] = 1200
Ld = lambda n: trimesh.load(f'out/{n}.stl')
import json
g = json.load(open('out/rig.json'))
cl = bx(SHAFT[0] - 22, SHAFT[0] + 14, SHAFT[1] - 8, SHAFT[1] + 22, 0, 22)
rig = I(Ld('rig_01_modul_2er'), bx(SHAFT[0] - 22, SHAFT[0] + 14, SHAFT[1] - 8, SHAFT[1] + 22, 0, ZT + 0.5)); lid = I(Ld('box_02_deckel'), bx(SHAFT[0] - 22, SHAFT[0] + 14, SHAFT[1] - 8, SHAFT[1] + 22, 0, ZT - 0.01))
render('out/final_splint_nah.png', [(I(Ld('box_01_unterteil'), cl), '#C8C6BD'), (Ld('ref_servo_sg90'), '#2E6FB7'), (Ld('box_03_ausloese_arm'), '#E8742A'),
        (lid, '#8F8D86'), (rig, '#185FA5')],
       [('Bogen-Splint jetzt 3 × 3 mm', (SHAFT[0] + 12 * 0.0, SHAFT[1] + 12, 29.7), (-470, -80)), ('Lasche vom Rig', (SHAFT[0] + 4.1, SHAFT[1] + 11.3, 32), (120, -170)),
        ('Deckel-Ösen', (SHAFT[0] + 6.9, SHAFT[1] + 9.8, 28), (140, 120))],
       az=-120, el=32, dist=95, tgt=(SHAFT[0] + 2, SHAFT[1] + 8, 29), title='Auslöser verstärkt: Splint 3 × 3 mm statt 2 × 2 mm')
print('ok')
