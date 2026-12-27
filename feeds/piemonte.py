"""Piemonte: lift, run and snow status from the resorts' own pages. A page that changed gives nothing."""
import datetime, html, re
from .net import need, page
FIELDS = "lifts_open lifts_total runs_open runs_total depth_valley depth_mountain last_snow_cm last_snow_date opens closes at read_at url".split()
MONTHS = {m: i for i, m in enumerate("gen feb mar apr mag giu lug ago set ott nov dic".split(), 1)}
MONTHS.update({m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)})
# Season days announced on the resort's own site, read by hand 2026-12-25. Refresh each autumn.
SEASON = {"prato-nevoso": ("2026-12-05", None), "bardonecchia": ("2026-12-05", "2027-04-11"),
          "sandomenico": ("2026-12-05", None), "macugnaga": ("2026-12-26", None)}

def clean(t): return re.sub(r"(?s)<!--.*?-->", " ", t)
def text(t):
    t = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", t)
    return re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", "|", t))))
def grab(x, pat):
    m = re.search(pat, x); need(m, "marker gone: " + pat); return [int(g) for g in m.groups()]
def between(x, a, b):
    i = x.find(a); need(i >= 0, "marker gone: " + a)
    j = x.find(b, i + len(a)); need(j > 0, "marker gone: " + b); return x[i:j]
def words(x, op, cl):   # one status cell per row -> open, total
    o, c = len(re.findall(rf"\| {op}(?=\s*(?:\||$))", x)), len(re.findall(rf"\| {cl}(?=\s*(?:\||$))", x)); return o, o + c
def stamp(y, m, d, hm=None): return datetime.date(int(y), int(m), int(d)).isoformat() + (f"T{hm}" if hm else "")
def row(lifts, runs=(None, None), **k): return dict(zip(FIELDS[:4], (*lifts, *runs)), **k)

def limone(p):
    x = text(p[0]); lifts, runs = grab(x, r"IMPIANTI APERTI: \| (\d+)/(\d+)"), grab(x, r"PISTE APERTE: \| (\d+)/(\d+)")
    n = re.findall(r'toggle impianto (\w+)', p[0])[:lifts[1]]
    need(n.count("aperto") == lifts[0], "lift rows and header differ")
    lo, hi = grab(x, r"Min (\d+) cm \| Max (\d+) cm")
    a = re.search(r"Agg\. (\d+) (\w{3})\w* (\d{4}) (\d\d:\d\d)", x); need(a, "no report time")
    s = re.search(r"Ultima Nevicata (\d+)/(\d+)/(\d{4})", x)
    return {"limone": row(lifts, runs, depth_valley=lo, depth_mountain=hi, at=stamp(a[3], MONTHS[a[2].lower()], a[1], a[4]),
                          last_snow_date=stamp(s[3], s[2], s[1]) if s else None)}

def prato(p):   # one page, two resorts: rows are grouped by place
    x = text(p[0]); x = x[x.index("Fonte Feratel"):]
    lifts, runs = between(x, "| 01 | Impianti", "| 02 | Piste"), between(x, "| 02 | Piste", "| 03 |")
    out = {}
    for rid, a, b in (("prato-nevoso", "Prato Nevoso", "| Frabosa |"), ("frabosa", "| Frabosa |", None)):
        L, R = (between(s + " \x00", a, b or "\x00") for s in (lifts, runs))
        l, r = words(L, "Aperto", "Chiuso"), words(R, "Aperta", "Chiusa")
        need([l[1]] == grab(L, r"(\d+) impianti") and [r[1]] == grab(R, r"(\d+) piste"), "row count differs")
        out[rid] = row(l, r)
    need([sum(o["lifts_open"] for o in out.values()), sum(o["lifts_total"] for o in out.values())] == grab(x, r"Impianti aperti \| (\d+)[ |]*/ (\d+)"), "sum differs")
    y = text(p[0]); m = re.search(r"Ultima variazione \| (\d+)/(\d+)/(\d{4}) · (\d\d:\d\d)", y); need(m, "no report time")
    for o in out.values(): o["at"] = stamp(m[3], m[2], m[1], m[4])
    # ponytail: the page gives one ground figure without a height, kept out of valley/mountain
    return out

