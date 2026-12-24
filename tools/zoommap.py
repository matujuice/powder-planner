# The sharper map print, loaded once somebody zooms in: AWS Terrain Tiles + Natural Earth lakes, halftoned like img/map.jpg with the same dot size but 3x the pixels.
# python -P tools/zoommap.py <tile cache folder> <lakes.geojson> [more.geojson]   (run in powder-planner/, writes img/map3.webp and img/map3-d.webp)
import json, math, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
Image.MAX_IMAGE_PIXELS = None
T, LAKES = sys.argv[1], sys.argv[2:]
Z, W, x0, x1, y0, y1 = 9, 3600, 5.3, 16.3, 48.2, 43.6  # same frame as map() in index.html
H = 717 * 3
tx = lambda lon: (lon + 180) / 360 * 2**Z
ty = lambda lat: (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * 2**Z
X0, X1, Y0, Y1 = int(tx(x0)), int(tx(x1)), int(ty(y0)), int(ty(y1))

def tile(xy):
    f = f'{T}/{Z}_{xy[0]}_{xy[1]}.png'
    if not os.path.exists(f):
        r = urllib.request.Request(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{xy[0]}/{xy[1]}.png', headers={'User-Agent': 'board-builder/1.0'})
        d = urllib.request.urlopen(r, timeout=30).read(); open(f, 'wb').write(d)
    a = np.asarray(Image.open(f).convert('RGB'), float)
    return xy, a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768

os.makedirs(T, exist_ok=True)
big = np.zeros(((Y1 - Y0 + 1) * 256, (X1 - X0 + 1) * 256), np.float32)
with ThreadPoolExecutor(8) as ex:
    for (x, y), e in ex.map(tile, [(x, y) for x in range(X0, X1 + 1) for y in range(Y0, Y1 + 1)]):
        big[(y - Y0) * 256:(y - Y0 + 1) * 256, (x - X0) * 256:(x - X0 + 1) * 256] = e
lon = x0 + (np.arange(W) + .5) / W * (x1 - x0); lat = y0 - (np.arange(H) + .5) / H * (y0 - y1)
e = big[((ty(lat) - Y0) * 256).astype(int)[:, None], ((tx(lon) - X0) * 256).astype(int)[None, :]]
# hillshade, light from the north-west; slopes measured at the scale of img/map.jpg's, so the tone matches
dx = (x1 - x0) / W * 111320 * math.cos(math.radians(46)); dy = (y0 - y1) / H * 111320
gy, gx = np.gradient(np.maximum(e, 0) * 2.0, dy, dx)
sl = np.arctan(np.hypot(gx, gy)); asp = np.arctan2(-gx, gy); alt = math.radians(40)
sh = np.clip(np.sin(alt) * np.cos(sl) + np.cos(alt) * np.sin(sl) * np.cos(math.radians(315) - asp), 0, 1)
st = [(0, (176, 200, 150)), (250, (196, 212, 160)), (600, (226, 220, 172)), (1100, (214, 184, 130)), (1700, (186, 138, 90)), (2400, (150, 104, 70)), (3200, (214, 200, 186)), (4500, (245, 242, 236))]
col = np.stack([np.interp(e, [s[0] for s in st], [s[1][i] for s in st]) for i in range(3)], -1)
im = Image.fromarray(np.clip(col * (.45 + .75 * sh[..., None]) * .92 + np.array([242, 236, 222]) * .08, 0, 255).astype(np.uint8))
water = Image.fromarray(((e <= 0) * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(9)); d = ImageDraw.Draw(water)
for f in LAKES:
    for g in (q['geometry'] for q in json.load(open(f, encoding='utf-8'))['features']):
        for p in g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]:
            if any(x0 < q[0] < x1 and y1 < q[1] < y0 for q in p[0]):
                d.polygon([((q[0] - x0) / (x1 - x0) * W, (y0 - q[1]) / (y0 - y1) * H) for q in p[0]], fill=255)
im.paste((88, 140, 186), mask=water)
g = ImageOps.autocontrast(ImageOps.grayscale(ImageEnhance.Brightness(im).enhance(1.4)), cutoff=1)

def plate(ang, gain, gamma, c=10):  # 5 px dots, drawn at 2x
    D = int(math.hypot(W, H) * 2) + c * 2; o = ((D - W * 2) // 2, (D - H * 2) // 2)
    pad = Image.new('L', (D, D), 255); pad.paste(g.resize((W * 2, H * 2), Image.BICUBIC), o)
    n = D // c + 1; sm = np.asarray(pad.rotate(ang, resample=Image.BICUBIC, fillcolor=255).resize((n, n), Image.BOX), float)
    m = Image.new('L', (D, D), 0); dr = ImageDraw.Draw(m); v = (1 - sm / 255)**gamma * gain
    for j, i in zip(*np.nonzero(v >= .03)):
        r = c * .72 * math.sqrt(min(v[j, i], 1.4)); x, y = i * c + c / 2, j * c + c / 2
        dr.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return np.asarray(m.rotate(-ang, resample=Image.BICUBIC).crop((*o, o[0] + W * 2, o[1] + H * 2)).resize((W, H), Image.LANCZOS), np.float32)[..., None] / 255

b, k = plate(15, .62, 1.5), plate(45, .75, 3.2)
C = lambda *v: np.array(v, np.float32)
def save(a, f): Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f, quality=60, method=6); print(f, os.path.getsize(f) // 1024, 'KB')
save(C(244, 236, 220) * (1 - b * (1 - C(42, 111, 219) / 255)) * (1 - k * (1 - C(28, 28, 28) / 255)), 'img/map3.webp')
b, k = np.clip(b * (1 - k), 0, 1), np.clip(k, 0, 1)
P = C(28, 24, 20); save(P + b**1.8 * .8 * (C(70, 105, 165) - P) + k**1.4 * (C(170, 200, 245) - P), 'img/map3-d.webp')
