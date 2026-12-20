"""Build drive.json: seconds by car from each city to each resort, {city: {resort id: s}}.

Run again after editing resorts.json or cities.json: python drive.py
OSRM ignores winter closures, so any leg that crosses a pass in CLOSED is dropped
and the trip is rebuilt from legs between HUBS on roads that stay open.
"""
import json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
load = lambda f: json.load(open(os.path.join(HERE, f), encoding="utf-8"))

HUBS = {  # lat, lon
    "Colico": (46.1350, 9.3750),
    "Tirano": (46.2160, 10.1690), "Edolo": (46.1790, 10.3300), "Bormio": (46.4660, 10.3700),
    "Bolzano": (46.4830, 11.3350), "Glorenza": (46.6710, 10.5560),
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
# OSRM's demo car profile is a bit slow: on 21 routes checked against Google Maps (Dec 2026)
# x0.92 fits best, mean error about 7 min. google.json (minutes read off Google Maps by hand) wins where present.
SCALE = 0.92


def table(src, dst):
    """Durations and snap distances (m) for {name: (lat, lon)} -> {name: (lat, lon)}."""
    pts = [*src.values(), *dst.values()]
    idx = lambda a, n: ";".join(str(a + i) for i in range(n))
    url = ("https://router.project-osrm.org/table/v1/driving/" + ";".join(f"{lon},{lat}" for lat, lon in pts)
           + f"?sources={idx(0, len(src))}&destinations={idx(len(src), len(dst))}&annotations=duration")
    with urllib.request.urlopen(url, timeout=60) as r:
        t = json.load(r)
    for n, p in zip([*src, *dst], t["sources"] + t["destinations"]):
        if p["distance"] > 600:
            print(f"check coordinates: {n} is {p['distance']:.0f} m from a road")
    return {(a, b): s for a, row in zip(src, t["durations"]) for b, s in zip(dst, row)}


def main():
    cities = {n: (la, lo) for n, la, lo in load("cities.json")}
    resorts = {r["id"]: (r["lat"], r["lon"]) for r in load("resorts.json")}
    src = {**cities, **HUBS, **CLOSED}
    t = {}
    items = list(resorts.items())
    for i in range(0, len(items), 35):  # public server: max 100 points per call
        t.update(table(src, {**HUBS, **CLOSED, **dict(items[i:i + 35])}))

    def leg(a, b):
        s = t[a, b]
        crosses = s is None or any(t[a, p] + t[p, b] - s < 60 for p in CLOSED)
        return float("inf") if crosses else s

    out = {}
    for c in cities:
        at = {h: leg(c, h) for h in HUBS}
        for _ in HUBS:
            at = {h: min(at[h], *(at[g] + leg(g, h) for g in HUBS if g != h)) for h in HUBS}
        out[c] = {}
        for r in resorts:
            s = min(leg(c, r), *(at[h] + leg(h, r) for h in HUBS))
            assert s < 12 * 3600, f"no winter route {c} -> {r}"
            if s - t[c, r] > 300:
                print(f"{c} -> {r}: {t[c, r] / 3600:.2f}h in summer, {s / 3600:.2f}h in winter")
            out[c][r] = round(s * SCALE)
    for c, m in load("google.json").items():
        for r, v in m.items():
            out[c][r] = v * 60
    json.dump(out, open(os.path.join(HERE, "drive.json"), "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
