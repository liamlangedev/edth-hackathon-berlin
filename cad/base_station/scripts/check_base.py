import json, itertools, numpy as np, trimesh
from lib import I, U
Ld = lambda n: trimesh.load(f'out/{n}.stl')
ix = json.load(open('out/index.json'))
M = {n: Ld(n) for n in ix['parts'] + ix['refs']}
skip = {frozenset(p) for p in [('ref_cc1101_e07_sma', 'ref_antenne_433'), ('ref_stativschraube', 'base_03_halter'), ('base_01_gehaeuse', 'ref_cc1101_e07_sma'), ('ref_ttgo_18650_oled', 'ref_pins_dupont')]}
bad = [(a, b, round(I(M[a], M[b]).volume, 2)) for a, b in itertools.combinations(M, 2) if frozenset((a, b)) not in skip and I(M[a], M[b]).volume > 0.3]
print('Kollisionen:', bad or 'keine')
g, l, h = M['base_01_gehaeuse'], M['base_02_frontdeckel'], M['base_03_halter']
mv = lambda m, x=0, y=0, z=0: (lambda c: (c.apply_translation((x, y, z)), c)[1])(m.copy())
print('SMA im Deckwand-Loch (Ueberlappung, Ziel ~0):', round(I(g, M['ref_cc1101_e07_sma']).volume, 2))
print('Deckel sitzt (Ziel 0):', round(I(l, g).volume, 2), '| haelt (0,5 mm vor):', round(I(mv(l, z=0.5), g).volume, 2))
print('Board von vorn einlegen (max):', round(max(I(mv(M['ref_ttgo_18650_oled'], z=dz), g).volume for dz in np.arange(0, 30, 2)), 2))
print('Halter: Stifte in Loechern (Ziel 0):', round(I(h, g).volume, 2), '| Stativschraube im Gewindeloch frei:', round(I(M['ref_stativschraube'], h).volume, 2))
print('Kondensator in der Wiege (Ziel 0):', round(I(M['ref_kondensator_4700uF'], g).volume, 2))
