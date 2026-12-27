# Writes lifts.json, run by .github/workflows/lifts.yml a few times a day:
#   r = lifts, runs, season and base per resort: Open Data Hub, else the resort's own page, else LiftRadar (CC BY 4.0, https://liftradar.eu/api)
#   s = snow that really fell, g = today's highest gust, both from the nearest measuring station; pass = passes shut in Alto Adige
#   k = yesterday's forecast against the station, added up per resort (the page corrects the snow forecast with it once there are 21 days)
# Sites whose terms or robots.txt forbid it are never read. Needs pdftotext (poppler-utils) for the Valle d'Aosta stations.
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit
from feeds import hub, net, piemonte, snow, trentino, valle, wind

# our resort id -> LiftRadar id (checked by hand 2026-12-25); garessio, pragelato and antagnod are not listed there
IDS = dict(limone='riserva-bianca', artesina='artesina', frabosa='frabosa-soprana', prali='prali', sestriere='sestriere', sauze='sauze-d-oulx',
  sansicario='sansicario', claviere='claviere', bardonecchia='bardonecchia', bielmonte='bielmonte', macugnaga='macugnaga',
  sandomenico='san-domenico', domobianca='domobianca', torgnon='torgnon', chamois='chamois', estoul='brusson', champorcher='champorcher',
  pila='pila', cogne='cogne', lathuile='la-thuile', courmayeur='courmayeur', crevacol='crevacol', livigno='livigno', bormio='bormio',
  santacaterina='santa-caterina-valfurva', aprica='aprica', madesimo='madesimo', valmalenco='valmalenco', tonale='pontedilegno-tonale',
  foppolo='foppolo-carona', colere='colere', montepora='monte-pora', spiazzi='spiazzi-di-gromo', bobbio='piani-di-bobbio',
  montecampione='montecampione', campiglio='madonna-di-campiglio', pinzolo='pinzolo', folgarida='folgarida-marilleva', peio='peio',
  paganella='paganella', folgaria='folgaria', bondone='monte-bondone', sanmartino='san-martino-di-castrozza', obereggen='obereggen',
  carezza='carezza', gardena='val-gardena', siusi='seiser-alm', altabadia='alta-badia', kronplatz='kronplatz', trezinne='3-zinnen-dolomiten',
  plose='plose', gitschberg='gitschberg-jochtal', klausberg='klausberg', speikboden='speikboden', racines='ratschings-jaufen',
  merano2000='meran-2000', senales='schnalstal', solda='sulden', watles='watles', schoeneben='schoeneben-haideralm', cortina='cortina-d-ampezzo',
  civetta='civetta', **{'prato-nevoso': 'prato-nevoso', 'gressoney-sj': 'gressoney-saint-jean'})
# LiftRadar has these as one area, we have them apart: its lifts by name, first match wins, so a shut valley never looks open
SPLIT = {
  'breuil-cervinia': [('valtournenche', r'Salette|Bec Carre|Gran Sometta|Becca d|Du Col|Motta|Desert'), ('cervinia', '')],
  'monterosa-ski': [('alagna', r'ALAGNA|PIANALUNGA|WOLD|CIMALEGNA'), ('gressoney', r'SANTANNA|STAFAL|MOOS|GABIET|SEEHORN|JOLANDA|INDREN'), ('champoluc', '')],
  'arabba-marmolada': [('marmolada', r'Serauta'), ('arabba', '')],
  'val-di-fiemme': [('cermis', r'Cermis|Cavalese|Laresi|Costabella|Lagorai|Pr\S*\s+Fior'), ('pampeago', '')],
  'alpe-lusia-san-pellegrino': [('lusia', r'Lusia|Le Cune|Lastè|Valbona|Piavac'), ('sanpellegrino', '')],
  'val-di-fassa': [('ciampac', r'Ciampac |Ciampac$|Brunech|Roseal|Buffaure|Valvacin|Baite|Orsa'), ('campitello', r'Rodella|Grohmann|Norei|Salei|Gherdecia|Toè'), ('canazei', r'Pecol|Rossi|Belvedere|Becé|Rocca|Pordoi|Kristiania|Lin$|Geiger')],
}

