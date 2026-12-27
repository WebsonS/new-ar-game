"""Post for arena previews (system python3 + PIL): bloom, cool-grey haze lift, vignette, film grain.
python3 arena_post.py in.png out.png"""
import sys
import numpy as np
from PIL import Image, ImageFilter
src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB"); a = np.asarray(im).astype(np.float32) / 255.0
lum = a.mean(axis=2, keepdims=True)
bright = np.clip((a - 0.55) / 0.45, 0, 1) * a
bl = np.zeros_like(a)
for rad, w in ((4, 0.5), (14, 0.45), (40, 0.35)):
    b = Image.fromarray((bright * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rad))
    bl += np.asarray(b).astype(np.float32) / 255.0 * w
a = 1 - (1 - a) * (1 - np.clip(bl, 0, 1))                      # screen-blend bloom
a = a * 0.94 + np.array([0.018, 0.018, 0.022]) * (1 - lum)    # smoky lift in the darks
h, w_ = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w_]
r = np.sqrt(((xx - w_ / 2) / (w_ / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
a *= np.clip(1.15 - 0.45 * r ** 1.6, 0.35, 1)[..., None]
rng = np.random.default_rng(3); a += rng.normal(0, 0.012, a.shape[:2])[..., None]
Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(dst)
print("saved", dst)