def artesina(p):   # the same page repeats Prato Nevoso and Frabosa further down: a spare source for them
    t = clean(p[0]); i, k = t.find("IMPIANTI APERTI:"), t.find("PISTE APERTE:"); n = t.find("Tipo:", k); need(0 < i < k < n, "sections gone")
    lt, rt = t[i:k], t[k:n]
    cells = lambda s: [m == "checked" for m in re.findall(r"images_artesina/(checked|unchecked)\.png", s)]
    l, r = cells(lt), cells(rt)
    need([sum(l)] == grab(lt, r"APERTI: (\d+)") and [sum(r)] == grab(rt, r"APERTE: (\d+)"), "ticks and header differ")
    m = re.search(r"Ultima Variazione: (\d+)\.(\d+)\.(\d{4}) - (\d\d:\d\d)", t); need(m, "no report time")
    x = text(t); lo, hi = grab(x, r"Neve: (\d+)-(\d+) cm")
    f = re.search(r"Ultima nevicata: (\d+)\.(\d+)\.(\d{4}) - (\d+)-(\d+) cm", x)
    return {"artesina": row((sum(l), len(l)), (sum(r), len(r)), depth_valley=lo, depth_mountain=hi, at=stamp(m[3], m[2], m[1], m[4]),
                            last_snow_date=stamp(f[3], f[2], f[1]) if f else None, last_snow_cm_range=[int(f[4]), int(f[5])] if f else None)}

def prali(p):
    x = text(p[0]); lifts, runs = grab(x, r"\| Impianti \| (\d+)/(\d+) \| (?:\d+/\d+ \| )?aperti"), grab(x, r"\| Piste \| (\d+)/(\d+) \| aperte")   # the second pair is some of the same lifts
    need(words(between(x, "| aperti | ✕ |", "| aperte | Area"), "Aperto", "Chiuso") == tuple(lifts), "lift rows and header differ")
    v = {}
    for k, place in (("depth_mountain", "Bric Rond"), ("depth_valley", "Malzat")):
        v[k] = grab(between(x, "| Neve al suolo | misurata", "| Ovunque" if "| Ovunque" in x else "Nevicate previste"), rf"(\d+) \| cm \| {place}")[0]
    m = re.search(r"Stato aggiornato \| (\d+) (\w{3})\w* alle (\d\d:\d\d)", x); need(m, "no report time")
    now = datetime.date.today(); mo = MONTHS[m[2].lower()]
    return {"prali": row(lifts, runs, at=stamp(now.year - (mo > now.month), mo, m[1], m[3]), **v)}

def bardonecchia(p):
    r = re.findall(r'<tr>\s*<td>[^<]+</td>\s*<td>\s*<img[^>]*alt="(\w+)"', between(p[0], 'id="lifts-section"', "<footer") if "<footer" in p[0] else p[0])
    need(set(r) <= {"LBL_APERTO", "LBL_CHIUSO"}, "unknown status " + str(set(r)))
    return {"bardonecchia": row((r.count("LBL_APERTO"), len(r)))}

def macugnaga(p):   # Belvedere only: Monte Moro lists no lifts while its cableway is shut
    i = p[0].find("Stato Impianti"); j = p[0].find("Stato Impianti", i + 9); need(0 < i < j, "sections gone")
    a, _, b = p[0][i:j].partition("Stato Piste")
    rows = lambda s: re.findall(r'item-name">\s*([^<]+?)\s*</div>\s*<div class="[^"]*">\s*<span class="status-dot (\w+)', s)
    l, r = rows(a), [q for q in rows(b) if re.match(r"[A-Z] - ", q[0])]
    need({s for _, s in l + r} <= {"open", "close"}, "unknown status")
    return {"macugnaga": row((sum(s == "open" for _, s in l), len(l)), (sum(s == "open" for _, s in r), len(r)))}

def sandomenico(p):
    x = text(p[0]); lifts, runs = grab(x, r"\| Impianti \| (\d+)/(\d+) Aperti"), grab(x, r"\| Piste \| (\d+)/(\d+) Aperti")
    need(words(between(x, "Stato impianti", "Stato piste"), "Aperto", "Chiuso") == tuple(lifts), "lift rows and header differ")
    v = [grab(x, rf"{k}: \| (\d+)")[0] for k in ("NEVE IN PAESE", "NEVE DOSSO")]
    return {"sandomenico": row(lifts, runs, **snow(v))}

