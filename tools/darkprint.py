# Night versions of the halftone prints: split each pixel into paper + two inks, re-ink on dark paper.
# python -P tools/darkprint.py  (run in powder-planner/, writes img/*-d.jpg)
import glob
import numpy as np
from PIL import Image, ImageFilter

def unmix(a, P, B, K):
    # least squares: pixel = P + x*(B-P) + y*(K-P), x,y clipped to 0..1
    M = np.stack([B - P, K - P], 1)  # 3x2
    xy = (a - P) @ np.linalg.pinv(M).T
    return np.clip(xy[..., 0], 0, 1), np.clip(xy[..., 1], 0, 1)

def ink(Pn, xb, yk, Bn, Kn):
    out = Pn + xb[..., None] * (Bn - Pn) + yk[..., None] * (Kn - Pn)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

C = lambda *v: np.array(v, float)

for f in glob.glob('img/p-*.jpg'):
    if f.endswith('-d.jpg'): continue
    a = np.asarray(Image.open(f).convert('RGB'), float)
    xb, yk = unmix(a, C(240, 232, 214), C(40, 90, 185), C(18, 20, 28))
    sky = np.asarray(Image.fromarray((xb * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), float) / 255
    sky = np.clip((sky - .3) / .12, 0, 1)[..., None]
    paper = (1 - sky) * C(196, 186, 166) + sky * C(11, 15, 26)  # snow stays cream, sky goes night
    ink(paper, xb ** 1.3, yk, C(38, 68, 128), C(20, 18, 16)).save(f[:-4] + '-d.jpg', quality=82, optimize=True)

a = np.asarray(Image.open('img/map.jpg').convert('RGB'), float)
xb, yk = unmix(a, C(244, 237, 221), C(45, 95, 175), C(8, 24, 52))
ink(C(28, 24, 20), xb ** 1.8 * .8, yk ** 1.4, C(70, 105, 165), C(170, 200, 245)).save('img/map-d.jpg', quality=82, optimize=True)
print('ok')
