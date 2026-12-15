# -*- coding: utf-8 -*-
"""Keep the problem structure (days, matches, windows) separate from the instance (venue coordinates, distances, host-country fixings).

Structure (common to all instances): 12 groups, R1 days, R2/R3 candidate days and host-country fixed days (count_days.py),
match keys (g, r, i), the 96 pairs of the objective, windows (5a)(5b).
Instance: names and coordinates (or a distance matrix) of the 16 venues, and venue fixings of the 9 host-country matches. Saved as JSON.
"""
import json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from count_days import GROUPS, R1, D2, D3, FIX2, FIX3, days_R2, days_R3  # noqa: E402
from count_days import representatives as _representatives  # noqa: E402
from functools import lru_cache


@lru_cache(maxsize=None)
def representatives():
    """593 representatives (count_days.representatives computed once and reused)"""
    return _representatives()

MATCHES = [(g, r, i) for g in GROUPS for r in (1, 2, 3) for i in (0, 1)]
PAIRS = [((g, ra, i), (g, rb, j)) for g in GROUPS for ra, rb in ((1, 2), (2, 3)) for i in (0, 1) for j in (0, 1)]
# Teams in match (g, r, i) (numbers 1-4 within the group). R1 is 1-2 / 3-4, R2 is 1-3 / 2-4, R3 is 1-4 / 2-3
TEAMS_OF = {(1, 0): (1, 2), (1, 1): (3, 4), (2, 0): (1, 3), (2, 1): (2, 4), (3, 0): (1, 4), (3, 1): (2, 3)}
SCALE = 10                                  # distances are integers in units of 0.1 mile
NV = 16
HOST_G = ("A", "B", "C")
# Host-country fixed days (R1 is the first match of R1[g]; R2/R3 are FIX2/FIX3 of count_days)
HOST_DAY = {(g, 1): R1[g][0] for g in HOST_G} | {(g, 2): FIX2[g] for g in HOST_G} | {(g, 3): FIX3[g] for g in HOST_G}

REAL_COORDS = {
    "Mexico_City": (19.432608, -99.133209),   "Guadalajara": (20.659698, -103.349609),
    "Monterrey": (25.686613, -100.316116),    "Toronto": (43.651070, -79.347015),
    "Vancouver": (49.282729, -123.120738),    "Seattle": (47.595152, -122.331639),
    "Inglewood": (33.953300, -118.338700),    "Santa_Clara": (37.403000, -121.970000),
    "Kansas_City": (39.048900, -94.483900),   "Houston": (29.684700, -95.410700),
    "Arlington": (32.747300, -97.094500),     "Atlanta": (33.755000, -84.401000),
    "Miami_Gardens": (25.958000, -80.238900), "Foxborough": (42.090900, -71.264300),
    "Philadelphia": (39.900800, -75.167500),  "East_Rutherford": (40.813600, -74.074500),
}
REAL_HOST = {"A10": "Mexico_City", "A20": "Guadalajara", "A30": "Mexico_City",
             "B10": "Toronto", "B20": "Vancouver", "B30": "Vancouver",
             "C10": "Inglewood", "C20": "Seattle", "C30": "Inglewood"}


def mkey(m):
    return f"{m[0]}{m[1]}{m[2]}"


def parse_key(k):
    return (k[0], int(k[1]), int(k[2]))


