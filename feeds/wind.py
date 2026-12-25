"""Highest gust near each resort while the lifts run (9-17), today so far and yesterday, from open station networks. km/h.
Hours are UTC and name the hour that ENDS then, so 9-17 Italian winter time = 09..16."""
import re, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from .net import RESORTS, get, getj, heights, km
UTC, CET = timezone.utc, timezone(timedelta(hours=1))
NOW = datetime.now(UTC); TODAY = NOW.astimezone(CET).date(); YDAY = TODAY - timedelta(1)
MAXKM, MAXDZ = 15, 700
OWM = {1455: ('La Magdeleine', 45.8145, 7.6084, 1760), 2231: ('Col du Belvédère', 45.6794, 6.9036, 2586), 922: ('Col du Petit St-Bernard', 45.6715, 6.87545, 2188),
       2163: ('Leiterspitz', 46.7071, 11.3834, 2320), 1545: ('Vigiljoch', 46.6242, 11.1185, 1400)}
# Meteotrentino stations known to carry wind, near the Trentino resorts
TN = 'T0065 T0450 T0437 T0366 T0364 T0103 T0369 T0406 T0404 T0382 T0403 T0104 T0360 T0368 T0425 T0357 T0433 T0372 T0066 T0384'.split()

def station(src, name, la, lo, el): return dict(src=src, name=name, lat=la, lon=lo, elev=el, gust={})
def close(la, lo, el): return any(km(r['lat'], r['lon'], la, lo) <= MAXKM and (el is None or abs(r['elev'] - el) <= MAXDZ) for r in RESORTS)
def add(s, t, kmh):
    """one 5-60 min reading, labelled at its end"""
    if kmh is None or not 0 <= kmh < 300: return
    k = (t.astimezone(UTC) + timedelta(minutes=59, seconds=59)).strftime('%Y-%m-%dT%H'); s['gust'][k] = max(s['gust'].get(k, 0), kmh)

def lombardia():
    S = {}
    for s in getj('https://www.dati.lombardia.it/resource/nf78-nj6b.json', {'$limit': 5000}):
        if s['tipologia'].startswith('Velocit') and s['storico'] == 'N':
            p = float(s['lat']), float(s['lng']), float(s['quota'])
            if close(*p): S[s['idsensore']] = station('ARPA Lombardia', s['nomestazione'], *p)
    # idoperatore 3 = highest; the current month only; solar time
    q = f"idoperatore='3' and idsensore in({','.join(repr(i) for i in S)}) and data>='{YDAY}T00:00:00' and stato in('VA','VV')"
    for v in getj('https://www.dati.lombardia.it/resource/647i-nhxk.json', {'$where': q, '$limit': 50000}):
        if float(v['valore']) < 80: add(S[v['idsensore']], datetime.fromisoformat(v['data'][:19]).replace(tzinfo=CET), float(v['valore']) * 3.6)
    return S.values()

def trentino_xml(b):
    """-> [(time, gust km/h)]; times carry their own zone"""
    out = []
    for e in ET.fromstring(b).iter():
        if e.tag.endswith('wind10m'):
            if e.get('UM_windgust') != 'm/s': return []
            c = {x.tag.split('}')[1]: x.text for x in e}
            if c.get('windgust') and re.search(r'[+-]\d\d$', c.get('date') or ''): out.append((datetime.fromisoformat(c['date'] + ':00'), float(c['windgust']) * 3.6))
    return out
def trentino():
    u = 'http://dati.meteotrentino.it/service.asmx/'; L = {}; out = []
    for a in ET.fromstring(get(u + 'listaStazioni')): c = {e.tag.split('}')[1]: e.text for e in a}; L[c['codice']] = c
    for i in TN:
        if i not in L: continue
        c = L[i]; s = station('Meteotrentino', c['nome'], float(c['latitudine']), float(c['longitudine']), float(c['quota'])); out.append(s)
        try: rows = trentino_xml(get(u + 'getLastDataOfMeteoStation?codice=' + i))
        except (OSError, ET.ParseError): continue   # one silent station must not cost the others
        for t, g in rows: add(s, t, g)
    return out

def owm():
    out = []
    for i, p in OWM.items():
        x = getj(f'https://api.pioupiou.fr/v1/archive/{i}', dict(start=f'{YDAY}T00:00:00Z', stop=f'{TODAY + timedelta(1)}T00:00:00Z', format='json'))
        if x.get('legend', [])[:6] != ['time', 'latitude', 'longitude', 'wind_speed_min', 'wind_speed_avg', 'wind_speed_max']: continue
        s = station('OpenWindMap', *p); out.append(s)
        for r in x['data']:
            if not (r[1] and km(p[1], p[2], r[1], r[2]) > .5): add(s, datetime.fromisoformat(r[0].replace('Z', '+00:00')), r[5])   # else the unit was moved
    return out