def split(area, lifts):
    out = {}
    for l in lifts:
        k = next((k for k, rx in SPLIT[area] if re.search(rx, l['name'])), None)
        if k and l['status'] != 'unknown':
            o, t = out.get(k, (0, 0)); out[k] = (o + (l['status'] == 'open'), t + 1)
    return out

# season days for places without a readable report, by hand from their own news 2026-12-25; refresh each autumn
SEASON = dict(pragelato=('2026-12-26', '2027-03-14'), domobianca=('2026-12-23', '2027-03-28'), foppolo=('2026-12-19', None), colere=('2026-12-04', '2027-04-19'),
  spiazzi=('2026-12-26', None), montecampione=('2026-12-05', None))
# base LiftRadar copies from a neighbour, or that is weeks old (checked against the resorts and stations 2026-12-25)
BADBASE = 'prali valtournenche cervinia campiglio sanmartino pampeago lusia crevacol plose carezza obereggen trezinne'.split()

def row(x, o, t, src, runs=True):
    s = x['snow']; sl = x['slopes'] if runs else {}
    return dict(lifts_open=o, lifts_total=t, depth_valley=s['valley_cm'], depth_mountain=s['mountain_cm'], runs_open=sl.get('open'), runs_total=sl.get('total'), at=x['checked_at'], src=src)

def build(index, get):
    # sources to credit; the avalanche services are credited on their own
    src = lambda x: {re.sub(r'https?://(www\.)?|/$', '', s['url']) for s in x['source_details']['conditions'] if not re.search('avalanche|aineva|meteo', s['url'])}
    by = {x['id']: x for x in index['resorts'] if x['country'] == 'it'}; r = {}; miss = []
    for k, i in IDS.items():
        x = by.get(i)
        if not x: miss.append(k); continue
        if x['status'] == 'no_report': continue
        if not x['lifts']['open']: # shut: some sources still show last spring's page, so believe only a fresh one
            u = get(f'it/{i}.json').get('lifts_updated_at')
            if u and datetime.fromisoformat(index['generated_at']) - datetime.fromisoformat(u) > timedelta(days=7): continue
        r[k] = row(x, x['lifts']['open'], x['lifts']['total'], src(x))
    for a in SPLIT:
        x = by.get(a)
        if not x or x['status'] == 'no_report': miss += [] if x else [a]; continue
        got = split(a, get(f'it/{a}.details.json')['lifts'])
        for k, _ in SPLIT[a]:
            if k in got: r[k] = row(x, *got[k], src(x), False)
            else: miss.append(k)
    return r, miss

