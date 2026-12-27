"""Snow that really fell, from public measuring stations near each resort. Needs `pdftotext` for Valle d'Aosta (without it that region stays empty).

New snow from a depth series: drop sensor codes and zero drop-outs, take hourly medians, then a 5-hour running median. In each
24 h block counted back from 9:00 take the biggest rise; if less than half of it is still there at the end count only what stayed
(wind drift). Rises below max(3 cm, 3 x sensor noise) are 0. A block needs 17 of 24 hours, else it is left out."""
import datetime as dt, json, math, os, re, statistics as st, subprocess, tempfile, zlib, urllib.parse
from .net import RESORTS, get, getj, heights, km
UTC, CET = dt.timezone.utc, dt.timezone(dt.timedelta(hours=1))
NOW = dt.datetime.now(UTC)
NINE = NOW.replace(hour=8, minute=0, second=0, microsecond=0)   # 9:00 in Italy in winter: the page counts snow from 9 to 9
GOOD, POOR = (15, 300), (25, 600)   # km, m
ERR = {}

def derive(series, end=NINE):
    """series: [(aware datetime, cm)] -> depth, new24/48/72, net change over the same hours, at."""
    s = [(t, float(v)) for t, v in series if v is not None and 0 <= float(v) <= 600 and t <= end]
    nz = [v for _, v in s if v > 0]
    if nz and st.median(nz) > 5: s = [x for x in s if x[1] > 0]   # 0 in a real snowpack = drop-out
    if not s: return None
    end = max(t for t, _ in s)
    h = {}
    for t, v in s: h.setdefault(int((end - t).total_seconds() // 3600), []).append(v)
    h = {k: st.median(v) for k, v in h.items()}
    sm = {k: st.median([h[j] for j in range(k - 2, k + 3) if j in h]) for k in h}
    d = [abs(h[k] - h[k + 1]) for k in h if k + 1 in h]
    floor = max(3, 3 * 1.4826 * st.median(d)) if d else 3
    out = {'depth': round(sm[0], 1), 'at': end.isoformat()}
    total = 0
    for n in (1, 2, 3):
        ks = sorted((k for k in sm if 24 * (n - 1) <= k <= 24 * n), reverse=True)   # old -> new
        if len(ks) < 17: break
        low, rise, kept = sm[ks[0]], 0, 0
        for k in ks:
            low = min(low, sm[k])
            if sm[k] - low > rise: rise, kept = sm[k] - low, sm[ks[-1]] - low
        if kept < rise / 2: rise = max(0, kept)
        total += rise if rise >= floor else 0
        out['new%d' % (24 * n)] = round(total, 1)
        out['net%d' % (24 * n)] = round(sm[0] - sm[ks[0]], 1)
    return out

def match(stations, limit=POOR):
    """The five best stations per resort: distance and height both count; 'good' = inside 15 km and 300 m."""
    out = {}
    for r in RESORTS:
        c = []
        for s in stations:
            d, z = km(r['lat'], r['lon'], s['lat'], s['lon']), abs(r['elev'] - s['elev'])
            if d <= limit[0] and z <= limit[1]: c.append((not (d <= GOOD[0] and z <= GOOD[1]), d / 15 + z / 300, d, s))
        ok = []
        for bad, z, d, s in sorted(c, key=lambda x: x[:2]):
            v = s['get']() if 'get' in s else s['v']
            if not v or NOW - dt.datetime.fromisoformat(v['at']) > dt.timedelta(hours=s.get('max_h', 24)): continue
            ok.append({**v, 'station': s['name'], 'dist_km': round(d, 1), 'elev_m': round(s['elev']),
                       'rank': (bad, z), 'match': 'poor' if bad else 'good'})
            if len(ok) == 5: break
        if ok: out[r['id']] = ok
    return out

def pick(near):
    """The nearest good station, its new snow replaced by the average of the five nearest, close ones counting most. Two winters at 48 stations, each guessed
    from those around it: 4.7 and 4.3 cm off on snow days, against 5.3 and 4.8 with one station alone (tools/backtest/9_stations.py). Leaving out stations that disagree made it worse."""
    near = [x for x in near if not x.get('low')] or near
    near = sorted(near, key=lambda x: ('new24' not in x, x['match'] != 'good', 'new72' not in x, x['rank'])); a = near[0]
    ks = [k for k in ('new24', 'new48', 'new72') if k in a]
    if not ks: return a
    day = lambda x: dt.datetime.fromisoformat(x['at']); last = max(day(x) for x in near if 'new24' in x)
    near = [x for x in near if last - day(x) < dt.timedelta(hours=6)]   # all over the same hours
    if sum('new72' in x for x in near) > 1: ks = ['new24', 'new48', 'new72']   # the nearest may have gaps, its neighbours fill them
    c = [x for x in near if all(k in x for k in ks)][:5] or [a]
    w = [1 / (.3 + (x['rank'][1] if x['rank'][0] < 2 else 2)) for x in c]   # rain gauges carry no distance: as far as the limit
    return {**a, **{k: round(sum(p * x[k] for p, x in zip(w, c)) / sum(w), 1) for k in ks}, 'at': last.isoformat(), 'match': 'good' if len(c) > 2 else a['match']}

def lazy(f):
    memo = []
    def g():
        if not memo:
            try: memo.append(f())
            except (OSError, ValueError) as e: ERR['station'] = repr(e)[:150]; memo.append(None)
        return memo[0]
    return g

def odh():
    base = 'https://mobility.api.opendatahub.com/v2/flat/MeteoStation/snow-level,snow_depth/'
    since = (NOW - dt.timedelta(days=4)).strftime('%Y-%m-%d'); to = (NOW + dt.timedelta(days=1)).strftime('%Y-%m-%d')
    meta = {x['scode']: x for x in getj(base + 'latest?limit=-1')['data'] if x['mvalidtime'][:10] >= since}
    ser = {}
    for x in getj(f'{base}{since}/{to}?limit=-1&select=mvalue,mvalidtime,mperiod,scode')['data']:
        if x['mperiod'] <= 1200: ser.setdefault(x['scode'], []).append((dt.datetime.fromisoformat(x['mvalidtime'][:19] + '+00:00'), x['mvalue']))
    m = [x for x in meta.values() if x['scode'] in ser]
    # the feed carries no height: take it from the 90 m terrain model at the station's point
    el = heights([(x['scoordinate']['y'], x['scoordinate']['x']) for x in m])
    res = {'SIAG': [], 'meteotrentino': []}
    for x, z in zip(m, el):
        if z is not None: res[x['sorigin']].append(dict(name=x['sname'], lat=x['scoordinate']['y'], lon=x['scoordinate']['x'], elev=z, v=derive(ser[x['scode']])))
    return {'Alto Adige province stations (Open Data Hub)': match(res['SIAG']), 'Meteotrentino stations (Open Data Hub)': match(res['meteotrentino'])}

def lts():
    s = []
    for x in getj('https://tourism.api.opendatahub.com/v1/Weather/Measuringpoint?pagesize=200')['Items']:
        g = (x.get('GpsPoints') or {}).get('position') or {}
        if not g.get('Altitude') or not x.get('SnowHeight') or not x.get('LastUpdate'): continue
        v = {'depth': float(x['SnowHeight']), 'at': x['LastUpdate'][:19] + '+00:00'}
        if x.get('newSnowHeight') and x.get('LastSnowDate'): v.update(new_last_fall=float(x['newSnowHeight']), last_snow_date=x['LastSnowDate'][:10])
        s.append(dict(name=x['Shortname'], lat=g['Latitude'], lon=g['Longitude'], elev=g['Altitude'], v=v, max_h=36))
    return {'South Tyrol ski-area measuring points (LTS, Open Data Hub)': match(s, (6, 600))}   # these belong to one ski area each

def arpav():
    api = 'https://api.arpa.veneto.it/REST/v1/'
    def series(code): return lazy(lambda: derive([(dt.datetime.fromisoformat(x['dataora']).replace(tzinfo=CET), x['valore']) for x in getj(f'{api}meteo_meteogrammi_tabella?codseqst={code}')['data'] if x['tipo'] == 'NIVOM']))
    return {'ARPAV Veneto stations': match([dict(name=x['nome_stazione'], lat=x['latitudine'], lon=x['longitudine'], elev=x['quota'], get=series(x['codseqst']))
            for x in getj(api + 'meteo_meteogrammi?rete=MGRAMMI&coordcd=20002&orario=0')['data'] if x['valore'] is not None])}

def lombardia():
    api = 'https://www.dati.lombardia.it/resource/'
    meta = getj(api + 'nf78-nj6b.json?tipologia=Altezza%20Neve&storico=N&$limit=200')
    q = urllib.parse.urlencode({'$where': "idsensore in (%s) and stato='VA' and data>='%s'" % (','.join("'%d'" % int(x['idsensore']) for x in meta), (NOW - dt.timedelta(days=4)).strftime('%Y-%m-%dT00:00:00')), '$limit': 100000})
    ser = {}
    for x in getj(api + '647i-nhxk.json?' + q): ser.setdefault(x['idsensore'], []).append((dt.datetime.fromisoformat(x['data']).replace(tzinfo=CET), x['valore']))
    return {'ARPA Lombardia stations': match([dict(name=x['nomestazione'], lat=float(x['lat']), lon=float(x['lng']), elev=float(x['quota']), v=derive(ser.get(x['idsensore'], []))) for x in meta])}

def png(raw, w, h):
    """Undo PNG row filters of an 8-bit RGB image."""
    d, n, prev, rows = zlib.decompress(raw), w * 3, bytearray(w * 3), []
    for y in range(h):
        f, r = d[y * (n + 1)], bytearray(d[y * (n + 1) + 1:(y + 1) * (n + 1)])
        for i in range(n) if f else ():
            a, b, c = (r[i - 3] if i > 2 else 0), prev[i], (prev[i - 3] if i > 2 else 0)
            if f == 4:
                p = a + b - c; q = (abs(p - a), abs(p - b), abs(p - c)); p = (a, b, c)[q.index(min(q))]
            else: p = {1: a, 2: b, 3: (a + b) // 2}[f]
            r[i] = (r[i] + p) & 255
        rows.append(r); prev = r
    return rows

def chart(rows, table):
    """96 h depth chart -> hourly series; scale from the axis ticks (lowest = 0), kept only if it agrees with the 24 h table."""
    w = len(rows[0]) // 3
    dark = lambda x, y: max(rows[y][x * 3:x * 3 + 3]) < 170
    left = next((x for x in range(30, 200) if sum(dark(x, y) for y in range(60, 350)) > 250), None)
    if left is None: return []
    ty = [y for y in range(50, 365) if all(dark(x, y) for x in range(left - 6, left)) and not dark(left - 3, y - 1)]
    base = max(y for y in range(300, 380) if sum(dark(x, y) for x in range(left, w)) > 500)
    tx = [x for x in range(left, w - 1) if all(dark(x, y) for y in range(base + 1, base + 6)) and not dark(x - 1, base + 3)]
    if len(ty) < 2 or len(tx) < 2: return []
    pts = {}
    for x in range(left + 3, w - 30):
        ys = [y for y in range(60, base - 1) if rows[y][x * 3 + 2] > rows[y][x * 3] + 60]
        if ys: pts[x] = sum(ys) / len(ys)
    if not pts: return []
    # some ticks are too faint to see: count intervals from the smallest gap
    span = lambda v: round((v[-1] - v[0]) / min(b - a for a, b in zip(v, v[1:])))
    ny = span(ty)
    pxh, xl, tl = (tx[-1] - tx[0]) / span(tx) / 12, max(pts), table[-1][0]
    at = lambda hrs: pts.get(round(xl - hrs * pxh))
    best = (9, 1)
    for step in (1, 2, 5, 10, 20, 50, 100):
        e = [((ty[-1] - at((tl - t).total_seconds() / 3600)) / (ty[-1] - ty[0]) * ny * step - v) ** 2 for t, v in table if at((tl - t).total_seconds() / 3600)]
        if len(e) > 12: best = min(best, (math.sqrt(sum(e) / len(e)), step))
    if best[0] > 2: return []
    k = ny * best[1] / (ty[-1] - ty[0])
    return [(tl - dt.timedelta(hours=i), max(0, (ty[-1] - at(i)) * k)) for i in range(24, 96) if at(i)]

def vda():
    s = []
    for z in 'ABCD':
        pdf = get(f'https://cf.regione.vda.it/uploads/prodotti_cf/bollettini/dettaglio/nivometri_Zona_{z}.pdf')
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'x.pdf'); open(p, 'wb').write(pdf)
            pages = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', p, '-'], capture_output=True, check=True).stdout.decode('utf8').split('\f')
        imgs, n = {}, -1   # pdfTeX writes a page's text first, then that page's images
        for m in re.finditer(rb'<<([^>]*(?:>(?!>)[^>]*|<<[^>]*>>[^>]*)*)>>\s*stream\r?\n', pdf):
            hd = m[1]; L = re.search(rb'/Length (\d+)', hd)
            if not L: continue
            raw = pdf[m.end():m.end() + int(L[1])]
            if b'/Subtype /Image' in hd:
                if re.search(rb'/Width 1024\s*/Height 400\b', hd): imgs.setdefault(n, []).append(raw)
            elif b'/FlateDecode' in hd and zlib.decompressobj().decompress(raw, 40).startswith(b'0 g 0 G\n1 0 0 1 48.188'): n += 1
        for i, t in enumerate(pages):
            q = re.search(r'Quota: (\d+) m.*?latitudine (\d+\.\d+); longitudine (\d+\.\d+)', t, re.S)
            stamp = re.search(r'(\d+) (\w+) (\d{4}) - (\d+):(\d+)', t)
            if not q or not stamp or 'H(cm)' not in t: continue
            name = t[stamp.end():q.start()].strip()
            today = dt.datetime(int(stamp[3]), 'gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split().index(stamp[2]) + 1, int(stamp[1]), tzinfo=CET)
            tab = []
            for a, b, h in re.findall(r'^ *(\d\d) - (\d\d):00 +-?[\d.]+ +(-?[\d.]+) *(?:\s|$)', t, re.M):
                day = today if int(a) == today.day else today - dt.timedelta(days=1)
                tab.append((day + dt.timedelta(hours=int(b)), float(h)))   # ponytail: fixed +01:00, one hour off in summer time
            if not tab: continue
            old = next((c for raw in imgs.get(i, []) if (c := chart(png(raw, 1024, 400), tab))), [])
            s.append(dict(name=name, lat=float(q[2]), lon=float(q[3]), elev=float(q[1]), v=derive(tab + old)))
    return {"Centro Funzionale Valle d'Aosta stations": match(s)}

def euregio():
    s = []
    for f in getj('https://static.avalanche.report/weather_stations/stations.geojson')['features']:
        p, (x, y, z) = f['properties'], (f['geometry']['coordinates'] + [0])[:3]
        if p.get('HS') is None or p['operator'] != 'LWD Tirol': continue   # the CC BY licence leaves out other operators' stations
        v = {'depth': p['HS'], 'at': p['date'], **{'net%d' % h: round(p['HSD%d' % h], 1) for h in (24, 48, 72) if p.get('HSD%d' % h) is not None}}
        v.update({k.replace('net', 'new'): max(0, n) for k, n in v.items() if k.startswith('net')}, low=1)   # net change only, up to now instead of 9:00: a lower bound for new snow
        s.append(dict(name=p['name'], lat=y, lon=x, elev=z, v=v))
    return {'LWD Tirol stations (avalanche.report)': match(s)}

def slf():
    api = 'https://measurement-api.slf.ch/public/api/imis/'
    def series(code): return lazy(lambda: derive([(dt.datetime.fromisoformat(x['measure_date'].replace('Z', '+00:00')), x.get('HS')) for x in getj(f'{api}station/{code}/measurements?period_in_days=7')]))
    return {'SLF IMIS stations': match([dict(name=f"{x['label']} ({x['code']})", lat=x['lat'], lon=x['lon'], elev=x['elevation'], get=series(x['code'])) for x in getj(api + 'stations') if x['type'] == 'SNOW_FLAT'])}

# ---- MeteoHub (ItaliaMeteo, CC BY 4.0): Piemonte snow stations, and gauges as an estimate where no station is close
WEST = 'limone prato-nevoso artesina frabosa garessio prali sestriere sauze sansicario claviere pragelato bardonecchia bielmonte alagna macugnaga domobianca gressoney'.split()
EAST = 'cermis kronplatz plose merano2000'.split()
BOX = {'W': (6.4, 43.9, 8.6, 46.4), 'E': (11.0, 46.0, 12.4, 47.1)}
WRONG_PLACE = {'Terento'}     # MeteoHub puts it 16 km from the position Open Data Hub gives

def ask(code, box, day):
    b = BOX[box]
    q = dict(q=f'reftime:>={day} 00:00,<={day} 23:59;product:{code};license:CCBY_COMPLIANT', lonmin=b[0], latmin=b[1], lonmax=b[2], latmax=b[3])
    return getj('https://meteohub.agenziaitaliameteo.it/api/observations?' + urllib.parse.urlencode(q))['data']

def load(code, box, conv):
    """-> {station key: {name, lat, lon, elev, net, v: [(time, value)]}}, first time range only (never adds two together)"""
    H = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'heights.json'))); S = {}
    for n in range(3, -1, -1):
        for s in ask(code, box, (NOW - dt.timedelta(days=n)).date()):
            o = s['stat']; k = f"{o['lat']:.4f},{o['lon']:.4f}"
            if o['details'][0]['val'] in WRONG_PLACE or H.get(k) is None or not s['prod']: continue
            p = s['prod'][0]
            e = S.setdefault((o['net'], k), dict(name=o['details'][0]['val'], net=o['net'], lat=o['lat'], lon=o['lon'], elev=H[k], tr=p['trange'], v=[]))
            if p['trange'] == e['tr']: e['v'] += [(dt.datetime.fromisoformat(v['ref']).replace(tzinfo=UTC), conv(v['val'])) for v in p['val'] if v.get('rel', 1) and v['val'] is not None]
    return S

