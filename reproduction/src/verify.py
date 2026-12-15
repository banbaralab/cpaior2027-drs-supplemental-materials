# -*- coding: utf-8 -*-
"""Verify the output Excel schedules independently of the solvers.

Read the wc26_schedule*.xlsx written by each model and independently check that it satisfies all of constraints (3c)-(3j),
the host-country fixing, and the R1 day fixing.
The objective (total travel distance) is also recomputed from the venue assignment.

    ../.venv/bin/python verify.py                      # verify all existing xlsx files
    ../.venv/bin/python verify.py wc26_schedule_cpsat.xlsx
"""
import glob
import math
import os
import re
import sys
from collections import defaultdict

import pandas as pd

# ---------------------------
# Data (same definitions as the 4 model files; an independent copy on the verification side)
# ---------------------------
VENUE_COORDS = {
    "Mexico_City":      (19.432608, -99.133209),
    "Guadalajara":      (20.659698, -103.349609),
    "Monterrey":        (25.686613, -100.316116),
    "Toronto":          (43.651070, -79.347015),
    "Vancouver":        (49.282729, -123.120738),
    "Seattle":          (47.595152, -122.331639),
    "Inglewood":        (33.953300, -118.338700),
    "Santa_Clara":      (37.403000, -121.970000),
    "Kansas_City":      (39.048900, -94.483900),
    "Houston":          (29.684700, -95.410700),
    "Arlington":        (32.747300, -97.094500),
    "Atlanta":          (33.755000, -84.401000),
    "Miami_Gardens":    (25.958000, -80.238900),
    "Foxborough":       (42.090900, -71.264300),
    "Philadelphia":     (39.900800, -75.167500),
    "East_Rutherford":  (40.813600, -74.074500),
}


def haversine_miles(c1, c2):
    R = 3958.8
    (lat1, lon1), (lat2, lon2) = c1, c2
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = (math.sin(dlat/2)**2 +
         math.cos(lat1)*math.cos(lat2)*(math.sin(dlon/2)**2))
    return 2 * R * math.asin(math.sqrt(h))


DIST = {a: {b: (0.0 if a == b else haversine_miles(VENUE_COORDS[a], VENUE_COORDS[b]))
            for b in VENUE_COORDS} for a in VENUE_COORDS}

DAY_LABELS = ["2026-06-%02d" % d for d in range(11, 28)]
D1 = list(range(1, 8))      # 6/11-6/17
D2 = list(range(8, 14))     # 6/18-6/23
D3 = list(range(14, 18))    # 6/24-6/27
DR = {1: D1, 2: D2, 3: D3}

# Cell format:  "m8 (C1): C3 vs C4"   (multiple matches separated by " | ")
CELL_RE = re.compile(r"m(\d+) \(([A-L])(\d)\): (\S+) vs (\S+)")


def load(path):
    """xlsx -> [(mid, group, round, team1, team2, venue, day_index), ...]"""
    df = pd.read_excel(path, sheet_name="Schedule", index_col=0)
    rows = []
    for venue in df.index:
        if not isinstance(venue, str) or venue not in VENUE_COORDS:
            continue
        for dlab in df.columns:
            cell = df.loc[venue, dlab]
            if not isinstance(cell, str) or not cell.strip():
                continue
            for part in cell.split(" | "):
                m = CELL_RE.match(part.strip())
                if not m:
                    raise ValueError(f"Cannot parse cell format: {path} [{venue},{dlab}] {part!r}")
                mid, g_tag, rnd, t1, t2 = m.groups()
                # Take the group from the team names, not from the label tag.
                # In mip_schedule.xlsx shipped with the prior work the tags are off
                # (m5 is "C1 vs C2" but its tag is "(D1)"), so the tags are not trusted.
                rows.append((int(mid), t1[0], int(rnd), t1, t2,
                             venue, DAY_LABELS.index(str(dlab)) + 1))
    return rows


def verify(path):
    return verify_rows(load(path))


