# -*- coding: utf-8 -*-
"""Build the benchmark of a hypothetical 2030 tournament (co-hosted by Spain, Portugal, and Morocco + 3 matches in South America).

  ../../.venv/bin/python build_2030.py      # instances/wc2030.json (48 teams, 20 venues), wc2030_18.json (without Spain's 2 replacement venues), wc2030_64.json (64 teams)

The 2030 match schedule and final venue list are not published (as of 2026-10-13; the research notes are not included in this copy), so we use what is known and build the rest as a problem "we assumed" (lab seminar, 10/8):
  - Venues: the 20 stadiums of the bid book + 2 replacement applications (Nou Mestalla, Balaídos) - 2 withdrawals (La Rosaleda, Riazor) = 20 (Spain 11, Portugal 3, Morocco 6)
    + the venues of the 3 centenary matches (Montevideo, Buenos Aires, Asunción). 23 in total. Coordinates from Wikipedia (independently re-verified)
  - Days: follow FIFA's proposed schedule (6/8-9 3 matches in South America, 6/13 opening ceremony, 6/13-14 opening matches of the main hosts, first matches of the other teams of the centenary groups 6/15-16, their second round 6/21-22, final 7/21)
    with day 1 = 6/8. The rest follows the rules of the official 2026 schedule, the only instance of FIFA's 48-team format (R1 up to 4 matches a day, R2 4 matches a day, R3 6 matches a day,
    round gaps 5-7 / 4-6, venue window 3 days (2 days in the R3 period)), shifted by 5 days: R1 days 6-12, R2 days 13-18, R3 days 19-22 (= 6/29; fits a 7/21 final if the round of 32 starts on 7/1)
  - Host countries: Spain (A1, opening 6/13), Portugal (B), Morocco (C). As with the 2026 host countries, the venues and days of 3 matches are fixed (2 at the main venue + 1 at the secondary venue)
  - Centenary groups: Uruguay (D1, 6/8 Montevideo), Argentina (E, 6/9 Buenos Aires), Paraguay (F, 6/9 Asunción). Only the first match is fixed to the home venue
    (structure "fixed"); the other match of the same group is on 6/15-16 (days 8-9), R2 on days 13-15 (gap12_by_group widens the gap from the South American first match to 5-14 days). South American venues have load exactly 1
  - Venue loads: the 20 European/African venues are [3, 4] for 69 matches; with 18 venues [3, 4] (54-72); 64 teams (93 matches) [4, 5]
  - Teams: anonymous except the host countries and the 3 South American countries
"""
import json
from pathlib import Path
from wcg import Structure, Instance

HERE = Path(__file__).resolve().parent
HOST_TEAMS = {"A": "Spain", "B": "Portugal", "C": "Morocco"}
HOST_VENUES = {"A": ("Bernabéu", "Camp Nou", "Bernabéu"), "B": ("Estádio da Luz", "Estádio do Dragão", "Estádio da Luz"),
               "C": ("Grand Stade Hassan II", "Moulay Abdellah", "Grand Stade Hassan II")}                         # main, secondary, main
CENT_TEAMS = {"D": "Uruguay", "E": "Argentina", "F": "Paraguay"}


def structure_48(name="wc2030", nv=23):
    """12 groups, 22 days (day 1 = 6/8). R1: A day 6 (opening), B and C days 7-8, D days 1 and 8, E and F days 2 and 9, G-L days 10-12"""
    R1 = {"A": (6, 6), "B": (7, 8), "C": (7, 8), "D": (1, 8), "E": (2, 9), "F": (2, 9),
          "G": (10, 10), "H": (10, 10), "I": (11, 11), "J": (11, 11), "K": (12, 12), "L": (12, 12)}
    return {"name": name, "groups": list("ABCDEFGHIJKL"), "nv": nv, "ndays": 22, "r1": {g: list(v) for g, v in R1.items()},
            "d2": list(range(13, 19)), "d3": list(range(19, 23)),
            "r2_per_day": {str(d): 4 for d in range(13, 19)}, "r3_per_day": {str(d): 6 for d in range(19, 23)},
            "r2_same_day": True, "gap12": [5, 7], "gap23": [4, 6], "gap12_by_group": {g: [5, 14] for g in CENT_TEAMS},
            "windows": [[i, 3] for i in range(1, 19)] + [[i, 2] for i in range(19, 22)], "load": [3, 4],
            "host": {"A": {"pos": 1, "r2_day": 13, "r3_day": 19}, "B": {"pos": 1, "r2_day": 13, "r3_day": 19},
                     "C": {"pos": 1, "r2_day": 14, "r3_day": 20}},
            "fixed": [f"{g}10" for g in CENT_TEAMS]}


def structure_64(name="wc2030_64", nv=23):
    """16 groups, 24 days. Same period layout as the 48-team version (R2 days 13-18, R3 days 19-24), with matches per day raised from 4 to 6
    (R1: G-O on days 10-12 at 6 matches/day, P on day 13. R2 is 4,6,6,6,6,4, R3 is 6,6,6,6,4,4).
    Extending R2 to day 20 was not adopted: 24 matches fall in the 3-day windows where R2 and R3 overlap, which was infeasible with 20 venues"""
    st = structure_48(name, nv)
    R1 = dict(st["r1"]); R1.update({"G": [10, 10], "H": [10, 10], "I": [10, 10], "J": [11, 11], "K": [11, 11], "L": [11, 11],
                                    "M": [12, 12], "N": [12, 12], "O": [12, 12], "P": [13, 13]})
    st.update({"groups": list("ABCDEFGHIJKLMNOP"), "ndays": 24, "r1": R1,
               "d2": list(range(13, 19)), "d3": list(range(19, 25)),
               "r2_per_day": {"13": 4, "14": 6, "15": 6, "16": 6, "17": 6, "18": 4}, "r3_per_day": {"19": 6, "20": 6, "21": 6, "22": 6, "23": 4, "24": 4},
               "windows": [[i, 3] for i in range(1, 19)] + [[i, 2] for i in range(19, 24)], "load": [4, 5]})
    return st


