"""Trentino, Bellunese and Dolomites: lift, run and snow status from the resorts' own pages.
Any surprise (no match, open > total, total off, odd depth) gives nothing for that resort."""
import html, re
from .net import need, page as get
MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
seen = {}

def page(u):
    if u not in seen: seen[u] = get(u)
    return seen[u]

def text(t):
    t = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", " ", t, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
def grab(rx, t):
    m = re.search(rx, t, re.S)
    if not m: raise ValueError("no match: " + rx[:50])
    return m.groups() if m.re.groups > 1 else m[1]
def iso(d):   # 22/12/2026, 22.12.2026, 04/04/27, 22 dicembre 2026
    m = re.match(r"(\d{1,2})[/. ](\w+)[/. ](\d{2,4})$", d.strip())
    mo = MONTHS.index(m[2]) + 1 if m[2] in MONTHS else int(m[2])
    return "%04d-%02d-%02d" % (int(m[3]) % 100 + 2000, mo, int(m[1]))
def lifts(o, t): return {"lifts_open": int(o), "lifts_total": int(t)}
def runs(o, t): return {"runs_open": int(o), "runs_total": int(t)}
def depth(v, m): return {"depth_valley": int(v), "depth_mountain": int(m)}

# --- one parser per host -------------------------------------------------
SKI = "https://www.ski.it/it/live/"
def ski_it():
    def tables(slug, kind):
        t = page(SKI + slug); out = []
        for k in re.split(r'<table class="default-table" id="tb-%s-' % kind, t)[1:]:
            rows = k.split("</table>")[0].split('class="py-3 tr-data"')[1:]
            out.append([(grab(r'data-state="([01])"', r) == "1", text(">" + r), re.findall(r"\d\d/\d\d/\d{4}", r)) for r in rows])
        need(len(out) == 3, "expected 3 areas"); return out, t
    L, t = tables("impianti-aperti", "lifts"); P, _ = tables("piste", "slopes")
    need("Tulot" in str(L[1]) and "Daolasa" in str(L[2]) and "Spinale" in str(L[0]), "area order changed")
    o, n = grab(r"(\d+) / (\d+) Status Impianti", text(t))
    need(int(o) == sum(r[0] for a in L for r in a) and int(n) == sum(map(len, L)), "rows differ from page total")
    s = text(page(SKI + "bollettino-neve"))
    out = {}
    for i, (rid, name) in enumerate((("campiglio", "Madonna di Campiglio"), ("pinzolo", "Pinzolo"), ("folgarida", "Folgarida Marilleva"))):
        a = [r for r in L[i] if "Zip Line" not in r[1]]   # the zip line is not a ski lift
        dates = sorted(iso(d) for r in a for d in r[2])
        out[rid] = {**lifts(sum(r[0] for r in a), len(a)), **runs(sum(r[0] for r in P[i]), len(P[i])),
                    **depth(*grab(name + r" Valle (\d+) cm " + name + r" Monte (\d+) cm", s)),
                    "last_snow_date": iso(grab(r"Data ultima nevicata: (\S+)", s)), "last_snow_cm": int(grab(r"Neve ultima nevicata: (\d+) cm", s)),
                    "opens": dates[0] if dates else None, "closes": dates[-1] if dates else None, "at": None, "url": SKI + "impianti-aperti"}
    return out

def tonale():
    u = "https://www.pontedilegnotonale.com/it/ponte-di-legno-tonale-sci/impianti/"; t = page(u); s = text(t)
    o, n = grab(r"% Impianti aperti (\d+)/(\d+)", s)
    c = re.findall(r"pagina-live-overview__row (is-open|is-closed)", t)
    need((c.count("is-open"), len(c)) == (int(o), int(n)), "rows differ from page total")
    return {"tonale": {**lifts(o, n), **runs(*grab(r"Piste Aperte (\d+)/(\d+)", s)), "at": None, "url": u}}