def verify_rows(rows):
    errs = []

    def check(cond, msg):
        if not cond:
            errs.append(msg)

    # --- basics ---
    check(len(rows) == 72, f"Number of matches is not 72: {len(rows)}")
    check(len({r[0] for r in rows}) == 72, "Duplicate or missing match IDs")

    by_day = defaultdict(list)      # day -> [row]
    by_venue = defaultdict(list)    # venue -> [day]
    venue_of = {}                   # (team, round) -> venue
    day_of = {}                     # mid -> day
    for (mid, g, rnd, t1, t2, venue, d) in rows:
        by_day[d].append((mid, g, rnd, venue))
        by_venue[venue].append(d)
        day_of[mid] = d
        for t in (t1, t2):
            check(venue_of.get((t, rnd), venue) == venue,
                  f"{t} appears at multiple venues in round {rnd}")
            venue_of[(t, rnd)] = venue
        # correspondence between rounds and day windows
        check(d in DR[rnd], f"m{mid}(R{rnd}) is outside its day window: {DAY_LABELS[d-1]}")

    # --- (3d) R1 and R2 have 4 matches per day (except 6/11 and 6/12) ---
    for r in (1, 2):
        for d in DR[r]:
            if d in (1, 2):          # 6/11, 6/12 are exceptions
                continue
            n = sum(1 for (_, _, rr, _) in by_day[d] if rr == r)
            check(n == 4, f"(3d) number of R{r} matches on {DAY_LABELS[d-1]} is not 4: {n}")

    # --- (3e) R3 has 6 matches per day ---
    for d in D3:
        n = len(by_day[d])
        check(n == 6, f"(3e) number of matches on {DAY_LABELS[d-1]} is not 6: {n}")

    # --- (3f) 3-5 matches per venue ---
    for v, days in by_venue.items():
        check(3 <= len(days) <= 5, f"(3f) number of matches at {v} is outside 3-5: {len(days)}")

    # --- (3g) paired matches (same group, same round) are on the same day ---
    pair = defaultdict(list)
    for (mid, g, rnd, _, _, _, d) in rows:
        pair[(g, rnd)].append((mid, d))
    for (g, rnd), lst in pair.items():
        if len(lst) != 2:
            errs.append(f"(3g) number of matches of group {g} R{rnd} is not 2: {len(lst)}")
            continue
        (mA, dA), (mB, dB) = sorted(lst)
        if dA in (1, 2, 3) or dB in (1, 2, 3):   # 6/11-6/13 are excluded
            continue
        check(dA == dB, f"(3g) m{mA}/m{mB} (group {g} R{rnd}) are on different days: "
                        f"{DAY_LABELS[dA-1]} / {DAY_LABELS[dB-1]}")

    # --- (3h) no matches on consecutive days at the same venue ---
    #     model: z[s,i] + z[s,i+1] <= 1 for i in 1..16 -> covers all days
    for v, days in by_venue.items():
        ds = sorted(set(days))
        for i in range(len(ds) - 1):
            check(ds[i+1] - ds[i] >= 2,
                  f"(3h) {v} hosts on consecutive days: {DAY_LABELS[ds[i]-1]}, {DAY_LABELS[ds[i+1]-1]}")

    # --- (3i) R1 and R2 only: no 2 or more matches within 3 consecutive days ---
    #     model: z[s,i] + z[s,i+1] + z[s,i+2] <= 1 for i in 1..13
    #     the window start i goes up to 13, so days 1-15 are covered.
    #     days 16 and 17 (6/26, 6/27) are only subject to the consecutive-day ban of (3h).
    #     two days d1 < d2 violate it when some window i ∈ [1,13] contains both.
    for v, days in by_venue.items():
        ds = sorted(set(days))
        for i in range(len(ds) - 1):
            d1, d2 = ds[i], ds[i+1]
            if d2 - d1 > 2:
                continue
            lo, hi = max(1, d2 - 2), min(13, d1)
            check(lo > hi,
                  f"(3i) {v} has 2 matches in a 3-day window: {DAY_LABELS[d1-1]}, {DAY_LABELS[d2-1]}")

    # --- (3j) gap to the next match of the same group: R1->R2 is 5-7 days, R2->R3 is 4-6 days ---
    chain = defaultdict(dict)   # (group, teamkey) -> {round: day}
    for (mid, g, rnd, t1, t2, _, d) in rows:
        key = "A" if f"{g}1" in (t1, t2) else "B"   # the one containing G1 is chain A, the other chain B
        chain[(g, key)][rnd] = (mid, d)
    for (g, key), rr in chain.items():
        for r, (lo, hi) in ((1, (5, 7)), (2, (4, 6))):
            if r in rr and r + 1 in rr:
                (mA, dA), (mB, dB) = rr[r], rr[r+1]
                check(lo <= dB - dA <= hi,
                      f"(3j) group {g} chain {key} R{r}->R{r+1} gap is outside {lo}-{hi} days: "
                      f"{dB - dA} days (m{mA} {DAY_LABELS[dA-1]} -> m{mB} {DAY_LABELS[dB-1]})")

    # --- host-country fixing ---
    HOST_FIX = [
        ("A", 1, "Mexico_City",  "2026-06-11"), ("A", 2, "Guadalajara", "2026-06-18"),
        ("A", 3, "Mexico_City",  "2026-06-24"),
        ("B", 1, "Toronto",      "2026-06-12"), ("B", 2, "Vancouver",   "2026-06-18"),
        ("B", 3, "Vancouver",    "2026-06-24"),
        ("C", 1, "Inglewood",    "2026-06-12"), ("C", 2, "Seattle",     "2026-06-19"),
        ("C", 3, "Inglewood",    "2026-06-25"),
    ]
    for (g, rnd, venue, dlab) in HOST_FIX:
        hit = [(mid, v, d) for (mid, gg, rr, t1, t2, v, d) in rows
               if gg == g and rr == rnd and f"{g}1" in (t1, t2)]
        check(len(hit) == 1, f"Host-country fixing: the {g}1 match of group {g} R{rnd} is not unique")
        if hit:
            mid, v, d = hit[0]
            check(v == venue and DAY_LABELS[d-1] == dlab,
                  f"Violates host-country fixing: group {g} R{rnd} should be {venue}/{dlab} but is "
                  f"{v}/{DAY_LABELS[d-1]}")

    # --- R1 day fixing ---
    R1_FIX = {"A": 1, "B": None, "C": None, "D": 3,
              "E": 4, "F": 4, "G": 5, "H": 5, "I": 6, "J": 6, "K": 7, "L": 7}
    for g, d_expected in R1_FIX.items():
        if d_expected is None:
            continue
        days = sorted({d for (_, gg, rr, _, _, _, d) in rows if gg == g and rr == 1})
        check(days == [d_expected],
              f"R1 day fixing: group {g} should be on {DAY_LABELS[d_expected-1]} but is on "
              f"{[DAY_LABELS[d-1] for d in days]}")

    # --- recompute the objective ---
    total = 0.0
    teams = sorted({t for (_, _, _, t1, t2, _, _) in rows for t in (t1, t2)})
    check(len(teams) == 48, f"Number of teams is not 48: {len(teams)}")
    for t in teams:
        vs = [venue_of.get((t, r)) for r in (1, 2, 3)]
        if all(vs):
            total += DIST[vs[0]][vs[1]] + DIST[vs[1]][vs[2]]
        else:
            errs.append(f"Some venues of {t} are undetermined: {vs}")

    return total, errs


def main():
    # Keeping a hand-written list makes us forget to verify new models' solutions (colgen's 29,933.1
    # was missed for a week). Scan all wc26_schedule*.xlsx files.
    targets = sys.argv[1:] or sorted(glob.glob("wc26_schedule*.xlsx"))

    ng = False
    for path in targets:
        print(f"\n=== {path} ===")
        try:
            total, errs = verify(path)
        except Exception as e:
            print(f"  Failed to read: {e}")
            ng = True
            continue
        print(f"  Total travel distance (recomputed): {total:.1f} miles")
        if errs:
            ng = True
            print(f"  * {len(errs)} violations:")
            for e in errs[:20]:
                print(f"    - {e}")
            if len(errs) > 20:
                print(f"    ... {len(errs) - 20} more")
        else:
            print("  No constraint violations")
    return 1 if ng else 0


if __name__ == "__main__":
    sys.exit(main())