def domobianca(p):   # the coloured dots live in a style file, so the total is the number of listed lifts
    x = text(p[0]); names = re.findall(r"\| (?:[A-Z]\. )?(?:SEGGIOVIA|SCIOVIA|TAPPETO) [^|]+", between(x, "Apertura Impianti", "Apertura Piste"))
    v = [grab(x, rf"{k}: \| (\d+)")[0] for k in ("NEVE A VALLE", "NEVE A MONTE")]
    return {"domobianca": row((grab(x, r"IMPIANTI APERTI: \| (\d+)")[0], len(names)), (grab(x, r"PISTE APERTE: \| (\d+)")[0], None), **snow(v))}

def snow(v):   # 0 everywhere is an unfilled form as often as bare ground: say nothing
    return dict(zip(("depth_valley", "depth_mountain"), v)) if any(v) else {}

# total lifts (low, high) and runs seen in December 2026: outside means the page now counts something else
SITES = [
    (limone, ["https://riservabianca.it/info"], {"limone": (15, 19, 40, 50)}),
    (prato, ["https://pratonevoso.com/inverno/live/aperture/"], {"prato-nevoso": (4, 7, 12, 18), "frabosa": (6, 8, 11, 16)}),
    (artesina, ["https://www.artesina.it/page.asp?pg=mondoleski"], {"artesina": (9, 13, 22, 36)}),
    (prali, ["https://www.praliskiarea.com/"], {"prali": (4, 7, 9, 18)}),
    (bardonecchia, ["https://www.bardonecchiaski.com/it/live-info/impianti-invernali-aperti"], {"bardonecchia": (15, 24, 0, 0)}),
    (macugnaga, ["https://macugnagamonterosaski.com/impianti/"], {"macugnaga": (3, 9, 6, 16)}),
    (sandomenico, ["https://www.san-domenico.com/inverno/info-live/situazione-impianti/"], {"sandomenico": (5, 8, 15, 22)}),
    (domobianca, ["https://www.domobianca365.it/inverno/ticket-aperture/"], {"domobianca": (8, 10, 0, 0)}),
]

def check(rid, v, lim):
    for o, t, lo, hi in (("lifts_open", "lifts_total", *lim[:2]), ("runs_open", "runs_total", *lim[2:])):
        need(v[t] is None or (lo <= v[t] <= hi and 0 <= v[o] <= v[t]), f"{rid} {t} out of range: {v[o]}/{v[t]}")
    a, b = v.get("depth_valley"), v.get("depth_mountain")
    need(all(d is None or 0 <= d <= 600 for d in (a, b)), rid + " depth out of range")

def parse(site, pages):
    fn, urls, lim = site; out = fn(pages); need(set(out) == set(lim), "resort missing")
    for rid, v in out.items():
        check(rid, v, lim[rid]); v["opens"], v["closes"] = SEASON.get(rid, (None, None)); v["url"] = urls[0]
    return out

def read():
    """-> ({resort: facts}, {parser: why it gave nothing}). One broken page never costs the others."""
    out, err = {}, {}
    for s in SITES:
        try: out.update(parse(s, [page(u) for u in s[1]]))
        except Exception as e: err[s[0].__name__] = repr(e)[:150]
    return out, err

def test():
    x = '<p>IMPIANTI APERTI:</p><b>1</b>/<b>16</b>'
    for s in SITES:   # an empty or rebuilt page must give nothing
        for bad in ("", x, "<html>site rebuilt 12/34 99 cm</html>"):
            try: parse(s, [bad]); raise SystemExit("not caught: " + s[0].__name__)
            except (ValueError, KeyError): pass
    r = lambda n, st: f'<tr><td>{n}</td><td><img alt="{st}"></td></tr>'
    page_ = '<div id="lifts-section">' + ''.join(r(f'L{i}', 'LBL_APERTO' if i < 12 else 'LBL_CHIUSO') for i in range(17)) + '<footer>'
    assert parse(SITES[4], [page_])["bardonecchia"]["lifts_open"] == 12
