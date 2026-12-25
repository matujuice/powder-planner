"""Valle d'Aosta, Alagna and Lombardia: lift, run and snow status from the resorts' own pages.
Left out because their terms or robots.txt say no: pila, crevacol, courmayeur, valmalenco."""
import datetime, html, json, re
from .net import page as get
NOW = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1))).replace(tzinfo=None)   # Italian winter time, also on a server abroad
OUT, ERR = {}, {}
# totals seen 25 Dec 2026 (lifts, runs): a page that suddenly shows something far off is a changed page, not news
TOT = {"alagna": (7, 18), "champoluc": (10, 19), "gressoney": (11, 26), "gressoney-sj": (6, 9), "antagnod": (4, 7), "estoul": (5, 9), "champorcher": (7, 15),
       "cervinia": (16, 41), "valtournenche": (9, 17), "torgnon": (7, 5), "chamois": (4, 2), "cogne": (None, 8), "lathuile": (18, 54), "livigno": (31, None), "bormio": (12, None),
       "santacaterina": (9, 18), "aprica": (15, 29), "madesimo": (11, 37), "colere": (5, 12), "montepora": (7, 24), "bobbio": (11, 18), "montecampione": (5, 7)}
MON = {m: i + 1 for i, m in enumerate("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}
MON.update({m[:3]: i for m, i in list(MON.items())})

def text(t):
    t = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", t)
    return re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", "|", t))))

def cut(x, a, b=None):
    i = x.index(a); j = x.index(b, i + len(a)) if b else None   # a lost marker raises: no number
    return x[i:j]

def pair(x, pat):
    m = re.search(pat + r"[\s|:]*(\d+)\s*\|?\s*/\s*\|?\s*(\d+)", x); return int(m[1]), int(m[2])

def count(x, op=r"apert[aoie]\b", cl=r"chius[aoie]\b"):
    o, c = (len(re.findall(r"(?i)\| \(?" + p, x)) for p in (op, cl)); return o, o + c

def dates(x):   # every "28 novembre 2026" in a text
    return [f"{y}-{MON[m.lower()]:02}-{int(d):02}" for d, m, y in re.findall(r"(?i)(\d{1,2})[°ºo]? (" + "|".join(MON) + r")\w* (\d{4})", x)]

def dmy(s): d, m, y = map(int, re.split(r"[/.-]", s)); return f"{y}-{m:02}-{d:02}"
def num(x, pat): return int(re.search(pat, x)[1])

def put(rid, url, lifts=(None, None), runs=(None, None), **v):
    tl, tr = TOT[rid]
    for (o, t), want, k in ((lifts, tl, "lifts"), (runs, tr, "runs")):
        if o is None: continue
        if not (0 <= o <= t and want and abs(t - want) <= max(2, want * .25)): raise ValueError(f"{rid} {k} {o}/{t}, expected about {want}")
        v[k + "_open"], v[k + "_total"] = o, t
    for k, hi in (("depth_valley", 400), ("depth_mountain", 700), ("last_snow_cm", 250)):
        if v.get(k) is not None and not 0 <= v[k] <= hi: raise ValueError(f"{rid} {k} {v[k]}")
    if v.get("last_snow_date") and not 0 <= (NOW.date() - datetime.date.fromisoformat(v["last_snow_date"])).days < 300: raise ValueError(rid + " snowfall date")
    if v.get("at") and not -1 <= (NOW - datetime.datetime.fromisoformat(v["at"])).days <= 3: raise ValueError(rid + " report is old: " + v["at"])
    OUT[rid] = {k: x for k, x in v.items() if x is not None} | {"url": url}

# ---- one parser per host
def monterosa():
    b = "https://monterosaski.eu"
    x = text(get(b + "/esperienze/date-di-apertura-stagione-sciistica-monterosa-ski-29318"))
    d, year = dates(cut(x, "tutti i giorni dal", "condizioni di innevamento")), re.search(r"stagione invernale Monterosa Ski (\d{4})/(\d{4})", x, re.I)
    main = (f"{year[1]}-11-28" if "Sabato 28 e domenica 29 novembre" in x else None, d[-1])
    sat = cut(x, "Brusson, Antagnod e Gressoney-Saint-Jean", "Champorcher"); cha = cut(x, "| Champorcher | 5", "Alpe di Mera")
    first = lambda s: re.sub(r".*?(\d+)/[\d/]+ (\w+ \d{4}).*", r"\1 \2", s, count=1, flags=re.S)   # "5/6/7/8 dicembre 2026"
    small = lambda s: (dates(first(s))[0], dates(s)[-1])
    for rid, p in {"alagna": "/bollettino-neve-e-piste/alagna-valsesia", "champoluc": "/bollettino-neve-e-piste/champoluc", "gressoney": "/snow-report/gressoney-lt", "antagnod": "/bollettino-neve-e-piste/antagnod",
                   "estoul": "/bollettino-neve-e-piste/brusson", "champorcher": "/bollettino-neve-e-piste/champorcher", "gressoney-sj": "/bollettino-neve-e-piste/gressoney-sj"}.items():
        def one():
            x = text(get(b + p)); o, c = main if rid in ("alagna", "champoluc", "gressoney") else small(cha if rid == "champorcher" else sat)
            m = re.search(r"Ultimo aggiornamento \| : \w+, (\S+) - (\d\d:\d\d)", x)
            x = re.sub(r"\| A (monte|valle) \| Pos", lambda m: f"| {m[1].title()} | Pos", x)   # both spellings are in use
            up, lo = cut(x, "| Monte | Pos", "| Valle | Pos"), cut(x, "| Valle | Pos", "| Impianto |")
            q = lambda s: num(s, r"Quantità \(cm\) \| (\d+)")
            c1 = re.search(r"Quantità ultima nevicata \(cm\) \| (\d+)", up); d1 = re.search(r"Ultima nevicata \| (\d+-\d+-\d{4})", up)
            put(rid, b + p, pair(x, "Impianti aperti"), pair(x, "Piste aperte"), depth_mountain=q(up), depth_valley=q(lo), last_snow_cm=c1 and int(c1[1]), last_snow_date=d1 and dmy(d1[1]), opens=o, closes=c, at=f"{dmy(m[1])}T{m[2]}")
        safe(one, rid)

def cervinia():   # impianto-status-O = open; one block per valley. Lift total includes the access cableway
    u = "https://www.cervinia.it/"; t = get(u + "impianti"); snow = {}; at = None
    try:
        x = cut(text(get(u + "meteo")), "Bollettino neve | Aggiornato il", "Pericolo valanghe")
        at = re.search(r"il (\S+) - (\d\d:\d\d)", x); at = f"{dmy(at[1])}T{at[2]}"
        snow = {n: (int(c), dmy(d)) for n, c, d in re.findall(r"\| ([^|]+) \| (\d+) cm \| (\d+/\d+/\d{4})", x)}
    except Exception as e: ERR["cervinia snow"] = repr(e)[:150]
    sites = {"cervinia": ("Breuil", "Plateau Rosa"), "valtournenche": ("Valtournenche", "La Salette"), "torgnon": (0, 0), "chamois": (0, 0)}
    blocks = re.split(r"Impianti di risalita\s*</h5>", t)
    for i, p in enumerate(blocks[1:], 1):
        lifts, _, runs = p.partition("Piste\n") if "Piste\n" in p else (lambda q: (q[0], "", (q + [""])[1]))(re.split(r"Piste\s*</h5>", p))
        name = re.search(r"</div>\s*([^<]+?)\s*</span>", lifts); rid = name and name[1].strip()
        if rid not in sites: continue
        def one():
            f = lambda s: (lambda r: (r.count("O"), len(r)))(re.findall(r"impianto-status-(\w)", s))
            s = re.sub(r"28-29 novembre 2026 \(posticipata\)", "", text(blocks[i - 1])[text(blocks[i - 1]).rindex("Apertura stagionale"):])
            d = dates(re.sub(r"Dal (\d+) all.(\d+) (\w+ \d{4})", r"\1 \3", s)); lo, up = (snow.get(n) for n in sites[rid])
            put(rid, u + "impianti", f(lifts), f(runs.split("Apertura stagionale")[0]), depth_valley=lo and lo[0], depth_mountain=up and up[0], last_snow_date=up and up[1], at=at if up else None, opens=min(d) if d else None, closes=max(d) if d else None)
        safe(one, rid)

def cogne():   # tick and cross per run; no lift status on the page
    u = "https://www.visitcogne.it/outdoor/sci-alpino-e-snowboard-nella-valle-di-cogne/"; x = text(get(u)); b = cut(x, "Denominazione", "A monte")
    up, lo = cut(x, "A monte", "a valle ("), cut(x, "a valle (", "Ultimo aggiornamento"); m = re.search(r"Ultimo aggiornamento: (\d+ \w+ \d{4}), (\d\d:\d\d)", x)
    put("cogne", u, runs=(b.count("✓"), b.count("✓") + b.count("⨉")), depth_mountain=num(up, r"\| Quantità \| (\d+) cm"), depth_valley=num(lo, r"\| Quantità \| (\d+) cm"),
        last_snow_cm=num(up, r"Quantità ultima nevicata \| (\d+)"), last_snow_date=re.search(r"Ultima nevicata \| ([\d-]{10})", up)[1], at=f"{dates(m[1])[0]}T{m[2]}")

def lathuile():   # Italian side only: the 34/37 in the page header mixes in La Rosiere
    u = "https://www.lathuile.it/"; t = get(u + "it/piste-impianti"); s = re.findall(r'accordion-item\s+la_thuile\s*"\s*data-index="(\d+)"', t); L, R = [], []
    if not 3 <= len(s) <= 7: raise ValueError("sectors changed")
    for k in s:
        c = json.loads(get(f"{u}get-impianti?locale=it&sector={k}&page=1&seasons=WINTER"))["content"]; i = c.index("Piste da sci")
        L += re.findall(r'slope-status (\w+)">', c[:i]); R += re.findall(r'slope-status (\w+)">', c[i:])
    d = dates(cut(text(t), "LA THUILE | Apertura Comprensorio", "Collegamento internazionale"))
    put("lathuile", u + "it/piste-impianti", (L.count("OPEN"), len(L)), (R.count("OPEN"), len(R)), opens=d[0], closes=d[1])

def livigno():
    u = "https://www.livigno.eu/"; t = text(get(u + "impianti-di-risalita")); a = re.findall(r"Stato attuale: \| (\w+)", t); x = text(get(u + "dati-neve")); m = re.search(r"Ultima nevicata (\d+\.\d+\.\d{4}) \| (\d+) cm", x)
    today = re.search(r"OGGI - \w+ (\d+) (\w+)", x)
    if (int(today[1]), MON[today[2]]) != (NOW.day, NOW.month): raise ValueError("livigno: snow page is not of today")
    put("livigno", u + "impianti-di-risalita", (a.count("Aperto"), len(a)), depth_mountain=num(x, r"Neve in quota \| (\d+)"), depth_valley=num(x, r"Neve in paese \| (\d+)"), last_snow_cm=int(m[2]), last_snow_date=dmy(m[1]),
        opens=dates(cut(t, "APERTURA IMPIANTI:", "CHIUSURA"))[0], closes=dates(cut(t, "CHIUSURA IMPIANTI:", "AGGIORNAMENTO"))[0])

def bormio():   # Bormio only; Cima Piazzi has its own table below. Table and header must agree
    u = "https://www.bormioski.eu/"; x = text(get(u + "info-impianti-e-piste/")); b = cut(cut(x, "Situazione impianti"), "StatoTipo", "StatoTipo"); a = count(b)
    if a != pair(x, r"Impianti: \|"): raise ValueError("table and header differ")
    x = cut(text(get(u + "bollettino-neve/")), "Tutte le nevicate stagionali", "TOTALE"); y = num(x, r"stagionali (\d{4})/")
    r = [(d, m, int(c)) for d, m, c in re.findall(r"#\d+ - (?:\d+-)?(\d+) (\w+) \| (\d+) cm", x) if int(c)]; d, m, c = r[-1]
    put("bormio", u + "info-impianti-e-piste/", a, last_snow_cm=c, last_snow_date=dates(f"{d} {m} {y + (MON[m] < 8)}")[0])

def santacaterina():
    u = "https://www.santacaterinaimpianti.it/"; x = text(get(u + "apertura-impianti-e-piste/")); d = dates(cut(text(get(u)), "APERTURA IMPIANTI | DAL", "Mappa"))
    # "APERTA DA STAZIONE INTERMEDIA" counts as open
    put("santacaterina", u + "apertura-impianti-e-piste/", count(cut(x, "NOME IMPIANTO", "salta la coda")), count(cut(x, "NOME PISTA", "NOME IMPIANTO")), opens=d[0], closes=d[1])

def aprica():
    u = "https://www.apricaonline.com/it/situazione-neve-e-piste"; x = text(get(u)); s = sorted((int(m), int(c)) for m, c in re.findall(r"\| m (\d+) \| cm (\d+)", x))
    put("aprica", u, count(cut(x, "Tipologia impianto", "Skipass Online")), count(cut(x, "Piste di discesa", "Tipologia impianto")), depth_valley=s[0][1], depth_mountain=s[-1][1])

def madesimo():
    u = "https://www.skiareavalchiavenna.it/impianti-ski/"; x = text(get(u))
    put("madesimo", u, pair(x, r"N\. impianti aperti \|"), pair(x, r"Piste aperte \|"), depth_mountain=num(x, r"Innevamento a \d+m \| (\d+)"))

def shut_today(x): return any(d == str(NOW.date()) for d in re.findall(r"\d{4}-\d\d-\d\d", x))

def colere():   # the banner "25/12/2026 IMPIANTI CHIUSI" beats the table, which stays on yesterday
    u = "https://www.colere.it/impianti"; x = text(get(u)); a, b = count(cut(x, "Tipologia", "ORARI IMPIANTI")), count(cut(x, "Difficoltà", "ACQUISTA SKIPASS"))
    if shut_today(" ".join(dmy(d) for d in re.findall(r"(\d+/\d+/\d{4}) IMPIANTI CHIUSI", x))): a, b = (0, a[1]), (0, b[1])
    put("colere", u, a, b)

def montepora():
    u = "https://www.montepora.com/impianti/"; x = text(get(u)); put("montepora", u, count(cut(x, "NOME IMPIANTO", "NOME PISTA")), count(cut(x, "NOME PISTA", "Skipass |")))

def bobbio():   # the live list showed 10 of 11 open on 25 Dec while the price page says shut that day
    b = "https://pianidibobbio.com/it/"; u = b + "ski-area/mappa/bobbio-valtorta"; x, y = text(get(u)), text(get(b + "prezzi-orari/barzio-piani-di-bobbio"))
    f = lambda k: tuple(map(int, re.search(r"(\d+) " + k + r" apert[ie] / (\d+)", x).groups())); a, r = f("impianti"), f("piste")
    if count(cut(x, "impianti aperti /", "piste aperte /")) != a: raise ValueError("bobbio: rows and total differ")
    if shut_today(" ".join(d for s in re.findall(r"([^|]*) chiusi \|", y) for d in dates(s))): a, r = (0, a[1]), (0, r[1])
    put("bobbio", u, a, r)

def montecampione():   # rows only: the counters on top are typed by hand
    u = "https://www.visitmontecampione.it/ski-area-montecampione"; x = text(get(u))
    put("montecampione", u, count(cut(x, "Prati di Preottone", "APERTURE PISTE")), count(cut(x, "APERTURE PISTE", "Prezzi Skipass")))

def safe(f, name):
    try: f()
    except Exception as e: ERR[name] = repr(e)[:150]

def test():
    def bad(**k):
        try: put("colere", "", **k)
        except ValueError: return True
    assert bad(lifts=(6, 5)) and bad(lifts=(1, 40)) and bad(lifts=(0, 0)) and bad(depth_valley=900) and bad(at="2020-01-01T10:00") and not bad(lifts=(2, 5))
    assert count("| APERTA | CHIUSO | (Aperto) | Aperture") == (2, 3) and dates("dal 5 dicembre 2026 al 1 Gen 2027") == ["2026-12-05", "2027-01-01"]
    assert pair("Impianti aperti 4 / 10", "Impianti aperti") == (4, 10)
    try: cut("abc", "zz"); assert 0
    except ValueError: pass

def read():
    for f in (monterosa, cervinia, cogne, lathuile, livigno, bormio, santacaterina, aprica, madesimo, colere, montepora, bobbio, montecampione): safe(f, f.__name__)
    return OUT, ERR