def merge(rid, h, w, l, old, now):
    """hub, web site and LiftRadar facts of one resort -> (row, where the lifts came from). Lifts and runs always come from one source together."""
    if w and w.get('at') and now.date() - date.fromisoformat(w['at'][:10]) > timedelta(days=3): w = {k: v for k, v in w.items() if k[:4] not in ('lift', 'runs')}   # a page nobody touched for days does not know today's lifts
    a = next(((n, x) for n, x in (('hub', h), ('web', w), ('lr', l)) if x and x.get('lifts_open') is not None), (None, {}))
    x = a[1] or next((x for x in (w,) if x and x.get('runs_open') is not None), {})
    stale = w and w.get('depth_at') and now.date() - date.fromisoformat(w['depth_at'][:10]) > timedelta(days=14)
    b = {} if stale else next((y for y in (w, h, None if rid in BADBASE else l) if y and y.get('depth_mountain')), {})
    d = SEASON.get(rid, (None, None))
    opens, closes = (next((y[k] for y in (w, h) if y and y.get(k)), z) for k, z in zip(('opens', 'closes'), d))
    n = [x.get(k) for k in ('lifts_open', 'lifts_total')]; m = [x.get(k) for k in ('runs_open', 'runs_total')]
    at = x.get('at') if a[0] == 'lr' else now.isoformat(timespec='minutes')
    # many pages show the live state: before the first lift and after the last one everything reads "shut". A lower number read then never replaces today's daytime one
    # (in the morning yesterday's), and a 0 is unknown rather than closed
    t = datetime.fromisoformat(at).astimezone(now.tzinfo)
    if not (t.date() == now.date() and 9.5 <= t.hour + t.minute / 60 < 15):
        o = datetime.fromisoformat(old[11]).astimezone(now.tzinfo) if old and old[0] is not None else None
        if o and (n[0] or 0) <= old[0] and (o.date() == now.date() or old[0] and now.hour < 10 and now - o < timedelta(hours=36)): n, m, at = old[:2], old[9:11], old[11]
        elif not n[0]: n[0] = None
    if not (any(v is not None for v in n + m) or b or opens): return None, None
    since = old[2] if old and old[:2] + old[9:11] == n + m and isinstance(old[2], str) else str(now.date())
    # the resort's own last snowfall; when its page can't be read the earlier one stays, it carries its date
    f = next(([y['last_snow_cm'], y['last_snow_date']] for y in (w, h) if y and y.get('last_snow_cm') and y.get('last_snow_date') and y['last_snow_date'] <= str(now.date())), old[6:8] if old else [None, None])
    # [lifts open, total, same numbers since, season opens, valley cm, mountain cm, last snowfall cm, its day, -, runs open, runs total, read at, season closes]
    return [*n, since, opens, b.get('depth_valley'), b.get('depth_mountain'), *f, None, *m, at, closes], a[0]

def third(n, o):
    """a snow row whose feed goes back two days only (Veneto): the third day comes from the row written before, today's or yesterday's"""
    if o and n[1] is not None and n[2] is not None and n[3] is None and o[2] is not None:
        d = (date.fromisoformat(n[0][:10]) - date.fromisoformat(o[0][:10])).days
        if d == 0 and o[3] is not None: n[3] = round(n[2] + max(0, o[3] - o[2]), 1)
        elif d == 1: n[3] = round(max(n[2], n[1] + o[2]), 1)
    return n

def check(k, day, fc, s, g):
    """add one day to the running comparison: k[id] = [days, forecast cm, measured cm, mean miss cm x days, wind days, gust forecast minus measured, miss]"""
    for rid, (f, gust) in fc.items():
        c = k['r'].setdefault(rid, [0] * 7); x, w = s.get(rid), g.get(rid)
        if x and x['match'] == 'good' and x.get('new24') is not None and x['at'][:10] == str(day): c[0] += 1; c[1] += f; c[2] += x['new24']; c[3] += abs(f - x['new24'])
        if w and w['yday'] is not None and gust is not None: c[4] += 1; c[5] += gust - w['yday']; c[6] += abs(gust - w['yday'])
        k['r'][rid] = [round(v, 1) for v in c]
    k['d'] = str(day)

def forecast(day):
    """what the forecast said a day ahead: {id: (snow in the 24 h to 9:00 of that day, highest gust 9-17 the day before)}"""
    q = dict(hourly='snowfall_previous_day1,wind_gusts_10m_previous_day1', timezone='Europe/Rome', past_days=2, forecast_days=1)
    a = net.getj('https://previous-runs-api.open-meteo.com/v1/forecast', {**{k: ','.join(str(r[f]) for r in net.RESORTS) for k, f in (('latitude', 'lat'), ('longitude', 'lon'), ('elevation', 'elev'))}, **q})
    out = {}
    for r, x in zip(net.RESORTS, a):
        h = x['hourly']; i = h['time'].index(f'{day}T09:00'); sn, gu = h['snowfall_previous_day1'][i - 23:i + 1], h['wind_gusts_10m_previous_day1'][i - 23:i - 15]
        if None not in sn: out[r['id']] = sum(sn), None if None in gu else (lambda g: 25 + g / 2 if g > 50 else g)(max(gu))   # as the page does
    return out