def load_venues(spain_applied=True):
    j = json.load(open(HERE / "data/venues_2030.json"))
    keep = {"candidate"} | ({"applied"} if spain_applied else set())
    main = [v for v in j["venues"] if v["status"] in keep]
    order = {"Spain": 0, "Portugal": 1, "Morocco": 2}
    main.sort(key=lambda v: (order[v["country"]], v["city"], v["stadium"]))
    name = lambda v: f"{v['stadium']}, {v['city']}"
    coords = {name(v): (v["lat"], v["lon"]) for v in main}
    cent = {c["team"]: name(c) for c in j["centenary"]}
    for c in j["centenary"]: coords[name(c)] = (c["lat"], c["lon"])
    assert set(cent) == set(CENT_TEAMS.values()), cent
    return coords, cent, {name(v): v["country"] for v in main}


def find(coords, key):
    hits = [v for v in coords if key in v]
    assert len(hits) == 1, (key, hits)
    return hits[0]


def build(st, coords, cent, country, name, load):
    venues = list(coords); vidx = {v: i for i, v in enumerate(venues)}
    st = dict(st); st["name"] = name; st["nv"] = len(venues); st["load"] = list(load)
    st["venue_load"] = {str(vidx[cent[t]]): [1, 1] for t in cent}                         # South American venues get exactly 1 match
    host = {f"{g}{r}0": find(coords, key) for g, keys in HOST_VENUES.items() for r, key in zip((1, 2, 3), keys)}
    fixed = {f"{g}10": cent[t] for g, t in CENT_TEAMS.items()}
    S = Structure(st)
    note = (f"Hypothetical FIFA World Cup 2030 ({len(S.groups) * 4} teams, {len(S.groups)} groups, {len(venues)} venues). Venues: bid book + replacement applications - withdrawals; "
            f"days assumed from FIFA's proposed schedule (day 1 = 6/8) and the 2026 rules. Venues fixed for 3 host-country matches and 3 centenary matches (South America). Official schedule not published")
    meta = {"year": 2030, "first_day": "2030-06-08", "hosts": HOST_TEAMS,
            "centenary": {g: {"team": t, "match": f"{g}10", "venue": cent[t], "day": S.r1[g][0]} for g, t in CENT_TEAMS.items()},
            "teams": {g: [HOST_TEAMS.get(g, CENT_TEAMS.get(g, f"{g}1")), f"{g}2", f"{g}3", f"{g}4"] for g in S.groups},
            "venue_country": country, "main_venues": len(venues) - len(cent), "main_load": list(load), "n_main_matches": len(S.matches) - len(cent),
            "coords_source": "data/venues_2030.json (Wikipedia stadium coordinates, independently cross-checked with Wikidata, OSM, and other-language Wikipedias; research notes not included)",
            "design": "R1 days 6-12 (A opens on day 6; centenary groups at home on days 1-2 + days 8-9), R2 days 13-18 at 4 matches/day, R3 days 19-22 at 6 matches/day, "
                      "gaps 5-7 / 4-6 (5-14 for R1->R2 of the centenary groups), window 3 days (2 days in the R3 period). The 64-team version is extended to 16 groups and 24 days"}
    inst = Instance.from_coords(name, st, coords, host, note, meta, fixed)
    return inst


def main():
    (HERE / "instances").mkdir(exist_ok=True)
    jobs = []
    coords, cent, country = load_venues(spain_applied=True)
    jobs.append((structure_48("wc2030"), coords, cent, country, "wc2030", (3, 4)))
    jobs.append((structure_64("wc2030_64"), coords, cent, country, "wc2030_64", (4, 5)))
    coords18, cent18, country18 = load_venues(spain_applied=False)
    jobs.append((structure_48("wc2030_18"), coords18, cent18, country18, "wc2030_18", (3, 4)))
    for st, co, ce, cn, name, load in jobs:
        inst = build(st, co, ce, cn, name, load)
        inst.save(HERE / f"instances/{name}.json"); inst = Instance.load(HERE / f"instances/{name}.json")
        S = inst.S; reps = S.representatives(); fx = inst.fixed_idx()
        print(f"{name}: groups {len(S.groups)} venues {S.nv} (main {inst.meta['main_venues']}) days {S.ndays} load {S.load} (South America [1,1])"
              f" schedules (representatives) {len(reps)} fixed {len(fx)} matches symmetry classes {S.sym_classes()}")
        for k, v in sorted(inst.host.items()): print(f"   host country {''.join(map(str, k))} (day {S.host_day.get(k[:2], S.r1[k[0]][k[2]])}) -> {v}")
        for k, v in sorted(inst.fixed.items()): print(f"   centenary {''.join(map(str, k))} (day {S.r1[k[0]][k[2]]}) -> {v}")
        print("   R2 candidates:", {g: S.r2_candidates(g) for g in S.groups})
        for m in S.matches:                                                 # South American venues must not be used except by the fixed matches
            for t in cent:
                s = inst.vidx[cent[t]]
                assert (s in inst.allowed(m)) == (fx.get(m) == s), (m, t)


if __name__ == "__main__":
    main()