def depth_cm(m): c = m * 100; return max(0, c) if c > -4 else c      # bare ground reads -2..0

def warm_rise(s, t):
    """air temperature while the snow rose fastest (6 h) is above 3 C"""
    s = sorted(s)[-150:]; best, when = 0, None
    for i, (a, x) in enumerate(s):
        w = [y for b, y in s[i:] if b - a <= dt.timedelta(hours=6)]
        if len(w) > 5 and st.median(w[-3:]) - x > best: best, when = st.median(w[-3:]) - x, a
    c = [x for a, x in t if when and dt.timedelta(0) <= a - when <= dt.timedelta(hours=6)]
    return bool(c) and st.median(c) > 3

def snow(S, T, ids):
    out = {}; ok = []
    for k, e in S.items():
        d = derive(e['v'])
        if not d or 'new72' not in d or NINE - dt.datetime.fromisoformat(d['at']) > dt.timedelta(hours=6): continue
        if d['new72'] and (k not in T or warm_rise(e['v'], T[k]['v'])): continue
        ok.append((e, d))
    for r in RESORTS:
        if r['id'] not in ids: continue
        c = []
        for e, d in ok:
            x, z = km(r['lat'], r['lon'], e['lat'], e['lon']), e['elev'] - r['elev']
            if x > 25 or abs(z) > 600: continue
            near = [q['new72'] for o, q in ok if o is not e and km(e['lat'], e['lon'], o['lat'], o['lon']) < 12 and abs(o['elev'] - e['elev']) < 400]
            alone = d['new72'] >= 8 and len(near) > 1 and st.median(near) < 3
            c.append((alone, not (x <= 15 and abs(z) <= 300), x / 15 + abs(z) / 300, x, z, e, d))
        c.sort(key=lambda q: q[:3])
        if not c or c[0][0]: continue
        _, bad, _, x, z, e, d = c[0]
        v = out[r['id']] = {**d, 'station': e['name'], 'dist_km': round(x, 1), 'elev_m': round(e['elev']), 'rank': (bad, x / 15 + abs(z) / 300), 'match': 'poor' if bad else 'good'}
        a = [q for q in c if q[0] and q[3] <= 10 and abs(q[4]) <= 300]
        if a and a[0][3] <= 5 and not any(q[3] <= 5 and not q[0] for q in c):      # the only close station is the disputed one: no number
            for h in (24, 48, 72): v.pop(f'new{h}'); v.pop(f'net{h}')
    return out

