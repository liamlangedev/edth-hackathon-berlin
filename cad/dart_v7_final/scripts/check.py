import json, math, itertools, trimesh, numpy as np
from lib import I, RM
L = lambda n: trimesh.load(f'out/{n}.stl')
idx = json.load(open('out/index.json')); names = idx['parts'] + idx['refs']
M = {n: L(n) for n in names}
M['asm_klappe_X'] = M['07_steuerklappe']
M['asm_klappenlager_X'] = M['11_klappenlager']
for ang in (-25, 25):
    for ax, base in (('X', M['07_steuerklappe']), ('Y', M['asm_klappe_Y'])):
        m = base.copy()
        # Drehachse der Klappe: X-Klappe um x-Achse durch (y=-6.1,z=291); Y-Klappe um y-Achse durch (x=6.1,z=291)
        if ax == 'X': T = RM(math.radians(ang), [1, 0, 0], [0, -6.1, 291])
        else: T = RM(math.radians(ang), [0, 1, 0], [6.1, 0, 291])
        m.apply_transform(T); M[f'klappe_{ax}_{ang:+d}'] = m
skip = {('08_ausloese_scheibe','ref_servo_R'), ('asm_klappe_X','ref_servo_X'), ('asm_klappe_Y','ref_servo_Y'),
        ('ref_antenne_17cm','09_schirmhaube'), ('ref_antenne_17cm','04_heck_finnen_kern'),
        ('ref_auswurffeder','ref_fallschirm_paket'), ('ref_auswurffeder','05_sicherungskeil_klappenservo'), ('ref_antenne_17cm','ref_auswurffeder'),
        ('ref_antenne_17cm','ref_fallschirm_paket')}
keys = [k for k in M if k not in ('07_steuerklappe', '11_klappenlager', '12_passungstest_verzahnung')]
bad = []
for a, b in itertools.combinations(keys, 2):
    if (a, b) in skip or (b, a) in skip: continue
    if a.startswith('klappe_') and b.startswith(('klappe_','asm_klappe')): continue
    if {a[-1:], b} and (a.startswith('ref_servo_') and b.startswith('klappe_'+a[-1])): continue
    if b.startswith('klappe_') and a.startswith(('asm_klappe',)): continue
    ma, mb = M[a], M[b]
    (a0, a1), (b0, b1) = ma.bounds, mb.bounds
    if np.any(a1 < b0) or np.any(b1 < a0): continue
    try: v = I(ma, mb).volume
    except Exception as e: v = float('nan')
    if not (v < 0.5): bad.append((a, b, round(v, 2)))
for x in bad: print('KOLLISION', x)
print('geprueft:', len(keys), 'Teile/Stellungen, Kollisionen:', len(bad))

# ---- Einbauweg der Servos: von innen in Wellenrichtung nach aussen schieben
def shifted(n, phi, d):
    m = M[f'ref_servo_{n}'].copy(); a = math.radians(phi)
    m.apply_translation((d*math.cos(a), d*math.sin(a), 0)); return m
tail = M['04_heck_finnen_kern']
print('Einbau (Reihenfolge Y, X, R):')
for n, phi, others in (('Y', 90, []), ('X', 0, ['ref_servo_Y']), ('R', 225, ['ref_servo_Y', 'ref_servo_X'])):
    worst = 0.0
    for d in np.arange(-5.0, 0.01, 0.5):
        s = shifted(n, phi, d)
        for o in [tail] + [M[k] for k in others]:
            worst = max(worst, I(s, o).volume)
    print(f'  Servo {n}: Weg 5 mm nach aussen, max. Ueberschneidung {worst:.2f} mm3')
# ---- Klappe dreht im eingeschnappten Lager
lagX = M['11_klappenlager']
w = max(I(lagX, M[f'klappe_X_{a:+d}']).volume for a in (-25, 25))
print(f'Klappe X +-25 Grad gegen Klappenlager: {w:.2f} mm3')
for a in (-40, 40):
    m = M['07_steuerklappe'].copy(); m.apply_transform(RM(math.radians(a), [1, 0, 0], [0, -6.1, 291]))
    print(f'Klappe X {a:+d} Grad: gegen Heck {I(m, tail).volume:.2f}, gegen Lager {I(m, lagX).volume:.2f} mm3')