def altoadige():
    b = 'https://mobility.api.opendatahub.com/v2/flat/MeteoStation'; w = 'sorigin.eq.SIAG'; S = {}
    for s in getj(b, dict(limit=-1, where=w, select='scode,sname,scoordinate,smetadata'))['data']:
        c = s.get('scoordinate')
        if c and close(c['y'], c['x'], None): S[s['scode']] = station('Alto Adige', s['sname'], c['y'], c['x'], None)
    for d in (YDAY, TODAY):
        for v in getj(f'{b}/wind-gust-speed/{d}T08:01:00+0000/{d}T16:01:00+0000', dict(limit=-1, where=w + ',mperiod.eq.600', select='scode,mvalidtime,mvalue'))['data']:
            if v['scode'] in S: add(S[v['scode']], datetime.fromisoformat(v['mvalidtime'][:16].replace(' ', 'T')).replace(tzinfo=UTC), v['mvalue'] * 3.6)
    return S.values()

def meteohub():
    """Piemonte, Veneto, Liguria: CC BY only"""
    S = {}
    for d in (YDAY, TODAY):
        for x in getj('https://meteohub.agenziaitaliameteo.it/api/observations', dict(q=f'reftime:>={d} 08:01,<={d} 16:00;product:B11041;license:CCBY_COMPLIANT', lonmin=6.5, latmin=43.9, lonmax=12.6, latmax=47.2))['data']:
            o = x['stat']
            if not close(o['lat'], o['lon'], None): continue
            s = S.setdefault((o['net'], o['lat'], o['lon']), station('MeteoHub', o['details'][0]['val'], o['lat'], o['lon'], None))
            p = next((p for t in ('2,0,900', '2,0,3600') for p in x['prod'] if p['trange'] == t), None)
            for v in p['val'] if p else []:
                if v.get('rel', 1) and v['val'] is not None: add(s, datetime.fromisoformat(v['ref'].replace('Z', '')).replace(tzinfo=UTC), v['val'] * 3.6)
    return S.values()

def slf():
    api = 'https://measurement-api.slf.ch/public/api/imis/'; out = []
    for x in getj(api + 'stations'):
        if not close(x['lat'], x['lon'], x['elevation']): continue
        s = station('SLF', x['label'], x['lat'], x['lon'], x['elevation']); out.append(s)
        for r in getj(f"{api}station/{x['code']}/measurements?period_in_days=3"):
            if r.get('VW_30MIN_MAX') is not None: add(s, datetime.fromisoformat(r['measure_date'].replace('Z', '+00:00')), r['VW_30MIN_MAX'] * 3.6)
    return out

def span(s, day, least):
    """highest gust 9-17 on that day; None with fewer hours than that, or 2+ hours at 0 above 1000 m (iced cups, a guess)"""
    v = [s['gust'][k] for k in (f'{day}T{h:02d}' for h in range(9, 17)) if k in s['gust']]
    if len(v) < least or ((s['elev'] or 0) > 1000 and v.count(0) >= 2): return None
    return round(max(v))

SOURCES = (lombardia, trentino, owm, altoadige, meteohub, slf)
def read():
    """-> {resort: gust today so far, gust yesterday, station, elev_m, dist_km, src}: the nearest station that has them, height counts too"""
    S, out, err = [], {}, {}
    for f in SOURCES:
        try: S += f()
        except Exception as e: err[f.__name__] = repr(e)[:150]
    S0 = [s for s in S if s['elev'] is None]
    for s, e in zip(S0, heights([(s['lat'], s['lon']) for s in S0])): s['elev'] = e
    for r in RESORTS:
        c = []
        for s in S:
            d = km(r['lat'], r['lon'], s['lat'], s['lon'])
            if s['elev'] is None or d > MAXKM or abs(s['elev'] - r['elev']) > MAXDZ: continue
            a, b = span(s, TODAY, 1), span(s, YDAY, 6)
            if a is not None or b is not None: c.append((a is None, d / 15 + abs(s['elev'] - r['elev']) / 700, d, a, b, s))
        if c:
            _, _, d, a, b, s = min(c, key=lambda x: x[:2])
            out[r['id']] = dict(today=a, yday=b, station=s['name'], elev_m=round(s['elev']), dist_km=round(d, 1), dz_m=round(s['elev'] - r['elev']), src=s['src'])
    return out, err

def test():
    x = '<d xmlns="u"><wind10m UM_speed="m/s" UM_windgust="m/s"><date>2026-12-25T13:00:00+01</date><windgust>5</windgust></wind10m></d>'
    assert trentino_xml(x)[0][1] == 18 and trentino_xml(x.replace('m/s', 'kn')) == [] and trentino_xml(x.replace('+01', '')) == []
    s = station('x', 'x', 0, 0, 2000)
    for h, m, g in ((9, 0, 99), (9, 10, 40), (16, 59, 50), (17, 1, 99)): add(s, datetime(2026, 12, 24, h, m, tzinfo=CET), g)
    assert span(s, '2026-12-24', 1) == 50 and span(s, '2026-12-24', 6) is None   # 9:00 and 17:01 are outside
    s['gust'].update({'2026-12-24T10': 0, '2026-12-24T11': 0}); assert span(s, '2026-12-24', 1) is None
