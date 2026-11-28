import json, itertools, math, trimesh
from lib import I
idx = json.load(open('out/index.json')); names = idx['parts'] + idx['refs']
M = {n: trimesh.load(f'out/{n}.stl') for n in names}
bad = [(a, b, round(I(M[a], M[b]).volume, 2)) for a, b in itertools.combinations(names, 2) if I(M[a], M[b]).volume > 0.3]
print('Kollisionen:', bad if bad else 'keine')
# Deckel: Rastnasen muessen beim Aufsetzen ueber die Wand (gewollte Ueberdeckung 0,45 mm), sitzen dann in der Nut
lid = M['box_02_deckel'].copy(); lid.apply_translation((0, 0, 2.0))
print('Rastnasen ueberdecken beim Aufschieben (gewollt, Federweg):', round(I(lid, M['box_01_unterteil']).volume, 1), 'mm3')
# Gewicht und Fallgeschwindigkeit (taumelnde Platte)
pla = sum(M[n].volume for n in idx['parts']) / 1000 * 1.24 * 0.95
comp = {'ESP32-DevKit ohne Stiftleisten': 8, 'CC1101-Modul': 3, 'KY-038': 3, 'KY-009': 1.5, 'LiPo 500 mAh': 10, 'Kabel/Antenne': 3}
m = pla + sum(comp.values())
A = 0.1032 * 0.0672
print(f'Gewicht: Druckteile {pla:.0f} g + Elektronik {sum(comp.values()):.0f} g = {m:.0f} g')
for cd, lab in ((1.2, 'flach (breite Seite voraus)'), (0.8, 'taumelnd (Mittel)')):
    v = math.sqrt(2 * m / 1000 * 9.81 / (1.2 * cd * A)); print(f'  Endgeschwindigkeit {lab}: {v:.0f} m/s')