def gauges(P, T, ids):
    out = {}
    for r in RESORTS:
        if r['id'] not in ids: continue
        g = []
        for k, e in P.items():
            x = km(r['lat'], r['lon'], e['lat'], e['lon'])
            if x > 12 or k not in T or not e['v']: continue
            e['v'] = [q for q in e['v'] if q[0] <= NINE]; end = max((a for a, _ in e['v']), default=NOW - dt.timedelta(9))
            hrs = {a.replace(minute=0) for a, _ in e['v'] if end - a < dt.timedelta(hours=72)}
            if NINE - end > dt.timedelta(hours=6) or len(hrs) < 60: continue
            t = {}
            for a, q in T[k]['v']: t.setdefault(a.replace(minute=0), []).append(q - .0065 * (r['elev'] - e['elev']))
            f = [sum(mm for a, mm in e['v'] if end - a < dt.timedelta(hours=h) and 0 <= mm < 30 and min(t.get(a.replace(minute=0), [99])) <= 1) for h in (24, 48, 72)]
            g.append((x, e, f, end))
        if sum(q[2][2] > 5 for q in g) >= 1: g = [q for q in g if q[2][2] > 0]      # a gauge at 0 beside wet ones is blocked by snow
        if len(g) < 2: continue
        g = sorted(g, key=lambda q: q[0])[:4]
        v = out[r['id']] = {'match': 'poor', 'rank': (2, 0), 'at': min(q[3] for q in g).isoformat(), 'station': ' + '.join(q[1]['name'] for q in g),
                            'dist_km': round(g[0][0], 1), 'elev_m': round(g[0][1]['elev'])}
        for i, h in enumerate((24, 48, 72)): a = [q[2][i] for q in g]; v[f'new{h}'] = round(st.median(a), 1)
    return out

