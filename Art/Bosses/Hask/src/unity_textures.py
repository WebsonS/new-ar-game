"""Textures/<Set>_*.png -> T_<Set>_*.png for Unity URP Lit (metallic in RGB, smoothness in alpha; AO on its own)."""
import os
from PIL import Image, ImageChops

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Textures')
DST = os.path.join(SRC, *['..'] * 4, 'Assets/_Project/Art/Hask')
for s, sub in (('Hask', ''), ('Lychgate', 'Lychgate')):
    os.makedirs(os.path.join(DST, sub), exist_ok=True)
    out = lambda im, m: im.save(os.path.join(DST, sub, f'T_{s}_{m}.png'))
    for m in ('BaseColor', 'Normal', 'Emission'):
        out(Image.open(f'{SRC}/{s}_{m}.png').convert('RGB'), m)
    ao, rough, metal = Image.open(f'{SRC}/{s}_ORM.png').convert('RGB').split()
    out(ao, 'AO')
    out(Image.merge('RGBA', (metal, metal, metal, ImageChops.invert(rough))), 'MetallicSmoothness')
