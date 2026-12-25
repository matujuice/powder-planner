"""Shared by all readers: one polite download (robots.txt first for web sites, at most one request a second per host) and small helpers."""
import json, math, os, re, threading, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
UA = 'board-builder/1.0'
RESORTS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'resorts.json'), encoding='utf8'))
_lock, _hl, _host = threading.Lock(), threading.Lock(), {}   # host -> [lock, last request, robots rules]

def _raw(u, h, wait):
    time.sleep(max(0, h[1] + wait - time.time()))
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90) as r:
            if urllib.parse.urlsplit(r.geturl()).netloc != urllib.parse.urlsplit(u).netloc: raise ValueError('moved to another site: ' + r.geturl())
            return r.read()
    finally: h[1] = time.time()

def get(u, robots=False):
    """bytes. robots=True for web sites (not for open-data services): a refusal or an unreadable robots.txt means nothing is read."""
    p = urllib.parse.urlsplit(u)
    with _lock: h = _host.setdefault(p.netloc, [threading.Lock(), 0, None])
    with h[0]:
        wait = 1.1
        if robots:
            if h[2] is None:
                r = urllib.robotparser.RobotFileParser()
                try: r.parse(_raw(f'{p.scheme}://{p.netloc}/robots.txt', h, wait).decode('utf8', 'replace').splitlines())
                except urllib.error.HTTPError as e:
                    if e.code != 404: raise
                    r.parse([])
                h[2] = r
            if not h[2].can_fetch(UA, u): raise PermissionError('robots.txt forbids ' + u)
            wait = h[2].crawl_delay(UA) or wait
        try: return _raw(u, h, wait)
        except urllib.error.HTTPError as e:
            if e.code < 500: raise         # refused: never tried again
        except OSError: pass
        return _raw(u, h, wait + 5)        # one retry for a server or network hiccup

def page(u): return get(u, True).decode('utf8', 'replace')
def getj(u, q=None): return json.loads(get(u + ('?' + urllib.parse.urlencode(q, safe=',:') if q else '')))
_hf = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'heights.json')
def heights(pts):
    """metres at [(lat, lon)] for feeds that give none: 90 m terrain model, kept in heights.json. None = the service did not answer"""
    with _hl: return _heights(pts)
def _heights(pts):
    H = json.load(open(_hf)); key = lambda p: '%.4f,%.4f' % tuple(p); miss = [p for p in {key(p): p for p in pts}.values() if key(p) not in H]
    try:
        for n in range(0, len(miss), 100):
            H.update(zip(map(key, miss[n:n + 100]), getj('https://api.open-meteo.com/v1/elevation', dict(zip(('latitude', 'longitude'), (','.join(map(str, v)) for v in zip(*miss[n:n + 100])))))['elevation']))
    except OSError: pass
    if miss:   # swapped in whole: snow and wind run side by side and both read it
        with open(_hf + '~', 'w') as f: json.dump(H, f, separators=(',', ':'))
        os.replace(_hf + '~', _hf)
    return [H.get(key(p)) for p in pts]
def km(a, b, c, d): return math.hypot((a - c) * 111.2, (b - d) * 111.2 * math.cos(math.radians(a)))
def need(ok, why):
    if not ok: raise ValueError(why)