def meteohub():
    out = {}
    for box, ids in (('W', WEST), ('E', EAST)):
        T = load('B12101', box, lambda x: x - 273.15)
        if box == 'E': out.update(gauges(load('B13011', box, float), T, ids))
        out.update(snow(load('B13013', box, depth_cm), T, ids))
    return {'MeteoHub': out}

SOURCES = (odh, lts, arpav, lombardia, vda, euregio, slf, meteohub)
def read():
    """-> {resort: best station: new24/48/72 in cm up to 9:00, depth, station, elev_m, dist_km, match, src}"""
    out = {}
    for f in SOURCES:
        try: r = f()
        except Exception as e: ERR[f.__name__] = repr(e)[:150]; continue   # one dead source must not lose the rest
        for src, v in r.items():
            for i, x in v.items(): out.setdefault(i, []).extend({**y, 'src': src} for y in (x if isinstance(x, list) else [x]))
    return {i: pick(x) for i, x in out.items()}, ERR

def test():
    mk = lambda *a, at='2026-12-25T08:00+00:00': [dict(new24=0, new48=x, new72=x, match='poor', rank=(1, i), at=at) for i, x in enumerate(a)]
    best = lambda *a: pick(mk(*a))['new48']
    assert (best(7), best(10, 10, 10), best(0, 20)) == (7, 10, 3.8) and 9 < best(0, 20.5, 29, 61, 11) < 11
    assert pick(mk(10, 10, 10) + mk(0, 0, 0, at='2026-12-24T08:00+00:00'))['new48'] == 10 and pick(mk(9, 9, 9))['match'] == 'good' and pick(mk(9, 9))['match'] == 'poor'
    gap = [{k: v for k, v in x.items() if k == 'new24' or k[:3] != 'new'} for x in mk(5)]
    assert pick(gap + mk(12, 12))['new72'] == 12 and pick(gap)['new24'] == 0 and pick([{**x, 'low': 1, 'at': '2026-12-25T18:00+00:00'} for x in mk(0, 0)] + mk(9, 9))['new72'] == 9
    t0 = dt.datetime(2026, 1, 10, tzinfo=UTC)
    derive2 = lambda s: derive(s, t0)
    mk = lambda f: [(t0 - dt.timedelta(minutes=10 * i), f(i / 6)) for i in range(6 * 72 + 1)]
    r = derive2(mk(lambda h: 50 + (20 if h < 10 else 0) + (10 if h < 60 else 0)))      # +10 cm 60 h ago, +20 cm 10 h ago
    assert (r['depth'], r['new24'], r['new48'], r['new72']) == (80, 20, 20, 30), r
    r = derive2(mk(lambda h: 0 if 30 < h < 36 else 377 if h == 5 else 40 + round(h) % 2)) # drop-out, spike, jitter
    assert (r['new24'], r['new48'], r['new72']) == (0, 0, 0), r
    r = derive2(mk(lambda h: 60 if 6 < h < 14 else 40)); assert r['new24'] == 0, r        # drift that blew away again
    assert 'new48' not in derive2([x for x in mk(lambda h: 40) if (t0 - x[0]).total_seconds() < 30 * 3600])
    at = lambda i: t0 + dt.timedelta(minutes=30 * i)
    s = [(at(i), 50 + max(0, min(20, i - 60))) for i in range(140)]
    assert warm_rise(s, [(at(i), 6) for i in range(140)]) and not warm_rise(s, [(at(i), -2) for i in range(140)])
    assert depth_cm(-.02) == 0 and depth_cm(-9.99) < 0