def haversine(c1, c2):
    R = 3958.8
    (la1, lo1), (la2, lo2) = c1, c2
    la1, lo1, la2, lo2 = map(math.radians, (la1, lo1, la2, lo2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


class Instance:
    def __init__(self, name, venues, dist, host, coords=None, note=""):
        assert len(venues) == NV and len(dist) == NV
        self.name, self.venues, self.dist, self.coords, self.note = name, list(venues), dist, coords, note
        self.vidx = {v: i for i, v in enumerate(self.venues)}
        self.host = {parse_key(k) if isinstance(k, str) else k: v for k, v in host.items()}   # (g, r, i) -> venue name
        assert all(m in MATCHES and v in self.vidx for m, v in self.host.items())
        self.idist = [[int(round(d * SCALE)) for d in row] for row in dist]

    @classmethod
    def from_coords(cls, name, coords, host, note=""):
        venues = list(coords)
        dist = [[0.0 if a == b else haversine(coords[a], coords[b]) for b in venues] for a in venues]
        return cls(name, venues, dist, host, coords, note)

    @classmethod
    def real(cls):
        return cls.from_coords("real", REAL_COORDS, REAL_HOST, "FIFA World Cup 2026 (real data)")

    @classmethod
    def load(cls, path):
        j = json.loads(Path(path).read_text())
        if "coords" in j and j["coords"]:
            return cls.from_coords(j["name"], {k: tuple(v) for k, v in j["coords"].items()}, j["host"], j.get("note", ""))
        return cls(j["name"], j["venues"], j["dist"], j["host"], None, j.get("note", ""))

    def save(self, path):
        Path(path).write_text(json.dumps({"name": self.name, "note": self.note, "venues": self.venues,
                                          "coords": self.coords, "host": {mkey(m): v for m, v in self.host.items()},
                                          "dist": [[round(d, 3) for d in row] for row in self.dist]}, ensure_ascii=False, indent=1))

    def host_idx(self):
        return {m: self.vidx[v] for m, v in self.host.items()}


# ---------------------------------------------------------------- days
def day_map(d2, d3):
    day = {}
    for g in GROUPS:
        day[(g, 1, 0)], day[(g, 1, 1)] = R1[g]
        day[(g, 2, 0)] = day[(g, 2, 1)] = d2[g]
        day[(g, 3, 0)] = day[(g, 3, 1)] = d3[g]
    return day


def windows(day):
    """List of matches in (5a) 3-day windows (i = 1..13) and (5b) consecutive-day windows (i = 14..16)"""
    w = [[m for m in MATCHES if day[m] in (i, i + 1, i + 2)] for i in range(1, 14)]
    w += [[m for m in MATCHES if day[m] in (i, i + 1)] for i in range(14, 17)]
    return w


def interval_within(d2, d3):
    """Σ_teams |gap1 - gap2| (gap1 = R2 - R1, gap2 = R3 - R2). Smaller means closer to even spacing (the indicator from the 9/24 hypothesis)"""
    tot = 0
    for g in GROUPS:
        for i in (0, 1):                                  # the 2 teams of the i-th R1 match
            g1 = d2[g] - R1[g][i]; g2 = d3[g] - d2[g]
            tot += 2 * abs(g1 - g2)
    return tot


def swap_groups_of(d2, d3, host_g=HOST_G):
    """Group pairs with identical schedules not containing a host country (can be swapped wholesale)"""
    key = {g: (R1[g], d2[g], d3[g]) for g in GROUPS}
    out = []
    for a in GROUPS:
        for b in GROUPS:
            if a < b and key[a] == key[b] and a not in host_g and b not in host_g: out.append((a, b))
    return out


# ---------------------------------------------------------------- solution evaluation
def cost(sol, dist):
    return sum(dist[sol[a]][sol[b]] for a, b in PAIRS)


def integer_cost(sol, idist):
    return sum(idist[sol[a]][sol[b]] for a, b in PAIRS)


def check_full(sol, wins, host_idx):
    """Satisfies windows (5a)(5b), load (3), host-country fixing Sect. 4 ((1) holds by the form of sol)"""
    if not all(len({sol[m] for m in w}) == len(w) for w in wins): return False
    from collections import Counter
    c = Counter(sol.values())
    if not all(3 <= c.get(s, 0) <= 5 for s in range(NV)): return False
    return all(sol[m] == s for m, s in host_idx.items())


def sol_to_json(sol):
    return {mkey(m): int(s) for m, s in sol.items()}


def sol_from_json(j):
    return {parse_key(k): int(s) for k, s in j.items()}
