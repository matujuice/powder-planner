# Writes lifts.json: today's open lifts per resort from the OnTheSnow Italy ski report. Run by .github/workflows/lifts.yml.
import json, re, sys, urllib.request
from datetime import datetime, timezone

# our resort id -> OnTheSnow slug (checked by hand 2026-12-20); klausberg and marmolada are not listed there
SLUG = dict(limone='limone-piemonte', **{'prato-nevoso': 'prato-nevoso'}, artesina='artesina-mondole-ski', frabosa='frabosa-soprana-mondole-ski',
  garessio='garessio-2000', prali='prali', sestriere='sestriere', sauze='sauze-doulx', sansicario='sansicario', claviere='claviere',
  pragelato='pragelato', bardonecchia='bardonecchia', bielmonte='bielmonte', alagna='alagna-valsesia-monterosa-ski', macugnaga='macugnaga',
  sandomenico='san-domenico-di-varzo', domobianca='domobianca', cervinia='cervinia-breuil', valtournenche='valtournenche', torgnon='torgnon',
  chamois='chamois', champoluc='champoluc-monterosa-ski', gressoney='gressoney-la-trinite-monterosa-ski',
  **{'gressoney-sj': 'gressoney-saint-jean-monterosa-ski'}, antagnod='antagnod', estoul='brusson', champorcher='champorcher', pila='pila',
  cogne='cogne', lathuile='la-thuile', courmayeur='courmayeur', crevacol='saint-rhemy-crevacol', livigno='livigno', bormio='bormio',
  santacaterina='santa-caterina', aprica='aprica', madesimo='madesimo', valmalenco='chiesa-valmalenco', tonale='pontedilegno-tonale-adamello-ski',
  foppolo='foppolo-carona-brembo-ski', colere='colere', montepora='presolana-monte-pora', spiazzi='spiazzi-di-gromo', bobbio='bobbio-valtorta',
  montecampione='montecampione-bovegno', campiglio='madonna-di-campiglio', pinzolo='pinzolo', folgarida='folgarida-marilleva', peio='pejo',
  paganella='andalo-fai-della-paganella', folgaria='alpe-cimbra', bondone='monte-bondone', sanmartino='san-martino-di-castrozza-passo-rolle',
  cermis='cavalese-alpe-cermis', pampeago='pampeago-predazzo-obereggen', canazei='canazei-belvedere',
  campitello='campitello-di-fassa-col-rodella-sellajoch', ciampac='alba-ciampac', sanpellegrino='falcade-passo-san-pellegrino',
  lusia='moena-alpe-lusia-bellamonte', obereggen='pampeago-predazzo-obereggen', carezza='carezza-karersee', gardena='val-gardena',
  siusi='alpe-di-siusi-seiser-alm', altabadia='alta-badia', kronplatz='plan-de-corones-kronplatz', trezinne='3-zinnen-dolomites',
  plose='plose-bressanone', gitschberg='gitschberg-maranza-jochtal-valles', speikboden='funivie-speikboden-berg-speikboden',
  racines='racines-giovo', merano2000='merano-2000-meran-2000', senales='val-senales-schnals', solda='solda-sulden', watles='watles',
  schoeneben='malga-san-valentino-haideralm', cortina='cortina-dampezzo', arabba='arabba-marmolada', civetta='comprensorio-ski-civetta')

def parse(html):
    # the report table is in the page's Next.js data: {"id","path":"$ref","flag","opens","lo","lt",...}; path points to {"slug":...}
    flight = ''.join(json.loads('"' + c + '"') for c in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', html))
    rows = {m[1]: m[2] for m in re.finditer(r'^([0-9a-f]+):(\{.*)$', flight, re.M)}
    out = {}
    # path was a "$ref" to another row until 2026-12-22, an inline object since: take both
    for m in re.finditer(r'\{"id":"[^"]*","(?:name|path)":', flight):
        try: t = json.JSONDecoder().raw_decode(flight, m.start())[0]
        except ValueError: continue
        p = t.get('path')
        if isinstance(p, str) and p.startswith('$') and p[1:] in rows: p = json.loads(rows[p[1:]])
        if 'lo' in t and isinstance(p, dict) and 'slug' in p:
            slug = p['slug']
            out[slug] = [t['lo'] or 0, t['lt'] or 0, t['flag'], t['opens'], t['base'], t['summit'], t['d24'], t['d48'], t['d72'], t['ro'], t['rt'], t['upd']]
            # flag 1 open, 2 closed, 4 weekends only; base/summit depth and d24/48/72 new snow in cm; ro/rt runs open/total; upd report time
    return out

if __name__ == '__main__':
    req = urllib.request.Request('https://www.onthesnow.com/italy/skireport', headers={'User-Agent': 'powder-planner/1.0 (personal ski planner)'})
    ots = parse(urllib.request.urlopen(req, timeout=60).read().decode('utf-8'))
    if len(ots) < 100: sys.exit(f'only {len(ots)} resorts parsed: page layout changed? lifts.json left as it was')
    miss = [k for k, s in SLUG.items() if s not in ots]
    if miss: print('not in report:', miss)
    r = {k: ots[s] for k, s in SLUG.items() if s in ots}
    json.dump({'at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'r': r}, open('lifts.json', 'w'), separators=(',', ':'))
    print(len(r), 'resorts written')
