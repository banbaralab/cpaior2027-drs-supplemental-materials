# -*- coding: utf-8 -*-
"""`../2026-09-29_system_pw/wc.py` + `count_days.py` generalized to any tournament (numbers of groups and venues, days).

Structure: groups, number of venues, R1 days (fixed), R2/R3 candidate days and matches per day, round gaps, venue windows, venue loads,
  host countries (position within the group and fixed days), usable venues per group (Korea / Japan in 2002). Stored in "structure" of the instance JSON.
  Optional items for 2030: per-venue load "venue_load" (the 3 South American venues get exactly 1 match) and matches with a fixed venue other than host-country matches, "fixed"
  (one R1 match each of Uruguay, Argentina, and Paraguay; the day stays the structure's R1 day, only the venue is fixed).
Instance: venue names and coordinates (or a distance matrix), venue fixings of host-country matches, venues of fixed matches ("fixed"), and the structure.
  JSON without "structure" (`../2026-09-29_system_pw/instances/*.json`) is read as the 2026 structure (for regression tests).
  On existing instances with neither fixed nor venue_load, behaves the same as `../2026-10-04_past_cups/` (the CpModel protos match; test_regression.py).

Schedule pattern: {g: (d2a, d2b, d3)} (day of the first R2 match, day of the second R2 match, R3 day). 2026 has r2_same_day, so d2a == d2b.
  representatives(S) enumerates in the same order as count_days.representatives, so for 2026 the 593 come out with the same numbers.
"""
import json, math
from collections import Counter
from functools import lru_cache
from pathlib import Path

SCALE = 10                                  # distances are integers in units of 0.1 mile
# Teams in match (r, i) (positions 1-4 within the group). R1 is 1-2 / 3-4, R2 is 1-3 / 2-4, R3 is 1-4 / 2-3 (FIFA's standard order)
TEAMS_OF = {(1, 0): (1, 2), (1, 1): (3, 4), (2, 0): (1, 3), (2, 1): (2, 4), (3, 0): (1, 4), (3, 1): (2, 3)}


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


def structure_2026():
    """The 2026 structure (the constants of count_days.py put into JSON form as is)"""
    R1 = {"A": (1, 1), "B": (2, 3), "C": (2, 3), "D": (3, 3), "E": (4, 4), "F": (4, 4),
          "G": (5, 5), "H": (5, 5), "I": (6, 6), "J": (6, 6), "K": (7, 7), "L": (7, 7)}
    return {"name": "wc2026", "groups": list("ABCDEFGHIJKL"), "nv": 16, "ndays": 17,
            "r1": {g: list(v) for g, v in R1.items()},
            "d2": list(range(8, 14)), "d3": list(range(14, 18)),
            "r2_per_day": {str(d): 4 for d in range(8, 14)}, "r3_per_day": {str(d): 6 for d in range(14, 18)},
            "r2_same_day": True, "gap12": [5, 7], "gap23": [4, 6],
            "windows": [[i, 3] for i in range(1, 14)] + [[i, 2] for i in range(14, 17)],
            "load": [3, 5],
            "host": {"A": {"pos": 1, "r2_day": 8, "r3_day": 14}, "B": {"pos": 1, "r2_day": 8, "r3_day": 14},
                     "C": {"pos": 1, "r2_day": 9, "r3_day": 15}}}