def test():
    T = '2026-12-24T13:44:41+01:00'
    X = lambda i, s, o: {'id': i, 'country': 'it', 'status': s, 'lifts': {'open': o, 'total': 9}, 'slopes': {'open': 1, 'total': 2}, 'checked_at': T,
      'snow': {'valley_cm': 5, 'mountain_cm': 10}, 'source_details': {'conditions': [{'url': 'https://www.a.it/'}, {'url': 'https://bollettini.aineva.it/'}]}}
    upd = {'chamois': '2026-04-07T08:00:00+02:00', 'frabosa-soprana': '2026-12-24T09:00:00+01:00'}
    lift = lambda n, s: {'name': n, 'status': s}
    get = lambda p: {'lifts': [lift('Serauta- P.Rocca', 'closed'), lift('Burz', 'open'), lift('Padon', 'unknown')]} if 'details' in p else {'lifts_updated_at': upd[p[3:-5]]}
    r, _ = build({'generated_at': T, 'resorts': [X('livigno', 'open', 7), X('colere', 'no_report', 0), X('chamois', 'closed', 0), X('frabosa-soprana', 'closed', 0), X('arabba-marmolada', 'open', 8)]}, get)
    assert set(r) == {'livigno', 'frabosa', 'marmolada', 'arabba'}, r # no report and last spring's "closed" stay unknown
    assert r['frabosa']['lifts_open'] == 0 and r['marmolada']['lifts_open'] == 0 and r['arabba']['lifts_total'] == 1 and r['arabba']['src'] == {'a.it'}
    now = datetime.fromisoformat(T); l = r['livigno']; w = dict(lifts_open=3, lifts_total=9, opens='2026-12-01'); h = dict(lifts_open=4, lifts_total=9, depth_mountain=60, depth_valley=20)
    m, k = merge('livigno', None, w, l, None, now); assert k == 'web' and m[:6] == [3, 9, '2026-12-24', '2026-12-01', 5, 10] and m[9] is None # own page first, base from the next source that has one
    assert merge('livigno', h, w, l, [4, 9, '2026-12-20', *[None] * 10], now)[0][:6] == [4, 9, '2026-12-20', '2026-12-01', 20, 60] # same numbers since the 20th
    assert merge('prali', None, {**w, 'at': '2026-12-20T06:37'}, l, None, now)[0][0] == 7 and merge('prali', None, {**w, 'at': '2026-12-23T06:37'}, l, None, now)[0][0] == 3
    f = dict(last_snow_cm=25, last_snow_date='2026-12-21'); assert merge('livigno', None, {**w, **f}, l, None, now)[0][6:8] == [25, '2026-12-21'] == merge('livigno', None, w, l, [*m[:6], 25, '2026-12-21', *m[8:]], now)[0][6:8]
    o = [6, 9, '2026-12-20', *[None] * 6, 12, 20, T, None]; shut = dict(lifts_open=0, lifts_total=9); late = lambda **k: merge('livigno', None, shut, None, o, now + timedelta(**k))[0]
    assert late(hours=2)[:3] == o[:3] and late(hours=2)[9:12] == o[9:12] and late(hours=0)[0] == 0 and late(hours=21)[0] == 0 # 15:44 keeps the day's number; 13:44 and the next 10:44 do not
    assert late(hours=19)[0] == 6 and late(hours=26)[0] is None and late(hours=43)[0] is None # next 8:44: yesterday's; next 15:44: not yesterday's; 8:44 after two days: unknown, not closed
    o = [0, *o[1:]]; assert late(hours=2)[0] == 0 and late(hours=19)[0] is None # shut at noon stays shut that day only
    assert merge('carezza', h, dict(depth_mountain=50, depth_at='2026-11-23'), l, None, now)[0][5] is None and merge('plose', None, None, l, None, now)[0][5] is None # a month-old base is no base
    assert merge('garessio', None, None, None, None, now) == (None, None) and merge('spiazzi', None, None, None, None, now)[0][3] == '2026-12-26'
    s = lambda d, *v: [f'2026-12-{d}T09:00', *v]; assert [third(s(25, 5, 7, None), o)[3] for o in (s(25, 5, 6, 20), s(24, 2, 12, 12), s(23, 2, 12, 12), None)] == [21, 17, None, None] and third(s(25, 5, 7, 9), s(24, 2, 12, 12))[3] == 9
    c = {'r': {}}; check(c, '2026-12-24', {'livigno': (10, 50), 'x': (1, 1)}, {'livigno': dict(match='good', new24=6, at='2026-12-24T08:00')}, {'livigno': dict(yday=40)})
    assert c == {'r': {'livigno': [1, 10, 6, 4, 1, 10, 10], 'x': [0] * 7}, 'd': '2026-12-24'}, c
    for m in (piemonte, valle, trentino, hub, snow, wind): m.test()
    print('lifts ok')

