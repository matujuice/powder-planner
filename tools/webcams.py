# Adds "cam" (Windy webcam id) to each resort in resorts.json; the page shows
# https://imgproxy.windy.com/_/preview/plain/current/<cam>/original.jpg (no key needed there).
# Usage: WINDY_KEY=<webcams api key> python tools/webcams.py   (key stays out of the repo)
import json, os, re, urllib.request

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = os.path.join(here, 'resorts.json')
R = json.load(open(p, encoding='utf-8'))
for r in R:
    q = urllib.request.Request(f"https://api.windy.com/webcams/api/v3/webcams?nearby={r['lat']},{r['lon']},8&limit=50&include=location",
                               headers={'x-windy-api-key': os.environ['WINDY_KEY'], 'User-Agent': 'board-builder/1.0'})
    W = [w for w in json.load(urllib.request.urlopen(q, timeout=20))['webcams'] if w['status'] == 'active']
    words = [x for x in re.split(r'\W+', r['name'].lower()) if len(x) > 3]
    # a cam named after the resort first, then the most watched
    best = max(W, key=lambda w: (any(x in w['title'].lower() for x in words), w['viewCount']), default=None)
    r['cam'] = best and best['webcamId']
    print(r['id'], r['cam'], best and best['title'])
json.dump(R, open(p, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=0)
