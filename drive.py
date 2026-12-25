"""Build drive.json: seconds by car from each city to each resort, {city: {resort id: s}},
and route.json: what the page needs to do the same sum for a typed address (trips() in index.html).

Run again after editing resorts.json or cities.json: python drive.py
OSRM ignores winter closures, so any leg that crosses a pass in CLOSED is dropped
and the trip is rebuilt from legs between HUBS on roads that stay open.
"""
import json, math, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
load = lambda f: json.load(open(os.path.join(HERE, f), encoding="utf-8"))

HUBS = {  # lat, lon
    "Colico": (46.1350, 9.3750),
    "Tirano": (46.2160, 10.1690), "Edolo": (46.1790, 10.3300), "Bormio": (46.4660, 10.3700),
    "Bolzano": (46.4830, 11.3350), "Glorenza": (46.6710, 10.5560),
    "Lecco": (45.8560, 9.3970),
    "St. Moritz": (46.4900, 9.8400), "Zernez": (46.6990, 10.0930),
}
CLOSED = {  # normally shut from late autumn to spring
    "Stelvio": (46.5286, 10.4531), "Umbrail": (46.5417, 10.4336), "Gavia": (46.3436, 10.4875),
    "Mortirolo": (46.2479, 10.2976), "Forcola di Livigno": (46.4408, 10.0575),
    "San Marco": (46.0475, 9.6233), "Vivione": (46.0366, 10.1989), "Crocedomini": (45.9086, 10.4103),
    "Manghen": (46.1753, 11.4394), "Giovo": (46.8394, 11.3211), "Pennes": (46.8186, 11.4406),
    "Erbe": (46.6756, 11.8147), "Rombo": (46.9056, 11.0967), "Stalle": (46.8878, 12.2000),
    "Spluga": (46.5053, 9.3303), "Finestre": (45.0717, 7.0533), "San Carlo": (45.7475, 6.9914),
    "Piccolo San Bernardo": (45.6803, 6.8836), "Moncenisio": (45.2603, 6.9008),
}
# where cars go, for resorts whose point in resorts.json sits up on the slopes
BASE = {
    "limone": (44.2020, 7.5760), "alagna": (45.8512, 7.9372), "valtournenche": (45.8790, 7.6230),
    "bormio": (46.4640, 10.3730), "folgarida": (46.3031, 10.8656), "folgaria": (45.9026, 11.1866),
    "lusia": (46.3769, 11.6593), "kronplatz": (46.7767, 11.9503), "bondone": (46.0389, 11.0660),
    "macugnaga": (45.9682, 7.9674),
    # bottom station of the main lift (OpenSkiMap), checked 25 Dec 2026
    "gressoney": (45.8579, 7.8120), "gressoney-sj": (45.7608, 7.8340), "crevacol": (45.8203, 7.1482),
    "colere": (45.9766, 10.0738), "solda": (46.5159, 10.5952), "schoeneben": (46.8217, 10.5088),
    "merano2000": (46.6711, 11.2101), "plose": (46.6981, 11.6830), "cermis": (46.2832, 11.4716),
    "siusi": (46.5402, 11.5637),
}
# google.json: minutes read off Google Maps by hand. Google / OSRM per resort corrects OSRM from anywhere,
# the nearer of the two cities counting more. Torino is left out where only a reading with traffic exists (Brenner motorway side).
# Those minutes are for a road without traffic, and Luca wants them shown as they are (25 Dec 2026): nothing added.
# Checked on 18 other routes: mean error about 5 min, worst 10.


def km(a, b):  # same as hav() in index.html
    la, lo, lb, lp = map(math.radians, (*a, *b))
    return 12742 * math.asin(math.sqrt(math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lp - lo) / 2) ** 2))


def table(src, dst):
    """Durations and snap distances (m) for {name: (lat, lon)} -> {name: (lat, lon)}."""
    pts = [*src.values(), *dst.values()]
    idx = lambda a, n: ";".join(str(a + i) for i in range(n))
    url = ("https://router.project-osrm.org/table/v1/driving/" + ";".join(f"{lon},{lat}" for lat, lon in pts)
           + f"?sources={idx(0, len(src))}&destinations={idx(len(src), len(dst))}&annotations=duration")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "board-builder/1.0"}), timeout=60) as r:
        t = json.load(r)
    for n, p in zip([*src, *dst], t["sources"] + t["destinations"]):
        if p["distance"] > 600:
            print(f"check coordinates: {n} is {p['distance']:.0f} m from a road")
    return {(a, b): s for a, row in zip(src, t["durations"]) for b, s in zip(dst, row)}


def main():
    cities = {n: (la, lo) for n, la, lo in load("cities.json")}
    resorts = {r["id"]: BASE.get(r["id"], (r["lat"], r["lon"])) for r in load("resorts.json")}
    src = {**cities, **HUBS, **CLOSED}
    t = {}
    items = list(resorts.items())
    for i in range(0, len(items), 35):  # public server: max 100 points per call
        t.update(table(src, {**HUBS, **CLOSED, **dict(items[i:i + 35])}))

    def leg(a, b):
        s = t[a, b]
        crosses = s is None or any(t[a, p] + t[p, b] - s < 60 for p in CLOSED)
        return float("inf") if crosses else s

    def winter(c):
        """{resort: (seconds, hubs passed)}"""
        at = {h: (leg(c, h), [h]) for h in HUBS}
        on = lambda g, x: (at[g][0] + leg(g, x), at[g][1])
        for _ in HUBS:
            at = {h: min(at[h], *((s, v + [h]) for s, v in (on(g, h) for g in HUBS if g != h))) for h in HUBS}
        return {r: min((leg(c, r), []), *(on(h, r) for h in HUBS)) for r in resorts}

    best = {c: winter(c) for c in [*cities, *HUBS]}
    vias = lambda c: {r: v for r, (_, p) in best[c].items() if (v := [[*HUBS].index(h) for h in p if h != c])}
    raw = {c: {r: s for r, (s, _) in m.items()} for c, m in best.items()}
    google = load("google.json")
    fix = {r: {g: round(m[r] * 60 / raw[g][r], 3) for g, m in google.items() if r in m} for r in resorts}

    def factor(at, r):
        w = {g: (km(at, cities[g]) + 1) ** -2 for g in fix[r]}
        return sum(w[g] * fix[r][g] for g in w) / sum(w.values())

    out = {c: {r: round(s * factor(cities[c], r)) for r, s in raw[c].items()} for c in cities}
    assert all(s < 14 * 3600 for m in out.values() for s in m.values()), "no winter route"
    ends = [*HUBS, *resorts]
    route = {
        "ids": [*resorts], "hubs": len(HUBS), "at": {g: cities[g] for g in google}, "fix": [fix[r] for r in resorts],
        "p": [*HUBS.values(), *resorts.values(), *CLOSED.values()],
        "hub": [[round(s) for s in raw[h].values()] for h in HUBS],
        # hubs (by number) the winter road goes through, where it is not the direct one: the page draws it
        "via": {c: vias(c) for c in cities}, "hubvia": [vias(h) for h in HUBS],
        "pass": [[round(t[p, e]) for e in ends] for p in CLOSED],
    }
    for name, d in ("drive.json", out), ("route.json", route):
        json.dump(d, open(os.path.join(HERE, name), "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