def peio():
    u = "https://www.skipejo.it/"; s = text(page(u)); v = u + "piste-e-impianti/impianti/"; t = page(v)
    o, n = grab(r"Impianti (\d+) su (\d+)", s); b = t[t.index("Persone/<br>"):]
    need((b.count("fa-check-square"), b.count("fa-check-square") + b.count("fas fa-times")) == (int(o), int(n)), "home and list differ")
    a, z = grab(r"Apertura impianti dal (\d+ \w+ \d{4}) al (\d+ \w+ \d{4})", text(t))
    return {"peio": {**lifts(o, n), **runs(*grab(r"Piste (\d+) su (\d+)", s)),
                     **depth(*grab(r"(\d+) cm a 1400 mt .*?(\d+) cm a 3000 mt", s)), "opens": iso(a), "closes": iso(z), "at": None, "url": v}}

def civetta():
    u = "https://skicivetta.com/it/live/neve-e-meteo"; s = text(page(u))
    m = re.search(r"Ultimo aggiornamento: (\d+ \w+ \d{4}) alle ore (\d\d:\d\d)", s); need(m, "no time")
    b = re.findall(r"Neve a valle (\d+) cm Neve in quota (\d+) cm Neve fresca 24h (\d+) cm Ultima nevicata (\d+ \w+ \d{4}).*?Rilevazione del (\d+ \w+ \d{4})", s)
    need(len(b) == 3, "expected 3 bulletins"); v, q, cm, last, when = max(b, key=lambda x: iso(x[4]))   # newest of three valleys
    return {"civetta": {**lifts(*grab(r"Impianti aperti (\d+)/(\d+)", s)), **runs(*grab(r"Piste aperte (\d+)/(\d+)", s)), **depth(v, q),
                        "last_snow_cm": int(cm), "last_snow_date": iso(last), "at": iso(m[1]) + "T" + m[2], "depth_at": iso(when), "url": u}}

def cermis():
    u = "https://www.alpecermis.it/inverno/impianti-e-piste-in-inverno/"; t = page(u)
    r = re.findall(r'<tr class="(lift|)"><td><div[^>]*data-bs-title="Impianto o pista (aperto|chiuso)"', t)
    c = lambda k: ([x for x in r if x == (k, "aperto")], [x for x in r if x[0] == k])
    (a, b), (d, e) = c("lift"), c("")
    return {"cermis": {**lifts(len(a), len(b)), **runs(len(d), len(e)), "at": None, "url": u}}

def icons(t):   # shared table layout of latemar.it and skiareasanpellegrino.it; statoND = no data, never counted as open
    L, P = [], []
    for r in t.split("<tr"):
        m = re.search(r'class="icoStato stato(Aperto|Chiuso|ND)"', r)
        if m: (L if 'class="lblImpianto"' in r else P).append(m[1])
    return {**lifts(L.count("Aperto"), len(L)), **runs(P.count("Aperto"), len(P))}
def latemar():
    u = "https://www.latemar.it/impianti-e-piste/"; t = page(u); a = {}
    for k in t.split('<span class="lblLocalita">')[1:]: a[k.split("<")[0]] = icons(k)
    need(set(a) == {"Obereggen", "Pampeago", "Predazzo"}, "areas changed")
    p = {k: a["Pampeago"][k] + a["Predazzo"][k] for k in a["Pampeago"]}   # our resort is Pampeago plus Predazzo
    return {"obereggen": {**a["Obereggen"], "at": None, "url": u}, "pampeago": {**p, "at": None, "url": u}}

def lusia():
    u = "https://www.alpelusia.it/it/inverno/live-info"; t = page(u); s = text(t)
    ro, rn, lo, ln = grab(r"Highlights (\d+)/(\d+) (\d+)/(\d+) Skipass", s)
    need(t.count('alt="Aperto"/>') == int(lo), "rows differ from page total")
    return {"lusia": {**lifts(lo, ln), **runs(ro, rn), "at": None, "url": u}}

