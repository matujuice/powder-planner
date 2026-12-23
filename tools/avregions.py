# Adds "av" (EAWS avalanche micro-region id) to each resort in resorts.json.
# Usage: python tools/avregions.py <folder with *_micro-regions.geojson.json files>
# Files from https://regions.avalanches.org/micro-regions/<IT-21|IT-23|IT-25|IT-32-BZ|IT-32-TN|IT-34|CH>_micro-regions.geojson.json
import json, sys, glob, math, os

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
polys = []  # (id, [rings])
for f in glob.glob(os.path.join(sys.argv[1], '*.json')):
    d = json.load(open(f, encoding='utf-8'))
    for ft in d.get('features', []):
        p, g = ft['properties'], ft['geometry']
        if p.get('end_date') or not g: continue
        parts = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        polys.append((p['id'], [r for part in parts for r in part]))

def inside(x, y, ring):
    c = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c

def km(a, b, lat): return math.hypot((a[0] - b[0]) * 111 * math.cos(math.radians(lat)), (a[1] - b[1]) * 111)

p = os.path.join(here, 'resorts.json')
R = json.load(open(p, encoding='utf-8'))
for r in R:
    x, y = r['lon'], r['lat']
    hit = [i for i, rings in polys if sum(inside(x, y, [pt[:2] for pt in ring]) for ring in rings) % 2]
    if not hit:  # just outside every region (coordinates in a valley on a border): nearest region within 10 km
        d, i = min((min(km(pt, (x, y), y) for ring in rings for pt in ring), i) for i, rings in polys)
        hit = [i] if d < 10 else []
    r['av'] = hit[0] if hit else None
    print(r['id'], r['av'])
assert all(r['av'] for r in R), 'resort without a region'
json.dump(R, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=0)