class Structure:
    def __init__(self, j):
        self.json = j
        self.name = j.get("name", "")
        self.groups = list(j["groups"]); self.nv = int(j["nv"]); self.ndays = int(j["ndays"])
        self.r1 = {g: tuple(int(x) for x in j["r1"][g]) for g in self.groups}
        self.d2 = [int(d) for d in j["d2"]]; self.d3 = [int(d) for d in j["d3"]]
        self.r2_per_day = {int(k): int(v) for k, v in j["r2_per_day"].items()}      # R2 matches per day
        self.r3_per_day = {int(k): int(v) for k, v in j["r3_per_day"].items()}      # R3 matches per day (twice the number of groups)
        assert all(v % 2 == 0 for v in self.r3_per_day.values()), "R3 has same group, same day, so matches per day must be even"
        self.r2_same_day = bool(j.get("r2_same_day", False))
        self.gap12 = tuple(int(x) for x in j["gap12"]); self.gap23 = tuple(int(x) for x in j["gap23"])
        # Per-group gap overrides "gap12_by_group" / "gap23_by_group": {g: [lo, hi]} (groups without one use gap12 / gap23).
        # In 2030 the centenary groups have nearly two weeks from the South American first match (6/8-9) to the second round (6/21-22) (FIFA's proposed schedule)
        self.gap12_g = {g: tuple(int(x) for x in j.get("gap12_by_group", {}).get(g, j["gap12"])) for g in self.groups}
        self.gap23_g = {g: tuple(int(x) for x in j.get("gap23_by_group", {}).get(g, j["gap23"])) for g in self.groups}
        self.windows_spec = [(int(a), int(b)) for a, b in j["windows"]]
        self.load = tuple(int(x) for x in j["load"])
        # Per-venue load {venue number: (lo, hi)} (venues without one use load; the 3 South American venues of 2030 are [1, 1])
        self.venue_load = {int(s): (int(v[0]), int(v[1])) for s, v in j.get("venue_load", {}).items()}
        assert all(0 <= s < self.nv for s in self.venue_load), self.venue_load
        self.host = {g: {"pos": int(h["pos"]), "r2_day": h.get("r2_day"), "r3_day": h.get("r3_day")}
                     for g, h in j.get("host", {}).items()}
        self.group_venues = {g: [int(s) for s in v] for g, v in j.get("group_venues", {}).items()}   # g -> usable venue numbers
        self.matches = [(g, r, i) for g in self.groups for r in (1, 2, 3) for i in (0, 1)]
        self.pairs = [((g, ra, i), (g, rb, jj)) for g in self.groups for ra, rb in ((1, 2), (2, 3)) for i in (0, 1) for jj in (0, 1)]
        self.midx = {m: i for i, m in enumerate(self.matches)}
        self.host_g = tuple(self.host)
        # Matches with a host-country team ((g, r) -> i) and their fixed days ((g, r) -> day)
        self.host_match = {(g, r): next(i for i in (0, 1) if h["pos"] in TEAMS_OF[(r, i)])
                           for g, h in self.host.items() for r in (1, 2, 3)}
        self.host_day = {}
        for g, h in self.host.items():
            self.host_day[(g, 1)] = self.r1[g][self.host_match[(g, 1)]]
            if h["r2_day"] is not None: self.host_day[(g, 2)] = int(h["r2_day"])
            if h["r3_day"] is not None: self.host_day[(g, 3)] = int(h["r3_day"])
        self.host_matches = {(g, r, self.host_match[(g, r)]) for g in self.host for r in (1, 2, 3)}
        # Matches with a fixed venue other than host-country matches ("fixed": ["A11", ...]; venue names are on the instance side). Days are not fixed
        self.fixed_matches = {parse_key(k) for k in j.get("fixed", [])}
        assert self.fixed_matches <= set(self.midx), self.fixed_matches
        assert not (self.fixed_matches & self.host_matches), "host-country matches must not be in fixed (they are fixed by host)"
        self.fixed_g = {m[0] for m in self.fixed_matches}                                 # groups with fixed matches
        self.pinned_g = set(self.host) | self.fixed_g                                     # groups that cannot be swapped with other groups
        # Groups that cannot be relabeled by positions 1<->2, 3<->4 (which swaps the labels of the 2 matches of R2 and R3; the 2 R1 matches stay):
        # host countries and groups with fixed matches in R2 or R3 (if only in R1, relabeling does not move the fixed match)
        self.no_relabel_g = set(self.host) | {m[0] for m in self.fixed_matches if m[1] != 1}
        self.r1_per_day = Counter(d for g in self.groups for d in self.r1[g])
        self._reps = None

    def load_of(self, s):
        """(lo, hi) of the load of venue s (load if not in venue_load)"""
        return self.venue_load.get(s, self.load)

    # ------------------------------------------------------------ schedule enumeration
    def r2_candidates(self, g):
        """(d2a, d2b) of group g. The 2 R2 matches include all 4 teams, so both are within gap12 of the days of the 2 R1 matches"""
        a, b = self.r1[g]; lo, hi = self.gap12_g[g]
        w = [d for d in self.d2 if max(a, b) + lo <= d <= min(a, b) + hi]
        out = []
        for da in w:
            for db in w:
                if self.r2_same_day and da != db: continue
                hd = self.host_day.get((g, 2))
                if hd is not None and (da if self.host_match[(g, 2)] == 0 else db) != hd: continue
                out.append((da, db))
        return out

    def r3_candidates(self, g, da, db):
        lo, hi = self.gap23_g[g]
        w = [d for d in self.d3 if max(da, db) + lo <= d <= min(da, db) + hi]
        hd = self.host_day.get((g, 3))
        return [d for d in w if d == hd] if hd is not None else w

    def patterns(self):
        """Enumerate all feasible schedules (same order as count_days.patterns: fix R2 for all groups, then R3)"""
        G = self.groups; out = []
        c2 = {g: self.r2_candidates(g) for g in G}
        t2 = Counter(self.r2_per_day); t3 = Counter({d: n // 2 for d, n in self.r3_per_day.items()})

        def rec3(i, acc2, acc3, cnt):
            if i == len(G):
                if cnt == t3: out.append({g: (acc2[g][0], acc2[g][1], acc3[g]) for g in G})
                return
            g = G[i]
            for d in self.r3_candidates(g, *acc2[g]):
                cnt[d] += 1
                if cnt[d] <= t3.get(d, 0): acc3[g] = d; rec3(i + 1, acc2, acc3, cnt); del acc3[g]
                cnt[d] -= 1

        def rec2(i, acc2, cnt):
            if i == len(G):
                if cnt == t2: rec3(0, acc2, {}, Counter())
                return
            g = G[i]
            for da, db in c2[g]:
                cnt[da] += 1; cnt[db] += 1
                if cnt[da] <= t2.get(da, 0) and cnt[db] <= t2.get(db, 0): acc2[g] = (da, db); rec2(i + 1, acc2, cnt); del acc2[g]
                cnt[da] -= 1; cnt[db] -= 1

        rec2(0, {}, Counter())
        return out

    def group_key(self, g):
        """Key for swappability: the R1 schedule, the usable venues (Korea / Japan in 2002; groups with different venues cannot be swapped), and venue-fixed matches
        (2030; groups with fixed matches are excluded from swapping by pinned_g, so the key only carries them as a marker)"""
        return (self.r1[g], tuple(self.group_venues.get(g, ())), tuple(sorted(m[1:] for m in self.fixed_matches if m[0] == g)))

    def sym_classes(self):
        """Classes of groups with the same R1 schedule and usable venues that are neither host countries nor groups with fixed matches (swapping them wholesale gives the same problem).
        Groups with fixed matches have different distances if their fixed venues differ, so they are not swapped with each other either"""
        cls = {}
        for g in self.groups:
            if g in self.pinned_g: continue
            cls.setdefault(self.group_key(g), []).append(g)
        return [c for c in cls.values() if len(c) >= 2]

    def canon(self, pat):
        """Map equivalent schedules to the same key. (1) For non-host groups, relabeling positions 1<->2, 3<->4 swaps the labels of the 2 R2 matches
        (the 2 R1 matches are invariant as a set, and R3 is on one day), so (da, db) is normalized to (min, max) (groups with fixed matches in R2 or R3
        are not normalized, since relabeling moves the fixed match; no_relabel_g). (2) Sort within swappable group classes"""
        key = {g: (pat[g] if g in self.no_relabel_g else (min(pat[g][:2]), max(pat[g][:2]), pat[g][2])) for g in self.groups}
        for c in self.sym_classes():
            for g, v in zip(c, sorted(key[g] for g in c)): key[g] = v
        return tuple(key[g] for g in self.groups)

    def representatives(self):
        """Representatives modulo symmetry (the first one met in each orbit; for 2026 the same 593 in the same order as count_days.representatives)"""
        if self._reps is None:
            seen, out = set(), []
            for pat in self.patterns():
                k = self.canon(pat)
                if k in seen: continue
                seen.add(k); out.append(pat)
            self._reps = out
        return self._reps

    # ------------------------------------------------------------ schedule -> match days and windows
    def day_map(self, pat):
        day = {}
        for g in self.groups:
            day[(g, 1, 0)], day[(g, 1, 1)] = self.r1[g]
            day[(g, 2, 0)], day[(g, 2, 1)] = pat[g][0], pat[g][1]
            day[(g, 3, 0)] = day[(g, 3, 1)] = pat[g][2]
        return day

    def windows(self, day):
        """(5) Venue windows: lists of matches on days [start, start+L-1] (matches in the same window have distinct venues)"""
        return [[m for m in self.matches if a <= day[m] <= a + L - 1] for a, L in self.windows_spec]

    def team_days(self, g, pat_g):
        """(R1 day, R2 day, R3 day) of each position 1-4 of group g"""
        da, db, d3 = pat_g; out = {}
        for pos in (1, 2, 3, 4):
            i1 = 0 if pos in TEAMS_OF[(1, 0)] else 1; i2 = 0 if pos in TEAMS_OF[(2, 0)] else 1
            out[pos] = (self.r1[g][i1], da if i2 == 0 else db, d3)
        return out

    def interval_within(self, pat):
        """Σ_teams |gap1 - gap2| (smaller when the gaps are closer to even; same value as interval_within for 2026)"""
        tot = 0
        for g in self.groups:
            for d1, d2, d3 in self.team_days(g, pat[g]).values(): tot += abs((d2 - d1) - (d3 - d2))
        return tot

    def swap_groups_of(self, pat):
        """Group pairs with identical schedules (R1, R2, R3) and usable venues, with neither host countries nor fixed matches (symmetry of the lower-level model)"""
        key = {g: (self.group_key(g), pat[g]) for g in self.groups}
        return [(a, b) for a in self.groups for b in self.groups
                if a < b and key[a] == key[b] and a not in self.pinned_g and b not in self.pinned_g]

    def pattern_feasible(self, pat):
        """Whether (2)(6) and the host-country fixed days are satisfied (for checking the official schedule)"""
        G = self.groups
        if Counter(d for g in G for d in pat[g][:2]) != Counter(self.r2_per_day): return False
        if Counter(pat[g][2] for g in G) != Counter({d: n // 2 for d, n in self.r3_per_day.items()}): return False
        return all((pat[g][0], pat[g][1]) in self.r2_candidates(g) and pat[g][2] in self.r3_candidates(g, *pat[g][:2]) for g in G)


class Instance:
    def __init__(self, name, structure, venues, dist, host, coords=None, note="", meta=None, fixed=None):
        S = structure if isinstance(structure, Structure) else Structure(structure)
        assert len(venues) == S.nv and len(dist) == S.nv, (len(venues), S.nv)
        self.S = S; self.name, self.venues, self.dist, self.coords, self.note = name, list(venues), dist, coords, note
        self.meta = meta or {}
        self.vidx = {v: i for i, v in enumerate(self.venues)}
        self.host = {parse_key(k) if isinstance(k, str) else k: v for k, v in host.items()}     # (g, r, i) -> venue name
        assert all(m in S.midx and v in self.vidx for m, v in self.host.items()), self.host
        assert set(self.host) == S.host_matches, (set(self.host), S.host_matches)
        # Venues of fixed matches other than host-country matches ("fixed": {"A11": venue name}). The key set must match the structure's fixed_matches
        self.fixed = {parse_key(k) if isinstance(k, str) else k: v for k, v in (fixed or {}).items()}
        assert set(self.fixed) == S.fixed_matches, (set(self.fixed), S.fixed_matches)
        assert all(v in self.vidx for v in self.fixed.values()), self.fixed
        self.idist = [[int(round(d * SCALE)) for d in row] for row in dist]
        # Venues whose load upper bound is filled only by matches fixed there (the 3 South American venues of 2030). Not usable by unfixed matches (preprocessing)
        cnt = Counter(self.fixed_idx().values())
        assert all(cnt[s] <= S.load_of(s)[1] for s in cnt), "fixed matches exceed the venue's load upper bound"
        self.full = {s for s in cnt if cnt[s] == S.load_of(s)[1]}

    @classmethod
    def from_coords(cls, name, structure, coords, host, note="", meta=None, fixed=None):
        venues = list(coords)
        dist = [[0.0 if a == b else haversine(coords[a], coords[b]) for b in venues] for a in venues]
        return cls(name, structure, venues, dist, host, coords, note, meta, fixed)

    @classmethod
    def load(cls, path):
        j = json.loads(Path(path).read_text())
        st = j.get("structure") or structure_2026()
        coords = {k: tuple(v) for k, v in j["coords"].items()} if j.get("coords") else None
        if coords is not None:
            return cls.from_coords(j["name"], st, coords, j["host"], j.get("note", ""), j.get("meta"), j.get("fixed"))
        return cls(j["name"], st, j["venues"], j["dist"], j["host"], None, j.get("note", ""), j.get("meta"), j.get("fixed"))

    def save(self, path):
        Path(path).write_text(json.dumps({"name": self.name, "note": self.note, "structure": self.S.json, "venues": self.venues,
                                          "coords": self.coords, "host": {mkey(m): v for m, v in self.host.items()},
                                          "fixed": {mkey(m): v for m, v in self.fixed.items()},
                                          "dist": [[round(d, 3) for d in row] for row in self.dist], "meta": self.meta},
                                         ensure_ascii=False, indent=1))

    def host_idx(self):
        return {m: self.vidx[v] for m, v in self.host.items()}

    def fixed_idx(self):
        """All matches with a fixed venue (host country + fixed): (g, r, i) -> venue number"""
        out = self.host_idx()
        out.update({m: self.vidx[v] for m, v in self.fixed.items()})
        return out

    def allowed(self, m):
        """Venue numbers usable by match m (all if no group_venues). Fixed matches (other than host-country) only their fixed venue.
        Venues whose load upper bound is filled by fixed matches (full) are not usable by matches other than those fixed there"""
        if m in self.fixed: return [self.vidx[self.fixed[m]]]
        gv = self.S.group_venues.get(m[0])
        base = list(range(self.S.nv)) if gv is None else gv
        if not self.full: return base
        mine = self.fixed_idx().get(m)
        return [s for s in base if s not in self.full or s == mine]


# ---------------------------------------------------------------- solution evaluation
def cost(S, sol, dist):
    return sum(dist[sol[a]][sol[b]] for a, b in S.pairs)


def integer_cost(S, sol, idist):
    return sum(idist[sol[a]][sol[b]] for a, b in S.pairs)


def check_full(inst, sol, wins):
    """Satisfies windows (5), load (3) (per venue), venue fixing Sect. 4 (host country + fixed), and per-group venue restrictions ((1) holds by the form of sol)"""
    S = inst.S
    if not all(len({sol[m] for m in w}) == len(w) for w in wins): return False
    c = Counter(sol.values())
    if not all(S.load_of(s)[0] <= c.get(s, 0) <= S.load_of(s)[1] for s in range(S.nv)): return False
    if not all(sol[m] in inst.allowed(m) for m in S.matches): return False
    return all(sol[m] == s for m, s in inst.fixed_idx().items())


def sol_to_json(sol):
    return {mkey(m): int(s) for m, s in sol.items()}


def sol_from_json(j):
    return {parse_key(k): int(s) for k, s in j.items()}