def main():
    lr = lambda p: net.getj('https://liftradar.eu/json/' + p)
    try: old = json.load(open('lifts.json'))
    except (OSError, ValueError): old = {}
    with ThreadPoolExecutor() as ex: # different hosts side by side; feeds/net.py keeps one request a second per host
        jobs = {n: ex.submit(f) for n, f in dict(lr=lambda: build(lr('index.json'), lr), hub=hub.read, piemonte=piemonte.read, valle=valle.read, trentino=trentino.read, snow=snow.read, wind=wind.read, passes=hub.passes).items()}
    def got(n, empty):
        try: return jobs[n].result()
        except Exception as e: print(n, 'gave nothing:', repr(e)[:200]); return empty
    L, miss = got('lr', ({}, [])); print('not on LiftRadar:', miss)
    H, W, S, G = (got(n, ({}, {})) for n in ('hub', 'piemonte', 'snow', 'wind')); web = dict(W[0])
    for n in ('valle', 'trentino'): x = got(n, ({}, {})); web.update(x[0]); W[1].update(x[1])
    for n, x in (('hub', H), ('sites', W), ('snow', S), ('wind', G)):
        if x[1]: print(n, 'skipped:', x[1])
    now = datetime.now(timezone(timedelta(hours=1))); r = {}; came = {}
    for x in net.RESORTS:
        i = x['id']; m, k = merge(i, H[0].get(i), web.get(i), L.get(i), old.get('r', {}).get(i), now)
        if m: r[i] = m; came[i] = k
    n = sum(m[0] is not None for m in r.values()); print(n, 'resorts with lifts', {k: list(came.values()).count(k) for k in set(came.values())}, sum(m[5] is not None for m in r.values()), 'with base')
    if n < 40: sys.exit('too few: lifts.json left as it was')
    k = old.get('k') or {'r': {}}; day = now.date()
    if k.get('d') != str(day) and now.hour >= 9 and S[0]:
        try: check(k, day, forecast(day), S[0], G[0])
        except Exception as e: print('forecast check skipped:', repr(e)[:200])
    src = {re.sub('^www[.]', '', urlsplit(web[i]['url']).netloc) for i in web if i in r and i not in H[0]}.union(*(L[i]['src'] for i, c in came.items() if c == 'lr'))
    json.dump({'at': now.isoformat(timespec='seconds'), 'src': sorted(src), 'r': r,
        's': {**old.get('s', {}), **{i: third([x['at'][:16], x.get('new24'), x.get('new48'), x.get('new72'), x.get('depth') and round(x['depth']), x['elev_m'], x['dist_km'], int(x['match'] == 'good'), x['station']], old.get('s', {}).get(i)) for i, x in S[0].items()}},   # dated, so an earlier reading may stay when a network is down
        'g': {i: [x['today'], x['elev_m'], x['dist_km'], x['station']] for i, x in G[0].items() if x['today'] is not None},
        'pass': got('passes', []), 'k': k}, open('lifts.json', 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)

if __name__ == '__main__': test() if sys.argv[1:] == ['test'] else main()
