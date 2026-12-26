"""Textures -> Unity URP Lit set (metallic in RGB, smoothness in alpha) and the timing table of the clips."""
import json, os
from PIL import Image, ImageChops
from anim import LENGTH, LOOPS, STRIDE, STANCE, WALK_T

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Textures')
DST = os.path.join(SRC, *['..'] * 4, 'Assets/_Project/Art/Shardmaw')
os.makedirs(DST, exist_ok=True)
for m, mode in (('BaseColor', 'RGB'), ('Normal', 'RGB'), ('Emission', 'RGB'), ('EmissionMask', 'L'), ('AO', 'L')):
    Image.open(f'{SRC}/Shardmaw_{m}.png').convert(mode).save(f'{DST}/Shardmaw_{m}.png')
r = Image.open(f'{SRC}/Shardmaw_Roughness.png').convert('L')
z = Image.new('L', r.size, 0)
Image.merge('RGBA', (z, z, z, ImageChops.invert(r))).save(f'{DST}/Shardmaw_MetallicSmoothness.png')
H = dict(SwipeR=([[.9, 1.1]], 'arc'), SwipeL=([[.9, 1.1]], 'arc'), Combo3=([[.75, .9], [1.3, 1.45], [2.3, 2.5]], 'arc'), Slam=([[1.6, 1.8]], 'box'), Lunge=([[.8, 1.1]], 'line'), ShardBurst=([[1.2, 1.5]], 'radial'))
c = {n: {'length': l, **({'hits': H[n][0], 'zone': H[n][1]} if n in H else {}), **({'loop': True} if n in LOOPS else {})} for n, l in LENGTH.items()}
c['Stalk']['groundSpeed'] = round(STRIDE / (STANCE * WALK_T), 3)
with open(f'{DST}/README_timings.json', 'w') as f:
    json.dump({'fps': 30, 'rig': 'Generic', 'facing': '+Z', 'clips': c}, f, indent=1)