def altabadia():
    u = "https://www.altabadia.org/it/mappa-piste-alta-badia/impianti-alta-badia"; s = text(page(u))
    m, v = grab(r"Altezza neve a monte (\d+) cm a monte Altezza neve a valle (\d+) cm", s)
    return {"altabadia": {**lifts(*grab(r"Impianti aperti (\d+) / (\d+)", s)), **depth(v, m),
                          "last_snow_date": iso(grab(r"Nevicata (\S+) Ultima nevicata", s)), "at": None, "url": u}}

def carezza():
    u = "https://carezza.it/it/impianti-di-risalita/sciare-a-carezza/neve-meteo"; s = text(page(u))
    d, v, m = grab(r"Altezze neve Ultimo aggiornamento: (\S+) (\d+) cm Valle.*?mt (\d+) cm Monte", s)
    return {"carezza": {**depth(v, m), "depth_at": iso(d), "url": u}}

def obereggen():
    u = "https://obereggen.com/en/info_service/snowinfo"; s = text(page(u))
    d, v, m = grab(r"Snow height Last updated: (\S+) (\d+) 1\.550 hm (\d+) 2\.100 hm", s)
    return {"obereggen": {**depth(v, m), "depth_at": iso(d), "depth_url": u}}

def trezinne():
    u = "https://www.dreizinnen.com/it/meteo"; s = text(page(u))
    m, mn, v, vn, d = grab(r"Altezza neve Neve fresca Stazione di montagna (\d+) cm (\d+) cm Stazione a valle (\d+) cm (\d+) cm Ultima nevicata: (\S+)", s)
    return {"trezinne": {**depth(v, m), "depth_at": iso(d), "at": None, "url": u}}   # no report date: the last snowfall they typed in is the last sign of life

def sanpellegrino():
    u = "https://www.skiareasanpellegrino.it/skiarea/piste-e-impianti/"
    return {"sanpellegrino": {**icons(page(u)), "at": None, "url": u}}

PARSERS = [ski_it, tonale, peio, civetta, cermis, latemar, lusia, altabadia, carezza, obereggen, trezinne, sanpellegrino]
def check(v):   # true only for a believable record
    for k in ("lifts", "runs"):
        o, n = v.get(k + "_open"), v.get(k + "_total")
        if n is not None and not (0 <= o <= n and 2 <= n <= 160): return False
    a, b = v.get("depth_valley"), v.get("depth_mountain")
    if b is not None and not (0 <= a <= 700 and 0 <= b <= 900 and a <= b + 50): return False
    return not (v.get("opens") and v.get("closes")) or v["opens"] < v["closes"]

def read():
    """-> ({resort: facts}, {parser: why it gave nothing}). One broken page never costs the others."""
    out, err = {}, {}
    for f in PARSERS:
        try:
            for i, v in f().items():
                need(check(v), "out of range")
                out.setdefault(i, {}).update({k: x for k, x in v.items() if x is not None})
        except Exception as e: err[f.__name__] = repr(e)[:150]
    return out, err

def test():
    global page
    real = page
    for bad in ("", "<html>site rebuilt 12/34 99 cm</html>"):
        page = lambda u: bad
        assert read()[0] == {}, "a changed page still gave numbers"
    page = lambda u: "Impianti aperti 17/22 Piste aperte 27/47 Ultimo aggiornamento: 25 dicembre 2026 alle ore 11:00" + "".join(
        f" Neve a valle {v} cm Neve in quota {q} cm Neve fresca 24h 5 cm Ultima nevicata 22 dicembre 2026 x Rilevazione del {d} dicembre 2026" for v, q, d in ((50, 60, 20), (60, 70, 22), (20, 60, 9)))
    assert civetta()["civetta"]["depth_mountain"] == 70   # newest of the three bulletins
    page = real
